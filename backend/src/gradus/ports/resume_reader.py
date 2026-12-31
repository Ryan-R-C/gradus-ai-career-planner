"""Port for reading the resume in memory (RN-201, RN-202, RN-208; task 04.1).

The reader receives the uploaded file's bytes or the pasted text, never a file path, and finds
the format by the content, not by the extension (RN-201). It returns the extracted text and the
number of pages, or refuses the resume with a `RejectionReason`. No type here shows the resume's
content in `repr` or `str` (RN-804), and none can be pickled or copied by `copy` (RN-208): the
content stays in memory. `dataclasses.asdict` cannot be blocked cheaply; no code may use it on
these types to persist them.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, NoReturn, Protocol

from gradus.domain.resume import RejectionReason

_NOT_PERSISTABLE: Final = "not persistable (RN-208)"


def _refuse_persistence(*_: object) -> NoReturn:
    raise TypeError(_NOT_PERSISTABLE)


@dataclass(frozen=True, slots=True)
class UploadedFile:
    """The bytes of an uploaded file (PDF or DOCX, RN-201), held only in memory (RN-208)."""

    content: bytes

    def __repr__(self) -> str:
        """RN-804: only the size, never the content."""
        return f"UploadedFile(<{len(self.content)} bytes>)"

    __str__ = __repr__
    __reduce_ex__ = _refuse_persistence
    __getstate__ = _refuse_persistence


@dataclass(frozen=True, slots=True)
class PastedText:
    """Resume text the person pasted (RN-201), held only in memory (RN-208)."""

    text: str

    def __repr__(self) -> str:
        """RN-804: only the size, never the content."""
        return f"PastedText(<{len(self.text)} characters>)"

    __str__ = __repr__
    __reduce_ex__ = _refuse_persistence
    __getstate__ = _refuse_persistence


ResumeInput = UploadedFile | PastedText
"""What the person sends as the resume (RN-201)."""


@dataclass(frozen=True, slots=True)
class ExtractedText:
    """RN-201 and RN-202: the text read from the resume and its number of pages, held only in
    memory (RN-208).

    `pages` is None when the format has no pages (pasted text; DOCX by Q-04-4: the page limit
    applies only to PDF).
    """

    text: str
    pages: int | None

    def __post_init__(self) -> None:
        if self.pages is not None and (isinstance(self.pages, bool) or self.pages < 0):
            raise ValueError("pages must be a non-negative integer or None")

    def __repr__(self) -> str:
        """RN-804: the number of characters and pages, never the text."""
        return f"ExtractedText(<{len(self.text)} characters>, pages={self.pages})"

    __str__ = __repr__
    __reduce_ex__ = _refuse_persistence
    __getstate__ = _refuse_persistence


READER_REJECTIONS: Final = frozenset(
    {RejectionReason.FORMAT_NOT_ACCEPTED, RejectionReason.PDF_WITHOUT_TEXT}
)
"""RN-201: the only reasons the reader itself refuses a resume; size and language come later."""


class ResumeRejected(Exception):
    """RN-201: the resume could not be read, for `reason` (FORMAT_NOT_ACCEPTED or
    PDF_WITHOUT_TEXT). The exception carries only the reason, never text from the resume.

    A library error (pypdf, python-docx) can quote the document's text, and `raise ... from None`
    still keeps it in `__context__`. An adapter therefore never raises this inside an `except`
    block: it uses `reject_without_text`, or records the failure in the `except` and raises after
    the block, so that `__context__` and `__cause__` are None.
    """

    def __init__(self, reason: RejectionReason) -> None:
        if reason not in READER_REJECTIONS:
            raise ValueError("the reader only rejects for FORMAT_NOT_ACCEPTED or PDF_WITHOUT_TEXT")
        super().__init__(reason.value)
        self.reason = reason


def reject_without_text[T](step: Callable[[], T], reason: RejectionReason) -> T:
    """RN-201 and RN-804: runs `step`; if it raises, raises `ResumeRejected` without the original
    error attached (`__context__` and `__cause__` None).

    A `ResumeRejected` raised by `step` keeps its own reason; any other `Exception` becomes
    `reason`. Call it outside any `except` block of your own.
    """
    failed_with: RejectionReason | None = None
    try:
        return step()
    except ResumeRejected as rejected:
        failed_with = rejected.reason
    except Exception:
        failed_with = reason
    raise ResumeRejected(failed_with)


class ResumeReader(Protocol):
    """Reads PDF with a text layer, DOCX and pasted text in memory (RN-201, RN-208)."""

    def read(self, resume_input: ResumeInput) -> ExtractedText:
        """RN-201: the extracted text, with images discarded (RN-204), and its pages (RN-202).

        Raises `ResumeRejected` with FORMAT_NOT_ACCEPTED when the content is neither PDF, DOCX
        nor text, and with PDF_WITHOUT_TEXT when a PDF has no extractable text (a protected or
        corrupted PDF included), always without the library's error attached. Nothing is written
        to disk (RN-208).
        """
        ...
