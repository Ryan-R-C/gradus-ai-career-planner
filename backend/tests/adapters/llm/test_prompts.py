"""Versioned prompts and the version registry (RN-908, RN-501, RN-901, RN-204; task 05.3).

The fixture folder `fixtures/prompts/` holds neutral sample prompts with their own
`versions.json`; the production folder `gradus/adapters/llm/prompts/` gets its real prompts in
tasks 05.6, 05.9 and 05.10. Error cases copy the fixture folder to `tmp_path` and change the copy.
Synthetic data only (RN-901).
"""

import dataclasses
import gc
import hashlib
import json
import re
import shutil
import unicodedata
import warnings
from pathlib import Path

import pytest
import yaml

from gradus.adapters.llm import prompts as prompts_module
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
        ("---\nperson_variables: note\nmodel: any\n---\n{{note}}\n", "header"),
        ("---\nperson_variables: note\nperson_variables: note\n---\n{{note}}\n", "twice"),
        ("---\n---\n{{note}}\n", "person_variables"),
        ("---\nperson_variables: note, note\n---\n{{note}}\n", "twice"),
        ("---\nperson_variables: Note\n---\n{{Note}}\n", "variable name"),
        ("---\nperson_variables: note\n---\nNo placeholder for it.\n", "not used"),
        ("---\nperson_variables:\n---\n{{ note }}\n", "placeholder"),
        ("---\nperson_variables:\n---\n{{note}\n", "placeholder"),
        ("---\nperson_variables:\n---\nnote}}\n", "placeholder"),
    ],
)
def test_rn908_invalid_prompt_header_or_placeholders_fail_at_load(
    prompts: Path, content: str, reason: str
) -> None:
    _write_prompt(prompts, "broken", "v1", content)

    with pytest.raises(PromptError, match=reason):
        load_prompt("broken", directory=prompts)


def test_rn908_prompt_exposes_the_file_sha256_and_fingerprint() -> None:
    prompt = load_prompt("sample_note", version=1, directory=FIXTURES)
    digest = _sha256(FIXTURES / "sample_note" / "v1.md")

    assert prompt.sha256 == digest
    assert prompt.fingerprint == f"sample_note@v1#{digest[:12]}"
    assert digest[:8] in repr(prompt)


def test_rn908_in_place_edit_of_a_registered_version_changes_the_fingerprint(
    prompts: Path,
) -> None:
    """The registry is not append-only: a file edited together with its hash still loads, but
    its fingerprint changes, so it cannot hide in the RN-501 cache or the RN-908 report."""
    before = load_prompt("sample_note", version=1, directory=prompts)
    file = prompts / "sample_note" / "v1.md"
    file.write_text(file.read_text(encoding="utf-8") + "Edited in place.\n", encoding="utf-8")
    _register(prompts, "sample_note", "v1", file)

    after = load_prompt("sample_note", version=1, directory=prompts)

    assert registry_problems(prompts) == []
    assert after.version == before.version
    assert after.fingerprint != before.fingerprint
    assert after.sha256 == _sha256(file)


def test_rn908_rendered_prompt_carries_sha256_and_fingerprint() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    rendered = render(prompt, _note_variables())

    assert rendered.sha256 == prompt.sha256
    assert rendered.fingerprint == prompt.fingerprint
    assert prompt.sha256[:8] in repr(rendered)


def test_prompts_temperature_is_none_without_the_header_key() -> None:
    assert load_prompt("sample_note", directory=FIXTURES).temperature is None


@pytest.mark.parametrize(
    ("value", "expected"), [("0", 0.0), ("0.0", 0.0), ("0.7", 0.7), ("2", 2.0), ("2.00", 2.0)]
)
def test_prompts_temperature_header_is_read(prompts: Path, value: str, expected: float) -> None:
    _write_prompt(
        prompts, "tempered", "v1", f"---\ntemperature: {value}\nperson_variables:\n---\nx\n"
    )

    assert load_prompt("tempered", directory=prompts).temperature == expected


@pytest.mark.parametrize(
    "value", ["", "2.1", "3", "-0", "-1", "00", ".5", "1.", "1e0", "abc", "nan", "\u0661", "0,5"]
)
def test_prompts_invalid_temperature_fails_at_load(prompts: Path, value: str) -> None:
    _write_prompt(
        prompts, "tempered", "v1", f"---\nperson_variables:\ntemperature: {value}\n---\nx\n"
    )

    with pytest.raises(PromptError, match="temperature"):
        load_prompt("tempered", directory=prompts)


def test_rn908_registry_rejects_duplicate_keys(prompts: Path) -> None:
    digest = _sha256(prompts / "sample_note" / "v1.md")
    duplicated = f'{{"sample_note": {{"v1": "{digest}", "v1": "{digest}"}}}}'
    (prompts / "versions.json").write_text(duplicated, encoding="utf-8")

    problems = registry_problems(prompts)

    assert len(problems) == 1
    assert "duplicate" in problems[0]
    with pytest.raises(PromptError, match="duplicate"):
        load_prompt("sample_note", version=1, directory=prompts)


