"""Reads the parts of the documentation that the tests check the code against.

- docs/regras-de-negocio.md: the specification, in Portuguese (the source of the rules).
- docs/business-rules.md: its English translation, with the code's names.
- docs/glossary.md and docs/glossary.pt-BR.md: each name the rules use mapped to the name in
  the code. Every identifier row has the form "| `rules name` | `code name` |".
"""

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs"
SPECIFICATION = DOCS / "regras-de-negocio.md"
BUSINESS_RULES = DOCS / "business-rules.md"
GLOSSARY = DOCS / "glossary.md"
GLOSSARY_PT_BR = DOCS / "glossary.pt-BR.md"

_IDENTIFIER_ROW = re.compile(r"^\| `([^`]+)` \| `([^`]+)` \|", re.MULTILINE)


def section_13_table(path: Path = SPECIFICATION) -> dict[str, str]:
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
