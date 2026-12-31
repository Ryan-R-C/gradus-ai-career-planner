"""Versioned prompts and their registry (RN-908, RN-501, RN-204, RN-804; task 05.3).

Each prompt version is one file, `prompts/<name>/v<N>.md`, never edited after it is registered:
a change is a new file `v<N+1>.md`. `prompts/versions.json` maps each name and version to the
sha256 of the file's bytes, so that a prompt changed without a new version is caught
(`registry_problems`, run by the tests, and `load_prompt`, which refuses a file whose hash
differs). The version recorded with every result (RN-908; the RN-501 cache key) is `name@vN`.

A prompt file starts with a header that declares which variables carry the person's text:

    ---
    person_variables: resume, message
    ---
    Instructions ... {{resume}} ... {{scale}} ...

The body after the header is the prompt's text. Its placeholders are `{{variable}}`, with a
lowercase identifier; every other `{{` or `}}` is an error. The variables of the prompt are its
placeholders; the header names the subset that is the person's. `render` accepts only an
`AnonymizedText` for a person variable (RN-204: no raw text reaches the LLM) and only a plain
`str` for the others, and requires exactly the prompt's variables.

RN-804: no error message and no `repr` here shows a variable's value or the rendered text; they
name only prompt names, versions, variable names and types.

This module only reads files; it writes nothing to disk (RN-208).
"""

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

from gradus.ports.anonymizer import AnonymizedText

PROMPTS_DIRECTORY: Final = Path(__file__).parent / "prompts"
"""The production prompts: `<name>/v<N>.md` and `versions.json`."""

REGISTRY_FILE: Final = "versions.json"

_HEADER_DELIMITER: Final = "---"
_PERSON_VARIABLES_KEY: Final = "person_variables"
_IDENTIFIER: Final = re.compile(r"[a-z][a-z0-9_]*")
_VERSION_FILE: Final = re.compile(r"v([1-9][0-9]*)\.md")
_VERSION_KEY: Final = re.compile(r"v([1-9][0-9]*)")
_SHA256: Final = re.compile(r"[0-9a-f]{64}")
_PLACEHOLDER: Final = re.compile(r"\{\{([a-z][a-z0-9_]*)\}\}")
_BRACES: Final = re.compile(r"\{\{|\}\}")


class PromptError(ValueError):
    """A prompt or the registry is invalid: the message names files, names and versions only."""


@dataclass(frozen=True, slots=True)
class Prompt:
    """RN-908: one registered prompt version.

    `version` is the recorded version, `name@vN`. `person_variables` are the variables declared
    in the header as the person's text (RN-204); `variables` are all the placeholders of `text`.
    """

    name: str
    version: str
    text: str = field(repr=False)
    person_variables: frozenset[str]
    variables: frozenset[str]


@dataclass(frozen=True, slots=True)
class RenderedPrompt:
    """A prompt with its variables filled in: the text that goes to the LLM, and its version.

    RN-804: `repr` and `str` show only the version and the size, never the text, which carries
    the person's anonymized text.
    """

    version: str
    text: str

    def __repr__(self) -> str:
        return f"RenderedPrompt(version={self.version!r}, <{len(self.text)} characters>)"

    __str__ = __repr__


# ---------------------------------------------------------------- loading


