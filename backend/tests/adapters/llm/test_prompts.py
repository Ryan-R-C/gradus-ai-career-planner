"""Versioned prompts and the version registry (RN-908, RN-501, RN-901, RN-204; task 05.3).

The fixture folder `fixtures/prompts/` holds neutral sample prompts with their own
`versions.json`; the production folder `gradus/adapters/llm/prompts/` gets its real prompts in
tasks 05.6, 05.9 and 05.10. Error cases copy the fixture folder to `tmp_path` and change the copy.
Synthetic data only (RN-901).
"""

import hashlib
import json
import re
import shutil
import unicodedata
import warnings
from pathlib import Path

import pytest

from gradus.adapters.llm.prompts import (
    PROMPTS_DIRECTORY,
    Prompt,
    PromptError,
    RenderedPrompt,
    load_prompt,
    registry_problems,
    render,
)
from gradus.ports.anonymizer import AnonymizedText

FIXTURES = Path(__file__).parent / "fixtures" / "prompts"
EVALUATION_DATA = Path(__file__).resolve().parents[3] / "evaluation" / "data"
"""Where the stage 3 cases live (`evaluation/data/<MATRIX_ID>/<case_id>.yaml`)."""

SECRET = "Synthetic-Value-7f3a"
"""A marker value that must never appear in an error message (RN-804)."""


@pytest.fixture
def prompts(tmp_path: Path) -> Path:
    """A changeable copy of the fixture prompts folder."""
    copy = tmp_path / "prompts"
    shutil.copytree(FIXTURES, copy)
    return copy


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _register(directory: Path, name: str, version: str, file: Path) -> None:
    registry_file = directory / "versions.json"
    registry = json.loads(registry_file.read_text(encoding="utf-8"))
    registry.setdefault(name, {})[version] = _sha256(file)
    registry_file.write_text(json.dumps(registry), encoding="utf-8")


def _write_prompt(directory: Path, name: str, version: str, content: str) -> Path:
    file = directory / name / f"{version}.md"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content, encoding="utf-8")
    _register(directory, name, version, file)
    return file


def _note_variables(**overrides: object) -> dict[str, object]:
    variables: dict[str, object] = {
        "note": AnonymizedText("[NOME] escreveu uma nota sintética"),
        "extra_note": AnonymizedText("Outra nota sintética"),
        "language": "Português",
    }
    variables.update(overrides)
    return variables


# ---------------------------------------------------------------- RN-908: the registry


def test_rn908_production_registry_is_consistent() -> None:
    assert (PROMPTS_DIRECTORY / "versions.json").is_file()
    assert registry_problems(PROMPTS_DIRECTORY) == []


def test_rn908_fixture_registry_is_consistent() -> None:
    assert registry_problems(FIXTURES) == []


def test_rn908_prompt_changed_without_new_version_fails(prompts: Path) -> None:
    file = prompts / "sample_note" / "v1.md"
    file.write_text(file.read_text(encoding="utf-8") + "One more line.\n", encoding="utf-8")

    problems = registry_problems(prompts)

    assert len(problems) == 1
    assert "sample_note/v1.md" in problems[0]
    assert "sha256" in problems[0]
    with pytest.raises(PromptError, match="sha256"):
        load_prompt("sample_note", version=1, directory=prompts)


def test_rn908_header_change_without_new_version_also_fails(prompts: Path) -> None:
    file = prompts / "sample_note" / "v1.md"
    text = file.read_text(encoding="utf-8")
    file.write_text(text.replace("person_variables: note", "person_variables: note, language"))

    assert any("sample_note/v1.md" in problem for problem in registry_problems(prompts))


def test_rn908_every_registered_version_has_a_file(prompts: Path) -> None:
    (prompts / "sample_note" / "v2.md").unlink()

    problems = registry_problems(prompts)

    assert len(problems) == 1
    assert "sample_note/v2.md" in problems[0]
    with pytest.raises(PromptError):
        load_prompt("sample_note", version=2, directory=prompts)


def test_rn908_every_prompt_file_is_registered(prompts: Path) -> None:
    new = prompts / "sample_note" / "v3.md"
    new.write_text("---\nperson_variables:\n---\nUnregistered fixture.\n", encoding="utf-8")

    problems = registry_problems(prompts)

    assert len(problems) == 1
    assert "sample_note/v3.md" in problems[0]
    assert "not registered" in problems[0]


@pytest.mark.parametrize("stray", ["sample_note/v01.md", "sample_note/draft.md", "notes.txt"])
def test_rn908_files_outside_the_layout_are_reported(prompts: Path, stray: str) -> None:
    (prompts / stray).write_text("stray\n", encoding="utf-8")

    problems = registry_problems(prompts)

    assert len(problems) == 1
    assert stray in problems[0]


