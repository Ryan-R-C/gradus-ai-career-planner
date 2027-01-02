"""The session memory: what the session keeps of the resume, only in memory (RN-206, RN-208,
RN-803, RN-804; task 04.13).

`SessionMemory` holds the anonymized resume text with its `source_id` (the source the resume
evidence points to, RN-302), the anonymizer's context (the name parts learned from the resume
and the `n → url` map of the links, RN-206) and the accepted language of the resume
(`resume_language`, as in `Profile`), which the anonymizer reuses for the person's messages
(RN-207, decision 6 of stage 4).

It lives only in memory and is never stored (RN-803; RN-208: the anonymized resume text is
discarded when the plan is generated, stage 7). Like the `AnonymizationContext`, it refuses
pickling and `copy`; it is not a dataclass, so `dataclasses.asdict` and `astuple` refuse it too,
and its `repr` shows no text, name or URL (RN-804). How it crosses requests without being stored
is a decision of stage 8 (decision 11 of stage 4).

`anonymize_message` (task 04.14) takes each message of the person through the same anonymizer,
with the resume's context and language (RN-207). Each message is an evidence source with origin
CONVERSATION and its own `source_id` (RN-302), numbered by the memory's `message_count`: the
memory is immutable, so the call returns a new memory with the count increased and the links the
message added (RN-206), and whoever holds the session keeps the new memory in place of the old.
Every memory derived from the same resume shares a private lineage, so an old memory given again
raises `StaleSessionMemory` instead of repeating a `source_id` (calls of one session must be
serialized, stage 8).
The name parts always stay the resume's: a name the anonymizer learned from a message is never
adopted (note of the 04.12 review), so a third party's name at the start of a message cannot
replace the person's.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Final, NoReturn, TypeGuard

from gradus.domain.models import ContentLanguage
from gradus.domain.resume import MarkerType
from gradus.ports.anonymizer import (
    AnonymizationContext,
    AnonymizationResult,
    AnonymizedText,
    Anonymizer,
)

ANONYMIZATION_FAILED: Final = "ANONYMIZATION_FAILED"
"""RN-205: the code of the error the person gets when the anonymizer fails (resume or message)."""

RESUME_SOURCE_ID: Final = "resume"
"""The `source_id` of the session's resume: a session has one resume (a new full analysis needs
the resume sent again, RN-208); the person's messages get their own `source_id` (task 04.14)."""

MESSAGE_SOURCE_ID_PREFIX: Final = "message_"
"""RN-302: a message's `source_id` is this prefix and the message's number in the session, from
1 (`message_1`, `message_2`...); see `message_source_id`."""

_NOT_PERSISTABLE: Final = "the session memory is not persistable (RN-803)"


def _refuse_persistence(*_: object) -> NoReturn:
    raise TypeError(_NOT_PERSISTABLE)


def message_source_id(number: int) -> str:
    """RN-302: the `source_id` of the session's message number `number` (from 1).

    Deterministic, from a counter (no clock, no randomness): the same session gives the same
    ids. Unique within the session, and never the resume's (`SessionMemory` refuses a resume
    `source_id` of this form).
    """
    if isinstance(number, bool) or not isinstance(number, int) or number < 1:
        raise ValueError("a message number is an int from 1")
    return f"{MESSAGE_SOURCE_ID_PREFIX}{number}"


def _is_message_source_id(source_id: str) -> bool:
    number = source_id.removeprefix(MESSAGE_SOURCE_ID_PREFIX)
    return number != source_id and number.isascii() and number.isdigit()


_LINK_MARKER: Final = re.compile(r"\[LINK_(\d+)\]")
_NOT_IN_URL: Final = re.compile(r"[\s<>\"']")
"""RN-206: characters a URL never contains (the same set the link adapter stops at)."""


class StaleSessionMemory(Exception):
    """RN-206 and RN-302: the memory given to `anonymize_message` already produced a newer one.

    Reusing it would give two messages the same `source_id` and point one `[LINK_n]` at two URLs.
    It is a programming error of whoever holds the session (keep only the returned memory;
    serialize the calls of one session), so it is raised, not returned as an anonymizer failure.
    It is raised before the anonymizer runs and carries no text (RN-804).
    """

    def __init__(self) -> None:
        super().__init__()

    def __str__(self) -> str:
        return "the session memory is stale: use the memory the last message returned"


