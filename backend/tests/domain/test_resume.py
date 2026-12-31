"""Resume types of the domain: rejection reasons, marker types and language detection
(RN-201 to RN-204; task 04.1), and the pure rejection decisions (RN-201 to RN-203; task 04.3)."""

import re

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.models import ContentLanguage
from gradus.domain.resume import (
    LanguageDetection,
    MarkerType,
    RejectionReason,
    check_extractable_text,
    check_size,
    decide_language,
)
from tests.specification import BUSINESS_RULES


def _rn204_table_markers() -> set[str]:
    """The markers of the RN-204 table, exactly as docs/business-rules.md writes them."""
    text = BUSINESS_RULES.read_text(encoding="utf-8")
    rule = text.split("**RN-204 ", 1)[1].split("\n**RN-", 1)[0]
    rows = re.findall(r"^\|[^|\n]+\| `(\[[A-Za-z_]+\])`", rule, flags=re.MULTILINE)
    return set(rows)


def test_rn204_marker_types_are_the_ones_in_the_table() -> None:
    table = _rn204_table_markers()
    assert table == {
        "[NOME]",
        "[EMAIL]",
        "[TELEFONE]",
        "[ENDERECO]",
        "[DOCUMENTO]",
        "[NASCIMENTO]",
        "[LINK_n]",
    }
    assert {marker_type.pattern for marker_type in MarkerType} == table


def test_rn206_link_marker_is_numbered() -> None:
    assert MarkerType.LINK.marker(1) == "[LINK_1]"
    assert MarkerType.LINK.marker(12) == "[LINK_12]"


@pytest.mark.parametrize("number", [0, -1])
def test_rn206_link_number_starts_at_one(number: int) -> None:
    with pytest.raises(ValueError, match="LINK"):
        MarkerType.LINK.marker(number)


@pytest.mark.parametrize("number", [True, 1.0])
def test_rn206_link_number_must_be_an_integer(number: object) -> None:
    with pytest.raises(TypeError, match="LINK"):
        MarkerType.LINK.marker(number)  # type: ignore[arg-type]


def test_rn206_link_marker_without_number_is_refused() -> None:
    with pytest.raises(ValueError, match="LINK"):
        MarkerType.LINK.marker()


@pytest.mark.parametrize("marker_type", [m for m in MarkerType if m is not MarkerType.LINK])
def test_rn204_unnumbered_markers_are_the_table_text(marker_type: MarkerType) -> None:
    assert marker_type.marker() == marker_type.pattern
    with pytest.raises(ValueError, match="numbered"):
        marker_type.marker(1)


@pytest.mark.parametrize("enum", [MarkerType, RejectionReason])
def test_section5_enum_member_name_and_value_are_the_same_text(
    enum: type[MarkerType] | type[RejectionReason],
) -> None:
    assert all(member.name == member.value for member in enum)


def test_section5_rejection_reasons_cover_format_size_and_language() -> None:
    assert {reason.name for reason in RejectionReason} == {
        "FORMAT_NOT_ACCEPTED",
        "PDF_WITHOUT_TEXT",
        "TOO_MANY_PAGES",
        "TOO_MANY_CHARACTERS",
        "LANGUAGE_NOT_ACCEPTED",
        "LANGUAGE_UNCERTAIN",
    }


def test_rn203_language_detection_keeps_code_and_confidence() -> None:
    detection = LanguageDetection(language="pt", confidence=0.93)
    assert detection.language == "pt"
    assert detection.confidence == 0.93


def test_rn203_language_detection_without_language() -> None:
    assert LanguageDetection(language=None, confidence=0.0).language is None


@pytest.mark.parametrize("confidence", [-0.01, 1.01, float("nan")])
def test_rn203_confidence_outside_zero_to_one_is_refused(confidence: float) -> None:
    with pytest.raises(ValueError, match="confidence"):
        LanguageDetection(language="en", confidence=confidence)


@pytest.mark.parametrize("language", ["PT", "por", "", "p1", "pt-BR"])
def test_rn203_language_code_is_iso_639_1_lowercase(language: str) -> None:
    with pytest.raises(ValueError, match="language"):
        LanguageDetection(language=language, confidence=0.9)


# ------------------------------------------------------------------ RN-201: extractable text


def test_rn201_text_without_visible_character_rejects() -> None:
    for text in ["", " ", "\n\t\r ", "\u00a0\u2003\u3000", "\u200b\u200d\ufeff", "\x00\x0c"]:
        assert check_extractable_text(text) is RejectionReason.PDF_WITHOUT_TEXT, repr(text)


@pytest.mark.parametrize("text", ["a", "  .  ", "\n7\n", "Desenvolvedora backend", "\u00e9"])
def test_rn201_text_with_a_visible_character_goes_on(text: str) -> None:
    assert check_extractable_text(text) is None


# ------------------------------------------------------------------ RN-202: size

_DEFAULTS = Parameters()
_MAX_PAGES = _DEFAULTS.max_resume_pages
_MAX_CHARACTERS = _DEFAULTS.max_resume_characters


def test_rn202_exactly_max_pages_accepts() -> None:
    assert (
        check_size(
            _MAX_PAGES, _MAX_CHARACTERS, max_pages=_MAX_PAGES, max_characters=_MAX_CHARACTERS
        )
        is None
    )