def test_rn908_registry_rejects_duplicate_prompt_names(prompts: Path) -> None:
    (prompts / "versions.json").write_text('{"a": {}, "a": {}}', encoding="utf-8")

    assert any("duplicate" in problem for problem in registry_problems(prompts))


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


class _TextSubclass(str):
    __slots__ = ()


def test_rn204_non_person_variable_rejects_str_subclasses() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    with pytest.raises(TypeError, match="language"):
        render(prompt, _note_variables(language=_TextSubclass("Português")))


def test_rn204_person_variable_requires_text_inside_anonymized_text() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)
    hollow = AnonymizedText(3)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="note"):
        render(prompt, _note_variables(note=hollow))


def test_prompts_render_missing_variable_raises() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)
    variables = _note_variables()
    del variables["language"]

    with pytest.raises(ValueError, match=r"missing.*language"):
        render(prompt, variables)


def test_prompts_render_extra_variable_raises() -> None:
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


def test_prompts_prompt_is_immutable() -> None:
    prompt = load_prompt("sample_note", directory=FIXTURES)

    with pytest.raises(AttributeError):
        prompt.text = "changed"  # type: ignore[misc]
    assert isinstance(prompt, Prompt)


# ---------------------------------------------------------------- RN-901: no case text in prompts
#
# The stage 3 cases are YAML files in `evaluation/data/<MATRIX_ID>/<case_id>.yaml`. The persona
# scripts live in the same case files, so scanning them covers resumes and scripted answers.
# YAML and JSON files are loaded and only their string values are scanned (recursively), so keys
# and structure never form a sequence; `.md` and `.txt` files are scanned as raw text. The
# `{{...}}` markers (synthetic data in the cases, placeholders in the prompts) are removed before
# the words are counted.

SEQUENCE_LENGTH = 8
"""No sequence of 8 words from the stage 3 cases may appear in a prompt (task 05.3)."""

STRUCTURED_SUFFIXES = (".yaml", ".yml", ".json")
RAW_SUFFIXES = (".md", ".txt")
_MARKER = re.compile(r"\{\{.*?\}\}", re.DOTALL)


def _words(text: str) -> list[str]:
    without_markers = _MARKER.sub(" ", unicodedata.normalize("NFC", text))
    return re.findall(r"\w+", without_markers.casefold())


def _sequences(text: str) -> set[tuple[str, ...]]:
    words = _words(text)
    return {
        tuple(words[start : start + SEQUENCE_LENGTH])
        for start in range(len(words) - SEQUENCE_LENGTH + 1)
    }


def _string_values(data: object) -> list[str]:
    """Every string value in loaded YAML or JSON, recursively; mapping keys are skipped."""
    if isinstance(data, str):
        return [data]
    if isinstance(data, dict):
        return [text for value in data.values() for text in _string_values(value)]
    if isinstance(data, list | tuple):
        return [text for item in data for text in _string_values(item)]
    return []


def _case_texts(file: Path) -> list[str]:
    content = file.read_text(encoding="utf-8")
    if file.suffix == ".json":
        return _string_values(json.loads(content))
    if file.suffix in STRUCTURED_SUFFIXES:
        return _string_values(list(yaml.safe_load_all(content)))
    return [content]


def _case_files(data: Path = EVALUATION_DATA) -> list[Path]:
    if not data.is_dir():
        return []
    suffixes = STRUCTURED_SUFFIXES + RAW_SUFFIXES
    return sorted(file for file in data.rglob("*") if file.is_file() and file.suffix in suffixes)


def _prompt_files(directory: Path = PROMPTS_DIRECTORY) -> list[Path]:
    return sorted(file for file in directory.rglob("*.md") if file.is_file())


def _has_prompts(directory: Path = PROMPTS_DIRECTORY) -> bool:
    registry = json.loads((directory / "versions.json").read_text(encoding="utf-8"))
    return bool(registry) or bool(_prompt_files(directory))


def _check_prompts_against_cases(directory: Path, case_files: list[Path]) -> None:
    """RN-901: fails if a prompt repeats an 8-word sequence of a case. With no case files it
    passes with a warning only while there is no prompt; once a prompt exists, it fails."""
    if not case_files:
        assert not _has_prompts(directory), (
            "RN-901: prompts are registered but there are no stage 3 case files "
            "to compare them with"
        )
        warnings.warn(
            "RN-901: no stage 3 case files and no prompts yet; nothing to compare", stacklevel=2
        )
        return
    case_sequences: set[tuple[str, ...]] = set()
    for file in case_files:
        for text in _case_texts(file):
            case_sequences |= _sequences(text)
    leaks = {
        file.relative_to(directory).as_posix(): " ".join(sorted(shared)[0])
        for file in _prompt_files(directory)
        if (shared := _sequences(file.read_text(encoding="utf-8")) & case_sequences)
    }
    assert not leaks, (
        f"RN-901: prompts repeat {SEQUENCE_LENGTH}-word sequences of the cases: {leaks}"
    )


