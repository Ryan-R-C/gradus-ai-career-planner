"""Reading PDF with a text layer in memory (RN-201, RN-202, RN-208, RN-804; task 04.5).

The PDFs with text are built by `synthetic_pdf.build_pdf` (standard library only) from synthetic
text (RN-901: the personal values come from `evaluation.synthetic.generate`); the PDF without
text is a blank page made with pypdf; the protected PDF is encrypted with pypdf. No binary
fixture is versioned (stage 4, technical decision 4).

RN-201 (partial): Q-04-5 was answered with option (b), "fewer than N characters per page", but N
is not yet a parameter of section 13 (rule question #129). Until the rule names it, only a PDF
without any visible character is refused, which every option of Q-04-5 agrees on; no test here
decides the threshold for a partially scanned PDF.
"""

import io
import logging
import subprocess
import sys

import pypdf
import pytest
from evaluation.synthetic import generate

from gradus.adapters.reading import DefaultResumeReader, pdf_reader
from gradus.config import Parameters
from gradus.domain.resume import RejectionReason
from gradus.ports.resume_reader import ExtractedText, ResumeRejected, UploadedFile
from tests.adapters.reading.runtime_guards import disk_forbidden
from tests.adapters.reading.synthetic_pdf import build_pdf

PERSON = generate(11, "pt")

PAGE_ONE = (
    f"{PERSON.full_name} · {PERSON.email}",
    "Desenvolvedora back-end com experiência em Python (FastAPI) e integração de serviços.",
    "Empresa Fictícia Ltda. — Desenvolvedora Sênior, 2021–2025",
)
PAGE_TWO = (
    "Formação: Bacharelado em Ciência da Computação, Universidade Exemplo.",
    f"Telefone {PERSON.value('phone')}",
)
PLANTED = PERSON.full_name
CANARY = "PlantedCanary7319"
"""A synthetic marker placed in the document where pypdf quotes it in a warning (RN-804)."""


def _read(content: bytes) -> ExtractedText:
    return DefaultResumeReader().read(UploadedFile(content=content))


def _lines(extracted: ExtractedText) -> list[str]:
    return [line for line in extracted.text.split("\n") if line.strip()]


def _blank_pdf(pages: int = 1) -> bytes:
    writer = pypdf.PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=595, height=842)
    stream = io.BytesIO()
    writer.write(stream)
    return stream.getvalue()


def _encrypted(content: bytes, *, user_password: str) -> bytes:
    writer = pypdf.PdfWriter(clone_from=pypdf.PdfReader(io.BytesIO(content)))
    writer.encrypt(user_password=user_password, owner_password="owner", algorithm="RC4-128")
    stream = io.BytesIO()
    writer.write(stream)
    return stream.getvalue()


def _with_broken_startxref(content: bytes) -> bytes:
    """The same PDF with a wrong `startxref` offset: pypdf repairs it and logs warnings."""
    head, _, _ = content.rpartition(b"startxref\n")
    return head + b"startxref\n12\n%%EOF\n"


# ---------------------------------------------------------------- RN-201: text layer


@pytest.mark.parametrize("compress", [False, True], ids=["plain", "flate"])
def test_rn201_pdf_with_text_extracts_the_text(compress: bool) -> None:
    """The lines of every page, in order, accents and personal data kept for the anonymizer."""
    extracted = _read(build_pdf([PAGE_ONE, PAGE_TWO], compress=compress))
    assert _lines(extracted) == [*PAGE_ONE, *PAGE_TWO]


def test_rn201_pdf_identified_by_content_not_by_name() -> None:
    """There is no file name at all: the `%PDF-` signature routes the bytes to the PDF reader."""
    assert PLANTED in _read(build_pdf([PAGE_ONE])).text


@pytest.mark.parametrize("pages", [1, 3], ids=["one-blank-page", "three-blank-pages"])
def test_rn201_pdf_without_text_rejects_asking_for_docx_or_text(pages: int) -> None:
    """A scan has no text layer: refused with PDF_WITHOUT_TEXT, whose message asks for DOCX or
    pasted text (RN-201)."""
    with pytest.raises(ResumeRejected) as raised:
        _read(_blank_pdf(pages))
    assert raised.value.reason is RejectionReason.PDF_WITHOUT_TEXT


def test_rn201_pdf_with_only_invisible_characters_rejects() -> None:
    """Spaces and other separators are not text (`check_extractable_text`)."""
    with pytest.raises(ResumeRejected) as raised:
        _read(build_pdf([["   ", "\u00a0"]]))
    assert raised.value.reason is RejectionReason.PDF_WITHOUT_TEXT


def test_rn201_pdf_with_text_on_one_page_and_blank_pages_is_read() -> None:
    """Partial scanning is Q-04-5's threshold, not yet a parameter: a PDF with some visible text
    goes on, whatever its other pages hold."""
    extracted = _read(build_pdf([PAGE_ONE, [], []]))
    assert _lines(extracted) == list(PAGE_ONE)
    assert extracted.pages == 3


# ---------------------------------------------------------------- RN-202: pages


