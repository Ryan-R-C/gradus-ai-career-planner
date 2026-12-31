"""Types of the anonymizer port (RN-204, RN-205, RN-206, RN-803, RN-804; task 04.1).

Synthetic data only (RN-901). The URLs use reserved names (RFC 2606).
"""

import dataclasses

import pytest

from gradus.domain.resume import MarkerType
from gradus.ports.anonymizer import (
    AnonymizationContext,
    AnonymizationFailure,
    AnonymizationResult,
    AnonymizedText,
    Anonymizer,
)

NAME_PARTS = ("Ana", "Exemplo", "Sintetica")
URLS = ("https://repo.example.org/anaexemplo", "https://portfolio.example.test/ana")


def test_rn804_anonymized_text_repr_does_not_show_content() -> None:
    text = AnonymizedText("[NOME] trabalhou com Python em Cidade Ficticia")
    for shown in (repr(text), str(text)):
        assert "Python" not in shown
        assert "Cidade" not in shown
        assert "[NOME]" not in shown
    assert str(len(text.text)) in repr(text)


def test_rn804_context_repr_does_not_show_name_or_url() -> None:
    context = AnonymizationContext(name_parts=NAME_PARTS, links=URLS)
    for shown in (repr(context), str(context)):
        for part in NAME_PARTS:
            assert part not in shown
        assert "example" not in shown
        assert "http" not in shown
    assert "name_parts=3" in repr(context)
    assert "links=2" in repr(context)


def test_rn804_result_repr_shows_only_counts() -> None:
    result = AnonymizationResult(
        text=AnonymizedText("[NOME] em [LINK_1]"),
        context=AnonymizationContext(name_parts=NAME_PARTS, links=URLS[:1]),
        marker_counts={MarkerType.NAME: 1, MarkerType.LINK: 1},
    )
    shown = repr(result)
    assert "Ana" not in shown
    assert "example" not in shown
    assert "[NOME] em" not in shown


def test_rn206_context_maps_link_number_to_url() -> None:
    context = AnonymizationContext(name_parts=(), links=URLS)
    assert context.link_url(1) == URLS[0]
    assert context.link_url(2) == URLS[1]
    assert context.next_link_number == 3
    for number in (0, 3):
        with pytest.raises(KeyError):
            context.link_url(number)


def test_rn206_empty_context_starts_the_numbering_at_one() -> None:
    context = AnonymizationContext()
    assert context.name_parts == ()
    assert context.links == ()
    assert context.next_link_number == 1


def test_rn206_same_url_twice_in_context_is_refused() -> None:
    with pytest.raises(ValueError, match="URL"):
        AnonymizationContext(links=(URLS[0], URLS[0]))


def test_rn803_context_is_immutable() -> None:
    context = AnonymizationContext(name_parts=NAME_PARTS)
    with pytest.raises(dataclasses.FrozenInstanceError):
        context.name_parts = ()  # type: ignore[misc]


def test_rn204_result_counts_per_marker_type() -> None:
    result = AnonymizationResult(
        text=AnonymizedText("[EMAIL] [TELEFONE] [TELEFONE]"),
        context=AnonymizationContext(),
        marker_counts={MarkerType.EMAIL: 1, MarkerType.PHONE: 2},
    )
    assert result.marker_counts[MarkerType.PHONE] == 2
    assert result.count(MarkerType.PHONE) == 2
    assert result.count(MarkerType.ADDRESS) == 0
    with pytest.raises(TypeError):
        result.marker_counts[MarkerType.NAME] = 1  # type: ignore[index]


@pytest.mark.parametrize("count", [-1, True])
def test_rn204_invalid_marker_count_is_refused(count: int) -> None:
    with pytest.raises(ValueError, match="count"):
        AnonymizationResult(
            text=AnonymizedText(""),
            context=AnonymizationContext(),
            marker_counts={MarkerType.EMAIL: count},
        )


def test_rn205_failure_carries_no_text() -> None:
    failure = AnonymizationFailure()
    assert str(failure) == "anonymization failed"
    assert failure.args == ()


class _FailingAnonymizer:
    def anonymize(self, text: str, context: AnonymizationContext) -> AnonymizationResult:
        raise AnonymizationFailure


class _EchoMarkerAnonymizer:
    def anonymize(self, text: str, context: AnonymizationContext) -> AnonymizationResult:
        return AnonymizationResult(
            text=AnonymizedText(MarkerType.NAME.marker()),
            context=context,
            marker_counts={MarkerType.NAME: 1},
        )


def test_rn205_anonymizer_port_contract() -> None:
    working: Anonymizer = _EchoMarkerAnonymizer()
    result = working.anonymize("Ana", AnonymizationContext())
    assert result.text.text == "[NOME]"
    failing: Anonymizer = _FailingAnonymizer()
    with pytest.raises(AnonymizationFailure):
        failing.anonymize("Ana", AnonymizationContext())
