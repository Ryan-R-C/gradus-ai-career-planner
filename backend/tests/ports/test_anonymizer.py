"""Types of the anonymizer port (RN-204, RN-205, RN-206, RN-803, RN-804; task 04.1).

Synthetic data only (RN-901). The URLs use reserved names (RFC 2606).
"""

import copy
import dataclasses
import json
import pickle

import pytest
from evaluation.synthetic import generate

from gradus.domain.models import ContentLanguage
from gradus.domain.resume import MarkerType
from gradus.ports.anonymizer import (
    AnonymizationContext,
    AnonymizationFailure,
    AnonymizationResult,
    AnonymizedText,
    Anonymizer,
    fail_without_text,
)

PERSON = generate(41, "pt")
NAME_PARTS = (PERSON.first_name, PERSON.middle_name, PERSON.last_name)
FULL_NAME = PERSON.full_name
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
    assert PERSON.first_name not in shown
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


def test_context_is_immutable() -> None:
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
    def anonymize(
        self, text: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        raise AnonymizationFailure


class _EchoMarkerAnonymizer:
    def anonymize(
        self, text: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        return AnonymizationResult(
            text=AnonymizedText(MarkerType.NAME.marker()),
            context=context,
            marker_counts={MarkerType.NAME: 1},
        )


def test_anonymizer_port_contract() -> None:
    working: Anonymizer = _EchoMarkerAnonymizer()
    result = working.anonymize(
        PERSON.first_name, AnonymizationContext(), language=ContentLanguage.PT
    )
    assert result.text.text == "[NOME]"
    failing: Anonymizer = _FailingAnonymizer()
    with pytest.raises(AnonymizationFailure):
        failing.anonymize(PERSON.first_name, AnonymizationContext(), language=ContentLanguage.EN)


def test_rn803_context_cannot_be_pickled() -> None:
    context = AnonymizationContext(name_parts=NAME_PARTS, links=URLS)
    with pytest.raises(TypeError, match="RN-803"):
        pickle.dumps(context)
    with pytest.raises(TypeError, match="RN-803"):
        context.__getstate__()
    with pytest.raises(TypeError, match="RN-803"):
        copy.deepcopy(context)


@pytest.mark.parametrize("part", ["", "   ", "\t"])
def test_rn204_blank_name_part_is_refused(part: str) -> None:
    with pytest.raises(ValueError, match="name part"):
        AnonymizationContext(name_parts=(PERSON.first_name, part))


@pytest.mark.parametrize("number", [True, 1.0])
def test_rn206_link_url_requires_an_integer(number: object) -> None:
    context = AnonymizationContext(links=URLS)
    with pytest.raises(TypeError):
        context.link_url(number)  # type: ignore[arg-type]


def _leaky_step() -> str:
    raise RuntimeError(f"the error quotes [synthetic] {FULL_NAME}")


def test_rn205_failure_built_outside_the_except_block_carries_no_original_error() -> None:
    with pytest.raises(AnonymizationFailure) as raised:
        fail_without_text(_leaky_step)
    assert raised.value.__context__ is None
    assert raised.value.__cause__ is None
    assert PERSON.first_name not in str(raised.value)


def test_rn205_from_none_would_still_keep_the_context() -> None:
    """Why the helper exists: `raise ... from None` only hides the original error."""

    def step() -> None:
        try:
            _leaky_step()
        except RuntimeError:
            raise AnonymizationFailure from None

    with pytest.raises(AnonymizationFailure) as raised:
        step()
    assert raised.value.__context__ is not None


def test_rn205_helper_returns_the_step_result_when_it_works() -> None:
    assert fail_without_text(lambda: "[NOME]") == "[NOME]"


def test_rn205_helper_turns_an_anonymization_failure_into_a_clean_one() -> None:
    def step() -> str:
        try:
            _leaky_step()
        except RuntimeError:
            raise AnonymizationFailure from None
        return ""

    with pytest.raises(AnonymizationFailure) as raised:
        fail_without_text(step)
    assert raised.value.__context__ is None


@pytest.mark.parametrize(
    "raw", [{"text": FULL_NAME}, FULL_NAME, [PERSON.first_name]], ids=["dict", "str", "list"]
)
def test_rn205_anonymized_text_is_not_built_by_pydantic_from_raw_data(raw: object) -> None:
    """RN-205 (04.2 review, decided in 04.7): pydantic builds a dataclass from a dict or JSON, so
    `AnonymizedText` only accepts an existing instance; the guard does not import pydantic."""
    import pydantic

    adapter = pydantic.TypeAdapter(AnonymizedText)
    with pytest.raises(pydantic.ValidationError):
        adapter.validate_python(raw)
    with pytest.raises(pydantic.ValidationError):
        adapter.validate_json(json.dumps({"text": FULL_NAME}))


def test_rn205_anonymized_text_instance_still_validates() -> None:
    import pydantic

    text = AnonymizedText("[NOME] trabalhou com Python")
    assert pydantic.TypeAdapter(AnonymizedText).validate_python(text) is text
