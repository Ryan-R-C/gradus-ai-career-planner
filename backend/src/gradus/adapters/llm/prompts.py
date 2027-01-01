"""Versioned prompts and their registry (RN-908, RN-501, RN-204, RN-804; task 05.3).

Each prompt version is one file, `prompts/<name>/v<N>.md`, never edited after it is registered:
a change is a new file `v<N+1>.md`. `prompts/versions.json` maps each name and version to the
sha256 of the file's bytes, so that a prompt changed without a new version is caught
(`registry_problems`, run by the tests, and `load_prompt`, which refuses a file whose hash
differs). The version recorded with every result (RN-908) is `name@vN`.

Limit: the registry is not append-only in CI. Editing a registered file and its hash together
passes every check. Such an edit changes the prompt's `fingerprint`, `name@vN#<sha256[:12]>`,
so the RN-501 cache key and the RN-908 report, which use the fingerprint (tasks 05.4 and
05.14), cannot mistake the edited prompt for the old one.

A prompt file starts with a header that declares which variables carry the person's text and,
optionally, the call's temperature (stage 5 decision 4; a decimal from 0 to 2):

    ---
    person_variables: resume, message
    temperature: 0
    ---
    Instructions ... {{resume}} ... {{scale}} ...

The body after the header is the prompt's text. Its placeholders are `{{variable}}`, with a
lowercase identifier; every other `{{` or `}}` is an error. The variables of the prompt are its
placeholders; the header names the subset that is the person's. `render` accepts only an
`AnonymizedText` for a person variable (RN-204: no raw text reaches the LLM) and only a plain
`str` for the others, and requires exactly the prompt's variables.

Limit of the check: it relies on the header. Raw person text passed in a slot the header does
not declare as the person's is a plain `str` and passes, so the header must be right (review of
every prompt PR); the recorder's personal data metric over the full text of the calls (RN-904)
is the backstop.

RN-804: no error message and no `repr` here shows a variable's value or the rendered text; they
name only prompt names, versions, variable names and types.

This module only reads files; it writes nothing to disk (RN-208).
"""

import hashlib
import json
import re
import weakref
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
_TEMPERATURE_KEY: Final = "temperature"
_HEADER_KEYS: Final = frozenset({_PERSON_VARIABLES_KEY, _TEMPERATURE_KEY})
_HEADER_LINE: Final = re.compile(r"([a-z_]+):(.*)")
_TEMPERATURE: Final = re.compile(r"(?:0|1|2)(?:\.[0-9]+)?", re.ASCII)
_MAX_TEMPERATURE: Final = 2.0
_SHORT_HASH: Final = 12
"""Hex digits of the sha256 in a fingerprint. Twins: `client.FINGERPRINT_HASH_LENGTH` and
`ports.llm.FINGERPRINT_HASH_LENGTH` (tied by `tests/adapters/llm/test_client.py`)."""
_REPR_HASH: Final = 8
_IDENTIFIER: Final = re.compile(r"[a-z][a-z0-9_]*")
_VERSION_FILE: Final = re.compile(r"v([1-9][0-9]*)\.md")
_VERSION_KEY: Final = re.compile(r"v([1-9][0-9]*)")
_SHA256: Final = re.compile(r"[0-9a-f]{64}")
_PLACEHOLDER: Final = re.compile(r"\{\{([a-z][a-z0-9_]*)\}\}")
_BRACES: Final = re.compile(r"\{\{|\}\}")


class PromptError(ValueError):
    """A prompt or the registry is invalid: the message names files, names and versions only."""


