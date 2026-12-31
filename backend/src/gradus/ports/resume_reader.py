"""Port for reading the resume in memory (RN-201, RN-202, RN-208; task 04.1).

The reader receives the uploaded file's bytes or the pasted text, never a file path, and finds
the format by the content, not by the extension (RN-201). It returns the extracted text and the
number of pages, or refuses the resume with a `RejectionReason`. No type here shows the resume's
content in `repr` or `str` (RN-804).
"""

from dataclasses import dataclass
from typing import Protocol

from gradus.domain.resume import RejectionReason


@dataclass(frozen=True, slots=True)
class UploadedFile:
    """The bytes of an uploaded file (PDF or DOCX, RN-201), held only in memory (RN-208)."""

    content: bytes

    def __repr__(self) -> str:
        """RN-804: only the size, never the content."""
        return f"UploadedFile(<{len(self.content)} bytes>)"

    __str__ = __repr__


@dataclass(frozen=True, slots=True)
class PastedText:
    """Resume text the person pasted (RN-201)."""

    text: str

    def __repr__(self) -> str:
        """RN-804: only the size, never the content."""
        return f"PastedText(<{len(self.text)} characters>)"

    __str__ = __repr__


ResumeInput = UploadedFile | PastedText
"""What the person sends as the resume (RN-201)."""


@dataclass(frozen=True, slots=True)
class ExtractedText:
    """RN-201 and RN-202: the text read from the resume and its number of pages.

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


class ResumeRejected(Exception):
    """RN-201: the resume could not be read, for `reason` (FORMAT_NOT_ACCEPTED or
    PDF_WITHOUT_TEXT). The exception carries only the reason, never text from the resume."""

    def __init__(self, reason: RejectionReason) -> None:
        super().__init__(reason.value)
        self.reason = reason


class ResumeReader(Protocol):
    """Reads PDF with a text layer, DOCX and pasted text in memory (RN-201, RN-208)."""

    def read(self, resume_input: ResumeInput) -> ExtractedText:
        """RN-201: the extracted text, with images discarded (RN-204), and its pages (RN-202).

        Raises `ResumeRejected` with FORMAT_NOT_ACCEPTED when the content is neither PDF, DOCX
        nor text, and with PDF_WITHOUT_TEXT when a PDF has no extractable text (a protected or
        corrupted PDF included). Nothing is written to disk (RN-208).
        """
        ...
