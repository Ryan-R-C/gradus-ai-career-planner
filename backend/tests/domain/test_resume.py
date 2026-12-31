"""Resume types of the domain: rejection reasons, marker types and language detection
(RN-201 to RN-204; task 04.1)."""

import re

import pytest

from gradus.domain.resume import LanguageDetection, MarkerType, RejectionReason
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
