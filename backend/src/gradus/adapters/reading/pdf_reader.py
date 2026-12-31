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
only against editing opens with the empty password and is read, when it uses RC4. Every AES
variant (AES-128 and AES-256) needs the `cryptography` package, which is not installed: pypdf's
fallback raises `DependencyError`, so an AES-encrypted PDF is refused too, even without a user
password.

RN-201 (partial): Q-04-5 was answered with option (b), "fewer than N characters per page", but N
is not yet a parameter of section 13 (rule question #129); until RN-201 names it, only a PDF
without any visible character is refused here (the case every option agrees on).

Hostile PDFs (stage 4, technical decision 14): pypdf's own limits bound the total decoding work
per stream, the content-stream parsing work and the page tree (`pypdf.Configuration` defaults,
relied on unchanged). The output of each stream filter and the form XObjects drawn per page are
lowered (`PYPDF_LIMITS`), the whole extraction is bounded by `MAX_PAGES_EXTRACTED` and by
`MAX_EXTRACTED_CHARACTERS` (counted while pypdf extracts, inside a page), and the `jbig2dec`
external decoder, which pypdf would run through a temporary folder, is turned off.

RN-804: pypdf logs its repairs through the standard `logging` module, and some of its messages
quote the document (strings, dictionary values, XObject names). The `pypdf` logger, which every
pypdf module's logger inherits from, is set above CRITICAL at import and again on each read, so
none of its records is emitted; this module emits nothing itself. The privacy guard allows this
module's `import logging` only for the statement `logging.getLogger("pypdf").setLevel(<level>)`
with a level above CRITICAL (tests/architecture/test_privacy.py, `LIBRARY_LOG_SILENCERS`).
"""

import io
import logging
from typing import Final

from pypdf import PdfReader, apply_configuration, get_configuration

from gradus.domain.resume import RejectionReason, check_extractable_text
from gradus.ports.resume_reader import ExtractedText, ResumeRejected, reject_without_text

MAX_PAGES_EXTRACTED: Final = 100
"""Technical safety ceiling (stage 4, technical decision 14; the author may revise):
text is extracted from at most the first 100 pages; the pages after them are counted, not read.
NOT an RN parameter (not in section 13 nor in `config.py`); it stays above `MAX_RESUME_PAGES`, so
a PDF read only in part is always refused by `check_size` for its pages."""

MAX_EXTRACTED_CHARACTERS: Final = 1_000_000
"""Technical safety ceiling (stage 4, technical decision 14; the author may revise):
extraction stops after the page on which the text passes 1,000,000 characters. NOT an RN
parameter; it stays above `MAX_RESUME_CHARACTERS`, so a PDF read only in part is always refused by
`check_size` for its characters."""

MAX_DECODED_STREAM_BYTES: Final = 10 * MAX_EXTRACTED_CHARACTERS
"""Technical safety ceiling (stage 4, technical decision 14; the author may revise): pypdf decodes
at most 10,000,000 bytes per stream filter (Flate, LZW, run-length, ASCII85, Brotli, JBIG2 and
array-based streams), instead of its 75 MB default. Ten times the character ceiling leaves room
for the operators around the text; it stays well above `MAX_RESUME_CHARACTERS`. NOT an RN
parameter."""

MAX_FORM_INVOCATIONS_PER_PAGE: Final = 500
"""Technical safety ceiling (stage 4, technical decision 14; the author may revise): pypdf draws at
most 500 form XObjects per page while extracting text (its default is 5,000); further form
content is skipped. NOT an RN parameter."""

DECODED_OUTPUT_FIELDS: Final = (
    "array_based_stream_maximum_output_length",
    "ascii85_maximum_output_length",
    "brotli_maximum_output_length",
    "jbig2_maximum_output_length",
    "lzw_maximum_output_length",
    "run_length_maximum_output_length",
    "zlib_maximum_output_length",
)
"""The `pypdf.Configuration` fields (pypdf 7.4.2) that bound the output of each stream filter."""

PYPDF_LIMITS: Final = {
    **dict.fromkeys(DECODED_OUTPUT_FIELDS, MAX_DECODED_STREAM_BYTES),
    "xform_maximum_invocations_per_extraction": MAX_FORM_INVOCATIONS_PER_PAGE,
}
"""The pypdf limits lowered for every read; the others keep pypdf's defaults."""

_ABOVE_EVERY_LEVEL: Final = 100
"""A level above CRITICAL (50): a logger at this level emits nothing."""

_PAGE_SEPARATOR: Final = "\n"

logging.getLogger("pypdf").setLevel(_ABOVE_EVERY_LEVEL)


def read_pdf(content: bytes) -> ExtractedText:
    """RN-201 (partial), RN-202 and RN-208: the text and the number of pages of a PDF, read in
    memory.

    Raises `ResumeRejected` with PDF_WITHOUT_TEXT when the PDF cannot be opened (corrupted or
    password-protected) or its text has no visible character, without pypdf's error attached.
    RN-201 is partial: the per-page threshold for a partially scanned PDF (Q-04-5, option (b))
    waits for its N in section 13 (rule question #129).
    When a ceiling cut the extraction short, the text is returned as read (always more than the
    character ceiling, or with more pages than the page ceiling) and the size check (RN-202)
    refuses it; the visible-text check is then skipped, since unread text may be visible.
    """
    logging.getLogger("pypdf").setLevel(_ABOVE_EVERY_LEVEL)
    pages, text, complete = reject_without_text(
        lambda: _extract(content), RejectionReason.PDF_WITHOUT_TEXT
    )
    if complete and check_extractable_text(text) is not None:
        raise ResumeRejected(RejectionReason.PDF_WITHOUT_TEXT)
    return ExtractedText(text=text, pages=pages)


class _BudgetExceeded(Exception):
    """Raised by `_CharacterBudget` to stop pypdf in the middle of a page."""


class _CharacterBudget:
    """A `visitor_text` for pypdf: it counts the characters extracted so far, across pages, and
    keeps the current page's pieces. Once the total passes `MAX_EXTRACTED_CHARACTERS` it raises
    `_BudgetExceeded` on that call and on every later one: pypdf swallows errors raised inside a
    form XObject, so the next call outside the form stops the page."""

    def __init__(self) -> None:
        self.spent = 0
        self.exceeded = False
        self.pieces: list[str] = []

    def __call__(self, text: str, *_: object) -> None:
        if not self.exceeded:
            self.pieces.append(text)
            self.spent += len(text)
            self.exceeded = self.spent > MAX_EXTRACTED_CHARACTERS
        if self.exceeded:
            raise _BudgetExceeded


def _extract(content: bytes) -> tuple[int, str, bool]:
    """The number of pages, the text read and whether every page was read."""
    limits = get_configuration().with_overwrites(jbig2dec_binary=None, **PYPDF_LIMITS)
    with apply_configuration(limits):
        pages = PdfReader(io.BytesIO(content), strict=False).pages
        count = len(pages)
        texts: list[str] = []
        budget = _CharacterBudget()
        for index in range(min(count, MAX_PAGES_EXTRACTED)):
            budget.pieces = []
            stopped = False
            try:
                page_text = pages[index].extract_text(visitor_text=budget)
            except _BudgetExceeded:
                stopped = True
            if stopped:
                texts.append("".join(budget.pieces))
            else:
                texts.append(page_text)
            if budget.exceeded:
                return count, _PAGE_SEPARATOR.join(texts), False
        return count, _PAGE_SEPARATOR.join(texts), count <= MAX_PAGES_EXTRACTED
