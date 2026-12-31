"""Reading pasted text and DOCX in memory (RN-201, RN-202, RN-204, RN-208, RN-804; task 04.4).

The DOCX files are built here with python-docx and the PNG image by hand, from synthetic data
(RN-901: the personal values come from `evaluation.synthetic.generate`); no binary fixture is
versioned (stage 4, technical decision 4). Which reason an empty DOCX or empty pasted text gets is
rule question #117 and is left to task 04.13, so no test here decides it.
"""

import builtins
import io
import os
import struct
import tempfile
import zipfile
import zlib
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import docx
import pytest
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches
from evaluation.synthetic import generate

from gradus.adapters.reading import DefaultResumeReader, docx_reader
from gradus.adapters.reading.docx_reader import read_docx
from gradus.adapters.reading.text_reader import read_pasted_text
from gradus.domain.resume import RejectionReason
from gradus.ports.resume_reader import (
    ExtractedText,
    PastedText,
    ResumeReader,
    ResumeRejected,
    UploadedFile,
)

PERSON = generate(7, "pt")

HEADER = f"{PERSON.full_name} · {PERSON.email}"
SUMMARY = "Desenvolvedora back-end com experiência em Python e integração de serviços."
TABLE_ROWS = (
    ("Empresa Fictícia Ltda.", "Desenvolvedora Sênior", "2021–2025"),
    ("Instituto Exemplo", "Estagiária", "2018–2020"),
)
CLOSING = "Formação: Bacharelado em Ciência da Computação, Universidade Exemplo."
FOOTER = f"Telefone {PERSON.value('phone')} · {PERSON.personal_url}"


def _minimal_png() -> bytes:
    """A valid 1x1 RGB PNG, built from its chunks (no binary fixture)."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"\x00\xff\x00\x00")
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")
    )


def _save(document: object) -> bytes:
    stream = io.BytesIO()
    document.save(stream)  # type: ignore[attr-defined]
    return stream.getvalue()


def _synthetic_docx(*, with_image: bool = False) -> bytes:
    """A resume with header, body paragraph, table, closing paragraph and footer."""
    document = docx.Document()
    section = document.sections[0]
    section.header.paragraphs[0].text = HEADER
    section.footer.paragraphs[0].text = FOOTER
    document.add_paragraph(SUMMARY)
    if with_image:
        document.add_picture(io.BytesIO(_minimal_png()), width=Inches(1))
    table = document.add_table(rows=len(TABLE_ROWS), cols=3)
    for row, values in zip(table.rows, TABLE_ROWS, strict=True):
        for cell, value in zip(row.cells, values, strict=True):
            cell.text = value
    document.add_paragraph(CLOSING)
    return _save(document)


def _lines(extracted: ExtractedText) -> list[str]:
    return [line for line in extracted.text.split("\n") if line.strip()]


# ---------------------------------------------------------------- pasted text


def test_rn201_pasted_text_accepted() -> None:
    text = f"{HEADER}\n{SUMMARY}\nAção, coração e índice: acentos preservados."
    extracted = DefaultResumeReader().read(PastedText(text=text))
    assert extracted.text == text
    assert extracted.pages is None  # Q-04-4 (a): pasted text has no pages


def test_rn201_pasted_text_reader_keeps_the_text() -> None:
    assert read_pasted_text(SUMMARY) == ExtractedText(text=SUMMARY, pages=None)


# ---------------------------------------------------------------- DOCX


def test_rn201_docx_read_in_memory() -> None:
    """Header, body paragraphs, table rows and footer, in document order; pages None (Q-04-4)."""
    extracted = DefaultResumeReader().read(UploadedFile(content=_synthetic_docx()))
    assert extracted.pages is None
    assert _lines(extracted) == [
        HEADER,
        SUMMARY,
        *("\t".join(row) for row in TABLE_ROWS),
        CLOSING,
        FOOTER,
    ]


def test_rn201_docx_keeps_accents_and_personal_data_for_the_anonymizer() -> None:
    """The reader extracts everything; replacing the personal data is the anonymizer's job."""
    text = DefaultResumeReader().read(UploadedFile(content=_synthetic_docx())).text
    for planted in (PERSON.full_name, PERSON.email, PERSON.value("phone"), "Sênior", "Fictícia"):
        assert planted in text


