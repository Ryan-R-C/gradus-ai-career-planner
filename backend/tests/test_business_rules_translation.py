"""docs/business-rules.md against docs/regras-de-negocio.md, which is the source.

The English translation must keep, rule by rule, what can be checked without reading the prose:
the normative words (DEVE/MUST, NÃO DEVE/MUST NOT, PODE/MAY, NUNCA/NEVER), the parameters in the
order they are cited, the enum values, the numbers and operators, the rule references, the
`[Q x.y]` references, and the number of list items and table rows. Sections 1, 2, 4, 13 and 14
are compared through the glossary. What these tests cannot catch is a change of meaning in plain
prose; that is for the review of each change.
"""

import re
from collections import Counter

import pytest

from tests.specification import (
    BUSINESS_RULES,
    SPECIFICATION,
    glossary_pairs,
    section_4_model,
    section_13_table,
)

_TEXT = {
    "pt": SPECIFICATION.read_text(encoding="utf-8"),
    "en": BUSINESS_RULES.read_text(encoding="utf-8"),
}
_RULE = re.compile(r"^\*\*(RN-\d{3})\b[^\n]*", re.MULTILINE)
_SECTION = re.compile(r"^## (\d+)\.", re.MULTILINE)
_CODE_NAME = dict(glossary_pairs())
_PARAMETERS = {"pt": set(section_13_table()), "en": set(section_13_table(BUSINESS_RULES))}
_ENUM_VALUES = {
    "pt": {rules for rules, _ in glossary_pairs() if rules.isupper()} - _PARAMETERS["pt"],
    "en": {code for rules, code in glossary_pairs() if rules.isupper()} - _PARAMETERS["en"],
}
_NORMATIVE = {
    "pt": {"NÃO DEVE": "MUST NOT", "DEVE": "MUST", "PODE": "MAY", "NUNCA": "NEVER"},
    "en": {"MUST NOT": "MUST NOT", "MUST": "MUST", "MAY": "MAY", "NEVER": "NEVER"},
}
_OPERATORS = "≥≤<>=×−→"


def _section(text: str, number: int) -> str:
    return re.split(rf"^## {number}\. ", text, maxsplit=1, flags=re.MULTILINE)[1].split("\n## ")[0]


def _rules(text: str) -> dict[str, str]:
    """{rule ID: the rule's paragraph, up to the next rule or section}."""
    matches = list(_RULE.finditer(text))
    rules = {}
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        rules[match.group(1)] = re.split(r"^## ", text[match.start() : end], flags=re.MULTILINE)[0]
    return rules


_RULES = {language: _rules(text) for language, text in _TEXT.items()}
_IDS = list(_RULES["pt"])


def _normative(paragraph: str, language: str) -> Counter[str]:
    words = _NORMATIVE[language]
    found = re.findall(
        r"\b(" + "|".join(sorted(words, key=len, reverse=True)) + r")M?\b", paragraph
    )
    return Counter(words[word] for word in found)


def _parameters(paragraph: str, language: str) -> list[str]:
    names = [n for n in re.findall(r"`([A-Z][A-Z0-9_]+)`", paragraph) if n in _PARAMETERS[language]]
    return [_CODE_NAME[n] for n in names] if language == "pt" else names


def _enum_values(paragraph: str, language: str) -> Counter[str]:
    found = [
        w for w in re.findall(r"\b[A-Z][A-Z0-9_]+\b", paragraph) if w in _ENUM_VALUES[language]
    ]
    return Counter(_CODE_NAME[w] for w in found) if language == "pt" else Counter(found)


def _shape(paragraph: str) -> tuple[Counter[str], Counter[str], int, int, list[str], list[str]]:
    without_ids = re.sub(r"RN-\d{3}|\[Q [^\]]+\]", "", paragraph)
    return (
        Counter(re.findall(r"\d+(?:\.\d+)?", without_ids)),
        Counter(c for c in paragraph if c in _OPERATORS),
        len(re.findall(r"^(?:- |\d+\. )", paragraph, flags=re.MULTILINE)),
        len(re.findall(r"^\|", paragraph, flags=re.MULTILINE)),
        re.findall(r"RN-\d{3}", paragraph),
        re.findall(r"\[Q [^\]]+\]", paragraph),
    )


def test_translation_has_the_same_rules_in_the_same_order() -> None:
    assert list(_RULES["en"]) == _IDS


def test_translation_has_the_same_numbered_sections() -> None:
    assert _SECTION.findall(_TEXT["en"]) == _SECTION.findall(_TEXT["pt"])


@pytest.mark.parametrize("rule", _IDS)
def test_translation_keeps_the_normative_words_of_each_rule(rule: str) -> None:
    assert _normative(_RULES["en"][rule], "en") == _normative(_RULES["pt"][rule], "pt")