def load_prompt(
    name: str, version: int | None = None, *, directory: Path = PROMPTS_DIRECTORY
) -> Prompt:
    """RN-908: the prompt `name` at `version` (the highest registered one when None).

    Raises `PromptError` when the name or version is not registered, the file is missing, its
    sha256 differs from `versions.json` (a changed prompt needs a new version) or its header or
    placeholders are invalid.
    """
    if not isinstance(name, str) or not _IDENTIFIER.fullmatch(name):
        raise PromptError("a prompt name must be a lowercase identifier")
    if version is not None and (
        isinstance(version, bool) or not isinstance(version, int) or version < 1
    ):
        raise PromptError("a prompt version must be a positive integer")
    registry = _read_registry(directory)
    versions = registry.get(name)
    if not versions:
        raise PromptError(f"prompt {name} is not registered in {REGISTRY_FILE}")
    number = max(versions) if version is None else version
    if number not in versions:
        raise PromptError(f"prompt {name}@v{number} is not registered in {REGISTRY_FILE}")
    path = directory / name / f"v{number}.md"
    relative = f"{name}/v{number}.md"
    if not path.is_file():
        raise PromptError(f"{relative} is registered but the file does not exist")
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != versions[number]:
        raise PromptError(
            f"{relative}: sha256 differs from {REGISTRY_FILE} "
            "(a changed prompt needs a new version)"
        )
    return _parse(name, number, content, relative)


def _read_registry(directory: Path) -> dict[str, dict[int, str]]:
    """`versions.json` as {name: {N: sha256}}; `PromptError` when missing or malformed."""
    path = directory / REGISTRY_FILE
    if not path.is_file():
        raise PromptError(f"{REGISTRY_FILE} does not exist")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raw = None
    if not isinstance(raw, dict):
        raise PromptError(f"{REGISTRY_FILE} must be a JSON object of prompt names")
    registry: dict[str, dict[int, str]] = {}
    for name, versions in raw.items():
        if not _IDENTIFIER.fullmatch(name):
            raise PromptError(f"{REGISTRY_FILE}: a prompt name must be a lowercase identifier")
        if not isinstance(versions, dict):
            raise PromptError(f"{REGISTRY_FILE}: {name} must map versions to sha256 hashes")
        registry[name] = {}
        for key, digest in versions.items():
            match = _VERSION_KEY.fullmatch(key)
            if match is None:
                raise PromptError(f"{REGISTRY_FILE}: {name} has a version key not in the vN form")
            if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
                raise PromptError(f"{REGISTRY_FILE}: {name}@{key} needs a lowercase sha256")
            registry[name][int(match.group(1))] = digest
    return registry


def _parse(name: str, number: int, content: bytes, relative: str) -> Prompt:
    """The header and the body of a prompt file, with their checks (RN-204)."""
    try:
        source = content.decode("utf-8")
    except UnicodeDecodeError:
        raise PromptError(f"{relative} is not UTF-8") from None
    lines = source.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != _HEADER_DELIMITER:
        raise PromptError(f"{relative}: the file must start with a {_HEADER_DELIMITER} header")
    try:
        closing = next(
            index
            for index, line in enumerate(lines[1:], start=1)
            if line.rstrip("\r\n") == _HEADER_DELIMITER
        )
    except StopIteration:
        raise PromptError(f"{relative}: the header has no closing {_HEADER_DELIMITER}") from None
    person_variables = _person_variables(lines[1:closing], relative)
    text = "".join(lines[closing + 1 :])
    variables = _placeholders(text, relative)
    unused = person_variables - variables
    if unused:
        raise PromptError(f"{relative}: person variables not used in the text: {sorted(unused)}")
    return Prompt(
        name=name,
        version=f"{name}@v{number}",
        text=text,
        person_variables=person_variables,
        variables=variables,
    )


def _person_variables(header: list[str], relative: str) -> frozenset[str]:
    """The header's only key, `person_variables`: a comma-separated list, possibly empty."""
    entries = [line.strip() for line in header if line.strip()]
    if len(entries) != 1 or not entries[0].startswith(f"{_PERSON_VARIABLES_KEY}:"):
        raise PromptError(
            f"{relative}: the header must have exactly one line, {_PERSON_VARIABLES_KEY}: ..."
        )
    value = entries[0].removeprefix(f"{_PERSON_VARIABLES_KEY}:").strip()
    names = [part.strip() for part in value.split(",")] if value else []
    for variable in names:
        if not _IDENTIFIER.fullmatch(variable):
            raise PromptError(f"{relative}: a variable name must be a lowercase identifier")
    if len(set(names)) != len(names):
        raise PromptError(f"{relative}: a person variable is declared twice")
    return frozenset(names)