@pytest.mark.parametrize("pages", [1, 2, 7])
def test_rn202_pdf_reports_number_of_pages(pages: int) -> None:
    """The reader reports the pages; the limit itself is `check_size` (RN-202), not the reader."""
    extracted = _read(build_pdf([PAGE_TWO] * pages))
    assert extracted.pages == pages


# ---------------------------------------------------------------- protected or corrupted


def _protected() -> bytes:
    return _encrypted(build_pdf([PAGE_ONE]), user_password="secret")


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(_protected, id="password-protected"),
        pytest.param(lambda: b"%PDF-1.7\n", id="signature-only"),
        pytest.param(lambda: b"%PDF-1.4\n" + b"\x00\xff" * 64, id="garbage"),
        pytest.param(lambda: build_pdf([PAGE_ONE])[:120], id="truncated"),
    ],
)
def test_rn201_protected_or_corrupted_pdf_rejects(content: object) -> None:
    """Technical decision 2: the same reason as a PDF without text, without pypdf's error
    attached (RN-804: it may quote the document)."""
    assert callable(content)
    with pytest.raises(ResumeRejected) as raised:
        _read(content())
    assert raised.value.reason is RejectionReason.PDF_WITHOUT_TEXT
    assert raised.value.__context__ is None
    assert raised.value.__cause__ is None
    assert PLANTED not in str(raised.value)


def test_rn201_pdf_encrypted_without_a_user_password_is_read() -> None:
    """Encrypted only against editing (empty user password): it opens without a password, so it
    is not protected in the sense of decision 2 and its text is read."""
    extracted = _read(_encrypted(build_pdf([PAGE_ONE]), user_password=""))
    assert _lines(extracted) == list(PAGE_ONE)


def test_rn201_pdf_repaired_by_pypdf_is_read() -> None:
    """A wrong `startxref` is repaired by pypdf (non-strict mode), as real files often need."""
    assert _lines(_read(_with_broken_startxref(build_pdf([PAGE_ONE])))) == list(PAGE_ONE)


# ---------------------------------------------------------------- technical ceilings


def test_section13_pdf_ceilings_stay_above_max_resume_pages_and_characters() -> None:
    """A truncated extraction must still be refused by `check_size`: the technical ceilings are
    above `MAX_RESUME_PAGES` and `MAX_RESUME_CHARACTERS`."""
    parameters = Parameters()
    assert parameters.max_resume_pages < pdf_reader.MAX_PAGES_EXTRACTED
    assert parameters.max_resume_characters < pdf_reader.MAX_EXTRACTED_CHARACTERS


def test_rn202_pages_beyond_the_ceiling_are_counted_but_not_extracted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(pdf_reader, "MAX_PAGES_EXTRACTED", 2)
    extracted = _read(build_pdf([[f"Página {number}"] for number in range(1, 6)]))
    assert extracted.pages == 5
    assert _lines(extracted) == ["Página 1", "Página 2"]


def test_rn202_extraction_stops_past_the_character_ceiling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(pdf_reader, "MAX_EXTRACTED_CHARACTERS", 10)
    extracted = _read(build_pdf([["Primeira página longa"], ["Segunda"], ["Terceira"]]))
    assert extracted.pages == 3
    assert _lines(extracted) == ["Primeira página longa"]


