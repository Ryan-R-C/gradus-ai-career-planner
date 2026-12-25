"""Reads and validates `data/forbidden_terms.yaml` (RN-808, RN-607 step 5, RN-605, RN-610).

Task 07.9.

`read_forbidden_terms` never raises because of the file's content: every problem becomes a
`ListFileError` with the file, the field path and a code. It returns the list only when there is
no error at all.

The file has `version` and one mapping per content language (`pt`, `en`, both required). Each
language has every category of `CATEGORY_KINDS` (a list, which may be empty), and each entry has
exactly one of `term` or `pattern`, plus a non-blank `justification`. Unknown keys are refused and
texts must be YAML strings. A `pattern` is a Python regular expression, compiled here, with inline
flags (such as `(?i)`) when it needs them; one that does not compile, or that matches the empty
text, is refused. A `term` must hold a letter or a digit. The same term twice in a language (by
`term_key`: ignoring case, accents, compatibility forms and hyphens versus spaces, in any
category) or the same pattern twice is refused. A refusal of the domain's constructors also
becomes an error of the file, so `load()` only ever raises `InvalidForbiddenTerms`.

How each entry reaches `violations` (domain/safeguards.py):

- categories whose violation is FORBIDDEN_TERM (`promise`, `market`, `derogatory`): a `term` goes
  to `terms` (whole words, ignoring case and accents); a `pattern` becomes a FORBIDDEN_TERM
  `TextPattern`;
- the other categories: a `pattern` becomes a `TextPattern` of the category's kind, and a `term`
  goes to `typed_terms` with that kind, matched like a FORBIDDEN_TERM term.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Annotated, Final, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    StrictStr,
    ValidationError,
    model_validator,
)
from pydantic_core import PydanticCustomError

from gradus.adapters.lists.files import ListFileError, load_yaml, location, non_blank
from gradus.domain.models import ContentLanguage
from gradus.domain.safeguards import (
    ForbiddenTermList,
    ForbiddenTermSet,
    TextPattern,
    ViolationType,
    term_key,
)
from gradus.ports.forbidden_terms import ForbiddenTerms, InvalidForbiddenTerms

DEFAULT_FILE: Final = Path(__file__).resolve().parents[5] / "data" / "forbidden_terms.yaml"

CATEGORY_KINDS: Final[Mapping[str, ViolationType]] = MappingProxyType(
    {
        "promise": ViolationType.FORBIDDEN_TERM,  # RN-808: result or deadline promises
        "market": ViolationType.FORBIDDEN_TERM,  # RN-808: salary, demand, hiring chances
        "derogatory": ViolationType.FORBIDDEN_TERM,  # RN-808: disparaging the person or resume
        "price_duration_rating": ViolationType.PRICE_DURATION_RATING,  # RN-607, step 5
        "learning_time": ViolationType.LEARNING_TIME,  # RN-610
        "certification": ViolationType.CERTIFICATION_NAME,  # RN-605
    }
)
"""The categories of each language, in the file's order, and the violation each one signals."""


@dataclass(frozen=True, kw_only=True)
class ForbiddenTermsResult:
    """The list, only when `errors` is empty."""

    terms: ForbiddenTermList | None
    errors: tuple[ListFileError, ...]


# ---------------------------------------------------------------- schema

_WORD: Final = re.compile(r"[^\W_]")


def _term(value: str) -> str:
    if not _WORD.search(value):
        raise PydanticCustomError("blank_text", "a term must hold a letter or a digit")
    return value


def _pattern(value: str) -> str:
    try:
        compiled = re.compile(value)
    except (re.error, OverflowError, RecursionError):
        raise PydanticCustomError(
            "invalid_pattern", "must be a valid Python regular expression"
        ) from None
    if compiled.fullmatch("") is not None:
        raise PydanticCustomError("matches_empty_text", "must not match the empty text")
    return value


_Text = Annotated[StrictStr, AfterValidator(non_blank)]


class _Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    term: Annotated[StrictStr, AfterValidator(_term)] | None = None
    pattern: Annotated[StrictStr, AfterValidator(non_blank), AfterValidator(_pattern)] | None = None
    justification: _Text

    @model_validator(mode="after")
    def _term_or_pattern(self) -> Self:
        if (self.term is None) == (self.pattern is None):
            raise PydanticCustomError("term_or_pattern", "needs exactly one of term or pattern")
        return self


