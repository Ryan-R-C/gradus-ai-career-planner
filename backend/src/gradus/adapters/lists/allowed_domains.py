"""Reads and validates `data/allowed_domains.yaml` (RN-607, step 2; RN-908; task 07.18).

`read_allowed_domains` never raises because of the file's content: every problem becomes a
`ListFileError` with the file, the field path, a code and, for YAML errors, the line. It returns
the list only when there is no error at all. Keys are the code's names (`version`, `domains`,
`domain`, `areas`, `languages`, `justification`, `checked_on`, and the optional `subdomains`, a
YAML boolean that defaults to false); unknown keys are refused, texts must be YAML strings and
`checked_on` a YAML date. `areas: [ANY]` marks an entry for any area and stands alone
(Q-07-9, issue #8; task 07.20). The YAML is read with a `yaml.SafeLoader`
subclass that also refuses a repeated key and the merge key `<<`.
"""

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Final

import yaml
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    Strict,
    StrictBool,
    StrictStr,
    ValidationError,
)
from pydantic_core import PydanticCustomError

from gradus.domain.models import Area, ContentLanguage
from gradus.domain.resources import AllowedDomain, AllowedDomainList, is_valid_host
from gradus.ports.allowed_domains import AllowedDomains, InvalidAllowedDomains

DEFAULT_FILE: Final = Path(__file__).resolve().parents[5] / "data" / "allowed_domains.yaml"


@dataclass(frozen=True, kw_only=True)
class ListFileError:
    """One problem of the file. `path` uses the file's keys, with positions in brackets."""

    file: str
    path: tuple[str, ...]
    code: str
    line: int | None = None

    def describe(self) -> str:
        where = ".".join(self.path) or "<file>"
        line = f" (line {self.line})" if self.line is not None else ""
        return f"{self.file}: {where}: {self.code}{line}"


@dataclass(frozen=True, kw_only=True)
class AllowedDomainsResult:
    """The list, only when `errors` is empty."""

    allowed: AllowedDomainList | None
    errors: tuple[ListFileError, ...]


# ---------------------------------------------------------------- schema


def _non_blank(value: str) -> str:
    if not value.strip():
        raise PydanticCustomError("blank_text", "text must not be blank")
    return value


def _host(value: str) -> str:
    if not is_valid_host(value):
        raise PydanticCustomError(
            "invalid_host", "must be a lowercase host, without scheme, path or port"
        )
    return value


def _distinct[T](values: list[T]) -> list[T]:
    if len(set(values)) != len(values):
        raise PydanticCustomError("duplicate_value", "values must not repeat")
    return values


class AreaValue(StrEnum):
    """A value of `areas` in the file: an `Area`, or ANY for an entry that holds for every area
    (Q-07-9 (ii), option (b)). Kept equal to `Area` plus ANY by a test."""

    TECHNOLOGY = "TECHNOLOGY"
    NURSING = "NURSING"
    OTHER = "OTHER"
    ANY = "ANY"


def _any_area_alone(values: list[AreaValue]) -> list[AreaValue]:
    if AreaValue.ANY in values and len(values) > 1:
        raise PydanticCustomError("any_area_alone", "ANY takes no other area")
    return values


_Text = Annotated[StrictStr, AfterValidator(_non_blank)]


class _Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    domain: Annotated[StrictStr, AfterValidator(_host)]
    areas: Annotated[
        list[AreaValue],
        Field(min_length=1),
        AfterValidator(_distinct),
        AfterValidator(_any_area_alone),
    ]
    languages: Annotated[list[ContentLanguage], Field(min_length=1), AfterValidator(_distinct)]
    justification: _Text
    checked_on: Annotated[datetime.date, Strict()]
    subdomains: StrictBool = False


