"""Port for the anonymizer that runs before any LLM call (RN-204 to RN-207, RN-803, RN-804;
task 04.1).

The anonymizer runs in the code (patterns and entity recognition), without an LLM. It receives a
text, the session's `AnonymizationContext` (the name learned from the resume and the links
already numbered) and the accepted language, which picks the engine (decision 6 of stage 4;
messages reuse the resume's language), and returns the `AnonymizedText`, the new context and
the count per marker type. When it fails, it raises `AnonymizationFailure`, which carries no
text, and nothing goes to the LLM (RN-205).

`AnonymizedText` is only built by the anonymizer adapter (RN-205; task 04.2 checks it). The
context lives only in memory and is never persisted (RN-803): it cannot be pickled or copied by
`copy`. `dataclasses.asdict` cannot be blocked cheaply; no code may use it to persist the context.
No type here shows text, names or URLs in `repr` or `str` (RN-804).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Final, NoReturn, Protocol

from gradus.domain.models import ContentLanguage
from gradus.domain.resume import MarkerType

_NOT_PERSISTABLE: Final = "not persistable (RN-803)"


def _refuse_persistence(*_: object) -> NoReturn:
    raise TypeError(_NOT_PERSISTABLE)


@dataclass(frozen=True, slots=True)
class AnonymizedText:
    """RN-204: a text after the anonymizer, the only text that may reach the LLM."""

    text: str

    def __repr__(self) -> str:
        """RN-804: only the size, never the content."""
        return f"AnonymizedText(<{len(self.text)} characters>)"

    __str__ = __repr__

    @classmethod
    def __get_pydantic_core_schema__(cls, _source: object, _handler: object) -> dict[str, object]:
        """RN-205 (04.2 review, decided in task 04.7): pydantic would build this dataclass from a
        raw dict or JSON, a path to an anonymized text that never went through the anonymizer.
        As a pydantic field it only accepts an existing instance (and nothing from JSON).

        The hook returns pydantic's core schema as a plain dict, so `ports/` does not import
        pydantic. It only guards validation: dumping a model that holds an instance still
        serializes the text, which the persistence guards of stage 8 must refuse.
        """
        return {"type": "is-instance", "cls": cls}


@dataclass(frozen=True, slots=True, kw_only=True)
class AnonymizationContext:
    """RN-204, RN-206 and RN-207: what the anonymizer has learned in the session.

    `name_parts`: the parts of the person's name learned from the resume, so that a message
    without the resume still has the name replaced (RN-207). `links`: the session's URLs in the
    order they were numbered; `links[n - 1]` is the URL of `[LINK_n]` (RN-206). Only in memory:
    never stored (RN-803), so pickling and `copy` raise TypeError.
    """

    name_parts: tuple[str, ...] = ()
    links: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if any(not isinstance(part, str) or not part.strip() for part in self.name_parts):
            raise ValueError("a name part must be non-blank text (RN-204)")
        if len(set(self.links)) != len(self.links):
            raise ValueError("the same URL has only one number in the session (RN-206)")

    @property
    def next_link_number(self) -> int:
        """RN-206: the number the next new URL gets; the numbering continues in the messages."""
        return len(self.links) + 1

    def link_url(self, number: int) -> str:
        """RN-206: the URL of `[LINK_number]`; KeyError for a number the session does not have."""
        if isinstance(number, bool) or not isinstance(number, int):
            raise TypeError("a link number must be an int (RN-206)")
        if not 1 <= number <= len(self.links):
            raise KeyError(number)
        return self.links[number - 1]

    def __repr__(self) -> str:
        """RN-804: only how many name parts and links, never the name or a URL."""
        return f"AnonymizationContext(name_parts={len(self.name_parts)}, links={len(self.links)})"

    __str__ = __repr__
    __reduce_ex__ = _refuse_persistence
    __getstate__ = _refuse_persistence


@dataclass(frozen=True, slots=True, kw_only=True)
class AnonymizationResult:
    """RN-204: the anonymized text, the session's new context and how many markers of each type
    went in.

    Only `text` goes onward, to the LLM. `context` goes only to the session memory and is never
    stored (RN-803). The counts may go to logs (RN-804: types and counts).
    """

    text: AnonymizedText
    context: AnonymizationContext
    marker_counts: Mapping[MarkerType, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        counts = dict(self.marker_counts)
        for marker_type, count in counts.items():
            if not isinstance(marker_type, MarkerType):
                raise ValueError("marker_counts keys must be marker types (RN-204)")
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise ValueError("a marker count must be a non-negative integer")
        object.__setattr__(self, "marker_counts", MappingProxyType(counts))

    def count(self, marker_type: MarkerType) -> int:
        """RN-204: how many markers of `marker_type` went in; 0 when none."""
        return self.marker_counts.get(marker_type, 0)


class AnonymizationFailure(Exception):
    """RN-205: the anonymizer failed, so nothing is sent to the LLM.

    It carries no text from the resume or the message, not even in its message. The original
    error may quote the text, and `raise ... from None` still keeps it in `__context__` (it only
    hides it). An adapter therefore never raises this inside an `except` block: it uses
    `fail_without_text`, or records the failure in the `except` and raises after the block, so
    that `__context__` and `__cause__` are None.
    """

    def __init__(self) -> None:
        super().__init__()

    def __str__(self) -> str:
        return "anonymization failed"


def fail_without_text[T](step: Callable[[], T]) -> T:
    """RN-205 and RN-804: runs `step`; if it raises any `Exception`, raises a new
    `AnonymizationFailure` outside the `except` block, so that `__context__` and `__cause__` are
    None and the original error, which may quote the text, does not travel with it.

    Call it outside any `except` block of your own.
    """
    try:
        return step()
    except Exception:
        pass  # leave the except block first, so the new error has no __context__
    raise AnonymizationFailure


class Anonymizer(Protocol):
    """Replaces the personal data of RN-204 with its markers, without an LLM."""

    def anonymize(
        self, text: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        """RN-204, RN-206 and RN-207: the anonymized text, the new context and the counts.

        `language` is the accepted language of the resume (RN-203), which picks the engine;
        messages reuse it. The same text, context and language give the same result (the RN-501
        cache depends on it). Raises `AnonymizationFailure` when anything fails, the final check
        of the output included (RN-205); there is no path that returns the original text.
        """
        ...
