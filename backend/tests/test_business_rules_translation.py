"""docs/business-rules.md against docs/regras-de-negocio.md, which is the source.

The English translation must have the same rules, in the same order, with the same `[Q x.y]`
references, the same section 13 parameters (under the glossary's names) and the same fixed
notice. These tests do not check the prose: they catch a rule, a reference or a parameter that
was left out or changed on one side only.
"""

import re

import pytest

from tests.specification import BUSINESS_RULES, SPECIFICATION, glossary_pairs, section_13_table

_RULE = re.compile(r"^\*\*(RN-\d{3})\b[^\n]*", re.MULTILINE)
_SECTION = re.compile(r"^## (\d+)\.", re.MULTILINE)


_TEXT = {
    "pt": SPECIFICATION.read_text(encoding="utf-8"),
    "en": BUSINESS_RULES.read_text(encoding="utf-8"),
}


def _rules(text: str) -> dict[str, str]:
    """{rule ID: the rule's paragraph, up to the next rule or section}."""
    matches = list(_RULE.finditer(text))
    rules = {}
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        rules[match.group(1)] = re.split(r"^## ", text[match.start() : end], flags=re.MULTILINE)[0]
    return rules


_PT = _rules(_TEXT["pt"])
_EN = _rules(_TEXT["en"])
_CODE_NAME = dict(glossary_pairs())


def test_translation_has_the_same_rules_in_the_same_order() -> None:
    assert list(_EN) == list(_PT)


def test_translation_has_the_same_numbered_sections() -> None:
    assert _SECTION.findall(_TEXT["en"]) == _SECTION.findall(_TEXT["pt"])


@pytest.mark.parametrize("rule", list(_PT))
def test_translation_keeps_the_q_references_of_each_rule(rule: str) -> None:
    def references(paragraph: str) -> list[str]:
        brackets = re.findall(r"\[Q [^\]]+\]", paragraph)
        return [number for bracket in brackets for number in re.findall(r"\d+\.\d+", bracket)]

    assert references(_EN[rule]) == references(_PT[rule])


@pytest.mark.parametrize("rule", list(_PT))
def test_translation_cites_the_same_parameters_and_rules_in_each_rule(rule: str) -> None:
    parameters = set(section_13_table())

    def cited(paragraph: str, names: set[str]) -> tuple[list[str], list[str]]:
        found = re.findall(r"`([A-Z][A-Z0-9_]+)`", paragraph)
        return sorted(n for n in found if n in names), sorted(re.findall(r"RN-\d{3}", paragraph))

    pt_parameters, pt_rules = cited(_PT[rule], parameters)
    en_parameters, en_rules = cited(_EN[rule], set(section_13_table(BUSINESS_RULES)))
    assert en_parameters == sorted(_CODE_NAME[name] for name in pt_parameters)
    assert en_rules == pt_rules


def _digits(value: str) -> str:
    return "".join(re.findall(r"\d", value))


def test_section13_translation_has_every_parameter_with_the_same_value_and_rule() -> None:
    def table_with_rules(text: str) -> dict[str, tuple[str, str]]:
        section = re.split(r"^## 13\. ", text, maxsplit=1, flags=re.MULTILINE)[1]
        rows = re.findall(r"^\| `([A-Z_]+)` \| ([^|]+) \| (RN-\d{3}) \|", section, re.MULTILINE)
        return {name: (_digits(value), rule) for name, value, rule in rows}

    pt = table_with_rules(_TEXT["pt"])
    en = table_with_rules(_TEXT["en"])
    assert en == {_CODE_NAME[name]: value for name, value in pt.items()}


def test_translation_keeps_the_fixed_notice_of_rn807_identical() -> None:
    def notices(text: str) -> list[str]:
        return re.findall(r'^- (?:pt-BR|en): "([^"]+)"', text, flags=re.MULTILINE)

    assert notices(_EN["RN-807"]) == notices(_PT["RN-807"])
    assert len(notices(_PT["RN-807"])) == 2