def test_rn202_one_page_above_rejects() -> None:
    assert (
        check_size(_MAX_PAGES + 1, 100, max_pages=_MAX_PAGES, max_characters=_MAX_CHARACTERS)
        is RejectionReason.TOO_MANY_PAGES
    )


def test_rn202_characters_above_maximum_rejects() -> None:
    assert (
        check_size(1, _MAX_CHARACTERS + 1, max_pages=_MAX_PAGES, max_characters=_MAX_CHARACTERS)
        is RejectionReason.TOO_MANY_CHARACTERS
    )


def test_rn202_pages_none_is_only_checked_by_characters() -> None:
    """Q-04-4, option (a): DOCX and pasted text have no pages; only the character limit."""
    assert (
        check_size(None, _MAX_CHARACTERS, max_pages=_MAX_PAGES, max_characters=_MAX_CHARACTERS)
        is None
    )
    assert (
        check_size(None, _MAX_CHARACTERS + 1, max_pages=_MAX_PAGES, max_characters=_MAX_CHARACTERS)
        is RejectionReason.TOO_MANY_CHARACTERS
    )


def test_rn202_both_limits_exceeded_reports_pages_first() -> None:
    assert (
        check_size(7, 40_000, max_pages=6, max_characters=30_000) is RejectionReason.TOO_MANY_PAGES
    )


@pytest.mark.parametrize(("pages", "characters"), [(-1, 10), (1, -1)])
def test_rn202_negative_count_is_a_programming_error(pages: int, characters: int) -> None:
    with pytest.raises(ValueError, match="negative"):
        check_size(pages, characters, max_pages=6, max_characters=30_000)


def _near_or_wide(limit: int, wide_maximum: int) -> st.SearchStrategy[int]:
    """A count within 2 of `limit` (clamped at 0) part of the time, so the exact limit is hit
    often; otherwise anywhere from 0 to `wide_maximum`."""
    near = st.integers(min_value=-2, max_value=2).map(lambda offset: max(0, limit + offset))
    return st.one_of(near, st.integers(min_value=0, max_value=wide_maximum))


@st.composite
def _size_case(draw: st.DrawFn) -> tuple[int | None, int, int, int]:
    max_pages = draw(st.integers(min_value=1, max_value=20))
    max_characters = draw(st.integers(min_value=1, max_value=60_000))
    pages = draw(st.none() | _near_or_wide(max_pages, 50))
    characters = draw(_near_or_wide(max_characters, 100_000))
    return pages, characters, max_pages, max_characters


@given(case=_size_case())
def test_rn202_property_rejects_if_and_only_if_a_limit_is_exceeded(
    case: tuple[int | None, int, int, int],
) -> None:
    pages, characters, max_pages, max_characters = case
    result = check_size(pages, characters, max_pages=max_pages, max_characters=max_characters)
    too_many_pages = pages is not None and pages > max_pages
    too_many_characters = characters > max_characters
    assert (result is not None) == (too_many_pages or too_many_characters)
    if too_many_pages:
        assert result is RejectionReason.TOO_MANY_PAGES
    elif too_many_characters:
        assert result is RejectionReason.TOO_MANY_CHARACTERS


# ------------------------------------------------------------------ RN-203: language

_MIN_CONFIDENCE = _DEFAULTS.min_language_confidence


@pytest.mark.parametrize(
    ("code", "language"), [("pt", ContentLanguage.PT), ("en", ContentLanguage.EN)]
)
def test_rn203_portuguese_and_english_go_on(code: str, language: ContentLanguage) -> None:
    detection = LanguageDetection(language=code, confidence=0.95)
    assert decide_language(detection, min_confidence=_MIN_CONFIDENCE) is language


@pytest.mark.parametrize("code", ["es", "fr", "de", "it"])
def test_rn203_language_outside_pt_and_en_rejects(code: str) -> None:
    detection = LanguageDetection(language=code, confidence=0.99)
    assert (
        decide_language(detection, min_confidence=_MIN_CONFIDENCE)
        is RejectionReason.LANGUAGE_NOT_ACCEPTED
    )


def test_rn203_confidence_below_minimum_rejects() -> None:
    detection = LanguageDetection(language="pt", confidence=0.79)
    assert decide_language(detection, min_confidence=0.8) is RejectionReason.LANGUAGE_UNCERTAIN


def test_rn203_confidence_equal_to_minimum_accepts() -> None:
    detection = LanguageDetection(language="en", confidence=_MIN_CONFIDENCE)
    assert decide_language(detection, min_confidence=_MIN_CONFIDENCE) is ContentLanguage.EN


def test_rn203_no_language_detected_is_uncertain() -> None:
    detection = LanguageDetection(language=None, confidence=0.0)
    assert decide_language(detection, min_confidence=0.8) is RejectionReason.LANGUAGE_UNCERTAIN


def test_rn203_other_language_with_low_confidence_is_uncertain() -> None:
    """Below the minimum the detection is not trusted, whatever language it names."""
    detection = LanguageDetection(language="es", confidence=0.5)
    assert decide_language(detection, min_confidence=0.8) is RejectionReason.LANGUAGE_UNCERTAIN


@pytest.mark.parametrize("minimum", [-0.1, 1.1, float("nan")])
def test_rn203_minimum_confidence_outside_zero_to_one_is_refused(minimum: float) -> None:
    with pytest.raises(ValueError, match="min_confidence"):
        decide_language(LanguageDetection(language="pt", confidence=0.9), min_confidence=minimum)
