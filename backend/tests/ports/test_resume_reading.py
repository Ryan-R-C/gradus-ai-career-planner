"""Types of the reading and language ports (RN-201, RN-202, RN-203, RN-804; task 04.1).

The texts here are synthetic (RN-901) and short; what matters is that no `repr` or `str` of a
type that carries resume content shows that content.
"""

import copy
import dataclasses
import pickle

import pytest

from gradus.domain.resume import LanguageDetection, RejectionReason
from gradus.ports.language_detector import LanguageDetector
from gradus.ports.resume_reader import (
    ExtractedText,
    PastedText,
    ResumeInput,
    ResumeReader,
    ResumeRejected,
    UploadedFile,
    reject_without_text,
)

SECRET_TEXT = "Ana Exemplo Sintetica, desenvolvedora em Cidade Ficticia"


def test_rn804_extracted_text_repr_does_not_show_content() -> None:
    extracted = ExtractedText(text=SECRET_TEXT, pages=2)
    for shown in (repr(extracted), str(extracted)):
        assert "Ana" not in shown
        assert "Cidade" not in shown
    assert str(len(SECRET_TEXT)) in repr(extracted)
    assert "pages=2" in repr(extracted)


@pytest.mark.parametrize(
    "resume_input",
    [PastedText(text=SECRET_TEXT), UploadedFile(content=SECRET_TEXT.encode())],
)
def test_rn804_resume_input_repr_does_not_show_content(resume_input: ResumeInput) -> None:
    for shown in (repr(resume_input), str(resume_input)):
        assert "Ana" not in shown
        assert "Cidade" not in shown


def test_rn202_extracted_text_without_pages() -> None:
    """RN-202: a format without pages (pasted text) has `pages` None."""
    assert ExtractedText(text=SECRET_TEXT, pages=None).pages is None


@pytest.mark.parametrize("pages", [-1, True])
def test_rn202_invalid_page_count_is_refused(pages: int) -> None:
    with pytest.raises(ValueError, match="pages"):
        ExtractedText(text=SECRET_TEXT, pages=pages)


def test_extracted_text_is_immutable() -> None:
    extracted = ExtractedText(text=SECRET_TEXT, pages=1)
    with pytest.raises(dataclasses.FrozenInstanceError):
        extracted.text = "other"  # type: ignore[misc]


def test_rn201_rejection_carries_only_the_reason() -> None:
    error = ResumeRejected(RejectionReason.PDF_WITHOUT_TEXT)
    assert error.reason is RejectionReason.PDF_WITHOUT_TEXT
    assert str(error) == "PDF_WITHOUT_TEXT"


class _FakeReader:
    def read(self, resume_input: ResumeInput) -> ExtractedText:
        if isinstance(resume_input, PastedText):
            return ExtractedText(text=resume_input.text, pages=None)
        raise ResumeRejected(RejectionReason.FORMAT_NOT_ACCEPTED)


class _FakeDetector:
    def detect(self, text: str) -> LanguageDetection:
        return LanguageDetection(language="pt", confidence=1.0)


def test_reader_port_contract() -> None:
    reader: ResumeReader = _FakeReader()
    assert reader.read(PastedText(text=SECRET_TEXT)).text == SECRET_TEXT
    with pytest.raises(ResumeRejected) as raised:
        reader.read(UploadedFile(content=b"\x00\x01"))
    assert raised.value.reason is RejectionReason.FORMAT_NOT_ACCEPTED


def test_language_detector_port_contract() -> None:
    detector: LanguageDetector = _FakeDetector()
    assert detector.detect(SECRET_TEXT) == LanguageDetection(language="pt", confidence=1.0)


@pytest.mark.parametrize(
    "value",
    [
        ExtractedText(text=SECRET_TEXT, pages=1),
        PastedText(text=SECRET_TEXT),
        UploadedFile(content=SECRET_TEXT.encode()),
    ],
    ids=["extracted_text", "pasted_text", "uploaded_file"],
)
def test_rn208_resume_content_cannot_be_pickled(value: object) -> None:
    with pytest.raises(TypeError, match="RN-208"):
        pickle.dumps(value)
    with pytest.raises(TypeError, match="RN-208"):
        copy.deepcopy(value)


@pytest.mark.parametrize(
    "reason",
    [
        RejectionReason.TOO_MANY_PAGES,
        RejectionReason.TOO_MANY_CHARACTERS,
        RejectionReason.LANGUAGE_NOT_ACCEPTED,
        RejectionReason.LANGUAGE_UNCERTAIN,
    ],
)
def test_rn201_reader_rejects_only_for_format_or_missing_text(reason: RejectionReason) -> None:
    with pytest.raises(ValueError, match="reader"):
        ResumeRejected(reason)


def _leaky_parse() -> ExtractedText:
    raise ValueError("the parser quotes [synthetic] Ana Exemplo Sintetica")


def test_rn201_rejection_built_outside_the_except_block_carries_no_original_error() -> None:
    with pytest.raises(ResumeRejected) as raised:
        reject_without_text(_leaky_parse, RejectionReason.PDF_WITHOUT_TEXT)
    assert raised.value.reason is RejectionReason.PDF_WITHOUT_TEXT
    assert raised.value.__context__ is None
    assert raised.value.__cause__ is None


def test_rn201_rejection_helper_returns_the_text_when_reading_works() -> None:
    extracted = ExtractedText(text=SECRET_TEXT, pages=1)
    assert reject_without_text(lambda: extracted, RejectionReason.PDF_WITHOUT_TEXT) is extracted