@dataclass(frozen=True, slots=True, weakref_slot=True)
class Prompt:
    """RN-908: one registered prompt version.

    `version` is the recorded version, `name@vN`; `sha256` is the hash of the file's bytes and
    `fingerprint` is `name@vN#<sha256[:12]>`, which changes even on an in-place edit.
    `person_variables` are the variables declared in the header as the person's text (RN-204);
    `variables` are all the placeholders of `text`; `temperature` is the header's value, or None.

    RN-204 (05.4 privacy review): only a `Prompt` issued by `load_prompt`, unchanged since, can
    be rendered. One built by hand, by `dataclasses.replace` or changed with `object.__setattr__`
    is refused by `render`, because its person variables would be whatever its builder chose.
    """

    name: str
    version: str
    sha256: str = field(repr=False)
    text: str = field(repr=False)
    person_variables: frozenset[str]
    variables: frozenset[str]
    temperature: float | None = None

    @property
    def fingerprint(self) -> str:
        """RN-908 and RN-501: `name@vN#<sha256[:12]>`."""
        return _fingerprint(self.version, self.sha256)

    def __repr__(self) -> str:
        return (
            f"Prompt(version={self.version!r}, sha256={self.sha256[:_REPR_HASH]!r}, "
            f"person_variables={sorted(self.person_variables)}, "
            f"variables={sorted(self.variables)}, temperature={self.temperature!r})"
        )


@dataclass(frozen=True, slots=True)
class RenderedPrompt:
    """A prompt with its variables filled in: the text that goes to the LLM, and its version.

    RN-804: `repr` and `str` show only the version and the size, never the text, which carries
    the person's anonymized text.
    """

    version: str
    sha256: str
    text: str

    @property
    def fingerprint(self) -> str:
        """RN-908 and RN-501: `name@vN#<sha256[:12]>`."""
        return _fingerprint(self.version, self.sha256)

    def __repr__(self) -> str:
        return (
            f"RenderedPrompt(version={self.version!r}, sha256={self.sha256[:_REPR_HASH]!r}, "
            f"<{len(self.text)} characters>)"
        )

    __str__ = __repr__


def _fingerprint(version: str, sha256: str) -> str:
    return f"{version}#{sha256[:_SHORT_HASH]}"


# ---------------------------------------------------------------- issued prompts (RN-204)

_Snapshot = tuple[str, str, str, str, frozenset[str], frozenset[str], float | None]

_ISSUED: Final[dict[int, tuple[weakref.ref[Prompt], _Snapshot]]] = {}
"""RN-204: every `Prompt` that `load_prompt` returned and that is still alive, by `id`, with a
snapshot of its fields. In memory only; an entry leaves with its prompt."""


def _snapshot(prompt: Prompt) -> _Snapshot:
    return (
        prompt.name,
        prompt.version,
        prompt.sha256,
        prompt.text,
        prompt.person_variables,
        prompt.variables,
        prompt.temperature,
    )


def _issue(prompt: Prompt) -> Prompt:
    """Registers a prompt that `load_prompt` built from a checked file."""
    key = id(prompt)

    def forget(reference: weakref.ref[Prompt]) -> None:
        entry = _ISSUED.get(key)
        if entry is not None and entry[0] is reference:
            del _ISSUED[key]

    _ISSUED[key] = (weakref.ref(prompt, forget), _snapshot(prompt))
    return prompt


def require_issued(prompt: object) -> None:
    """RN-204: raises `PromptError` unless `prompt` is a `Prompt` that `load_prompt` returned,
    unchanged since (same object and same fields)."""
    entry = _ISSUED.get(id(prompt)) if isinstance(prompt, Prompt) else None
    if (
        entry is None or entry[0]() is not prompt or entry[1] != _snapshot(prompt)  # type: ignore[arg-type]
    ):
        raise PromptError("a prompt must come from load_prompt, unchanged")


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
    return _issue(_parse(name, number, content, relative))


def _reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """`object_pairs_hook` for `versions.json`: a repeated key would silently hide a hash."""
    keys = [key for key, _ in pairs]
    if len(set(keys)) != len(keys):
        raise PromptError(f"{REGISTRY_FILE} has a duplicate key")
    return dict(pairs)


