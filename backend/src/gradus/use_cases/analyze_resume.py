"""Analyzing the resume (RN-201 to RN-206, RN-208; task 04.13: `prepare_resume`).

`prepare_resume` takes what the person sent (the bytes of a PDF or DOCX, or pasted text) to the
session memory, in this order:

1. read in memory with the `ResumeReader` (RN-201, RN-208); the reader refuses a content that is
   neither PDF, DOCX nor text, and a PDF without text;
2. size (RN-202): `MAX_RESUME_PAGES` and `MAX_RESUME_CHARACTERS` (`check_size`);
3. extractable text (RN-201, partial): a PDF text with no visible character is refused with
   PDF_WITHOUT_TEXT (`check_extractable_text`). Only a PDF has pages (Q-04-4 (a)), so `pages`
   tells it apart. The PDF reader already decides a completely read PDF; the re-check here only
   matters for one the reader cut short at its ceilings, whose unread part may be visible, so it
   runs after the size check, which refuses such a PDF first (RN-201 and RN-202 fix no order);
4. language (RN-203): detected by the code in the extracted text, before anonymization; pt or en
   with a confidence of at least `MIN_LANGUAGE_CONFIDENCE` go on (`decide_language`);
5. anonymization (RN-204 to RN-206) with an empty context: a resume opens the session.

The result is a `PreparedResume` (the `SessionMemory` and the marker counts), a `Rejection`
(only the reason) or an `AnonymizationFailed` (only the error code, RN-205). Neither the upload nor
the extracted text is kept in any of them (RN-208); the `n → url` map of the links exists only in
the memory's context (RN-206). Nothing here logs or prints (RN-804).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Final, NoReturn

from gradus.domain.resume import (
    MarkerType,
    RejectionReason,
    check_extractable_text,
    check_size,
    decide_language,
)
from gradus.ports.anonymizer import AnonymizationContext, AnonymizationResult, Anonymizer
from gradus.ports.language_detector import LanguageDetector
from gradus.ports.resume_reader import ResumeInput, ResumeReader, ResumeRejected
from gradus.use_cases.session_memory import SessionMemory

ANONYMIZATION_FAILED: Final = "ANONYMIZATION_FAILED"
"""RN-205: the code of the error the person gets when the anonymizer fails."""


def _refuse_persistence(*_: object) -> NoReturn:
    raise TypeError("a prepared resume is not persistable (RN-803)")


@dataclass(frozen=True, slots=True, kw_only=True)
class ResumePorts:
    """The ports `prepare_resume` uses (RN-201, RN-203, RN-204)."""

    reader: ResumeReader
    language_detector: LanguageDetector
    anonymizer: Anonymizer


@dataclass(frozen=True, slots=True)
class Rejection:
    """RN-201 to RN-203: the resume was refused for `reason`, before the anonymizer; each reason
    has its own message in the interface (stage 9)."""

    reason: RejectionReason


@dataclass(frozen=True, slots=True)
class AnonymizationFailed:
    """RN-205: the anonymizer failed, so nothing goes on to the LLM. Only the error code: no text
    of the resume and no detail of the failure, which could quote it."""

    code: str = field(default=ANONYMIZATION_FAILED, init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class PreparedResume:
    """RN-204 and RN-208: the session memory (anonymized resume, its `source_id`, the
    anonymizer's context and the accepted language) and how many markers of each type went in
    (RN-804: types and counts may go to logs). Only in memory, like the memory itself (RN-803).
    """

    memory: SessionMemory
    marker_counts: Mapping[MarkerType, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.memory, SessionMemory):
            raise TypeError("a prepared resume holds a SessionMemory")
        object.__setattr__(self, "marker_counts", MappingProxyType(dict(self.marker_counts)))

    def count(self, marker_type: MarkerType) -> int:
        """RN-204: how many markers of `marker_type` went in; 0 when none."""
        return self.marker_counts.get(marker_type, 0)

    def __repr__(self) -> str:
        """RN-804: the memory's sizes and the counts, never the text."""
        counts = {marker.value: count for marker, count in self.marker_counts.items()}
        return f"PreparedResume(memory={self.memory!r}, marker_counts={counts})"

    __str__ = __repr__
    __reduce_ex__ = _refuse_persistence
    __getstate__ = _refuse_persistence


def prepare_resume(
    resume_input: ResumeInput,
    ports: ResumePorts,
    *,
    max_resume_pages: int,
    max_resume_characters: int,
    min_language_confidence: float,
) -> PreparedResume | Rejection | AnonymizationFailed:
    """RN-201 to RN-206 and RN-208: read → size → extractable text → language → anonymize.

    The limits are the section 13 parameters of the same names (`config.Parameters`), passed by
    whoever composes the application. A refusal stops before the anonymizer. Any `Exception`
    from the anonymizer, or a result that is not an `AnonymizationResult`, becomes an
    `AnonymizationFailed` with no text: there is no path that returns the original text (RN-205).
    Errors of the reader other than `ResumeRejected`, and of the detector, are programming or
    infrastructure errors and propagate; neither port's errors carry resume text by contract,
    but their frames hold it in local variables, so error reporting must never capture frame
    locals (RN-804; task 08.7).
    """
    rejected_by_reader: RejectionReason | None = None
    try:
        extracted = ports.reader.read(resume_input)
    except ResumeRejected as rejected:
        rejected_by_reader = rejected.reason
    if rejected_by_reader is not None:
        return Rejection(rejected_by_reader)

    text = extracted.text
    reason = check_size(
        extracted.pages,
        len(text),
        max_pages=max_resume_pages,
        max_characters=max_resume_characters,
    )
    if reason is not None:
        return Rejection(reason)

    if extracted.pages is not None:
        # A PDF (the only format with pages, Q-04-4 (a)): RN-201's text-less PDF.
        reason = check_extractable_text(text)
        if reason is not None:
            return Rejection(reason)
    # Rule question #117: RN-201 has no reason for an empty DOCX or a blank pasted text, so no
    # check runs here for them (PDF_WITHOUT_TEXT would ask for the DOCX or text just sent). Until
    # the answer, such a text goes on to the language check; with the lingua detector a text
    # without letters detects no language and ends as LANGUAGE_UNCERTAIN. That outcome is not a
    # decision of this task: the answer to #117 replaces it.

    language = decide_language(
        ports.language_detector.detect(text), min_confidence=min_language_confidence
    )
    if isinstance(language, RejectionReason):
        return Rejection(language)

    result: object = None
    try:
        result = ports.anonymizer.anonymize(text, AnonymizationContext(), language=language)
    except Exception:
        result = None  # RN-205: the error may quote the text; nothing of it is kept
    if not isinstance(result, AnonymizationResult):
        return AnonymizationFailed()
    memory = SessionMemory(
        resume_text=result.text, context=result.context, resume_language=language
    )
    return PreparedResume(memory=memory, marker_counts=result.marker_counts)
