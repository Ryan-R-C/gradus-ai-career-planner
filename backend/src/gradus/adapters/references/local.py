"""Adapter for the `References` port: reads the local copies and builds in-memory indexes.

The files and columns are the ones `scripts/download_references.py` writes (task 02.4):

- CBO occupation: `cbo/occupations.csv`, column `code` (the 6 digits of the CODIGO column of
  `cbo2002-ocupacao.csv`). Families and synonyms are not occupations and are left out;
- ESCO occupation: `esco/occupations_pt.csv` and `esco/occupations_en.csv`, column `uri`;
- ESCO skill: `esco/skills_pt.csv` and `esco/skills_en.csv`, column `uri`.

No normalization: ADR 0003 sets the canonical form of each code, and the script already writes
it that way. Each index is read on the first lookup and kept in memory; a missing copy only
fails when that index is queried.
"""

import csv
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Final

from gradus.domain.models import ReferenceSystem
from gradus.ports.references import MissingLocalCopy, References

_COMMAND = "uv run python scripts/download_references.py"
_LANGUAGES: Final = ("pt", "en")

_CBO_OCCUPATION: Final = "CBO occupation"
_ESCO_OCCUPATION: Final = "ESCO occupation"
_ESCO_SKILL: Final = "ESCO skill"

_FILES: Final[Mapping[str, tuple[tuple[str, str], ...]]] = MappingProxyType(
    {
        _CBO_OCCUPATION: (("cbo/occupations.csv", "code"),),
        _ESCO_OCCUPATION: tuple(
            (f"esco/occupations_{language}.csv", "uri") for language in _LANGUAGES
        ),
        _ESCO_SKILL: tuple((f"esco/skills_{language}.csv", "uri") for language in _LANGUAGES),
    }
)
"""File and identifier column of each index."""

_OCCUPATION_INDEX: Final[Mapping[ReferenceSystem, str]] = MappingProxyType(
    {ReferenceSystem.CBO: _CBO_OCCUPATION, ReferenceSystem.ESCO: _ESCO_OCCUPATION}
)


class LocalReferences(References):
    """`References` over the copies' directory (usually `dados/referencias/`)."""

    def __init__(self, directory: Path) -> None:
        self._directory = Path(directory)
        self._indexes: dict[str, frozenset[str]] = {}

    def exists(self, system: ReferenceSystem, identifier: str) -> bool:
        """RN-404: the occupation is in the system's local copy, exactly as written."""
        system = ReferenceSystem(system)
        if system not in _OCCUPATION_INDEX:
            raise ValueError(f"{system.value} has no local copy; only ESCO and CBO do")
        return self._contains(_OCCUPATION_INDEX[system], identifier)

    def esco_skill_exists(self, uri: str) -> bool:
        """RN-404: the skill is in the ESCO local copy, exactly as written."""
        return self._contains(_ESCO_SKILL, uri)

    def _contains(self, index: str, identifier: object) -> bool:
        if not isinstance(identifier, str):
            raise ValueError(f"identifier must be text: {type(identifier).__name__}")
        if index not in self._indexes:
            self._indexes[index] = self._load(index)
        return identifier in self._indexes[index]

    def _load(self, index: str) -> frozenset[str]:
        identifiers: set[str] = set()
        for relative, column in _FILES[index]:
            path = self._directory / relative
            if not path.is_file():
                raise MissingLocalCopy(
                    f"RN-404: the local copy ({index}) is not in {self._directory} "
                    f"({relative} is missing). Generate it with `{_COMMAND}` (RN-405)."
                )
            with path.open(encoding="utf-8", newline="") as file:
                reader = csv.DictReader(file)
                if column not in (reader.fieldnames or []):
                    raise MissingLocalCopy(
                        f"RN-404: {path} has no {column!r} column; the local copy ({index}) is "
                        f"incomplete. Generate it again with `{_COMMAND}` (RN-405)."
                    )
                identifiers.update(row[column] for row in reader if row[column])
        return frozenset(identifiers)