@pytest.mark.parametrize("rule", _IDS)
def test_translation_cites_the_same_parameters_in_the_same_order(rule: str) -> None:
    assert _parameters(_RULES["en"][rule], "en") == _parameters(_RULES["pt"][rule], "pt")


@pytest.mark.parametrize("rule", _IDS)
def test_translation_keeps_the_enum_values_of_each_rule(rule: str) -> None:
    assert _enum_values(_RULES["en"][rule], "en") == _enum_values(_RULES["pt"][rule], "pt")


@pytest.mark.parametrize("rule", _IDS)
def test_translation_keeps_numbers_operators_lists_tables_and_references(rule: str) -> None:
    assert _shape(_RULES["en"][rule]) == _shape(_RULES["pt"][rule])


def test_translation_keeps_the_fixed_notice_of_rn807_identical() -> None:
    def notices(paragraph: str) -> list[str]:
        return re.findall(r'^- (?:pt-BR|en): "([^"]+)"', paragraph, flags=re.MULTILINE)

    assert notices(_RULES["en"]["RN-807"]) == notices(_RULES["pt"]["RN-807"])
    assert len(notices(_RULES["pt"]["RN-807"])) == 2


# ---------------------------------------------------------------- sections outside the rules


def test_translation_of_section_1_has_one_row_per_term() -> None:
    def rows(text: str) -> int:
        return len(re.findall(r"^\| ", _section(text, 1), flags=re.MULTILINE))

    assert rows(_TEXT["en"]) == rows(_TEXT["pt"])


@pytest.mark.parametrize("table", ["2.1", "2.2", "2.3", "2.4"])
def test_translation_of_section_2_keeps_each_table_row(table: str) -> None:
    def rows(text: str, language: str) -> list[tuple[list[str], list[str]]]:
        part = re.split(rf"^### {re.escape(table)} ", text, maxsplit=1, flags=re.MULTILINE)[1]
        lines = re.findall(r"^\|.*", part.split("\n### ")[0].split("\n## ")[0], re.MULTILINE)
        return [
            (
                sorted(_enum_values(line, language).elements()),
                re.findall(r"\d+(?:\.\d+)?", re.sub(r"RN-\d{3}", "", line)),
            )
            for line in lines[2:]
        ]

    assert rows(_TEXT["en"], "en") == rows(_TEXT["pt"], "pt")


def test_translation_of_section_4_has_every_entity_field_and_enum_value() -> None:
    """Entities and fields in the same order, through the glossary; same enum values per field."""
    rules_model = section_4_model()
    english_model = section_4_model(BUSINESS_RULES)

    def code_field(entity: str, field: str) -> str:
        return _CODE_NAME.get(f"{entity}.{field}", f"{entity}.{field}").split(".")[-1]

    expected = {
        _CODE_NAME[entity]: (
            [code_field(entity, field) for field in fields],
            [sorted(_enum_values(kind, "pt").elements()) for kind in fields.values()],
        )
        for entity, fields in rules_model.items()
    }
    found = {
        entity: (
            list(fields),
            [sorted(_enum_values(kind, "en").elements()) for kind in fields.values()],
        )
        for entity, fields in english_model.items()
    }
    assert list(found) == list(expected)
    assert found == expected


def test_section13_translation_has_every_parameter_with_the_same_value_and_rule() -> None:
    def value(text: str, language: str) -> object:
        if "·" in text:
            pairs = re.findall(r"([A-Z]+) (\d+)", text)
            return {(_CODE_NAME[k] if language == "pt" else k): int(v) for k, v in pairs}
        thousands, decimal = (".", ",") if language == "pt" else (",", ".")
        numbers = []
        for raw in re.findall(r"\d[\d.,]*\d|\d", text):
            if re.fullmatch(rf"\d{{1,3}}(?:{re.escape(thousands)}\d{{3}})+", raw):
                raw = raw.replace(thousands, "")
            numbers.append(float(raw.replace(decimal, ".")))
        return numbers

    def table(language: str) -> dict[str, tuple[object, str]]:
        rows = re.findall(
            r"^\| `([A-Z_]+)` \| ([^|]+) \| (RN-\d{3}) \|",
            _section(_TEXT[language], 13),
            flags=re.MULTILINE,
        )
        return {
            (_CODE_NAME[name] if language == "pt" else name): (value(raw, language), rule)
            for name, raw, rule in rows
        }

    assert list(table("en")) == list(table("pt"))
    assert table("en") == table("pt")


def test_translation_of_section_14_has_the_same_items() -> None:
    def items(text: str) -> int:
        title, items_paragraph = _section(text, 14).strip().split("\n\n")[:2]
        assert title
        return len(items_paragraph.split(";"))

    assert items(_TEXT["en"]) == items(_TEXT["pt"])