class _Document(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: _Text
    domains: list[_Entry]


# ---------------------------------------------------------------- YAML


class _DuplicateKey(yaml.constructor.ConstructorError):
    pass


class _StrictSafeLoader(yaml.SafeLoader):
    """`yaml.SafeLoader` that refuses a repeated key and the merge key in a mapping."""


_MERGE_TAG: Final = "tag:yaml.org,2002:merge"


def _construct_mapping(loader: yaml.SafeLoader, node: yaml.Node) -> dict[Any, Any]:
    if not isinstance(node, yaml.MappingNode):
        raise yaml.constructor.ConstructorError(None, None, "expected a mapping", node.start_mark)
    seen: list[Any] = []
    for key_node, _ in node.value:
        if key_node.tag == _MERGE_TAG:
            raise _DuplicateKey(None, None, "merge key", key_node.start_mark)
        key = loader.construct_object(key_node, deep=True)
        if key in seen:
            raise _DuplicateKey(None, None, "repeated key", key_node.start_mark)
        seen.append(key)
    return loader.construct_mapping(node, deep=True)


_StrictSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)

_CONSTRUCTOR_FAILURES: Final = (
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    IndexError,
    OverflowError,
    RecursionError,
)
"""What PyYAML's safe constructors raise on content they cannot build."""


def _line(error: yaml.YAMLError) -> int | None:
    mark = getattr(error, "problem_mark", None) or getattr(error, "context_mark", None)
    return None if mark is None else int(mark.line) + 1


# ---------------------------------------------------------------- reading


def _location(location: Sequence[int | str]) -> tuple[str, ...]:
    return tuple(f"[{part}]" if isinstance(part, int) else str(part) for part in location)


def read_allowed_domains(path: Path) -> AllowedDomainsResult:
    """RN-607, step 2: the validated list, or every problem found in the file."""

    def failure(*errors: ListFileError) -> AllowedDomainsResult:
        return AllowedDomainsResult(allowed=None, errors=errors)

    def error(code: str, location: tuple[str, ...] = (), line: int | None = None) -> ListFileError:
        return ListFileError(file=path.name, path=location, code=code, line=line)

    try:
        text = path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        return failure(error("missing_file"))
    except UnicodeDecodeError:
        return failure(error("not_utf8"))
    try:
        raw = yaml.load(text, Loader=_StrictSafeLoader)  # a SafeLoader subclass
    except _DuplicateKey as exc:
        return failure(error("duplicate_key", line=_line(exc)))
    except yaml.YAMLError as exc:
        return failure(error("invalid_yaml", line=_line(exc)))
    except _CONSTRUCTOR_FAILURES:
        return failure(error("invalid_yaml"))

    try:
        document = _Document.model_validate(raw)
    except ValidationError as exc:
        return failure(*(error(item["type"], _location(item["loc"])) for item in exc.errors()))

    seen: set[str] = set()
    duplicates: list[ListFileError] = []
    for position, entry in enumerate(document.domains):
        if entry.domain in seen:
            duplicates.append(error("duplicate_domain", ("domains", f"[{position}]", "domain")))
        seen.add(entry.domain)
    if duplicates:
        return failure(*duplicates)

    allowed = AllowedDomainList(
        version=document.version,
        domains=tuple(
            AllowedDomain(
                domain=entry.domain,
                areas=frozenset(Area(area) for area in entry.areas if area is not AreaValue.ANY),
                languages=frozenset(entry.languages),
                justification=entry.justification,
                checked_on=entry.checked_on,
                subdomains=entry.subdomains,
                any_area=AreaValue.ANY in entry.areas,
            )
            for entry in document.domains
        ),
    )
    return AllowedDomainsResult(allowed=allowed, errors=())


class YamlAllowedDomains(AllowedDomains):
    """`AllowedDomains` over a YAML file (usually `data/allowed_domains.yaml`)."""

    def __init__(self, path: Path = DEFAULT_FILE) -> None:
        self._path = path

    def load(self) -> AllowedDomainList:
        """RN-607, step 2, and RN-908. Reads the file on each call; an invalid list raises."""
        result = read_allowed_domains(self._path)
        if result.allowed is None:
            problems = "; ".join(error.describe() for error in result.errors)
            raise InvalidAllowedDomains(f"invalid allowed domains list: {problems}")
        return result.allowed