@pytest.mark.parametrize(
    "registry",
    [
        "[]",
        "not json",
        '{"sample_note": ["v1"]}',
        '{"sample_note": {"v1": "short"}}',
        '{"sample_note": {"1": "' + "0" * 64 + '"}}',
        '{"Bad-Name": {"v1": "' + "0" * 64 + '"}}',
    ],
)
def test_rn908_malformed_registry_is_reported(prompts: Path, registry: str) -> None:
    (prompts / "versions.json").write_text(registry, encoding="utf-8")

    assert registry_problems(prompts)


def test_rn908_missing_registry_is_reported(prompts: Path) -> None:
    (prompts / "versions.json").unlink()

    assert any("versions.json" in problem for problem in registry_problems(prompts))
    with pytest.raises(PromptError, match=r"versions\.json"):
        load_prompt("sample_note", directory=prompts)


def test_rn908_invalid_prompt_file_is_reported_by_the_registry(prompts: Path) -> None:
    _write_prompt(prompts, "sample_note", "v3", "No header at all {{note}}\n")

    problems = registry_problems(prompts)

    assert len(problems) == 1
    assert "sample_note/v3.md" in problems[0]


# ---------------------------------------------------------------- RN-908: loading


def test_rn908_recorded_version_is_name_at_vn() -> None:
    first = load_prompt("sample_note", version=1, directory=FIXTURES)

    assert first.name == "sample_note"
    assert first.version == "sample_note@v1"


def test_rn908_load_prompt_takes_the_highest_registered_version() -> None:
    assert load_prompt("sample_note", directory=FIXTURES).version == "sample_note@v2"


def test_rn908_highest_version_is_numeric_not_alphabetical(prompts: Path) -> None:
    for number in range(3, 11):
        content = f"---\nperson_variables:\n---\n{number}\n"
        _write_prompt(prompts, "sample_note", f"v{number}", content)

    assert load_prompt("sample_note", directory=prompts).version == "sample_note@v10"


def test_rn908_load_prompt_reads_text_and_person_variables() -> None:
    prompt = load_prompt("sample_note", version=1, directory=FIXTURES)

    assert prompt.person_variables == frozenset({"note"})
    assert prompt.variables == frozenset({"note", "language"})
    assert prompt.text.startswith("Fixture prompt, version 1.")
    assert "person_variables" not in prompt.text
    assert "---" not in prompt.text


def test_rn908_prompt_without_variables() -> None:
    prompt = load_prompt("fixed_instruction", directory=FIXTURES)

    assert prompt.person_variables == frozenset()
    assert prompt.variables == frozenset()
    assert render(prompt, {}).text == prompt.text


def test_rn908_unregistered_prompt_name_fails() -> None:
    with pytest.raises(PromptError, match="not registered"):
        load_prompt("missing_prompt", directory=FIXTURES)


def test_rn908_unregistered_version_fails() -> None:
    with pytest.raises(PromptError, match="not registered"):
        load_prompt("sample_note", version=7, directory=FIXTURES)


@pytest.mark.parametrize("name", ["../sample_note", "sample_note/v1", "", "Sample", "a b"])
def test_rn908_prompt_name_must_be_a_plain_identifier(name: str) -> None:
    with pytest.raises(PromptError, match="name"):
        load_prompt(name, directory=FIXTURES)


@pytest.mark.parametrize("version", [0, -1, True])
def test_rn908_version_must_be_a_positive_integer(version: int) -> None:
    with pytest.raises(PromptError, match="version"):
        load_prompt("sample_note", version=version, directory=FIXTURES)


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        ("No header {{note}}\n", "header"),
        ("---\nperson_variables: note\nNo closing line {{note}}\n", "header"),
        ("---\nperson_variables: note\ntemperature: 0\n---\n{{note}}\n", "header"),
        ("---\n---\n{{note}}\n", "person_variables"),
        ("---\nperson_variables: note, note\n---\n{{note}}\n", "twice"),
        ("---\nperson_variables: Note\n---\n{{Note}}\n", "variable name"),
        ("---\nperson_variables: note\n---\nNo placeholder for it.\n", "not used"),
        ("---\nperson_variables:\n---\n{{ note }}\n", "placeholder"),
        ("---\nperson_variables:\n---\n{{note}\n", "placeholder"),
        ("---\nperson_variables:\n---\nnote}}\n", "placeholder"),
    ],
)
def test_rn204_invalid_prompt_header_or_placeholders_fail_at_load(
    prompts: Path, content: str, reason: str
) -> None:
    _write_prompt(prompts, "broken", "v1", content)

    with pytest.raises(PromptError, match=reason):
        load_prompt("broken", directory=prompts)


def test_rn804_prompt_repr_does_not_show_the_text() -> None:
    prompt = load_prompt("sample_note", version=1, directory=FIXTURES)

    assert "Fixture prompt" not in repr(prompt)
    assert "sample_note@v1" in repr(prompt)


# ---------------------------------------------------------------- RN-204: rendering


def test_rn204_render_rejects_person_text_not_anonymized() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    for variable in sorted(prompt.person_variables):
        with pytest.raises(TypeError, match=variable) as error:
            render(prompt, _note_variables(**{variable: SECRET}))
        assert SECRET not in str(error.value)
        assert "AnonymizedText" in str(error.value)


