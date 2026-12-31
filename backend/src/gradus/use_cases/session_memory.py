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
"""

from typing import Final, NoReturn

from gradus.domain.models import ContentLanguage
from gradus.ports.anonymizer import AnonymizationContext, AnonymizedText

RESUME_SOURCE_ID: Final = "resume"
"""The `source_id` of the session's resume: a session has one resume (a new full analysis needs
the resume sent again, RN-208); the person's messages get their own `source_id` (task 04.14)."""

_NOT_PERSISTABLE: Final = "the session memory is not persistable (RN-803)"


def _refuse_persistence(*_: object) -> NoReturn:
    raise TypeError(_NOT_PERSISTABLE)


class SessionMemory:
    """RN-206, RN-208 and RN-803: the anonymized resume, its source and the anonymizer's context,
    held only in memory and read-only."""

    __slots__ = ("_context", "_resume_language", "_resume_source_id", "_resume_text")

    _resume_text: AnonymizedText
    _resume_source_id: str
    _context: AnonymizationContext
    _resume_language: ContentLanguage

    def __init__(
        self,
        *,
        resume_text: AnonymizedText,
        context: AnonymizationContext,
        resume_language: ContentLanguage,
        resume_source_id: str = RESUME_SOURCE_ID,
    ) -> None:
        """RN-204: the resume text must be an `AnonymizedText` (only the anonymizer builds one,
        RN-205); a plain `str` is refused with TypeError."""
        if not isinstance(resume_text, AnonymizedText):
            raise TypeError("the session memory only keeps an AnonymizedText (RN-204)")
        if not isinstance(context, AnonymizationContext):
            raise TypeError("the session memory keeps an AnonymizationContext (RN-803)")
        if not isinstance(resume_source_id, str) or not resume_source_id.strip():
            raise ValueError("the resume's source_id must be non-blank text")
        object.__setattr__(self, "_resume_text", resume_text)
        object.__setattr__(self, "_resume_source_id", resume_source_id)
        object.__setattr__(self, "_context", context)
        object.__setattr__(self, "_resume_language", ContentLanguage(resume_language))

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

    def __setattr__(self, name: str, value: object) -> NoReturn:
        raise AttributeError("the session memory is read-only")

    def __delattr__(self, name: str) -> NoReturn:
        raise AttributeError("the session memory is read-only")

    def __repr__(self) -> str:
        """RN-804: sizes and counts only, never the text, a name or a URL."""
        return (
            f"SessionMemory(resume_text=<{len(self._resume_text.text)} characters>, "
            f"resume_language={self._resume_language.value}, context={self._context!r})"
        )

    __str__ = __repr__
    __reduce_ex__ = _refuse_persistence
    __reduce__ = _refuse_persistence
    __getstate__ = _refuse_persistence
    __copy__ = _refuse_persistence
    __deepcopy__ = _refuse_persistence
