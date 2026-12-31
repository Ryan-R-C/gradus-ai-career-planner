"""docs/glossary.md against the rules and the code: the names the rules use and the code's names.

The rules are written in Portuguese and the code is in English; the glossary is the link. These
tests keep it complete (every section 13 parameter), in sync between its two language versions
and true to the code (every enum value and every field that already exists).
"""

import dataclasses
import re
from enum import StrEnum

import pytest

from gradus.config import Parameters
from gradus.domain import evidence, gaps, models, self_perception, session
from tests.specification import (
    GLOSSARY_PT_BR,
    glossary_pairs,
    section_4_enum_values,
    section_4_model,
    section_13_table,
)

RULE_ENUMS: tuple[type[StrEnum], ...] = (
    models.Area,
    models.ContentLanguage,
    models.Importance,
    models.Priority,
    models.GapType,
    models.EvidenceOrigin,
    models.ExampleContext,
    models.KnowledgeClaim,
    models.SelfPerception,
    models.TransitionType,
    models.SessionStage,
    models.MatrixSource,
    models.ReferenceSystem,
    models.RequirementType,
    models.PlanItemType,
    models.PlanItemStatus,
    models.RequirementStatus,
    models.PublicProofKind,
)
"""Enums whose values the rules define (sections 2 and 4)."""

_DOMAIN_CLASSES = {
    name: value
    for module in (models, evidence, gaps, self_perception, session)
    for name, value in vars(module).items()
    if isinstance(value, type) and dataclasses.is_dataclass(value)
}


def test_section4_glossary_has_the_same_tables_in_both_languages() -> None:
    assert glossary_pairs() == glossary_pairs(GLOSSARY_PT_BR)


def test_section4_glossary_maps_each_rules_name_only_once() -> None:
    names = [rules for rules, _ in glossary_pairs()]
    repeated = sorted({name for name in names if names.count(name) > 1})
    assert not repeated, f"rules names listed more than once: {repeated}"


@pytest.mark.parametrize("enum", RULE_ENUMS, ids=lambda enum: enum.__name__)
def test_section4_every_enum_value_is_in_the_glossary(enum: type[StrEnum]) -> None:
    code_names = {code for _, code in glossary_pairs()}
    missing = [member.value for member in enum if member.value not in code_names]
    assert not missing, f"{enum.__name__} values without a row in docs/glossary.md: {missing}"


@pytest.mark.parametrize("enum", RULE_ENUMS, ids=lambda enum: enum.__name__)
def test_section4_enum_member_name_and_value_are_the_same_text(enum: type[StrEnum]) -> None:
    assert all(member.name == member.value for member in enum)


def test_section13_every_parameter_of_the_rules_is_in_the_glossary() -> None:
    rules_names = {rules for rules, _ in glossary_pairs()}
    missing = sorted(set(section_13_table()) - rules_names)
    assert not missing, f"section 13 parameters without a row in docs/glossary.md: {missing}"


def test_section13_every_config_parameter_has_its_glossary_name() -> None:
    code_names = {code for _, code in glossary_pairs()}
    missing = [
        f.name.upper() for f in dataclasses.fields(Parameters) if f.name.upper() not in code_names
    ]
    assert not missing, f"config.py parameters without a row in docs/glossary.md: {missing}"


def _existing_fields() -> list[tuple[str, str]]:
    """(class, field) of every glossary row whose class already exists in the domain."""
    pairs = []
    for _, code in glossary_pairs():
        class_name, dot, field_name = code.partition(".")
        if dot and class_name in _DOMAIN_CLASSES:
            pairs.append((class_name, field_name))
    return pairs


@pytest.mark.parametrize(("class_name", "field_name"), _existing_fields())
def test_section4_glossary_fields_exist_in_the_code(class_name: str, field_name: str) -> None:
    names = {f.name for f in dataclasses.fields(_DOMAIN_CLASSES[class_name])}
    assert field_name in names, f"{class_name} has no field {field_name!r}"


def test_section4_glossary_covers_the_fields_of_the_rule_entities() -> None:
    """Every field of a domain entity listed in the glossary has its own row."""
    listed = {code for _, code in glossary_pairs()}
    entities = {code for code in listed if "." not in code and code in _DOMAIN_CLASSES}
    same_name = {"id", "area", "pt", "en", "url", "email", "status"}
    missing = [
        f"{entity}.{f.name}"
        for entity in sorted(entities)
        for f in dataclasses.fields(_DOMAIN_CLASSES[entity])
        if f.name not in same_name and f"{entity}.{f.name}" not in listed
    ]
    assert not missing, f"fields without a row in docs/glossary.md: {missing}"


# ---------------------------------------------------------------- the glossary against the rules

_SAME_NAME_FIELDS = frozenset({"id", "email", "area", "url"})
"""Section 4 fields whose name is the same in the rules and in the code; the glossary skips them."""


def _rules_side() -> dict[str, list[str]]:
    """The glossary's rules names, by kind of row."""
    parameters = set(section_13_table())
    kinds: dict[str, list[str]] = {
        "entity": [],
        "field": [],
        "subfield": [],
        "enum": [],
        "param": [],
    }
    for rules, _ in glossary_pairs():
        if rules in parameters:
            kinds["param"].append(rules)
        elif rules.isupper():
            kinds["enum"].append(rules)
        else:
            kinds[("entity", "field", "subfield")[rules.count(".")]].append(rules)
    return kinds


def test_section4_glossary_entities_are_the_rules_entities() -> None:
    assert set(_rules_side()["entity"]) == set(section_4_model())


def test_section4_glossary_fields_are_the_rules_fields() -> None:
    rules_fields = {
        f"{entity}.{field}"
        for entity, fields in section_4_model().items()
        for field in fields
        if field not in _SAME_NAME_FIELDS
    }
    listed = set(_rules_side()["field"])
    assert sorted(rules_fields - listed) == [], "section 4 fields missing from the glossary"
    assert sorted(listed - rules_fields) == [], "glossary fields that section 4 does not have"


@pytest.mark.parametrize("name", _rules_side()["subfield"])
def test_section4_glossary_subfields_are_in_the_rules_field_type(name: str) -> None:
    entity, field, subfield = name.split(".")
    kind = section_4_model()[entity][field]
    assert re.search(rf"[{{,]\s*{subfield}\b", kind), (
        f"{subfield} is not in {entity}.{field}: {kind}"
    )


def test_section4_glossary_enum_values_are_the_rules_values() -> None:
    assert set(_rules_side()["enum"]) == section_4_enum_values()


def test_section4_glossary_code_names_are_unique_where_they_must_be() -> None:
    """Two rules names may share a code name only as enum values of different enums (OTHER)."""
    pairs = glossary_pairs()
    kinds = _rules_side()
    for kind in ("entity", "field", "subfield", "param"):
        names = [code for rules, code in pairs if rules in kinds[kind]]
        repeated = sorted({name for name in names if names.count(name) > 1})
        assert not repeated, f"{kind} code names used more than once: {repeated}"
