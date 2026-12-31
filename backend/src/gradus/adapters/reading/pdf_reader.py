"""Reading PDF with a text layer in memory with pypdf (RN-201, RN-202, RN-208; task 04.5).

The bytes are wrapped in `io.BytesIO`; nothing is written to disk (RN-208). pypdf reads in
non-strict mode, so the small defects real generators leave (a wrong `startxref`, a broken xref
table) are repaired instead of refusing the resume.

What comes out: the text of each page, as pypdf's plain extraction gives it, pages joined by a
line break, and the number of pages (RN-202; the limit itself is `check_size`, applied after the
reader). Images are never decoded (RN-204: discarded on extraction).

Refusals (stage 4, technical decision 2): a PDF pypdf cannot open, a password-protected PDF (one
that does not open with the empty user password) and a PDF whose text has no visible character
(`check_extractable_text`) are all refused with PDF_WITHOUT_TEXT, whose message asks for DOCX or
pasted text, and always without pypdf's error attached (`reject_without_text`). A PDF encrypted
only against editing opens with the empty password and is read. An AES-256 PDF needs the
`cryptography` package, which is not installed, so pypdf cannot open it and it is refused too.

Partial scanning: Q-04-5 was answered with option (b), "fewer than N characters per page", but N
is not yet a parameter of section 13; until RN-201 names it, only a PDF without any visible
character is refused here (the case every option agrees on).

Hostile PDFs: pypdf's own limits bound each stream's decompression (75 MB per filter, a total
decoding budget per stream), the content-stream parsing work, the page tree and the form XObjects
per page (`pypdf.Configuration` defaults, relied on unchanged). On top of them, two technical
ceilings bound the whole extraction (`MAX_PAGES_EXTRACTED`, `MAX_EXTRACTED_CHARACTERS`), and the
`jbig2dec` external decoder, which pypdf would run through a temporary folder, is turned off.

RN-804: pypdf logs its repairs through the standard `logging` module, and some of its messages
quote the document (strings, dictionary values). The `pypdf` logger, which every pypdf module's
logger inherits from, is set above CRITICAL on each read, so none of its records is emitted; this
module emits nothing itself. The privacy guard allows this module's `import logging` for exactly
the statement `logging.getLogger("pypdf").setLevel(...)` (tests/architecture/test_privacy.py,
`LIBRARY_LOG_SILENCERS`).
"""

import io
import logging
from typing import Final

from pypdf import PdfReader, apply_configuration

from gradus.domain.resume import RejectionReason, check_extractable_text
from gradus.ports.resume_reader import ExtractedText, ResumeRejected, reject_without_text

MAX_PAGES_EXTRACTED: Final = 100
"""Technical safety ceiling (stage 4, alongside technical decision 14; the author may revise):
text is extracted from at most the first 100 pages; the pages after them are counted, not read.
NOT an RN parameter (not in section 13 nor in `config.py`); it stays above `MAX_RESUME_PAGES`, so
a PDF read only in part is always refused by `check_size` for its pages."""

MAX_EXTRACTED_CHARACTERS: Final = 1_000_000
"""Technical safety ceiling (stage 4, alongside technical decision 14; the author may revise):
extraction stops after the page on which the text passes 1,000,000 characters. NOT an RN
parameter; it stays above `MAX_RESUME_CHARACTERS`, so a PDF read only in part is always refused by
`check_size` for its characters."""

_ABOVE_EVERY_LEVEL: Final = 100
"""A level above CRITICAL (50): a logger at this level emits nothing."""

_PAGE_SEPARATOR: Final = "\n"


def read_pdf(content: bytes) -> ExtractedText:
    """RN-201, RN-202 and RN-208: the text and the number of pages of a PDF, read in memory.

    Raises `ResumeRejected` with PDF_WITHOUT_TEXT when the PDF cannot be opened (corrupted or
    password-protected) or its text has no visible character, without pypdf's error attached.
    When a ceiling cut the extraction short, the text is returned as read and the size check
    (RN-202) refuses it; the visible-text check is then skipped, since unread pages may hold text.
    """
    logging.getLogger("pypdf").setLevel(_ABOVE_EVERY_LEVEL)
    pages, text, complete = reject_without_text(
        lambda: _extract(content), RejectionReason.PDF_WITHOUT_TEXT
    )
    if complete and check_extractable_text(text) is not None:
        raise ResumeRejected(RejectionReason.PDF_WITHOUT_TEXT)
    return ExtractedText(text=text, pages=pages)


def _extract(content: bytes) -> tuple[int, str, bool]:
    """The number of pages, the text read and whether every page was read."""
    with apply_configuration(jbig2dec_binary=None):
        pages = PdfReader(io.BytesIO(content), strict=False).pages
        count = len(pages)
        texts: list[str] = []
        characters = 0
        for index in range(min(count, MAX_PAGES_EXTRACTED)):
            page_text = pages[index].extract_text()
            texts.append(page_text)
            characters += len(page_text)
            if characters > MAX_EXTRACTED_CHARACTERS:
                return count, _PAGE_SEPARATOR.join(texts), False
        return count, _PAGE_SEPARATOR.join(texts), count <= MAX_PAGES_EXTRACTED