def test_rn901_checker_finds_an_8_word_sequence_across_case_and_prompt() -> None:
    case = "Resumo: [NOME] liderou a migração do sistema de pagamentos para filas em 2024."
    prompt = "Exemplo: liderou a MIGRAÇÃO do sistema de\npagamentos para filas, e mais."

    assert _sequences(case) & _sequences(prompt)


def test_rn901_checker_ignores_shorter_shared_sequences() -> None:
    case = "liderou a migração do sistema de pagamentos para filas"
    prompt = "liderou a migração do sistema de pagamentos e outras coisas"

    assert not _sequences(case) & _sequences(prompt)


def test_rn901_checker_strips_markers_before_counting() -> None:
    case = "{{NAME}} liderou a migração {{EMAIL}} do sistema de pagamentos para filas"

    assert "name" not in _words(case)
    assert ("liderou", "a", "migração", "do", "sistema", "de", "pagamentos", "para") in (
        _sequences(case)
    )


def test_rn901_case_yaml_scans_string_values_not_keys(tmp_path: Path) -> None:
    case = tmp_path / "case.yaml"
    case.write_text(
        "synthetic: true\n"
        "resume: |\n  liderou a migração do sistema de pagamentos para filas\n"
        "script:\n  - answer: respondeu sobre testes automatizados em pipelines de integração\n"
        "one: 1\ntwo: 2\nthree: 3\nfour: 4\nfive: 5\nsix: 6\nseven: 7\neight: 8\n",
        encoding="utf-8",
    )

    texts = _case_texts(case)

    assert any("liderou a migração" in text for text in texts)
    assert any("respondeu sobre testes" in text for text in texts)
    sequences = set().union(*(_sequences(text) for text in texts))
    assert ("one", "two", "three", "four", "five", "six", "seven", "eight") not in sequences


def test_rn901_case_json_scans_string_values(tmp_path: Path) -> None:
    case = tmp_path / "case.json"
    case.write_text(
        json.dumps({"synthetic": True, "turns": [{"text": "uma resposta sintética"}]}),
        encoding="utf-8",
    )

    assert _case_texts(case) == ["uma resposta sintética"]


def _prompts_folder(tmp_path: Path, *, with_prompt: bool) -> Path:
    directory = tmp_path / "prompts"
    directory.mkdir()
    (directory / "versions.json").write_text("{}", encoding="utf-8")
    if with_prompt:
        _write_prompt(
            directory,
            "sample",
            "v1",
            "---\nperson_variables:\n---\nliderou a migração do sistema de pagamentos para filas\n",
        )
    return directory


def test_rn901_no_cases_with_registered_prompts_fails(tmp_path: Path) -> None:
    directory = _prompts_folder(tmp_path, with_prompt=True)

    with pytest.raises(AssertionError, match="no stage 3 case files"):
        _check_prompts_against_cases(directory, [])


def test_rn901_no_cases_and_no_prompts_warns_and_passes(tmp_path: Path) -> None:
    directory = _prompts_folder(tmp_path, with_prompt=False)

    with pytest.warns(UserWarning, match="RN-901"):
        _check_prompts_against_cases(directory, [])


def test_rn901_prompt_repeating_a_case_fails(tmp_path: Path) -> None:
    directory = _prompts_folder(tmp_path, with_prompt=True)
    case = tmp_path / "case.yaml"
    case.write_text(
        "synthetic: true\n"
        "resume: '{{NAME}} liderou a migração do sistema de pagamentos para filas'\n",
        encoding="utf-8",
    )

    with pytest.raises(AssertionError, match=r"sample/v1\.md"):
        _check_prompts_against_cases(directory, [case])


def test_rn901_prompts_do_not_contain_excerpts_from_the_cases() -> None:
    _check_prompts_against_cases(PROMPTS_DIRECTORY, _case_files())


# ---------------------------------------------------------------- RN-204: issued prompts (05.4)


def test_rn204_render_refuses_a_prompt_not_issued_by_load_prompt() -> None:
    real = load_prompt("sample_note", version=1, directory=FIXTURES)
    forged = prompts_module.Prompt(
        name=real.name,
        version=real.version,
        sha256=real.sha256,
        text=real.text,
        person_variables=frozenset(),
        variables=real.variables,
    )

    with pytest.raises(PromptError, match="load_prompt"):
        render(forged, {"note": "Synthetic raw text", "language": "English"})
    with pytest.raises(PromptError, match="load_prompt"):
        render(dataclasses.replace(real), {"note": AnonymizedText("x"), "language": "English"})


def test_rn208_an_issued_prompt_leaves_the_registry_with_the_prompt() -> None:
    prompt = load_prompt("sample_note", version=1, directory=FIXTURES)
    key = id(prompt)
    assert key in prompts_module._ISSUED

    del prompt
    gc.collect()

    assert key not in prompts_module._ISSUED
