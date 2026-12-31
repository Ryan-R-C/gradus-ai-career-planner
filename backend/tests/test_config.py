"""Section 13 parameters in `config.py` (task 01.2)."""

import dataclasses
import re

import pytest

from gradus.config import InvalidParameter, Parameters, load_parameters
from gradus.domain.models import Importance
from tests.specification import parameter_names, section_13_table


def test_section13_config_initial_value_min_words_6() -> None:
    assert load_parameters({}).min_evidence_words_for_level == 6


def test_section13_config_initial_values_of_weight_minimum_and_concurrent() -> None:
    parameters = load_parameters({})
    assert dict(parameters.importance_weight) == {
        Importance.ESSENTIAL: 3,
        Importance.IMPORTANT: 2,
        Importance.DESIRABLE: 1,
    }
    assert parameters.min_item_hours == 4
    assert parameters.max_concurrent_items == 2


def test_section13_config_overridden_by_environment_variable() -> None:
    assert load_parameters({"MAX_QUESTIONS": "20"}).max_questions == 20


def test_section13_config_importance_weight_from_environment() -> None:
    parameters = load_parameters({"IMPORTANCE_WEIGHT": "ESSENTIAL=5, IMPORTANT=3,DESIRABLE=1"})
    assert dict(parameters.importance_weight) == {
        Importance.ESSENTIAL: 5,
        Importance.IMPORTANT: 3,
        Importance.DESIRABLE: 1,
    }


def test_config_variables_that_are_not_parameters_are_ignored() -> None:
    assert load_parameters({"PATH": "/usr/bin", "max_questions": "99"}) == Parameters()


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("MAX_QUESTIONS", "fifteen"),
        ("MAX_QUESTIONS", ""),
        ("MAX_QUESTIONS", "15.5"),
        ("MAX_QUESTIONS", "1_5"),
        ("MAX_QUESTIONS", "\N{ARABIC-INDIC DIGIT FIVE}"),  # int() would accept it
        ("MAX_DEADLINE_MONTHS", "0"),
        ("MAX_WEEKLY_HOURS", "-1"),
        ("HORIZON_WEEKS", "0"),
        ("MIN_EVIDENCE_WORDS_FOR_LEVEL", "0"),
        ("MIN_ITEM_HOURS", "0"),
        ("MAX_CONCURRENT_ITEMS", "0"),
        ("MAX_FOLLOW_UPS", "-1"),
    ],
)
def test_section13_config_invalid_value_fails_with_the_parameter_name(
    name: str, value: str
) -> None:
    with pytest.raises(InvalidParameter, match=name):
        load_parameters({name: value})


def test_section13_config_max_follow_ups_accepts_0() -> None:
    assert load_parameters({"MAX_FOLLOW_UPS": "0"}).max_follow_ups == 0


def test_section13_config_accepts_the_minimum_1_and_surrounding_spaces() -> None:
    parameters = load_parameters({"MAX_DEADLINE_MONTHS": "1", "MAX_WEEKLY_HOURS": " 12\n"})
    assert (parameters.max_deadline_months, parameters.max_weekly_hours) == (1, 12)


@pytest.mark.parametrize(
    "value",
    [
        "9" * 5000,  # int() would fail without saying the parameter's name
        "\N{NO-BREAK SPACE}12",  # only plain space, tab and line break are trimmed
        "+12",
    ],
)
def test_section13_config_refused_formats_say_the_name(value: str) -> None:
    with pytest.raises(InvalidParameter, match="MAX_WEEKLY_HOURS"):
        load_parameters({"MAX_WEEKLY_HOURS": value})


@pytest.mark.parametrize(
    "value",
    [
        "ESSENTIAL=3,IMPORTANT=2",  # an importance is missing
        "ESSENTIAL=3,IMPORTANT=2,DESIRABLE=1,OTHER=1",  # an importance that does not exist
        "ESSENTIAL=3,IMPORTANT=2,DESIRABLE=1,ESSENTIAL=5",  # complete, but repeated
        "ESSENTIAL=3,IMPORTANT=two,DESIRABLE=1",
        "ESSENTIAL=3,IMPORTANT=0,DESIRABLE=1",
        "essential=3,important=2,desirable=1",
        "ESSENTIAL 3,IMPORTANT 2,DESIRABLE 1",
        "ESSENCIAL=3,IMPORTANTE=2,DESEJAVEL=1",  # the rules' names are not the code's
        "",
    ],
)
def test_section13_config_invalid_importance_weight_fails_with_the_name(value: str) -> None:
    with pytest.raises(InvalidParameter, match="IMPORTANCE_WEIGHT"):
        load_parameters({"IMPORTANCE_WEIGHT": value})