def test_rn201_docx_nested_table_and_merged_cells_read_once() -> None:
    document = docx.Document()
    table = document.add_table(rows=1, cols=2)
    merged = table.cell(0, 0).merge(table.cell(0, 1))
    merged.text = "Competências"
    outer = document.add_table(rows=1, cols=1)
    outer.cell(0, 0).paragraphs[0].text = "Projetos"
    inner = outer.cell(0, 0).add_table(rows=1, cols=2)
    inner.cell(0, 0).text = "API de pagamentos"
    inner.cell(0, 1).text = "2024"
    extracted = read_docx(_save(document))
    assert _lines(extracted) == ["Competências", "Projetos", "API de pagamentos\t2024"]


def test_rn201_docx_first_page_header_is_read() -> None:
    document = docx.Document()
    section = document.sections[0]
    section.different_first_page_header_footer = True
    section.first_page_header.paragraphs[0].text = "Cabeçalho da primeira página"
    section.header.paragraphs[0].text = "Cabeçalho das demais páginas"
    document.add_paragraph(SUMMARY)
    lines = _lines(read_docx(_save(document)))
    assert lines == ["Cabeçalho das demais páginas", "Cabeçalho da primeira página", SUMMARY]


def test_rn201_docx_content_controls_and_tracked_changes() -> None:
    """Block and inline content controls are read; inserted text stays; deleted and moved-from
    text and text boxes are left out (text boxes: technical decision 3)."""
    document = docx.Document()
    body = document.element.body
    body.insert(
        0,
        parse_xml(
            f"<w:sdt {nsdecls('w')}><w:sdtContent>"
            "<w:p><w:r><w:t>Resumo em controle de conteúdo</w:t></w:r></w:p>"
            "</w:sdtContent></w:sdt>"
        ),
    )
    body.insert(
        1,
        parse_xml(
            f"<w:p {nsdecls('w')}>"
            "<w:r><w:t xml:space='preserve'>Cargo: </w:t></w:r>"
            "<w:sdt><w:sdtContent><w:r><w:t>Analista</w:t></w:r></w:sdtContent></w:sdt>"
            "<w:ins w:id='1' w:author='x'>"
            "<w:r><w:t xml:space='preserve'> Sênior</w:t></w:r></w:ins>"
            "<w:del w:id='2' w:author='x'><w:r><w:delText> Júnior</w:delText></w:r></w:del>"
            "<w:moveFrom w:id='3' w:author='x'><w:r><w:t> Movido daqui</w:t></w:r></w:moveFrom>"
            "<w:r><w:tab/><w:t>2024</w:t></w:r>"
            "<w:r><w:pict><w:txbxContent><w:p><w:r><w:t>Caixa de texto</w:t></w:r></w:p>"
            "</w:txbxContent></w:pict></w:r>"
            "</w:p>"
        ),
    )
    assert _lines(read_docx(_save(document))) == [
        "Resumo em controle de conteúdo",
        "Cargo: Analista Sênior\t2024",
    ]


def test_rn204_docx_discards_images() -> None:
    """RN-204: the image is discarded on extraction; only the text stays."""
    with_image = _synthetic_docx(with_image=True)
    assert "word/media/" in " ".join(zipfile.ZipFile(io.BytesIO(with_image)).namelist())
    extracted = DefaultResumeReader().read(UploadedFile(content=with_image))
    assert extracted == DefaultResumeReader().read(UploadedFile(content=_synthetic_docx()))
    assert "PNG" not in extracted.text
    assert "Picture" not in extracted.text


