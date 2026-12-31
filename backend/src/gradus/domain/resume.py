"""Resume types of the domain (docs/business-rules.md, section 5: RN-201 to RN-204).

Why a resume is refused (RN-201 to RN-203), the anonymizer's marker types (RN-204) and the result
of the language detection (RN-203). The pure decisions over them come in task 04.3. Each enum
member's value is its own name. Standard library only.
"""

import re
from dataclasses import dataclass
from enum import StrEnum


class RejectionReason(StrEnum):
    """Why a resume is refused before anonymization; each reason has its own message (RN-201 to
    RN-203).

    FORMAT_NOT_ACCEPTED: neither PDF, DOCX nor pasted text, by the content (RN-201).
    PDF_WITHOUT_TEXT: a PDF without extractable text, such as a scan; the message asks for DOCX or
    pasted text (RN-201).
    TOO_MANY_PAGES: more than `MAX_RESUME_PAGES` pages (RN-202).
    TOO_MANY_CHARACTERS: more than `MAX_RESUME_CHARACTERS` characters of extracted text (RN-202).
    LANGUAGE_NOT_ACCEPTED: a language other than Portuguese or English (RN-203).
    LANGUAGE_UNCERTAIN: a confidence below `MIN_LANGUAGE_CONFIDENCE` (RN-203).
    """

    FORMAT_NOT_ACCEPTED = "FORMAT_NOT_ACCEPTED"
    PDF_WITHOUT_TEXT = "PDF_WITHOUT_TEXT"
    TOO_MANY_PAGES = "TOO_MANY_PAGES"
    TOO_MANY_CHARACTERS = "TOO_MANY_CHARACTERS"
    LANGUAGE_NOT_ACCEPTED = "LANGUAGE_NOT_ACCEPTED"
    LANGUAGE_UNCERTAIN = "LANGUAGE_UNCERTAIN"


_MARKER_PATTERNS: dict[str, str] = {
    "NAME": "[NOME]",
    "EMAIL": "[EMAIL]",
    "PHONE": "[TELEFONE]",
    "ADDRESS": "[ENDERECO]",
    "DOCUMENT": "[DOCUMENTO]",
    "BIRTH": "[NASCIMENTO]",
    "LINK": "[LINK_n]",
}
"""RN-204: the marker of each type, exactly as the rule's table writes it (not translated)."""


class MarkerType(StrEnum):
    """RN-204: the kind of personal data the anonymizer replaces, one per row of the table.

    NAME: the person's name, anywhere in the text. EMAIL. PHONE. ADDRESS: street, number and
    postal code (city and state stay). DOCUMENT: CPF, RG, CNH, passport and professional
    registration numbers. BIRTH: date of birth and age. LINK: a URL, numbered (RN-206).

    The table is closed as RN-204 stands. Q-04-6 (b) asks for a marker for sensitive data in the
    header (marital status, children, nationality...); it waits for the rule change in #116.

    The code names are English; the text that goes into the anonymized text is the rule's marker
    (`pattern`, `marker()`), which is not translated.
    """

    NAME = "NAME"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    ADDRESS = "ADDRESS"
    DOCUMENT = "DOCUMENT"
    BIRTH = "BIRTH"
    LINK = "LINK"

    @property
    def pattern(self) -> str:
        """RN-204: the marker as the table writes it; `[LINK_n]` for LINK."""
        return _MARKER_PATTERNS[self.value]

    def marker(self, number: int | None = None) -> str:
        """RN-204 and RN-206: the text that replaces the datum.

        LINK takes the link's number in the session, from 1 (`[LINK_1]`); the other types are not
        numbered and take no number.
        """
        if self is MarkerType.LINK:
            if number is None:
                raise ValueError("a LINK marker needs a number from 1 (RN-206)")
            if isinstance(number, bool) or not isinstance(number, int):
                raise TypeError("a LINK marker number must be an int (RN-206)")
            if number < 1:
                raise ValueError("a LINK marker needs a number from 1 (RN-206)")
            return f"[LINK_{number}]"
        if number is not None:
            raise ValueError(f"the {self.value} marker is not numbered (RN-204)")
        return self.pattern


_ISO_639_1 = re.compile(r"[a-z]{2}")


@dataclass(frozen=True, slots=True, kw_only=True)
class LanguageDetection:
    """RN-203: the language detected in the extracted text and the detector's confidence.

    `language` is the ISO 639-1 code in lowercase (`"pt"`, `"en"`, `"es"`...), so that a language
    other than Portuguese or English can be told apart; None when the detector could not tell one.
    `confidence` goes from 0 to 1. Deciding whether the resume goes on is task 04.3's.
    """

    language: str | None
    confidence: float

    def __post_init__(self) -> None:
        if self.language is not None and not _ISO_639_1.fullmatch(self.language):
            raise ValueError("language must be an ISO 639-1 code in lowercase, or None")
        if not (0.0 <= self.confidence <= 1.0):  # also refuses NaN
            raise ValueError("confidence must go from 0 to 1")