def _read_registry(directory: Path) -> dict[str, dict[int, str]]:
    """`versions.json` as {name: {N: sha256}}; `PromptError` when missing or malformed."""
    path = directory / REGISTRY_FILE
    if not path.is_file():
        raise PromptError(f"{REGISTRY_FILE} does not exist")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_reject_duplicates)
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
    person_variables, temperature = _header(lines[1:closing], relative)
    text = "".join(lines[closing + 1 :])
    variables = _placeholders(text, relative)
    unused = person_variables - variables
    if unused:
        raise PromptError(f"{relative}: person variables not used in the text: {sorted(unused)}")
    return Prompt(
        name=name,
        version=f"{name}@v{number}",
        sha256=hashlib.sha256(content).hexdigest(),
        text=text,
        person_variables=person_variables,
        variables=variables,
        temperature=temperature,
    )


def _header(header: list[str], relative: str) -> tuple[frozenset[str], float | None]:
    """The header's keys, each at most once: `person_variables` (required, a comma-separated
    list, possibly empty) and `temperature` (optional). Any other key is an error."""
    values: dict[str, str] = {}
    for line in header:
        if not line.strip():
            continue
        match = _HEADER_LINE.fullmatch(line.strip())
        if match is None or match.group(1) not in _HEADER_KEYS:
            raise PromptError(
                f"{relative}: the header accepts only {sorted(_HEADER_KEYS)} as key: value lines"
            )
        if match.group(1) in values:
            raise PromptError(f"{relative}: the header has {match.group(1)} twice")
        values[match.group(1)] = match.group(2).strip()
    if _PERSON_VARIABLES_KEY not in values:
        raise PromptError(f"{relative}: the header must declare {_PERSON_VARIABLES_KEY}: ...")
    temperature = values.get(_TEMPERATURE_KEY)
    return (
        _person_variables(values[_PERSON_VARIABLES_KEY], relative),
        None if temperature is None else _temperature(temperature, relative),
    )


def _person_variables(value: str, relative: str) -> frozenset[str]:
    names = [part.strip() for part in value.split(",")] if value else []
    for variable in names:
        if not _IDENTIFIER.fullmatch(variable):
            raise PromptError(f"{relative}: a variable name must be a lowercase identifier")
    if len(set(names)) != len(names):
        raise PromptError(f"{relative}: a person variable is declared twice")
    return frozenset(names)


def _temperature(value: str, relative: str) -> float:
    """Stage 5 decision 4: a plain ASCII decimal from 0 to 2 inclusive."""
    if not _TEMPERATURE.fullmatch(value) or float(value) > _MAX_TEMPERATURE:
        raise PromptError(f"{relative}: temperature must be a decimal from 0 to 2")
    return float(value)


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
    `AnonymizedText` holding a `str`; any other variable takes only a plain `str`, not a
    subclass (an `AnonymizedText` there means the header failed to declare it). Raw person text
    in an undeclared slot passes: see the module docstring. Values are inserted as they are, in
    one pass, so a `{{...}}` inside a value is not expanded. Errors name variables and types,
    never values (RN-804). Raises `PromptError` for a prompt that `load_prompt` did not issue or
    that was changed after (RN-204), before looking at the variables.
    """
    require_issued(prompt)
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
            if not isinstance(value, AnonymizedText) or not isinstance(value.text, str):
                raise TypeError(
                    f"{prompt.version}: person variable {variable} takes only AnonymizedText, "
                    f"not {type(value).__name__}"
                )
            values[variable] = value.text
        else:
            if type(value) is not str:
                raise TypeError(
                    f"{prompt.version}: variable {variable} takes only plain text (str), "
                    f"not {type(value).__name__}"
                )
            values[variable] = value
    text = _PLACEHOLDER.sub(lambda match: values[match.group(1)], prompt.text)
    return RenderedPrompt(version=prompt.version, sha256=prompt.sha256, text=text)
