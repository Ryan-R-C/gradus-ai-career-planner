"""Port for the fixed texts: the interface's translation files (RN-812; ADR 0004)."""

from typing import Final, Literal, Protocol

TextLanguage = Literal["pt-BR", "en"]
"""The interface languages (RN-105), named like the translation files. Section 4's
`Account.interface_language` values map to them as PT_BR -> "pt-BR" and EN -> "en"; the
caller that holds an account converts."""

TEXT_LANGUAGES: Final[tuple[TextLanguage, ...]] = ("pt-BR", "en")


class MissingText(LookupError):
    """The key has no text in the language's catalog."""


class TextParameterError(ValueError):
    """The parameters do not match the text's placeholders: one is missing or unknown."""


class InvalidTextCatalog(RuntimeError):
    """A translation file is missing or malformed, or the key's value is not a usable text.

    It lives in the port, not in the adapter, so use cases can handle it.
    """


class TextCatalog(Protocol):
    """The fixed texts the backend shows (plan, exports and neutral templates), in pt-BR and en.

    Keys join nested names with "." (`plan.sections.gap_map`). A text may have `{{name}}`
    placeholders; the parameters fill them, exactly: a missing or unknown parameter raises
    `TextParameterError`. The text comes back as it is in the catalog, not escaped.
    """

    def text(self, key: str, language: TextLanguage, **params: str | int) -> str:
        """RN-812: the key's fixed text in `language`, with its placeholders filled.

        Raises `MissingText` for an unknown key, `TextParameterError` for parameters that do not
        match, `InvalidTextCatalog` when the catalog cannot be read, and `ValueError` for a
        language outside `TEXT_LANGUAGES`.
        """
        ...
