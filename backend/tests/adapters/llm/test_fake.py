"""`FakeClient`: answers scripted by prompt name, for tests and `run --llm fake` (task 05.2).

It is never selectable through `LLM_PROVIDER`: no source module outside `fake.py` may name it or
import its module, so a provider registry cannot list it. All texts are synthetic (RN-901).
"""

import ast
from pathlib import Path

import pytest

from gradus.adapters.llm.client import (
    _REQUEST_KEY,
    ClientError,
    ClientRequest,
    LLMClient,
    Message,
    Role,
    TokenUsage,
)
from gradus.adapters.llm.fake import FakeClient, UnscriptedPrompt

SOURCE = Path(__file__).resolve().parents[3] / "src" / "gradus"
FAKE_MODULE = SOURCE / "adapters" / "llm" / "fake.py"


def _request(prompt: str, *texts: str) -> ClientRequest:
    return ClientRequest(
        key=_REQUEST_KEY,
        prompt_name=prompt,
        prompt_version=f"{prompt}@v1",
        prompt_fingerprint=f"{prompt}@v1#0123456789ab",
        model="m-1",
        messages=tuple(
            Message(Role.USER, text, key=_REQUEST_KEY) for text in texts or ("Synthetic text",)
        ),
        temperature=0.0,
    )


def test_fake_client_is_an_llm_client() -> None:
    client: LLMClient = FakeClient({"profile_extraction": "{}"})

    assert client.complete(_request("profile_extraction")).text == "{}"


def test_fake_single_answer_repeats_for_every_call() -> None:
    client = FakeClient({"profile_extraction": '{"experiences": []}'})

    answers = [client.complete(_request("profile_extraction")).text for _ in range(3)]

    assert answers == ['{"experiences": []}'] * 3


def test_fake_answer_list_is_consumed_in_order_then_fails() -> None:
    client = FakeClient({"matrix_assessment": ["not json", '{"assessments": []}']})

    assert client.complete(_request("matrix_assessment")).text == "not json"
    assert client.complete(_request("matrix_assessment")).text == '{"assessments": []}'
    with pytest.raises(UnscriptedPrompt, match="matrix_assessment"):
        client.complete(_request("matrix_assessment"))


def test_fake_scripted_client_error_is_raised() -> None:
    client = FakeClient({"profile_example": [ClientError(), "{}"]})

    with pytest.raises(ClientError):
        client.complete(_request("profile_example"))
    assert client.complete(_request("profile_example")).text == "{}"


def test_fake_unscripted_prompt_fails_with_its_name_only() -> None:
    client = FakeClient({"profile_extraction": "{}"})

    with pytest.raises(UnscriptedPrompt) as raised:
        client.complete(_request("matrix_assessment", "Synthetic [NAME_1] text"))

    assert "matrix_assessment" in str(raised.value)
    assert "NAME_1" not in str(raised.value)


def test_fake_counts_tokens_deterministically_by_words() -> None:
    client = FakeClient({"profile_extraction": "one two three"})

    response = client.complete(_request("profile_extraction", "alpha beta", "gamma"))

    assert response.usage == TokenUsage(input_tokens=3, output_tokens=3)


def test_rn804_fake_repr_does_not_show_answers() -> None:
    client = FakeClient({"profile_extraction": "Synthetic echo of [NAME_1]"})

    assert "NAME_1" not in repr(client)
    assert "profile_extraction" in repr(client)


@pytest.mark.parametrize("script", [{}, {"": "{}"}, {"p": []}, {"p": [3]}, {"p": 3}])
def test_fake_rejects_malformed_script(script: object) -> None:
    with pytest.raises(ValueError, match="script"):
        FakeClient(script)  # type: ignore[arg-type]


FAKE_MODULE_NAME = "gradus.adapters.llm.fake"


