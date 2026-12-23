"""Adapter for the `TextCatalog` port over the interface's translation files (RN-812; ADR 0004).

The backend reads the same files as the frontend, `frontend/src/i18n/pt-BR.json` and
`frontend/src/i18n/en.json`, so a fixed text such as RN-807's notice has a single source. The
format is react-i18next's default: nested objects, whose names join with "." into the key, and
`{{name}}` placeholders. A backend text uses only those: i18next's formatters, plurals and
nesting are not supported, and a text that uses them fails when it is asked for. Each file is
read on the first text asked in its language and kept in memory.

The default directory is the repository's `frontend/src/i18n/`, found from this file. It is not
in `config.py`, which holds only the section 13 parameters, each with its row in the glossary:
the directory is a deployment detail, and whoever composes the application may pass another.
"""

import json
import re
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Final

from gradus.ports.text_catalog import (
    TEXT_LANGUAGES,
    InvalidTextCatalog,
    MissingText,
    TextCatalog,
    TextLanguage,
    TextParameterError,
)

DEFAULT_DIRECTORY: Final = Path(__file__).resolve().parents[5] / "frontend" / "src" / "i18n"
"""The repository's `frontend/src/i18n/` (this file is in `backend/src/gradus/adapters/texts/`)."""

_PLACEHOLDER: Final = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_SEPARATOR: Final = "."


class JsonTextCatalog(TextCatalog):
    """`TextCatalog` over a directory with one `<language>.json` file per language."""

    def __init__(self, directory: Path = DEFAULT_DIRECTORY) -> None:
        self._directory = Path(directory)
        self._catalogs: dict[str, Mapping[str, object]] = {}

    def text(self, key: str, language: TextLanguage, **params: str | int) -> str:
        """RN-812: the key's text in the language, with its placeholders filled in one pass."""
        template = self._template(key, language)
        names = set(_PLACEHOLDER.findall(template))
        missing = sorted(names - params.keys())
        unknown = sorted(params.keys() - names)
        if missing or unknown:
            raise TextParameterError(
                f"{key!r} in {language}: missing parameters {missing}, "
                f"unknown parameters {unknown}"
            )
        return _PLACEHOLDER.sub(lambda match: str(params[match.group(1)]), template)

    def _template(self, key: str, language: str) -> str:
        if language not in TEXT_LANGUAGES:
            raise ValueError(f"no catalog for language {language!r}; use one of {TEXT_LANGUAGES}")
        if language not in self._catalogs:
            self._catalogs[language] = self._load(language)
        catalog = self._catalogs[language]
        if key not in catalog:
            raise MissingText(f"no text for key {key!r} in {language}")
        value = catalog[key]
        if not isinstance(value, str):
            raise InvalidTextCatalog(f"{self._path(language)}: the value of {key!r} is not a text")
        if value.count("{{") != len(_PLACEHOLDER.findall(value)):
            raise InvalidTextCatalog(
                f"{self._path(language)}: {key!r} has a placeholder other than {{{{name}}}}"
            )
        return value

    def _path(self, language: str) -> Path:
        return self._directory / f"{language}.json"

    def _load(self, language: str) -> Mapping[str, object]:
        path = self._path(language)
        if not path.is_file():
            raise InvalidTextCatalog(f"{path} is missing: there is no catalog for {language}")
        try:
            tree = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_names)
        except ValueError as error:
            raise InvalidTextCatalog(f"{path} cannot be read: {error}") from None
        if not isinstance(tree, dict):
            raise InvalidTextCatalog(f"{path} must hold a JSON object")
        flat: dict[str, object] = {}
        _flatten(tree, "", flat, path)
        return MappingProxyType(flat)


def _unique_names(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """`object_pairs_hook` that refuses a name repeated in the same object."""
    names: dict[str, object] = {}
    for name, value in pairs:
        if name in names:
            raise ValueError(f"duplicate key {name!r}")
        names[name] = value
    return names


def _flatten(tree: Mapping[str, object], prefix: str, flat: dict[str, object], path: Path) -> None:
    """Joins the nested names with "." into the keys; a name with a "." would be ambiguous."""
    for name, value in tree.items():
        key = f"{prefix}{name}"
        if _SEPARATOR in name:
            raise InvalidTextCatalog(f"{path}: {key!r} has a {_SEPARATOR!r} inside a name")
        if isinstance(value, dict):
            _flatten(value, f"{key}{_SEPARATOR}", flat, path)
        else:
            flat[key] = value