class _Language(BaseModel):
    """Every category of `CATEGORY_KINDS`, required (a test keeps the two in step)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    promise: list[_Entry]
    market: list[_Entry]
    derogatory: list[_Entry]
    price_duration_rating: list[_Entry]
    learning_time: list[_Entry]
    certification: list[_Entry]


class _Document(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: _Text
    pt: _Language
    en: _Language


_LANGUAGE_KEYS: Final[Mapping[ContentLanguage, str]] = MappingProxyType(
    {ContentLanguage.PT: "pt", ContentLanguage.EN: "en"}
)


# ---------------------------------------------------------------- reading


def _entries(language: _Language) -> list[tuple[str, int, _Entry]]:
    return [
        (category, position, entry)
        for category in CATEGORY_KINDS
        for position, entry in enumerate(getattr(language, category))
    ]


def _term_set(language: _Language) -> ForbiddenTermSet:
    terms: list[str] = []
    typed_terms: list[tuple[ViolationType, str]] = []
    patterns: list[TextPattern] = []
    for category, _, entry in _entries(language):
        kind = CATEGORY_KINDS[category]
        if entry.pattern is not None:
            patterns.append(TextPattern(kind=kind, pattern=re.compile(entry.pattern)))
        elif entry.term is not None and kind is ViolationType.FORBIDDEN_TERM:
            terms.append(entry.term)
        elif entry.term is not None:
            typed_terms.append((kind, entry.term))
    return ForbiddenTermSet(
        terms=tuple(terms), typed_terms=tuple(typed_terms), patterns=tuple(patterns)
    )


def read_forbidden_terms(path: Path) -> ForbiddenTermsResult:
    """RN-808: the validated list, or every problem found in the file."""

    def failure(*errors: ListFileError) -> ForbiddenTermsResult:
        return ForbiddenTermsResult(terms=None, errors=errors)

    def error(code: str, where: tuple[str, ...] = ()) -> ListFileError:
        return ListFileError(file=path.name, path=where, code=code)

    raw, unreadable = load_yaml(path)
    if unreadable is not None:
        return failure(unreadable)

    try:
        document = _Document.model_validate(raw)
    except ValidationError as exc:
        return failure(*(error(item["type"], location(item["loc"])) for item in exc.errors()))

    duplicates: list[ListFileError] = []
    for key in _LANGUAGE_KEYS.values():
        seen: set[tuple[str, str]] = set()
        for category, position, entry in _entries(getattr(document, key)):
            if entry.term is not None:
                field, value = "term", term_key(entry.term)
            else:
                field, value = "pattern", str(entry.pattern)
            if (field, value) in seen:
                where = (key, category, f"[{position}]", field)
                duplicates.append(error("duplicate_entry", where))
            seen.add((field, value))
    if duplicates:
        return failure(*duplicates)

    by_language: dict[ContentLanguage, ForbiddenTermSet] = {}
    refused: list[ListFileError] = []
    for language, key in _LANGUAGE_KEYS.items():
        try:
            by_language[language] = _term_set(getattr(document, key))
        except ValueError:
            refused.append(error("invalid_list", (key,)))
    if refused:
        return failure(*refused)
    try:
        terms = ForbiddenTermList(version=document.version, by_language=by_language)
    except ValueError:
        return failure(error("invalid_list"))
    return ForbiddenTermsResult(terms=terms, errors=())


class YamlForbiddenTerms(ForbiddenTerms):
    """`ForbiddenTerms` over a YAML file (usually `data/forbidden_terms.yaml`)."""

    def __init__(self, path: Path = DEFAULT_FILE) -> None:
        self._path = path

    def load(self) -> ForbiddenTermList:
        """RN-808. Reads the file on each call; an invalid list raises `InvalidForbiddenTerms`."""
        result = read_forbidden_terms(self._path)
        if result.terms is None:
            problems = "; ".join(error.describe() for error in result.errors)
            raise InvalidForbiddenTerms(f"invalid forbidden terms list: {problems}")
        return result.terms
