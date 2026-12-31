"""Resume types of the domain (docs/business-rules.md, section 5: RN-201 to RN-204).

Why a resume is refused (RN-201 to RN-203), the anonymizer's marker types (RN-204), the result
of the language detection (RN-203) and the pure decisions over them (task 04.3). Each enum
member's value is its own name. Standard library only.

The decisions return a value instead of raising: `RejectionReason` when the resume is refused,
`None` (or the `ContentLanguage`) when it goes on. A refusal is an expected outcome with its own
message, not an error; `ValueError` is kept for arguments no caller should send. The limits come
as keyword arguments from `Parameters` (section 13), never as constants here.
"""

import math
import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum

from gradus.domain.models import ContentLanguage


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


_VISIBLE_CATEGORIES = frozenset({"L", "N", "P", "S"})
"""Unicode major categories counted as visible: letters, numbers, punctuation and symbols.

Separators (Z: spaces, line and paragraph separators), control and format characters (C: such as
NUL, form feed, zero-width space and the byte order mark, plus unassigned and private use code
points) and lone combining marks (M) are not visible on their own.
"""


def _is_visible(character: str) -> bool:
    return unicodedata.category(character)[0] in _VISIBLE_CATEGORIES


def check_extractable_text(text: str) -> RejectionReason | None:
    """RN-201 (partial): a PDF whose extracted text has no visible character is refused as a scan.

    Returns `PDF_WITHOUT_TEXT` when no character of `text` is a letter, number, punctuation mark or
    symbol; `None` otherwise. Only the absence of any visible character is decided here; the
    minimum of characters per page for a partially scanned PDF (Q-04-5, option (b)) waits for its
    N to become a section 13 parameter (rule question #129); the PDF reader (task 04.5) applies
    only this check.
    Which reason an empty DOCX or empty pasted text gets is rule question #117; until it is
    answered, this check is only applied to PDF text.
    """
    if any(_is_visible(character) for character in text):
        return None
    return RejectionReason.PDF_WITHOUT_TEXT


def check_size(
    pages: int | None, characters: int, *, max_pages: int, max_characters: int
) -> RejectionReason | None:
    """RN-202: up to `max_pages` pages and `max_characters` characters of extracted text.

    `pages` is None for a format without pages (DOCX and pasted text), which is checked only by the
    character limit (Q-04-4, option (a)). Exactly the maximum goes on. When both limits are
    exceeded, `TOO_MANY_PAGES` is returned, so the result does not depend on anything but the
    arguments.
    """
    if (pages is not None and pages < 0) or characters < 0:
        raise ValueError("pages and characters cannot be negative")
    if pages is not None and pages > max_pages:
        return RejectionReason.TOO_MANY_PAGES
    if characters > max_characters:
        return RejectionReason.TOO_MANY_CHARACTERS
    return None


_ACCEPTED_LANGUAGES: dict[str, ContentLanguage] = {
    "pt": ContentLanguage.PT,
    "en": ContentLanguage.EN,
}
"""RN-203: the ISO 639-1 codes that go on, and the content language each becomes."""


def decide_language(
    detection: LanguageDetection, *, min_confidence: float
) -> ContentLanguage | RejectionReason:
    """RN-203: Portuguese or English go on; another language, or a confidence below
    `min_confidence`, is refused.

    A confidence below the minimum, or no language detected, is `LANGUAGE_UNCERTAIN`, whatever
    language the detector named: the detection is not trusted then. With enough confidence, a
    language other than pt or en is `LANGUAGE_NOT_ACCEPTED`. A confidence equal to the minimum
    goes on.
    """
    if math.isnan(min_confidence) or not (0.0 <= min_confidence <= 1.0):
        raise ValueError("min_confidence must go from 0 to 1")
    if detection.language is None or detection.confidence < min_confidence:
        return RejectionReason.LANGUAGE_UNCERTAIN
    accepted = _ACCEPTED_LANGUAGES.get(detection.language)
    if accepted is None:
        return RejectionReason.LANGUAGE_NOT_ACCEPTED
    return accepted
