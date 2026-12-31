"""Reading the resume in memory: pasted text, DOCX and, from task 04.5, PDF (RN-201, RN-208).

`DefaultResumeReader` implements the `ResumeReader` port. It receives only bytes (`UploadedFile`)
or text (`PastedText`), never a file path, and finds the format by the content's signature, not
by a file name or extension (stage 4, technical decision 1):

- `%PDF-` at the start: PDF (until task 04.5, `NotImplementedError`);
- a ZIP (`PK\\x03\\x04`) with a `word/document.xml` entry: DOCX;
- anything else: FORMAT_NOT_ACCEPTED (an image, an old `.doc`, RTF, plain text uploaded as a
  file, another kind of ZIP).

Nothing in this package writes to disk (RN-208), logs or prints (RN-804); every rejection is
raised without the library's error attached (`reject_without_text`).
"""

import io
import zipfile
from typing import Final

from gradus.adapters.reading.docx_reader import read_docx
from gradus.adapters.reading.text_reader import read_pasted_text
from gradus.domain.resume import RejectionReason
from gradus.ports.resume_reader import (
    ExtractedText,
    PastedText,
    ResumeInput,
    ResumeRejected,
    UploadedFile,
    reject_without_text,
)

__all__ = ["DefaultResumeReader"]

PDF_SIGNATURE: Final = b"%PDF-"
ZIP_SIGNATURE: Final = b"PK\x03\x04"
DOCX_MAIN_PART: Final = "word/document.xml"


class DefaultResumeReader:
    """RN-201: reads pasted text, DOCX and (from task 04.5) PDF with a text layer, in memory."""

    def read(self, resume_input: ResumeInput) -> ExtractedText:
        """RN-201, RN-202 and RN-208: the extracted text and its pages (None for DOCX and pasted
        text, Q-04-4 option (a)).

        Raises `TypeError` for anything that is not an `UploadedFile` with bytes or a
        `PastedText` with a str (a path included), `ResumeRejected` as the port describes and,
        for a PDF until task 04.5, `NotImplementedError`.
        """
        if isinstance(resume_input, PastedText):
            return read_pasted_text(resume_input.text)
        if not isinstance(resume_input, UploadedFile):
            raise TypeError("the reader takes an UploadedFile or a PastedText, never a path")
        content = resume_input.content
        if not isinstance(content, bytes):
            raise TypeError("an UploadedFile holds bytes, never a path or text")
        if content.startswith(PDF_SIGNATURE):
            return _read_pdf(content)
        if content.startswith(ZIP_SIGNATURE) and reject_without_text(
            lambda: _has_docx_main_part(content), RejectionReason.FORMAT_NOT_ACCEPTED
        ):
            return read_docx(content)
        raise ResumeRejected(RejectionReason.FORMAT_NOT_ACCEPTED)


def _has_docx_main_part(content: bytes) -> bool:
    """A ZIP is a DOCX candidate when it has the main document part; a broken ZIP raises."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        return DOCX_MAIN_PART in archive.namelist()


def _read_pdf(content: bytes) -> ExtractedText:
    """Seam for task 04.5 (`pdf_reader.py`, with pypdf), which replaces this body.

    Until then a PDF is recognized by its signature and this raises `NotImplementedError` (a
    missing piece of the code, not a refusal the person should see), with no content in the
    message. No caller reaches it before the API exists (task 08.7).
    """
    del content
    raise NotImplementedError("PDF reading is task 04.5")