class _Lineage:
    """RN-302: shared by every memory derived from the same resume; `current` is the
    `message_count` of the newest memory, the only one `anonymize_message` accepts. Only in
    memory, like the memory (RN-803)."""

    __slots__ = ("current",)

    def __init__(self, current: int) -> None:
        self.current = current

    def __repr__(self) -> str:
        return f"_Lineage(current={self.current})"

    __reduce_ex__ = _refuse_persistence
    __reduce__ = _refuse_persistence
    __getstate__ = _refuse_persistence
    __copy__ = _refuse_persistence
    __deepcopy__ = _refuse_persistence


@dataclass(frozen=True, slots=True)
class AnonymizationFailed:
    """RN-205: the anonymizer failed, so nothing goes on to the LLM. Only the error code: no text
    of the resume or of the message and no detail of the failure, which could quote it."""

    code: str = field(default=ANONYMIZATION_FAILED, init=False)


class SessionMemory:
    """RN-206, RN-208 and RN-803: the anonymized resume, its source and the anonymizer's context,
    held only in memory and read-only."""

    __slots__ = (
        "_context",
        "_lineage",
        "_message_count",
        "_resume_language",
        "_resume_source_id",
        "_resume_text",
    )

    _resume_text: AnonymizedText
    _resume_source_id: str
    _context: AnonymizationContext
    _resume_language: ContentLanguage
    _message_count: int
    _lineage: _Lineage

    def __init__(
        self,
        *,
        resume_text: AnonymizedText,
        context: AnonymizationContext,
        resume_language: ContentLanguage,
        resume_source_id: str = RESUME_SOURCE_ID,
        message_count: int = 0,
    ) -> None:
        """RN-204: the resume text must be an `AnonymizedText` (only the anonymizer builds one,
        RN-205); a plain `str` is refused with TypeError. RN-302: `message_count` is how many
        messages the session has anonymized (it numbers their `source_id`), and the resume's
        `source_id` cannot have a message's form."""
        if not isinstance(resume_text, AnonymizedText):
            raise TypeError("the session memory only keeps an AnonymizedText (RN-204)")
        if not isinstance(context, AnonymizationContext):
            raise TypeError("the session memory keeps an AnonymizationContext (RN-803)")
        if not isinstance(resume_source_id, str) or not resume_source_id.strip():
            raise ValueError("the resume's source_id must be non-blank text")
        if _is_message_source_id(resume_source_id):
            raise ValueError("the resume's source_id cannot be a message's source_id (RN-302)")
        if isinstance(message_count, bool) or not isinstance(message_count, int):
            raise TypeError("message_count must be an int")
        if message_count < 0:
            raise ValueError("message_count cannot be negative")
        object.__setattr__(self, "_resume_text", resume_text)
        object.__setattr__(self, "_resume_source_id", resume_source_id)
        object.__setattr__(self, "_context", context)
        object.__setattr__(self, "_resume_language", ContentLanguage(resume_language))
        object.__setattr__(self, "_message_count", message_count)
        object.__setattr__(self, "_lineage", _Lineage(message_count))

    @property
    def resume_text(self) -> AnonymizedText:
        """RN-208: the anonymized resume text, for the assessment against the matrix (RN-501)."""
        return self._resume_text

    @property
    def resume_source_id(self) -> str:
        """RN-302: the source the resume evidence points to."""
        return self._resume_source_id

    @property
    def context(self) -> AnonymizationContext:
        """RN-206 and RN-207: the name parts and the `n → url` map; never leaves the memory."""
        return self._context

    @property
    def resume_language(self) -> ContentLanguage:
        """RN-203: the accepted language of the resume, reused for the messages (RN-207)."""
        return self._resume_language

    @property
    def message_count(self) -> int:
        """RN-302: how many messages the session has anonymized; the next one is number
        `message_count + 1`."""
        return self._message_count

    def _is_current(self) -> bool:
        """RN-302: whether this is the newest memory of its resume (no newer one was derived)."""
        return self._lineage.current == self._message_count

    def _next(self, links: tuple[str, ...]) -> "SessionMemory":
        """RN-206 and RN-302: the memory after one more message, with the resume's name parts
        and `links`, in the same lineage; this memory becomes stale."""
        following = SessionMemory(
            resume_text=self._resume_text,
            context=AnonymizationContext(name_parts=self._context.name_parts, links=links),
            resume_language=self._resume_language,
            resume_source_id=self._resume_source_id,
            message_count=self._message_count + 1,
        )
        following._join(self._lineage)
        self._lineage.current = following._message_count
        return following

    def _join(self, lineage: _Lineage) -> None:
        """RN-302: this new memory follows the others of `lineage` (used only by `_next`)."""
        object.__setattr__(self, "_lineage", lineage)

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise AttributeError("the session memory is read-only")

    def __delattr__(self, name: str) -> NoReturn:
        raise AttributeError("the session memory is read-only")

    def __repr__(self) -> str:
        """RN-804: sizes and counts only, never the text, a name or a URL."""
        return (
            f"SessionMemory(resume_text=<{len(self._resume_text.text)} characters>, "
            f"resume_language={self._resume_language.value}, "
            f"message_count={self._message_count}, context={self._context!r})"
        )

    __str__ = __repr__
    __reduce_ex__ = _refuse_persistence
    __reduce__ = _refuse_persistence
    __getstate__ = _refuse_persistence
    __copy__ = _refuse_persistence
    __deepcopy__ = _refuse_persistence