def test_config_parameters_are_immutable() -> None:
    parameters = load_parameters({})
    with pytest.raises(dataclasses.FrozenInstanceError):
        parameters.max_questions = 1  # type: ignore[misc]
    with pytest.raises(TypeError):
        parameters.importance_weight[Importance.ESSENTIAL] = 9  # type: ignore[index]


def test_config_parameters_built_in_code_are_also_validated() -> None:
    with pytest.raises(InvalidParameter, match="MIN_ITEM_HOURS"):
        Parameters(min_item_hours=0)
    with pytest.raises(InvalidParameter, match="MAX_QUESTIONS"):
        Parameters(max_questions=True)
    with pytest.raises(InvalidParameter, match="IMPORTANCE_WEIGHT"):
        Parameters(importance_weight=None)  # type: ignore[arg-type]


def test_section13_config_weights_built_with_text_become_importance() -> None:
    parameters = Parameters(importance_weight={"ESSENTIAL": 3, "IMPORTANT": 2, "DESIRABLE": 1})  # type: ignore[dict-item]
    assert all(type(key) is Importance for key in parameters.importance_weight)


# ---------------------------------------------------------------- section 13 of the document


_WEIGHTS_IN_DOCUMENT = re.compile(r"ESSENCIAL (\d+) · IMPORTANTE (\d+) · DESEJAVEL (\d+)")
# Integer with a thousands dot and an optional comment: "6", "30.000", "13 (cerca de 90 dias)".
_INTEGER_IN_DOCUMENT = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(?: \([^)]*\))?")
# Decimal with a decimal comma, as the Portuguese document writes it: "0,8".
_DECIMAL_IN_DOCUMENT = re.compile(r"(\d+),(\d+)")
_DECIMAL_PARAMETERS = frozenset({"CONFIANCA_MIN_IDIOMA"})


def _initial_value_in_document(name: str, text: str) -> object:
    """Reads the table value requiring the integer format; "6,5" or "6 a 8" make the test fail.

    Only the parameters in `_DECIMAL_PARAMETERS` are read as a decimal ("0,8").
    """
    if name == "PESO_IMPORTANCIA":
        weights = _WEIGHTS_IN_DOCUMENT.fullmatch(text)
        assert weights, f"{name}: initial value {text!r} outside the expected format"
        return dict(zip(Importance, map(int, weights.groups()), strict=True))
    if name in _DECIMAL_PARAMETERS:
        decimal = _DECIMAL_IN_DOCUMENT.fullmatch(text)
        assert decimal, f"{name}: initial value {text!r} is not a decimal"
        return float(f"{decimal[1]}.{decimal[2]}")
    number = _INTEGER_IN_DOCUMENT.fullmatch(text)
    assert number, f"{name}: initial value {text!r} is not an integer"
    return int(number[1].replace(".", ""))


@pytest.mark.parametrize(
    "parameter", dataclasses.fields(Parameters), ids=lambda parameter: parameter.name
)
def test_section13_initial_values_equal_to_the_document_table(
    parameter: dataclasses.Field[object],
) -> None:
    """Each `config.py` parameter is in section 13, through the glossary, with the same value."""
    name = parameter.name.upper()
    rules_name = parameter_names().get(name)
    assert rules_name, f"{name} has no section 13 parameter in docs/glossary.md"
    value = getattr(Parameters(), parameter.name)
    if name == "IMPORTANCE_WEIGHT":
        value = dict(value)
    assert value == _initial_value_in_document(rules_name, section_13_table()[rules_name])


def test_section13_config_matrix_size_is_8_to_15_by_default() -> None:
    parameters = load_parameters({})
    assert (parameters.min_matrix_competencies, parameters.max_matrix_competencies) == (8, 15)