def test_rn201_truncated_extraction_is_left_to_the_size_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Past the page ceiling the text check is skipped: the text of the later pages was not read,
    and `check_size` refuses the PDF for its pages anyway."""
    monkeypatch.setattr(pdf_reader, "MAX_PAGES_EXTRACTED", 1)
    extracted = _read(build_pdf([[], ["Texto só na segunda página"]]))
    assert extracted.pages == 2
    assert extracted.text.strip() == ""


def test_rn202_form_invoked_many_times_stops_early(monkeypatch: pytest.MonkeyPatch) -> None:
    """The character ceiling is checked inside a page, while pypdf extracts it: a form XObject
    drawn hundreds of times on one page stops the extraction once the ceiling is passed."""
    monkeypatch.setattr(pdf_reader, "MAX_EXTRACTED_CHARACTERS", 100)
    drawn: list[str] = []
    original = pypdf.PageObject._extract_text__xform

    def counting(self: object, *args: object, **kwargs: object) -> object:
        drawn.append("form")
        return original(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(pypdf.PageObject, "_extract_text__xform", counting)
    content = build_pdf([["Capa"]], form=["Bloco repetido do formulário"], calls=["Form"] * 900)
    extracted = _read(content)
    assert extracted.pages == 1
    assert len(drawn) < 20
    assert 100 < len(extracted.text) < 1_000, "kept text passes the ceiling, for check_size"


def test_rn202_form_invocations_bounded_by_the_technical_ceiling() -> None:
    """pypdf stops drawing forms on a page after `MAX_FORM_INVOCATIONS_PER_PAGE`."""
    calls = pdf_reader.MAX_FORM_INVOCATIONS_PER_PAGE + 50
    extracted = _read(build_pdf([["Capa"]], form=["Bloco"], calls=["Form"] * calls))
    assert extracted.text.count("Bloco") <= pdf_reader.MAX_FORM_INVOCATIONS_PER_PAGE


def test_section13_pypdf_limits_sized_from_the_ceilings() -> None:
    """The decoded-stream limits pypdf gets are far below its 75 MB defaults and well above the
    characters any accepted resume can have."""
    limits = pdf_reader.PYPDF_LIMITS
    for field in pdf_reader.DECODED_OUTPUT_FIELDS:
        assert limits[field] == pdf_reader.MAX_DECODED_STREAM_BYTES
        assert getattr(pypdf.Configuration(), field) == 75_000_000
    assert Parameters().max_resume_characters < pdf_reader.MAX_DECODED_STREAM_BYTES < 75_000_000
    assert limits["xform_maximum_invocations_per_extraction"] < 5_000


# ---------------------------------------------------------------- RN-208 and RN-804 at runtime


def test_rn208_pdf_reader_does_not_touch_the_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    content = build_pdf([PAGE_ONE, PAGE_TWO], compress=True)
    blank = _blank_pdf()
    with disk_forbidden(monkeypatch):
        extracted = _read(content)
        with pytest.raises(ResumeRejected):
            _read(blank)
    assert PLANTED in extracted.text


def test_rn208_pdf_reader_never_calls_an_external_decoder() -> None:
    """pypdf decodes JBIG2 images with the `jbig2dec` program through a temporary folder; the
    reader turns that off, so no file and no process are created (RN-208), even where the program
    is installed."""
    seen: list[object] = []

    def spy(page: object, **_: object) -> str:
        seen.append(pypdf.get_configuration().jbig2dec_binary)
        return "Texto"

    with (
        pypdf.apply_configuration(jbig2dec_binary="/usr/bin/jbig2dec"),
        pytest.MonkeyPatch.context() as patch,
    ):
        patch.setattr(pypdf.PageObject, "extract_text", spy)
        _read(build_pdf([PAGE_ONE]))
    assert seen == [None]


def _canary_pdf() -> bytes:
    """A PDF that invokes an XObject named after the canary, absent from its resources: pypdf
    warns "Impossible to decode XFormObject /<name>", quoting the document."""
    return build_pdf([PAGE_ONE], calls=[CANARY])


def test_rn804_canary_is_logged_by_pypdf_when_unmuted(caplog: pytest.LogCaptureFixture) -> None:
    """The control: unmuted, pypdf does log the canary, so the muted test cannot pass for
    nothing."""
    pypdf_logger = logging.getLogger("pypdf")
    level = pypdf_logger.level
    caplog.set_level("DEBUG")
    try:
        pypdf_logger.setLevel(logging.NOTSET)
        for page in pypdf.PdfReader(io.BytesIO(_canary_pdf())).pages:
            page.extract_text()
    finally:
        pypdf_logger.setLevel(level)
    assert CANARY in caplog.text


def test_rn804_pdf_reading_logs_and_prints_nothing(
    caplog: pytest.LogCaptureFixture, capsys: pytest.CaptureFixture[str]
) -> None:
    """pypdf logs repairs and some of its warnings quote the document; none reaches a log."""
    caplog.set_level("DEBUG")
    assert PLANTED in _read(_canary_pdf()).text
    _read(_with_broken_startxref(build_pdf([PAGE_ONE])))
    _read(build_pdf([PAGE_ONE, PAGE_TWO], compress=True))
    for content in (_blank_pdf(), _protected(), b"%PDF-1.4\n" + b"\x00\xff" * 64):
        with pytest.raises(ResumeRejected):
            _read(content)
    captured = capsys.readouterr()
    assert caplog.records == []
    assert CANARY not in caplog.text
    assert CANARY not in captured.out + captured.err
    assert captured.out == ""
    assert captured.err == ""


def test_rn804_pypdf_logger_muted_even_below_critical() -> None:
    """Muting is a level above CRITICAL on the `pypdf` logger, which every pypdf module's logger
    inherits; it is set at import and again on each read."""
    _read(build_pdf([PAGE_ONE]))
    for name in ("pypdf", "pypdf._reader", "pypdf._cmap", "pypdf.generic._base"):
        assert not logging.getLogger(name).isEnabledFor(logging.CRITICAL)


def test_rn804_pypdf_muted_at_import() -> None:
    """Importing the reader is enough, before any read: checked in a fresh interpreter, since
    this one has already read PDFs."""
    check = (
        "import logging, gradus.adapters.reading.pdf_reader; "
        "assert logging.getLogger('pypdf').level > logging.CRITICAL"
    )
    result = subprocess.run([sys.executable, "-c", check], check=False, capture_output=True)
    assert result.returncode == 0, result.stderr.decode(errors="replace")


def test_rn804_pypdf_child_loggers_inherit_the_mute() -> None:
    """No `pypdf.*` logger has its own level or handler, which would bypass the `pypdf` level."""
    _read(_canary_pdf())
    children = {
        name: logger
        for name, logger in logging.root.manager.loggerDict.items()
        if name.startswith("pypdf.") and isinstance(logger, logging.Logger)
    }
    assert children
    for name, logger in children.items():
        assert logger.level == logging.NOTSET, name
        assert logger.handlers == [], name
    assert logging.getLogger("pypdf").handlers == []