class AnonymizedMessage:
    """RN-207 and RN-302: one message of the person after the anonymizer, with its `source_id`
    (an evidence source with origin CONVERSATION). Only the anonymized text and the id: the
    original message is not kept. Only in memory (RN-803: the full conversation messages are
    never stored), read-only, refuses pickling, `copy` and `dataclasses.asdict`; its `repr`
    shows no text (RN-804)."""

    __slots__ = ("_source_id", "_text")

    _text: AnonymizedText
    _source_id: str

    def __init__(self, *, text: AnonymizedText, source_id: str) -> None:
        if not isinstance(text, AnonymizedText):
            raise TypeError("a message keeps only an AnonymizedText (RN-204)")
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("the message's source_id must be non-blank text")
        object.__setattr__(self, "_text", text)
        object.__setattr__(self, "_source_id", source_id)

    @property
    def text(self) -> AnonymizedText:
        """RN-207: the anonymized message, the only form of it that may reach the LLM."""
        return self._text

    @property
    def source_id(self) -> str:
        """RN-302: the source the conversation evidence of this message points to."""
        return self._source_id

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise AttributeError("an anonymized message is read-only")

    def __delattr__(self, name: str) -> NoReturn:
        raise AttributeError("an anonymized message is read-only")

    def __repr__(self) -> str:
        """RN-804: the id and the size, never the text."""
        size = len(self._text.text)
        return f"AnonymizedMessage(source_id={self._source_id}, text=<{size} characters>)"

    __str__ = __repr__
    __reduce_ex__ = _refuse_persistence
    __reduce__ = _refuse_persistence
    __getstate__ = _refuse_persistence
    __copy__ = _refuse_persistence
    __deepcopy__ = _refuse_persistence


class PreparedMessage:
    """RN-207: the anonymized message, the session memory to keep from now on (the resume's name
    parts, the links with the message's new ones and the message count increased) and how many
    markers of each type went in (RN-804: types and counts may go to logs). Only in memory, like
    the memory itself (RN-803)."""

    __slots__ = ("_marker_counts", "_memory", "_message")

    _message: AnonymizedMessage
    _memory: SessionMemory
    _marker_counts: Mapping[MarkerType, int]

    def __init__(
        self,
        *,
        message: AnonymizedMessage,
        memory: SessionMemory,
        marker_counts: Mapping[MarkerType, int],
    ) -> None:
        if not isinstance(message, AnonymizedMessage):
            raise TypeError("a prepared message holds an AnonymizedMessage")
        if not isinstance(memory, SessionMemory):
            raise TypeError("a prepared message holds a SessionMemory")
        object.__setattr__(self, "_message", message)
        object.__setattr__(self, "_memory", memory)
        object.__setattr__(self, "_marker_counts", MappingProxyType(dict(marker_counts)))

    @property
    def message(self) -> AnonymizedMessage:
        """RN-207: the anonymized message and its `source_id`."""
        return self._message

    @property
    def memory(self) -> SessionMemory:
        """RN-206 and RN-207: the session memory after this message; it replaces the old one."""
        return self._memory

    @property
    def marker_counts(self) -> Mapping[MarkerType, int]:
        """RN-804: how many markers of each type went into the message."""
        return self._marker_counts

    def count(self, marker_type: MarkerType) -> int:
        """RN-204: how many markers of `marker_type` went in; 0 when none."""
        return self._marker_counts.get(marker_type, 0)

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise AttributeError("a prepared message is read-only")

    def __delattr__(self, name: str) -> NoReturn:
        raise AttributeError("a prepared message is read-only")

    def __repr__(self) -> str:
        """RN-804: ids, sizes and counts, never the text."""
        counts = {marker.value: count for marker, count in self._marker_counts.items()}
        return (
            f"PreparedMessage(message={self._message!r}, memory={self._memory!r}, "
            f"marker_counts={counts})"
        )

    __str__ = __repr__
    __reduce_ex__ = _refuse_persistence
    __reduce__ = _refuse_persistence
    __getstate__ = _refuse_persistence
    __copy__ = _refuse_persistence
    __deepcopy__ = _refuse_persistence