@pytest.mark.parametrize(
    "environment",
    [
        {"MIN_MATRIX_COMPETENCIES": "16"},
        {"MAX_MATRIX_COMPETENCIES": "7"},
        {"MIN_MATRIX_COMPETENCIES": "10", "MAX_MATRIX_COMPETENCIES": "9"},
    ],
)
def test_section13_config_min_greater_than_max_fails_on_load(environment: dict[str, str]) -> None:
    with pytest.raises(InvalidParameter, match=r"MAX_MATRIX_COMPETENCIES.*MIN_MATRIX_COMPETENCIES"):
        load_parameters(environment)
    with pytest.raises(InvalidParameter, match="MAX_MATRIX_COMPETENCIES"):
        Parameters(min_matrix_competencies=12, max_matrix_competencies=11)


def test_section13_config_min_equal_to_max_is_accepted() -> None:
    parameters = load_parameters({"MIN_MATRIX_COMPETENCIES": "10", "MAX_MATRIX_COMPETENCIES": "10"})
    assert parameters.min_matrix_competencies == parameters.max_matrix_competencies == 10


def test_section13_config_plan_item_limits_initial_values_and_environment() -> None:
    """MAX_RESUME_ADJUSTMENTS 8 and MAX_TOPICS_PER_GAP 3, both overridable (task 07.3)."""
    parameters = load_parameters({})
    assert (parameters.max_resume_adjustments, parameters.max_topics_per_gap) == (8, 3)
    parameters = load_parameters({"MAX_RESUME_ADJUSTMENTS": "5", "MAX_TOPICS_PER_GAP": "2"})
    assert (parameters.max_resume_adjustments, parameters.max_topics_per_gap) == (5, 2)
    for name in ("MAX_RESUME_ADJUSTMENTS", "MAX_TOPICS_PER_GAP"):
        with pytest.raises(InvalidParameter, match=name):
            load_parameters({name: "0"})


def test_section13_config_search_parameters_initial_values_and_environment() -> None:
    """MAX_LINKS_PER_TOPIC 3 and SEARCH_CACHE_DAYS 30, both overridable (task 07.25)."""
    parameters = load_parameters({})
    assert (parameters.max_links_per_topic, parameters.search_cache_days) == (3, 30)
    parameters = load_parameters({"MAX_LINKS_PER_TOPIC": "2", "SEARCH_CACHE_DAYS": "7"})
    assert (parameters.max_links_per_topic, parameters.search_cache_days) == (2, 7)
    for name in ("MAX_LINKS_PER_TOPIC", "SEARCH_CACHE_DAYS"):
        with pytest.raises(InvalidParameter, match=name):
            load_parameters({name: "0"})


def test_section13_config_resume_limits_initial_values_and_environment() -> None:
    """MAX_RESUME_PAGES 6, MAX_RESUME_CHARACTERS 30,000 and MIN_LANGUAGE_CONFIDENCE 0.8, all
    overridable (task 04.3)."""
    parameters = load_parameters({})
    assert (
        parameters.max_resume_pages,
        parameters.max_resume_characters,
        parameters.min_language_confidence,
    ) == (6, 30_000, 0.8)
    parameters = load_parameters(
        {
            "MAX_RESUME_PAGES": "4",
            "MAX_RESUME_CHARACTERS": "20000",
            "MIN_LANGUAGE_CONFIDENCE": " 0.75\n",
        }
    )
    assert (
        parameters.max_resume_pages,
        parameters.max_resume_characters,
        parameters.min_language_confidence,
    ) == (4, 20_000, 0.75)
    assert load_parameters({"MIN_LANGUAGE_CONFIDENCE": "1"}).min_language_confidence == 1.0
    for name in ("MAX_RESUME_PAGES", "MAX_RESUME_CHARACTERS"):
        with pytest.raises(InvalidParameter, match=name):
            load_parameters({name: "0"})


@pytest.mark.parametrize(
    "value", ["", "high", "1.5", "-0.1", "0,8", ".8", "8e-1", "nan", "inf", "+0.8", "0.8.1"]
)
def test_section13_config_invalid_min_language_confidence_fails_with_the_name(value: str) -> None:
    with pytest.raises(InvalidParameter, match="MIN_LANGUAGE_CONFIDENCE"):
        load_parameters({"MIN_LANGUAGE_CONFIDENCE": value})


@pytest.mark.parametrize("value", [1.5, -0.1, float("nan"), True, "0.8"])
def test_section13_config_min_language_confidence_built_in_code_is_validated(
    value: object,
) -> None:
    with pytest.raises(InvalidParameter, match="MIN_LANGUAGE_CONFIDENCE"):
        Parameters(min_language_confidence=value)  # type: ignore[arg-type]
