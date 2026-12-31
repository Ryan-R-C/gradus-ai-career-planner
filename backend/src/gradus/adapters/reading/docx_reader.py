"""Reading DOCX in memory with python-docx (RN-201, RN-204, RN-208; task 04.4).

The bytes are wrapped in `io.BytesIO`; nothing is written to disk (RN-208) and nothing is logged
(RN-804). python-docx parses the XML with `resolve_entities=False`, so the document cannot pull in
external entities.

What is read, in this order (stage 4, technical decision 3): the headers of each section, the
body, then the footers of each section. In the body and in headers and footers, paragraphs and
tables come in document order, block-level content controls (`w:sdt`) are opened, and a table
row becomes its cells joined by a tab (a nested table gives its own lines inside the cell). A
paragraph's text comes from its runs, including those inside hyperlinks, inline content controls,
fields and tracked insertions; deleted and moved-from text is left out.

What is left out: images and every other drawing (RN-204: discarded on extraction); text boxes,
footnotes and endnotes (technical decision 3 and the stage's risks: lost content, not privacy);
comments, on purpose (they are reviewers' notes, not the resume, and may name third parties).
Empty paragraphs are skipped. The number of pages is None (Q-04-4, option (a)).

Before python-docx parses anything, the ZIP's declared expansion is checked against two technical
ceilings (stage 4, technical decision 14), so that a small upload cannot expand into a huge
document in memory.
"""

import io
import zipfile
from collections.abc import Iterator
from typing import Final

from docx import Document
from docx.oxml.ns import qn
from docx.oxml.xmlchemy import BaseOxmlElement

from gradus.domain.resume import RejectionReason
from gradus.ports.resume_reader import ExtractedText, ResumeRejected, reject_without_text

MAX_UNCOMPRESSED_BYTES: Final = 50 * 1024 * 1024
"""Technical safety ceiling (stage 4, technical decision 14; the author may revise): a DOCX whose
members declare more than 50 MiB uncompressed in total is refused before parsing. NOT an RN
parameter: it is not in section 13 nor in `config.py`."""

MAX_ZIP_MEMBERS: Final = 10_000
"""Technical safety ceiling (stage 4, technical decision 14; the author may revise): a DOCX with
more than 10,000 ZIP members is refused before parsing. NOT an RN parameter."""

_P = qn("w:p")
_TBL = qn("w:tbl")
_TR = qn("w:tr")
_TC = qn("w:tc")
_SDT = qn("w:sdt")
_SDT_CONTENT = qn("w:sdtContent")
_R = qn("w:r")
_T = qn("w:t")
_TEXT_BOX = qn("w:txbxContent")
_MOVED_FROM = qn("w:moveFrom")
_LEFT_OUT_ANCESTORS = frozenset({_TEXT_BOX, _MOVED_FROM})
_RUN_CHARACTERS = {
    qn("w:tab"): "\t",
    qn("w:ptab"): "\t",
    qn("w:br"): "\n",
    qn("w:cr"): "\n",
    qn("w:noBreakHyphen"): "-",
}


def read_docx(content: bytes) -> ExtractedText:
    """RN-201 and RN-208: the text of a DOCX read from its bytes, in memory.

    A file python-docx cannot open (a broken ZIP, invalid XML, a macro-enabled or template
    package) is refused with FORMAT_NOT_ACCEPTED, without the library's error attached (RN-804),
    and so is a ZIP above `MAX_UNCOMPRESSED_BYTES` or `MAX_ZIP_MEMBERS`, before it is parsed.
    Which reason a DOCX without text gets is rule question #117, left to task 04.13.
    """
    text = reject_without_text(lambda: _extract(content), RejectionReason.FORMAT_NOT_ACCEPTED)
    return ExtractedText(text=text, pages=None)


def _check_expansion(content: bytes) -> None:
    """Refuses, from the ZIP's central directory alone, a package that would expand too much."""
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        members = archive.infolist()
    if len(members) > MAX_ZIP_MEMBERS:
        raise ResumeRejected(RejectionReason.FORMAT_NOT_ACCEPTED)
    if sum(member.file_size for member in members) > MAX_UNCOMPRESSED_BYTES:
        raise ResumeRejected(RejectionReason.FORMAT_NOT_ACCEPTED)


def _extract(content: bytes) -> str:
    _check_expansion(content)
    document = Document(io.BytesIO(content))
    sections = list(document.sections)
    headers = [
        header
        for section in sections
        for header in (section.header, section.first_page_header, section.even_page_header)
    ]
    footers = [
        footer
        for section in sections
        for footer in (section.footer, section.first_page_footer, section.even_page_footer)
    ]
    roots: list[BaseOxmlElement] = []
    seen: set[int] = set()
    for header in headers:
        if not header.is_linked_to_previous and id(header.part) not in seen:
            seen.add(id(header.part))
            roots.append(header.part.element)
    roots.append(document.element.body)
    for footer in footers:
        if not footer.is_linked_to_previous and id(footer.part) not in seen:
            seen.add(id(footer.part))
            roots.append(footer.part.element)
    return "\n".join(line for root in roots for line in _block_lines(root))


def _block_lines(container: BaseOxmlElement) -> Iterator[str]:
    """The lines of the paragraphs and tables directly in `container`, in document order."""
    for child in container:
        if child.tag == _P:
            text = _paragraph_text(child)
            if text:
                yield text
        elif child.tag == _TBL:
            yield from _table_lines(child)
        elif child.tag == _SDT:
            for sdt_content in child.iterchildren(_SDT_CONTENT):
                yield from _block_lines(sdt_content)


def _table_lines(table: BaseOxmlElement) -> Iterator[str]:
    """One line per row, its cells joined by a tab; a horizontally merged cell is one `w:tc`, so
    its text appears once."""
    for row in table.iterchildren(_TR):
        cells = ["\n".join(_block_lines(cell)) for cell in row.iterchildren(_TC)]
        line = "\t".join(cells)
        if line.strip():
            yield line


def _paragraph_text(paragraph: BaseOxmlElement) -> str:
    """The text of the runs of a paragraph, outside text boxes and moved-from text."""
    parts: list[str] = []
    for run in paragraph.iter(_R):
        if _left_out(run, paragraph):
            continue
        for item in run:
            if item.tag == _T:
                parts.append(item.text or "")
            else:
                parts.append(_RUN_CHARACTERS.get(item.tag, ""))
    return "".join(parts)


def _left_out(run: BaseOxmlElement, paragraph: BaseOxmlElement) -> bool:
    """A run inside a text box or moved-from text (deleted text at its old place)."""
    for ancestor in run.iterancestors():
        if ancestor is paragraph:
            return False
        if ancestor.tag in _LEFT_OUT_ANCESTORS:
            return True
    return False