def _placeholders(text: str, relative: str) -> frozenset[str]:
    """The `{{variable}}` names of `text`; any other `{{` or `}}` is an error."""
    if _BRACES.search(_PLACEHOLDER.sub("", text)):
        raise PromptError(f"{relative}: a placeholder must be {{{{lowercase_identifier}}}}")
    return frozenset(_PLACEHOLDER.findall(text))


# ---------------------------------------------------------------- registry check


def registry_problems(directory: Path = PROMPTS_DIRECTORY) -> list[str]:
    """RN-908: every inconsistency between the prompt files and `versions.json`, as messages.

    A registered version without its file, a file whose sha256 differs from the registry, a file
    not registered, a file outside the `<name>/v<N>.md` layout and a prompt file with an invalid
    header or placeholders. An empty list means the registry is consistent. Hidden files (a
    leading dot) are ignored.
    """
    try:
        registry = _read_registry(directory)
    except PromptError as error:
        return [str(error)]
    problems: list[str] = []
    registered = {
        f"{name}/v{number}.md" for name, versions in registry.items() for number in versions
    }
    for relative in sorted(registered):
        name, file = relative.split("/")
        match = _VERSION_FILE.fullmatch(file)
        assert match is not None  # built from the vN keys above
        try:
            load_prompt(name, int(match.group(1)), directory=directory)
        except PromptError as error:
            problems.append(str(error))
    for path in sorted(directory.rglob("*")):
        relative_path = path.relative_to(directory)
        if not path.is_file() or any(part.startswith(".") for part in relative_path.parts):
            continue
        relative = relative_path.as_posix()
        if relative == REGISTRY_FILE or relative in registered:
            continue
        parts = relative_path.parts
        if (
            len(parts) == 2
            and _IDENTIFIER.fullmatch(parts[0])
            and _VERSION_FILE.fullmatch(parts[1])
        ):
            problems.append(f"{relative} is not registered in {REGISTRY_FILE}")
        else:
            problems.append(f"{relative} is outside the <name>/v<N>.md layout")
    return problems


# ---------------------------------------------------------------- rendering


def render(prompt: Prompt, variables: Mapping[str, object]) -> RenderedPrompt:
    """RN-204: fills the prompt's placeholders.

    `variables` must have exactly the prompt's variables. A person variable takes only an
    `AnonymizedText`; any other variable takes only a plain `str` (an `AnonymizedText` there
    means the header failed to declare it). Values are inserted as they are, in one pass, so a
    `{{...}}` inside a value is not expanded. Errors name variables and types, never values
    (RN-804).
    """
    given = set(variables)
    missing = prompt.variables - given
    if missing:
        raise ValueError(f"{prompt.version}: missing variables {sorted(missing)}")
    extra = given - prompt.variables
    if extra:
        named = sorted(key for key in extra if isinstance(key, str) and _IDENTIFIER.fullmatch(key))
        others = len(extra) - len(named)
        suffix = f" and {others} key(s) that are not variable names" if others else ""
        raise ValueError(f"{prompt.version}: unexpected variables {named}{suffix}")
    values: dict[str, str] = {}
    for variable in prompt.variables:
        value = variables[variable]
        if variable in prompt.person_variables:
            if not isinstance(value, AnonymizedText):
                raise TypeError(
                    f"{prompt.version}: person variable {variable} takes only AnonymizedText, "
                    f"not {type(value).__name__}"
                )
            values[variable] = value.text
        else:
            if not isinstance(value, str):
                raise TypeError(
                    f"{prompt.version}: variable {variable} takes only plain text (str), "
                    f"not {type(value).__name__}"
                )
            values[variable] = value
    text = _PLACEHOLDER.sub(lambda match: values[match.group(1)], prompt.text)
    return RenderedPrompt(version=prompt.version, text=text)
