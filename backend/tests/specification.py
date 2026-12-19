"""Reads the parts of the documentation that the tests check the code against.

- docs/business-rules.md: the specification, in English, with the code's names (the source of the
  rules).
- docs/regras-de-negocio.md: its Portuguese translation, with the Portuguese rules names. The
  section 4 and section 13 readers default to it, because the glossary maps those names.
- docs/glossary.md and docs/glossary.pt-BR.md: each name the rules use mapped to the name in
  the code. Every identifier row has the form "| `rules name` | `code name` |".
"""

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs"
BUSINESS_RULES = DOCS / "business-rules.md"
PORTUGUESE_RULES = DOCS / "regras-de-negocio.md"
GLOSSARY = DOCS / "glossary.md"
GLOSSARY_PT_BR = DOCS / "glossary.pt-BR.md"

_IDENTIFIER_ROW = re.compile(r"^\| `([^`]+)` \| `([^`]+)` \|", re.MULTILINE)


def section_13_table(path: Path = PORTUGUESE_RULES) -> dict[str, str]:
    """Section 13 parameters of a rules document: {name: initial value as written}."""
    text = path.read_text(encoding="utf-8")
    section = re.split(r"^## 13\. ", text, maxsplit=1, flags=re.MULTILINE)[1].split("\n## ", 1)[0]
    rows = re.findall(r"^\| `([A-Z_]+)` \| ([^|]+) \|", section, flags=re.MULTILINE)
    return {name: value.strip() for name, value in rows}


def glossary_pairs(path: Path = GLOSSARY) -> list[tuple[str, str]]:
    """Every (rules name, code name) identifier row of a glossary file, in order."""
    return _IDENTIFIER_ROW.findall(path.read_text(encoding="utf-8"))


def parameter_names() -> dict[str, str]:
    """{code name: rules name} for the section 13 parameters listed in the glossary."""
    table = section_13_table()
    return {code: rules for rules, code in glossary_pairs() if rules in table}


def _split_top_level(text: str) -> list[str]:
    """Splits on commas that are not inside braces or brackets."""
    parts, depth, current = [], 0, ""
    for character in text:
        if character in "{[":
            depth += 1
        elif character in "}]":
            depth -= 1
        if character == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += character
    return [*parts, current]


def section_4_model(path: Path = PORTUGUESE_RULES) -> dict[str, dict[str, str]]:
    """Section 4's data model: {entity: {field: type as written, or "" without a type}}.

    Reads the `text` block of section 4: an entity starts at column 0, and its fields are the
    indented lines, several per line when separated by commas (`inicio, fim: int`). Comments
    (`# ...`) are ignored.
    """
    text = path.read_text(encoding="utf-8")
    section = re.split(r"^## 4\. ", text, maxsplit=1, flags=re.MULTILINE)[1].split("\n## ", 1)[0]
    block = section.split("```text\n", 1)[1].split("```", 1)[0]
    model: dict[str, dict[str, str]] = {}
    entity = ""
    for raw_line in block.splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if not line.startswith(" "):
            entity = line.strip()
            model[entity] = {}
            continue
        for part in _split_top_level(line.strip()):
            name, _, kind = part.partition(":")
            model[entity][name.strip()] = kind.strip()
    return model


def section_4_enum_values() -> set[str]:
    """Every value of an `A | B | C` union in section 4, except `None` and the `GEN_n` IDs."""
    values: set[str] = set()
    for fields in section_4_model().values():
        for kind in fields.values():
            for union in re.findall(r"\b[A-Z][A-Z0-9_]*\b(?:\s*\|\s*\b[A-Z][A-Z0-9_]*\b)+", kind):
                values.update(v.strip() for v in union.split("|"))
    return {v for v in values if v != "None" and not re.fullmatch(r"GEN_\d", v)}