def anonymize_message(
    text: str, memory: SessionMemory, anonymizer: Anonymizer
) -> PreparedMessage | AnonymizationFailed:
    """RN-207, RN-205, RN-206 and RN-302: the person's message through the same anonymizer.

    The anonymizer always receives the resume's context (name parts and links) and the resume's
    accepted language, which picks the engine (RN-203; decision 6 of stage 4: a message is not
    detected again). The message gets `message_source_id(memory.message_count + 1)`.

    The returned memory keeps the resume, its `source_id` and the resume's name parts, takes the
    links from the anonymizer's result (the numbering continues, RN-206) and counts the message.
    Any `Exception` from the anonymizer, a result that is not an `AnonymizationResult` with an
    `AnonymizedText`, or a result whose links do not start with the session's (it would point
    `[LINK_n]` of earlier texts at other URLs) becomes an `AnonymizationFailed` with no text:
    there is no path that returns the original message (RN-205). The full list of result
    checks is in `_is_sound`. A memory that already produced a newer one raises
    `StaleSessionMemory` before the anonymizer runs. Nothing here logs (RN-804).
    """
    if not isinstance(memory, SessionMemory):
        raise TypeError("anonymize_message needs the session memory (RN-207)")
    if not memory._is_current():
        raise StaleSessionMemory
    result: object = None
    try:
        result = anonymizer.anonymize(text, memory.context, language=memory.resume_language)
    except Exception:
        result = None  # RN-205: the error may quote the message; nothing of it is kept
    if not _is_sound(result, text, memory.context.links):
        return AnonymizationFailed()
    new_memory = memory._next(result.context.links)
    source_id = message_source_id(new_memory.message_count)
    message = AnonymizedMessage(text=result.text, source_id=source_id)
    return PreparedMessage(message=message, memory=new_memory, marker_counts=result.marker_counts)


def _is_sound(
    result: object, text: str, session_links: tuple[str, ...]
) -> TypeGuard[AnonymizationResult]:
    """RN-205 and RN-206: whether the anonymizer's result may go on.

    It must be an `AnonymizationResult` with an `AnonymizedText` and an `AnonymizationContext`;
    its links must start with the session's (earlier `[LINK_n]` keep their URLs); each new link
    must be a URL-shaped piece of the message, as the adapter stores it (a literal slice of the
    text, with no space, `<`, `>` or quote), so no other text of the message travels in the
    memory; and the new links must be exactly the new `[LINK_n]` numbers in the output.
    """
    if not isinstance(result, AnonymizationResult):
        return False
    if not isinstance(result.text, AnonymizedText):
        return False
    if not isinstance(result.context, AnonymizationContext):
        return False
    links = result.context.links
    if links[: len(session_links)] != session_links:
        return False
    new_links = links[len(session_links) :]
    for link in new_links:
        if not isinstance(link, str) or not link or _NOT_IN_URL.search(link) or link not in text:
            return False
    added = {
        int(number)
        for number in _LINK_MARKER.findall(result.text.text)
        if int(number) > len(session_links)
    }
    return added == set(range(len(session_links) + 1, len(links) + 1))