def test_rn204_render_accepts_anonymized_text_for_person_variables() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    rendered = render(prompt, _note_variables())

    assert isinstance(rendered, RenderedPrompt)
    assert rendered.version == "sample_note@v2"
    assert "[NOME] escreveu uma nota sintética" in rendered.text
    assert "Outra nota sintética" in rendered.text
    assert "Answer in Português." in rendered.text
    assert "{{" not in rendered.text


def test_rn204_render_rejects_anonymized_text_in_a_variable_not_declared_as_person() -> None:
    """Person text in a slot the header does not declare means the header is wrong."""
    prompt = load_prompt("sample_note", directory=FIXTURES)

    with pytest.raises(TypeError, match="language"):
        render(prompt, _note_variables(language=AnonymizedText(SECRET)))


@pytest.mark.parametrize("value", [3, None, b"bytes", ["a"]])
def test_rn204_non_person_variable_must_be_plain_text(value: object) -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    with pytest.raises(TypeError, match="language"):
        render(prompt, _note_variables(language=value))


def test_rn204_render_missing_variable_raises() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)
    variables = _note_variables()
    del variables["language"]

    with pytest.raises(ValueError, match=r"missing.*language"):
        render(prompt, variables)


def test_rn204_render_extra_variable_raises() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    with pytest.raises(ValueError, match=r"unexpected.*surplus") as error:
        render(prompt, _note_variables(surplus=SECRET))
    assert SECRET not in str(error.value)


def test_rn804_render_errors_do_not_show_values_or_odd_keys() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    with pytest.raises(ValueError, match="unexpected") as error:
        render(prompt, _note_variables(**{SECRET: "x"}))
    assert SECRET not in str(error.value)


def test_rn204_render_does_not_expand_placeholders_inside_values() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    rendered = render(prompt, _note_variables(note=AnonymizedText("texto {{language}} sintético")))

    assert "texto {{language}} sintético" in rendered.text


def test_rn804_rendered_prompt_repr_does_not_show_text() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    rendered = render(prompt, _note_variables(note=AnonymizedText(SECRET)))

    for shown in (repr(rendered), str(rendered)):
        assert SECRET not in shown
        assert "sample_note@v2" in shown


def test_rn204_prompt_is_immutable() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    with pytest.raises(AttributeError):
        prompt.text = "changed"  # type: ignore[misc]
    assert isinstance(prompt, Prompt)


# ---------------------------------------------------------------- RN-901: no case text in prompts

SEQUENCE_LENGTH = 8
"""No sequence of 8 words from the stage 3 cases may appear in a prompt (task 05.3)."""

CASE_SUFFIXES = (".yaml", ".yml", ".json", ".md", ".txt")


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold())


def _sequences(text: str) -> set[tuple[str, ...]]:
    words = _words(text)
    return {
        tuple(words[start : start + SEQUENCE_LENGTH])
        for start in range(len(words) - SEQUENCE_LENGTH + 1)
    }


def _case_files() -> list[Path]:
    if not EVALUATION_DATA.is_dir():
        return []
    return sorted(
        file
        for file in EVALUATION_DATA.rglob("*")
        if file.is_file() and file.suffix in CASE_SUFFIXES
    )


def _prompt_files() -> list[Path]:
    return sorted(file for file in PROMPTS_DIRECTORY.rglob("*.md") if file.is_file())


def test_rn901_checker_finds_an_8_word_sequence_across_case_and_prompt() -> None:
    case = "Resumo: [NOME] liderou a migração do sistema de pagamentos para filas em 2024."
    prompt = "Exemplo: liderou a MIGRAÇÃO do sistema de\npagamentos para filas, e mais."

    assert _sequences(case) & _sequences(prompt)


def test_rn901_checker_ignores_shorter_shared_sequences() -> None:
    case = "liderou a migração do sistema de pagamentos para filas"
    prompt = "liderou a migração do sistema de pagamentos e outras coisas"

    assert not _sequences(case) & _sequences(prompt)


def test_rn901_prompts_do_not_contain_excerpts_from_the_cases() -> None:
    case_files = _case_files()
    if not case_files:
        warnings.warn(
            f"RN-901: no stage 3 case files under {EVALUATION_DATA}; nothing to compare yet",
            stacklevel=1,
        )
    case_sequences: set[tuple[str, ...]] = set()
    for file in case_files:
        case_sequences |= _sequences(file.read_text(encoding="utf-8"))

    leaks = {
        file.relative_to(PROMPTS_DIRECTORY).as_posix(): " ".join(sorted(shared)[0])
        for file in _prompt_files()
        if (shared := _sequences(file.read_text(encoding="utf-8")) & case_sequences)
    }
    assert not leaks, (
        f"RN-901: prompts repeat {SEQUENCE_LENGTH}-word sequences of the cases: {leaks}"
    )