# ---------------------------------------------------------------- format by content


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"plain text uploaded as a file",
        SUMMARY.encode(),
        _minimal_png(),
        b"{\\rtf1\\ansi resume}",
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1 old .doc file",
    ],
    ids=["empty", "ascii", "utf8", "png", "rtf", "ole-doc"],
)
def test_rn201_format_not_accepted_rejects(content: bytes) -> None:
    """Bytes that are neither PDF nor DOCX are refused, whatever the file was called."""
    with pytest.raises(ResumeRejected) as raised:
        DefaultResumeReader().read(UploadedFile(content=content))
    assert raised.value.reason is RejectionReason.FORMAT_NOT_ACCEPTED


def _zip(entries: dict[str, bytes]) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return stream.getvalue()


@pytest.mark.parametrize(
    "content",
    [
        _zip({"notes.txt": SUMMARY.encode()}),
        b"PK\x03\x04" + b"\x00" * 64,
        _zip({"word/document.xml": b"<not-xml", "[Content_Types].xml": b"<broken"}),
        _synthetic_docx()[:200],
    ],
    ids=["zip-without-word-document", "broken-zip", "broken-xml", "truncated-docx"],
)
def test_rn201_malformed_docx_rejects_without_the_library_error(content: bytes) -> None:
    """A ZIP that is not a readable DOCX is refused, with no library error attached (RN-804)."""
    with pytest.raises(ResumeRejected) as raised:
        DefaultResumeReader().read(UploadedFile(content=content))
    assert raised.value.reason is RejectionReason.FORMAT_NOT_ACCEPTED
    assert raised.value.__context__ is None
    assert raised.value.__cause__ is None


def test_rn201_docx_identified_by_content_not_by_name() -> None:
    """There is no file name at all: the same bytes are a DOCX whatever they were called."""
    assert DefaultResumeReader().read(UploadedFile(content=_synthetic_docx())).text


def test_pdf_signature_routed_to_the_seam_of_task_04_5() -> None:
    """Placeholder until task 04.5: a PDF is recognized by its signature and routed to the PDF
    seam, which is not implemented yet. Task 04.5 replaces this test with real PDF reading."""
    content = b"%PDF-1.7\n%synthetic\n"
    with pytest.raises(NotImplementedError) as raised:
        DefaultResumeReader().read(UploadedFile(content=content))
    assert "04.5" in str(raised.value)
    assert "synthetic" not in str(raised.value)