def _absolute(node: ast.ImportFrom, package: str) -> str:
    """The absolute module of a `from` import, relative forms resolved against `package`."""
    if not node.level:
        return node.module or ""
    parts = package.split(".")
    base = parts[: len(parts) - node.level + 1]
    return ".".join([*base, *([node.module] if node.module else [])])


def _names_fake(tree: ast.Module, package: str) -> bool:
    """Whether a module names `FakeClient`, imports the fake module or imports a module whose
    name is not a literal (which could be the fake), in any form."""
    for node in ast.walk(tree):
        if _non_literal_dynamic_import(node):
            return True
        if isinstance(node, ast.Name) and node.id == "FakeClient":
            return True
        if isinstance(node, ast.Attribute) and node.attr == "FakeClient":
            return True
        if isinstance(node, ast.Constant) and node.value in {"FakeClient", FAKE_MODULE_NAME}:
            return True
        if isinstance(node, ast.Import) and any(a.name == FAKE_MODULE_NAME for a in node.names):
            return True
        if isinstance(node, ast.ImportFrom):
            module = _absolute(node, package)
            imported = {f"{module}.{alias.name}" for alias in node.names}
            if module == FAKE_MODULE_NAME or FAKE_MODULE_NAME in imported:
                return True
            if any(alias.name == "FakeClient" for alias in node.names):
                return True
    return False


DYNAMIC_IMPORTS = {"__import__", "import_module"}


def _non_literal_dynamic_import(node: ast.AST) -> bool:
    """`import_module(x)` or `__import__(x)` whose module is not a literal string: a provider
    map built that way could reach the fake without naming it (task 05.5 keeps a literal dict)."""
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
    if name not in DYNAMIC_IMPORTS:
        return False
    first = node.args[0] if node.args else next((k.value for k in node.keywords), None)
    return not (isinstance(first, ast.Constant) and isinstance(first.value, str))


def _package_of(file: Path) -> str:
    return ".".join(file.relative_to(SOURCE.parent).with_suffix("").parts[:-1])


def test_fake_client_is_never_selectable_through_llm_provider() -> None:
    """Stage 5 task 05.2: the fake runs only in tests and in `run --llm fake` (outside `src`).
    The provider selection by `LLM_PROVIDER` (task 05.5) lives in `src`, so no module there
    other than `fake.py` may reach the fake client."""
    offenders = [
        str(file.relative_to(SOURCE))
        for file in sorted(SOURCE.rglob("*.py"))
        if file != FAKE_MODULE
        and _names_fake(ast.parse(file.read_text(encoding="utf-8")), _package_of(file))
    ]

    assert FAKE_MODULE.is_file()
    assert not offenders, offenders


@pytest.mark.parametrize(
    "source",
    [
        "from gradus.adapters.llm.fake import FakeClient",
        "from gradus.adapters.llm import fake",
        "from . import fake",
        "from .fake import FakeClient",
        "import gradus.adapters.llm.fake",
        "PROVIDERS = {'fake': FakeClient}",
        "importlib.import_module('gradus.adapters.llm.fake')",
        "importlib.import_module(name)",
        "import_module(f'gradus.adapters.llm.{provider}')",
        "__import__(module_name)",
        "importlib.import_module(name=module_name)",
    ],
)
def test_fake_reachability_checker_flags_each_form(source: str) -> None:
    assert _names_fake(ast.parse(source), "gradus.adapters.llm")


@pytest.mark.parametrize(
    ("source", "package"),
    [
        ("from gradus.adapters.web_search.fake import FakeWebSearch", "gradus.api"),
        ("from . import fake", "gradus.adapters.web_search"),
        ("from .fake import FakeWebSearch", "gradus.adapters.web_search"),
        ("importlib.import_module('gradus.adapters.llm.providers.example')", "gradus.api"),
    ],
)
def test_fake_reachability_checker_allows_other_fakes(source: str, package: str) -> None:
    assert not _names_fake(ast.parse(source), package)
