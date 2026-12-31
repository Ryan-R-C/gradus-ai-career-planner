"""A minimal PDF with a text layer, built with the standard library only (stage 4, task 04.5).

The tests build their PDFs from synthetic text (RN-901: the personal values come from
`evaluation.synthetic.generate` or are written in the test); no binary fixture is versioned
(stage 4, technical decision 4).

Each page holds its lines in the standard Helvetica font with WinAnsiEncoding, so Portuguese
accents (cp1252) are written as single bytes and read back as the same characters. A page with no
lines has an empty content stream, like a scanned page without an image. The content streams can
be compressed with zlib (FlateDecode), as real generators do.
"""

import zlib
from collections.abc import Sequence

_FONT_SIZE = 11
_LEADING = 14
_TOP = 800
_LEFT = 50


def _pdf_string(line: str) -> bytes:
    """A PDF literal string in WinAnsiEncoding, with `\\`, `(` and `)` escaped."""
    raw = line.encode("cp1252")
    escaped = raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
    return b"(" + escaped + b")"


def _content(lines: Sequence[str]) -> bytes:
    if not lines:
        return b""
    operations = [b"BT", f"/F1 {_FONT_SIZE} Tf".encode(), f"{_LEADING} TL".encode()]
    operations.append(f"{_LEFT} {_TOP} Td".encode())
    for line in lines:
        operations.append(_pdf_string(line) + b" Tj T*")
    operations.append(b"ET")
    return b"\n".join(operations)


def _stream(data: bytes, *, compress: bool) -> bytes:
    if compress:
        data = zlib.compress(data)
        header = f"<< /Length {len(data)} /Filter /FlateDecode >>".encode()
    else:
        header = f"<< /Length {len(data)} >>".encode()
    return header + b"\nstream\n" + data + b"\nendstream"


def build_pdf(
    pages: Sequence[Sequence[str]], *, compress: bool = False, page_entry: str = ""
) -> bytes:
    """A PDF whose page `i` shows the lines of `pages[i]`, in order, one per line.

    `page_entry` is raw dictionary text added to every page dictionary, in cp1252 (for example a
    custom key whose string pypdf cannot decode, so that it warns while reading the page).
    """
    if not pages:
        raise ValueError("a PDF needs at least one page")
    font_number = 3
    first_page_number = 4
    page_numbers = [first_page_number + 2 * index for index in range(len(pages))]
    kids = " ".join(f"{number} 0 R" for number in page_numbers)
    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
        font_number: (
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        ),
    }
    for number, lines in zip(page_numbers, pages, strict=True):
        objects[number] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 {font_number} 0 R >> >> "
            f"/Contents {number + 1} 0 R {page_entry}>>"
        ).encode("cp1252")
        objects[number + 1] = _stream(_content(lines), compress=compress)

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: dict[int, int] = {}
    for number in sorted(objects):
        offsets[number] = len(output)
        output += f"{number} 0 obj\n".encode() + objects[number] + b"\nendobj\n"
    xref_offset = len(output)
    size = max(objects) + 1
    output += f"xref\n0 {size}\n".encode()
    output += b"0000000000 65535 f \n"
    for number in range(1, size):
        output += f"{offsets[number]:010d} 00000 n \n".encode()
    output += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode()
    return bytes(output)