def _docx_parser_forbidden(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(docx_reader, "Document", _forbidden("python-docx Document"))


def test_rn208_zip_expanding_beyond_ceiling_rejected_without_parsing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A DOCX candidate that would expand beyond the technical ceiling is refused before
    python-docx parses it, with no error attached."""
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
        archive.writestr("word/document.xml", b"<w:document/>")
        with archive.open("word/media/filler.bin", "w") as member:
            chunk = b"\x00" * (1 << 20)
            for _ in range(docx_reader.MAX_UNCOMPRESSED_BYTES // len(chunk)):
                member.write(chunk)
            member.write(b"\x00")
    content = stream.getvalue()
    assert len(content) < docx_reader.MAX_UNCOMPRESSED_BYTES // 100
    _docx_parser_forbidden(monkeypatch)
    with pytest.raises(ResumeRejected) as raised:
        DefaultResumeReader().read(UploadedFile(content=content))
    assert raised.value.reason is RejectionReason.FORMAT_NOT_ACCEPTED
    assert raised.value.__context__ is None
    assert raised.value.__cause__ is None


def test_rn208_zip_with_too_many_members_rejected_without_parsing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("word/document.xml", b"<w:document/>")
        for number in range(docx_reader.MAX_ZIP_MEMBERS):
            archive.writestr(f"customXml/item{number}.xml", b"")
    _docx_parser_forbidden(monkeypatch)
    with pytest.raises(ResumeRejected) as raised:
        DefaultResumeReader().read(UploadedFile(content=stream.getvalue()))
    assert raised.value.reason is RejectionReason.FORMAT_NOT_ACCEPTED
    assert raised.value.__context__ is None


def test_rn208_docx_below_the_ceilings_is_still_read() -> None:
    """The ceilings only refuse what exceeds them: a normal resume is far below both."""
    content = _synthetic_docx(with_image=True)
    archive = zipfile.ZipFile(io.BytesIO(content))
    assert len(archive.infolist()) <= docx_reader.MAX_ZIP_MEMBERS
    assert sum(i.file_size for i in archive.infolist()) <= docx_reader.MAX_UNCOMPRESSED_BYTES
    assert DefaultResumeReader().read(UploadedFile(content=content)).text


@pytest.mark.parametrize(
    "resume_input",
    [
        "a path/or text passed as a bare str",
        Path("resume.docx"),
        b"bare bytes",
        UploadedFile(content="text where bytes belong"),  # type: ignore[arg-type]
        UploadedFile(content=Path("resume.docx")),  # type: ignore[arg-type]
        PastedText(text=b"bytes where text belongs"),  # type: ignore[arg-type]
    ],
    ids=["str", "path", "bytes", "uploaded-str", "uploaded-path", "pasted-bytes"],
)
def test_rn208_reader_only_takes_bytes_or_text_never_a_path(resume_input: object) -> None:
    with pytest.raises(TypeError):
        DefaultResumeReader().read(resume_input)  # type: ignore[arg-type]


def test_default_reader_satisfies_the_port() -> None:
    reader: ResumeReader = DefaultResumeReader()
    assert isinstance(reader.read(PastedText(text=SUMMARY)), ExtractedText)


# ---------------------------------------------------------------- RN-208 and RN-804 at runtime


def _forbidden(name: str) -> Callable[..., object]:
    def fail(*_: object, **__: object) -> object:
        raise AssertionError(f"{name} was called while reading the resume (RN-208)")

    return fail


@contextmanager
def _disk_forbidden(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    with monkeypatch.context() as patch:
        for module, name in (
            (builtins, "open"),
            (io, "open"),
            (io, "FileIO"),
            (os, "open"),
            (tempfile, "mkstemp"),
            (tempfile, "mkdtemp"),
            (tempfile, "NamedTemporaryFile"),
            (tempfile, "TemporaryFile"),
            (tempfile, "SpooledTemporaryFile"),
            (tempfile, "TemporaryDirectory"),
        ):
            patch.setattr(module, name, _forbidden(f"{module.__name__}.{name}"))
        yield


def test_rn208_docx_reader_does_not_touch_the_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    content = _synthetic_docx(with_image=True)
    with _disk_forbidden(monkeypatch):
        extracted = DefaultResumeReader().read(UploadedFile(content=content))
    assert PERSON.full_name in extracted.text


def test_rn208_text_reader_does_not_touch_the_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    with _disk_forbidden(monkeypatch):
        extracted = DefaultResumeReader().read(PastedText(text=HEADER))
    assert extracted.text == HEADER


def test_rn208_rejection_does_not_touch_the_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    content = _zip({"word/document.xml": b"<not-xml", "[Content_Types].xml": b"<broken"})
    with _disk_forbidden(monkeypatch), pytest.raises(ResumeRejected):
        DefaultResumeReader().read(UploadedFile(content=content))


def test_rn804_reading_logs_and_prints_nothing(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    caplog.set_level("DEBUG")
    reader = DefaultResumeReader()
    reader.read(UploadedFile(content=_synthetic_docx(with_image=True)))
    reader.read(PastedText(text=HEADER))
    with pytest.raises(ResumeRejected):
        reader.read(UploadedFile(content=b"PK\x03\x04" + b"\x00" * 64))
    captured = capsys.readouterr()
    assert caplog.records == []
    assert captured.out == ""
    assert captured.err == ""
