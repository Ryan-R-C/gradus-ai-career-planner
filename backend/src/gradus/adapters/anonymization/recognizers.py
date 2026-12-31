"""Gradus's own Presidio recognizers for phone numbers and documents (RN-204; task 04.8) and for
address, birth date and age (RN-204, RN-210; task 04.9); stage 4, technical decisions 6 and 7.

RN-204 replaces "CPF, RG, CNH, passport and professional registration numbers" with `[DOCUMENTO]`
and the phone number with `[TELEFONE]`. Decision 6 splits them in two kinds:

- **By layout** (the number alone says what it is): CPF (`CpfRecognizer`), RG (`RgRecognizer`)
  and phone number (`PhoneRecognizer`). A word before the number on the same line ("CPF",
  "RG", "Telefone", "Phone"...) only raises the score, which decides between two recognizers
  that found the same span (a bare 11-digit number is shaped like a CPF and like a mobile
  number).
- **By context word** (`ContextDocumentRecognizer`): CNH, passport and professional registration
  have no layout of their own (a CNH is 9 to 11 digits, a passport two letters and six digits),
  so they are only recognized after a word that names them.

The professional registration has no list of councils: RN-204 and the stage 4 plan name none, and
golden rule 4 says not to write them from memory. It is recognized in two generic ways: after a
registration word ("registro profissional", "registro no conselho", "número de registro",
"inscrição", "professional registration", "registration number", "license number"), or after an
uppercase acronym joined by `-`, `/` or a space to a Brazilian state abbreviation
("XXXX-SP 123456", "XXX/RJ 12345", "XXX SP 12345") or to a numbered region ("XXX 06/123456"),
the usual ways a council registration is written; a bare "registro" or "registration" before a
number counts too. A lone year or a year range after the word or the acronym is not a
registration ("Inscrição: 2019 a 2022"). Only the number becomes
`[DOCUMENTO]`; the words and the acronym stay, because they are context, not personal data.

The CPF check digits are not required: a mistyped CPF is still personal data. They only raise
the score of a bare 11-digit number, so that a valid CPF wins over a mobile number of the same
shape and an invalid one loses to it.

Scores (deterministic; the anonymizer keeps the longer span, then the higher score, then
DOCUMENT before PHONE, decision 7): a word before the number 0.95; a punctuated layout 0.85; a
mobile number without area code 0.6; bare digits from 0.3 to 0.55.

What stays (RN-204: dates of experience and education, and numbers that give context): periods
("2019-2022", "03/2021 a 06/2026"), versions ("Python 3.12.1"), team sizes and plain numbers
("1.500", "1.200.000") have no layout here. Two shapes are refused on purpose: an 8-digit local
number ("3123-4567") is only a phone after a phone word, because it is shaped like a period; and
an area code followed by a year range ("17 2021-2023") is not a phone.

Unicode (H1 of the 04.8 privacy review): every recognizer and the final check run on a folded
copy of the text (`fold`), one character for one character, so the offsets found on the copy
are the offsets of the original: Unicode dashes (U+2010 to U+2015, U+2212) become "-", Unicode
spaces (no-break, narrow no-break, thin and the other U+2000 spaces) become " ", fullwidth forms
become their ASCII character and any other decimal digit becomes its ASCII digit. The classes
of the patterns stay ASCII.

A context word may be on the line before its number, with only whitespace (and a colon) between
them ("Passaporte\nFX123456"). "mobile" and "cell" are also technology words, so they only
count when a colon or a number sign follows them ("Mobile: ...").

Out of scope: US and other numbers without a country code ("(555) 010-1234" is refused by the
final check, a 7-digit "555-0101" is not caught), and a council acronym followed directly by the
number with no state ("XXX 123456"), which is rule question #134.

Address, birth date and age (task 04.9; see the sections at the end): `AddressRecognizer` takes
street, number (with its complement: "apto 12", "bloco B", "casa 2", "Apt 4B", "Suite 210") and
postal code to `[ENDERECO]`; the neighbourhood, the city and the state stay (RN-204 lists only
street, number and postal code). A street needs its type before the name ("Rua", "Av.",
"Travessa", "Alameda"... capitalized or uppercase, never lowercase) or its suffix after it
("Street", "Ave", "Road", "Lane"...), and a number (or "s/n"); a number that starts a year
range or is followed by a measure ("892 km") is not one. A CEP is recognized by its 5-3 layout
("01310-100", "01.310-100") or in any layout after "CEP", "código postal", "postal code" or "ZIP"
(a five-digit ZIP too). `BirthRecognizer` takes the date of birth and the age to `[NASCIMENTO]`,
only by context (RN-210: the age is removed, never used): a full date ("12/03/1990", "1990-03-12",
"12 de março de 1990", "March 12, 1990") after a birth word on the same line, within 40
characters and with no digit in between, or on the line after it; a month and year or a lone
year only right after the birth word ("Ano de nascimento: 1990"); an age with its own words ("32
anos de idade", "32 years old"), after an age label ("Idade: 32", "Age: 32", "Aged 32") or said
of oneself at the end of a sentence or item ("tenho 32 anos.", "I am 32,"). The labels stay.
"5 anos de experiência", "há 3 anos" and the dates of experience and education stay.

No recognizer logs, writes or keeps text (RN-804, RN-208); Presidio's base class only logs the
recognizer's name when it is loaded.
"""

import re
import unicodedata
from collections.abc import Iterator
from functools import cache
from typing import Final

from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts

from gradus.domain.resume import MarkerType

DOCUMENT_ENTITY: Final = MarkerType.DOCUMENT.value
PHONE_ENTITY: Final = MarkerType.PHONE.value
ADDRESS_ENTITY: Final = MarkerType.ADDRESS.value
BIRTH_ENTITY: Final = MarkerType.BIRTH.value

CONTEXT_SCORE: Final = 0.95
LAYOUT_SCORE: Final = 0.85
LOCAL_MOBILE_SCORE: Final = 0.6
VALID_BARE_CPF_SCORE: Final = 0.55
BARE_PHONE_SCORE: Final = 0.5
INVALID_BARE_CPF_SCORE: Final = 0.45
BARE_RG_SCORE: Final = 0.4
OTHER_BARE_PHONE_SCORE: Final = 0.3

# ---------------------------------------------------------------- Unicode folding

UNICODE_DASHES: Final = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63"
"""Hyphens and dashes written in place of "-" (U+2010 to U+2015, the minus sign U+2212 and the
small forms)."""

UNICODE_SPACES: Final = (
    "\u00a0\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000"
)
"""Spaces written in place of " " (no-break U+00A0, thin U+2009, narrow no-break U+202F and the
other typographic spaces)."""

_FULLWIDTH: Final = range(0xFF01, 0xFF5F)


@cache
def _fold_character(character: str) -> str:
    if character.isascii():
        return character
    if character in UNICODE_DASHES:
        return "-"
    if character in UNICODE_SPACES:
        return " "
    if ord(character) in _FULLWIDTH:
        return chr(ord(character) - 0xFEE0)
    digit = unicodedata.decimal(character, None)
    return str(digit) if digit is not None else character


def fold(text: str) -> str:
    """H1: a copy of `text` with Unicode dashes, spaces, fullwidth forms and digits made ASCII,
    one character for one character, so an offset on the copy is an offset on `text`."""
    return "".join(_fold_character(c) for c in text)


# ---------------------------------------------------------------- shared pieces

_CONTEXT_WINDOW: Final = 30
"""How many characters before a number, on the same line, are searched for a context word."""

_SEPARATOR: Final = r"[ \t.\-]"
"""One separator between groups of digits, never a line break."""

_STATES: Final = "AC|AL|AP|AM|BA|CE|DF|ES|GO|MA|MT|MS|MG|PA|PB|PR|PE|PI|RJ|RN|RS|RO|RR|SC|SP|SE|TO"
"""The 27 Brazilian state abbreviations (26 states and the Federal District), used only to
recognize the "ACRONYM-UF number" layout of a professional registration."""

_NUMBER_SIGN: Final = r"(?:n[º°o]|no|num(?:ero|ber)?|número|number|#)\.?"

_GAP: Final = (
    r"[ \t]*(?:\([^()\n]{0,20}\)[ \t]*)?"
    r"(?i:" + _NUMBER_SIGN + r"[ \t]*)?"
    r"[:\-]?[ \t]*(?:\r?\n[ \t]*)?"
)
"""What may come between a context word and the number: a parenthesis ("(CNH)"), a number
sign ("nº", "No.", "number", "#"), a colon or dash, and at most one line break."""

_YEAR: Final = r"(?:19|20)\d\d"
_YEAR_RANGE: Final = re.compile(_YEAR + r"[ \t]*-[ \t]*" + _YEAR)
_YEAR_PAIR: Final = re.compile(_YEAR + r"[ \t.,/\-]*" + _YEAR)
"""Two years with any separator ("2019 2022", "2019.2022"): a period, never a phone."""

_NOT_A_YEAR: Final = r"(?!" + _YEAR + r"(?!\d))"
"""Refuses a value that starts with a lone year ("2019", "2019-2022", "2019 a 2022")."""


def _words(*words: str) -> str:
    return r"(?<![^\W\d_])(?:" + "|".join(words) + r")(?![^\W\d_])"


_PHONE_WORDS: Final = re.compile(
    _words(
        r"tel",
        r"telefone",
        r"telefone fixo",
        r"fone",
        r"celular",
        r"cel",
        r"whats ?app",
        r"whats",
        r"phone",
        r"telephone",
        r"cell ?phone",
        # technology words too ("mobile developer"): only with a colon or a number sign
        r"(?:mobile|cell)[ \t]*(?::|#|" + _NUMBER_SIGN + r")",
    ),
    re.IGNORECASE,
)
_CPF_WORDS: Final = re.compile(_words(r"cpf"), re.IGNORECASE)
_RG_WORD_LIST: Final = (
    r"rg",
    r"r\.g\.",
    r"identidade",
    r"carteira de identidade",
    r"registro geral",
    r"identity card",
    r"id card",
)
_RG_WORDS: Final = re.compile(_words(*_RG_WORD_LIST), re.IGNORECASE)

_GAP_TO_END: Final = re.compile(_GAP + r"\Z")


def _has_word_before(words: re.Pattern[str], text: str, start: int) -> bool:
    """Whether one of `words` is in the `_CONTEXT_WINDOW` characters before `start` on the same
    line, or ends the line before, with only whitespace before `start` on this line (M2)."""
    line_start = text.rfind("\n", 0, start) + 1
    if words.search(text, max(line_start, start - _CONTEXT_WINDOW), start) is not None:
        return True
    if line_start == 0 or text[line_start:start].strip():
        return False
    previous_start = text.rfind("\n", 0, line_start - 1) + 1
    window_start = max(previous_start, line_start - 1 - _CONTEXT_WINDOW)
    for match in words.finditer(text, window_start, line_start - 1):
        if _GAP_TO_END.match(text[match.end() : start]):
            return True
    return False


def _digit_count(text: str) -> int:
    return sum(c.isdigit() for c in text)


def _is_bare(text: str) -> bool:
    return text.isdigit()


def cpf_has_valid_check_digits(digits: str) -> bool:
    """RN-204: the CPF module-11 check (11 digits, not all equal). Only raises the score."""
    if len(digits) != 11 or not digits.isascii() or not digits.isdigit() or len(set(digits)) == 1:
        return False
    numbers = [int(d) for d in digits]
    for size in (9, 10):
        total = sum(n * w for n, w in zip(numbers[:size], range(size + 1, 1, -1), strict=True))
        remainder = total % 11
        if numbers[size] != (0 if remainder < 2 else 11 - remainder):
            return False
    return True


class GradusRecognizer(EntityRecognizer):
    """A recognizer of one entity with Gradus's own regular expressions (no Presidio patterns,
    no context enhancer and no logging). `find` runs on the folded copy of the text (H1)."""

    ENTITY: str = ""

    def __init__(self, *, supported_language: str) -> None:
        super().__init__(supported_entities=[self.ENTITY], supported_language=supported_language)

    def load(self) -> None:
        """Nothing to load: the patterns are compiled at import."""

    def analyze(
        self, text: str, entities: list[str], nlp_artifacts: NlpArtifacts | None = None
    ) -> list[RecognizerResult]:
        if self.ENTITY not in entities:
            return []
        return [
            RecognizerResult(self.ENTITY, start, end, score)
            for start, end, score in sorted(self.find(fold(text)))
        ]

    def find(self, text: str) -> Iterator[tuple[int, int, float]]:
        """The (start, end, score) of each number found in `text` (already folded)."""
        raise NotImplementedError


# ---------------------------------------------------------------- CPF

_CPF: Final = re.compile(r"(?<!\d)\d{3}[ \t.,/_]?\d{3}[ \t.,/_]?\d{3}[ \t./,_\-]?\d{2}(?!\d)")
"""RN-204: a CPF, "123.456.789-09", "123 456 789-09", "123,456,789-09", "123/456/789-09",
"123_456_789_09" or 11 bare digits."""


class CpfRecognizer(GradusRecognizer):
    """RN-204: CPF, with or without punctuation; the check digits only raise the score."""

    ENTITY = DOCUMENT_ENTITY

    def find(self, text: str) -> Iterator[tuple[int, int, float]]:
        for match in _CPF.finditer(text):
            value = match.group()
            if _has_word_before(_CPF_WORDS, text, match.start()):
                score = CONTEXT_SCORE
            elif not _is_bare(value):
                score = LAYOUT_SCORE
            elif cpf_has_valid_check_digits(value):
                score = VALID_BARE_CPF_SCORE
            else:
                score = INVALID_BARE_CPF_SCORE
            yield match.start(), match.end(), score


# ---------------------------------------------------------------- RG

_RG_LAYOUT: Final = re.compile(r"(?<![\d.])\d{1,2}\.\d{3}\.\d{3}-[\dXx](?![^\W_])")
"""RN-204: an RG in the usual layout, "12.345.678-9" (the check digit may be X). The dash is
required, so that "1.200.000" stays."""

_RG_BARE: Final = re.compile(r"(?<!\d)\d{9}(?!\d)")
"""Nine bare digits, the RG without punctuation."""

_RG_AFTER_WORD: Final = re.compile(
    r"(?i:"
    + _words(*_RG_WORD_LIST)
    + r")"
    + _GAP
    + r"(?:[A-Z]{2}[ \t]?-?[ \t]?)?"
    + _NOT_A_YEAR
    + r"(?P<value>\d{3} \d{3} \d{3}(?: ?-?[\dXx])?|\d{2} \d{3} \d{3} [\dXx]"
    r"|\d(?:[.\-]?\d){4,12}(?:[.\-]?[Xx](?![^\W_]))?)(?![\d])"
)
"""An RG after its word ("RG: MG-12.345.678", "Identidade nº 1234567"): 5 to 13 digits with
only dots and dashes inside, or spaces only in the 3-3-3 and 2-3-3-1 groupings (M3), so a period
after it ("RG 123456789 2019-2022") stays; the state prefix stays."""

_YEAR_TAIL: Final = re.compile(r"[.\-](?:19|20)\d\d\Z")


class RgRecognizer(GradusRecognizer):
    """RN-204: RG in its usual layout, as nine bare digits, or in any layout after its word."""

    ENTITY = DOCUMENT_ENTITY

    def find(self, text: str) -> Iterator[tuple[int, int, float]]:
        for match in _RG_AFTER_WORD.finditer(text):
            start, end = match.start("value"), match.end("value")
            tail = _YEAR_TAIL.search(text, start, end)
            if tail is not None and _digit_count(text[start : tail.start()]) >= 5:
                end = tail.start()  # "RG 1234567-2019": the year stays
            yield start, end, CONTEXT_SCORE
        for pattern, score in ((_RG_LAYOUT, LAYOUT_SCORE), (_RG_BARE, BARE_RG_SCORE)):
            for match in pattern.finditer(text):
                with_word = _has_word_before(_RG_WORDS, text, match.start())
                yield match.start(), match.end(), CONTEXT_SCORE if with_word else score


# ---------------------------------------------------------------- phone

_PHONE: Final = re.compile(
    r"(?<![\d+])"
    r"(?P<country>\+[ \t]?\d{1,3}" + _SEPARATOR + r"?)?"
    r"(?P<area>\([ \t]?0?\d{2}[ \t]?\)|0?\d{2})" + _SEPARATOR + r"?"
    r"(?P<local>(?:9" + _SEPARATOR + r"?)?\d{4}" + _SEPARATOR + r"?\d{4})(?!\d)"
)
"""RN-204: a Brazilian number with area code, and optionally the country code: "(11) 91234-5678",
"+55 11 91234-5678", "(11) 3123-4567", "(11) 9 1234-5678", "11.91234.5678", "+5511912345678" or
10 and 11 bare digits."""

_INTERNATIONAL: Final = re.compile(
    r"(?<![\d+\w])\+[ \t]?\d{1,3}(?:[ \t.\-]?\(?\d{1,4}\)?){2,5}(?!\d)"
)
"""Any number written with a country code, "+1 (555) 010-1234" or "+44 20 7946 0958"."""
_INTERNATIONAL_DIGITS: Final = range(8, 16)

_TOLL_FREE: Final = re.compile(
    r"(?<!\d)0[3589]00" + _SEPARATOR + r"?\d{3}" + _SEPARATOR + r"?\d{4}(?!\d)"
)
"""A non-geographic number, "0800 123 4567"."""

_LOCAL_MOBILE: Final = re.compile(r"(?<![\d)])9[ \t]?\d{4}[\-. ]\d{4}(?!\d)")
"""A mobile number without area code, "91234-5678" (nine digits, so not a period)."""

_LOCAL_AFTER_WORD: Final = re.compile(r"(?<!\d)(?:9[ \t]?)?\d{4}[\-. ]?\d{4}(?!\d)")
"""Eight or nine digits without area code, a phone number only after a phone word."""


class PhoneRecognizer(GradusRecognizer):
    """RN-204: phone numbers, Brazilian (with or without area code) and international."""

    ENTITY = PHONE_ENTITY

    def find(self, text: str) -> Iterator[tuple[int, int, float]]:
        for match in _PHONE.finditer(text):
            bare_area = match.group("country") is None and not match.group("area").startswith("(")
            if bare_area and _YEAR_PAIR.fullmatch(match.group("local").strip()):
                continue  # "Sprint 12 2021-2023": the period stays
            yield match.start(), match.end(), self._score(text, match)
        for pattern, score in ((_TOLL_FREE, LAYOUT_SCORE), (_LOCAL_MOBILE, LOCAL_MOBILE_SCORE)):
            for match in pattern.finditer(text):
                yield match.start(), match.end(), self._with_word(text, match.start(), score)
        for match in _INTERNATIONAL.finditer(text):
            if _digit_count(match.group()) in _INTERNATIONAL_DIGITS:
                yield match.start(), match.end(), self._with_word(text, match.start(), LAYOUT_SCORE)
        for match in _LOCAL_AFTER_WORD.finditer(text):
            if _has_word_before(_PHONE_WORDS, text, match.start()) and not _YEAR_PAIR.fullmatch(
                match.group()
            ):
                yield match.start(), match.end(), CONTEXT_SCORE

    @staticmethod
    def _with_word(text: str, start: int, score: float) -> float:
        return CONTEXT_SCORE if _has_word_before(_PHONE_WORDS, text, start) else score

    @classmethod
    def _score(cls, text: str, match: re.Match[str]) -> float:
        value = match.group()
        if not _is_bare(value):
            return cls._with_word(text, match.start(), LAYOUT_SCORE)
        mobile = len(value) == 11 and value[2] == "9"
        landline = len(value) == 10 and value[2] in "2345"
        bare = BARE_PHONE_SCORE if mobile or landline else OTHER_BARE_PHONE_SCORE
        return cls._with_word(text, match.start(), bare)


# ---------------------------------------------------------------- CNH, passport, registration

_CNH_AFTER_WORD: Final = re.compile(
    r"(?i:"
    + _words(
        r"cnh",
        r"carteira de habilita[çc][ãa]o",
        r"carteira nacional de habilita[çc][ãa]o",
        r"habilita[çc][ãa]o",
        r"driver'?s licen[cs]e",
        r"driving licen[cs]e",
        r"driver licen[cs]e",
    )
    + r")"
    + _GAP
    + _NOT_A_YEAR
    + r"(?P<value>\d(?:[ \t.\-]?\d){7,10})(?!\d)"
)
"""RN-204: a CNH after its word, 8 to 11 digits (L1: the registration number has 11; older and
mistyped ones are shorter)."""

_PASSPORT_AFTER_WORD: Final = re.compile(
    r"(?i:"
    + _words(r"passaporte", r"passport")
    + r")"
    + r"(?:[ \t]+[^\W\d_]{2,20}(?![^\W\d_]))?"  # one word in between ("Passaporte brasileiro")
    + _GAP
    + r"(?P<value>(?<![^\W_])[A-Za-z]{0,2}[ \t\-]?\d{6,9})(?![^\W_])"
)
"""RN-204: a passport number (up to two letters, an optional space or dash, and 6 to 9 digits)
after its word, with at most one word in between."""

_COUNCIL: Final = (
    r"[A-Z]{2,8}(?:[ \t]?[-/][ \t]?(?:" + _STATES + r")|[ \t]+(?:" + _STATES + r")"
    r"|[ \t]+\d{1,2}/)(?![^\W\d_])"
)
"""A council acronym with its state ("XXX-SP", "XXX/RJ", "XXX SP") or numbered region
("XXX 06/")."""

_REGISTRATION_VALUE: Final = r"(?P<value>" + _NOT_A_YEAR + r"\d(?:[ \t./\-]?\d){3,11})(?!\d)"

_REGISTRATION_AFTER_WORD: Final = re.compile(
    r"(?i:"
    + _words(
        r"registro profissional",
        r"registro no conselho",
        r"registro de classe",
        r"n[úu]mero de registro",
        r"n[º°o]\.? de registro",
        r"registro",
        r"inscri[çc][ãa]o",
        r"professional registration(?: number| no\.?)?",
        r"registration number",
        r"registration no\.?",
        r"registration",
        r"licen[cs]e number",
    )
    + r")"
    + _GAP
    + r"(?:(?:"
    + _COUNCIL
    + r"|[A-Z]{2,8})[ \t]*)?"
    + _GAP
    + _REGISTRATION_VALUE
)
"""RN-204: a professional registration number (4 to 12 digits) after a registration word,
optionally after the council's acronym ("Registro profissional: XXX 06/123456"); a lone year or
a year range is refused (L2)."""

_REGISTRATION_ACRONYM: Final = re.compile(
    r"(?<![^\W_])" + _COUNCIL + r"(?:" + _GAP + r")?" + _REGISTRATION_VALUE
)
"""RN-204: "ACRONYM-UF number", "ACRONYM/UF number", "ACRONYM UF number" or "ACRONYM NN/number",
the usual layouts of a council registration; a lone year after it ("XX-SP 2019") is not one."""


class ContextDocumentRecognizer(GradusRecognizer):
    """RN-204: CNH, passport and professional registration numbers, recognized only after a word
    (or a council acronym) that names them (decision 6)."""

    ENTITY = DOCUMENT_ENTITY

    def find(self, text: str) -> Iterator[tuple[int, int, float]]:
        for pattern in (
            _CNH_AFTER_WORD,
            _PASSPORT_AFTER_WORD,
            _REGISTRATION_AFTER_WORD,
            _REGISTRATION_ACRONYM,
        ):
            for match in pattern.finditer(text):
                yield match.start("value"), match.end("value"), CONTEXT_SCORE


DOCUMENT_AND_PHONE_RECOGNIZERS: Final = (
    CpfRecognizer,
    RgRecognizer,
    ContextDocumentRecognizer,
    PhoneRecognizer,
)
"""The recognizers of the documents-and-phones pass, in decision 7 order (documents, then
phones)."""


def document_and_phone_recognizers(language: str) -> list[EntityRecognizer]:
    """One instance of each recognizer for a Presidio language (the same patterns for pt and en:
    an English resume of a person in Brazil carries Brazilian documents)."""
    return [
        recognizer(supported_language=language) for recognizer in DOCUMENT_AND_PHONE_RECOGNIZERS
    ]


# ---------------------------------------------------------------- address (task 04.9)


def _title_and_upper(*words: str) -> str:
    """Each word as written ("Rua", "Av.") and in uppercase ("RUA", "AV."), never in lowercase:
    "rua" and "via" are ordinary words in a sentence."""
    variants = dict.fromkeys(v for word in words for v in (word, word.upper()))
    return "|".join(re.escape(v) for v in sorted(variants, key=len, reverse=True))


_PT_STREET_TYPES: Final = _title_and_upper(
    "Rua",
    "Avenida",
    "Travessa",
    "Alameda",
    "Rodovia",
    "Estrada",
    "Praça",
    "Largo",
    "Ladeira",
    "Beco",
    "Servidão",
    "R.",
    "Av.",
    "Av",
    "Avda.",
    "Tv.",
    "Trav.",
    "Al.",
    "Rod.",
    "Estr.",
    "Pça.",
    "Pç.",
)
"""The street types that open a Brazilian address ("Rua das Flores, 12"); a type alone never
makes an address: a name and a number (or "s/n") must follow it."""

_PT_TOKEN: Final = r"[^\W_][\w'.\-]*"
"""One word of a street name ("das", "Acácias", "Brig.", "25", "D'Ávila")."""

_STREET_NUMBER_SIGN: Final = r"(?:(?i:n[º°o]|número|numero|num|nr)\.?[ \t]*)?"

_PT_COMPLEMENT: Final = (
    r"(?:(?:[ \t]*[,\-][ \t]*|[ \t]+)"
    r"(?i:apartamento|apto|apt|ap|bloco|bl|casa|cs|sala|sl|conjunto|conj|cj|andar|lote|lt"
    r"|quadra|qd|torre|loja|lj|unidade|unid)(?![^\W\d_])\.?[ \t]*(?:n[º°o]\.?[ \t]*)?"
    r"(?:\d{1,5}[A-Za-z]?|[A-Za-z])(?![^\W_])"
    r"|(?:[ \t]*[,\-][ \t]*|[ \t]+)\d{1,3}[º°o]?[ \t]*(?i:andar)(?![^\W_]))"
)
"""A complement after the number ("apto 12", "bloco B", "casa 2", "sala 304", "12º andar"): it
locates the door, so it goes with the number. Its value is a number or a single letter, so a
neighbourhood after a dash ("- Casa Verde") is not taken for one."""

_NOT_A_MEASURE: Final = r"(?![ \t]*(?i:km|%|mil|anos|years|horas|hours|pessoas|people)(?![^\W_]))"
"""A street number is not a distance, a share or a count ("Estrada de Ferro Carajás, 892 km")."""

_PT_STREET: Final = re.compile(
    r"(?<![^\W_])(?:" + _PT_STREET_TYPES + r")(?![^\W_])"
    r"[ \t]+(?P<name>" + _PT_TOKEN + r"(?:[ \t]+" + _PT_TOKEN + r"){0,7}?)"
    r"(?:[ \t]*,[ \t]*|[ \t]+)" + _STREET_NUMBER_SIGN + r"(?P<number>\d{1,5}[A-Za-z]?"
    r"(?![^\W_]|[.,]\d)" + _NOT_A_MEASURE + r"|(?i:s/n|s\.n\.|sem n[úu]mero)(?![^\W_]))"
    r"(?:" + _PT_COMPLEMENT + r"){0,4}"
)
"""RN-204: a Brazilian street, its number and complement ("Rua das Acácias, 123, apto 12",
"Av. dos Ipês nº 45 bloco B", "Travessa das Hortênsias, s/n"). The neighbourhood, the city and
the state after it stay."""

_EN_SUFFIXES: Final = _title_and_upper(
    "Street",
    "St",
    "Avenue",
    "Ave",
    "Road",
    "Rd",
    "Lane",
    "Ln",
    "Boulevard",
    "Blvd",
    "Drive",
    "Dr",
    "Way",
    "Court",
    "Ct",
    "Place",
    "Pl",
    "Terrace",
    "Circle",
    "Parkway",
    "Pkwy",
    "Highway",
    "Hwy",
    "Square",
    "Sq",
    "Trail",
    "Crescent",
    "Close",
    "Alley",
    "Plaza",
)
"""The street suffixes that close an English street name ("Maple Street", "Cedar Ave")."""

_EN_TOKEN: Final = r"(?:[A-Z][\w'\-]*\.?|\d{1,3}(?:st|nd|rd|th))"
"""One capitalized word of an English street name, or an ordinal ("5th")."""

_EN_NAME: Final = r"(?:" + _EN_TOKEN + r"[ \t]+){1,4}?(?:" + _EN_SUFFIXES + r")(?![^\W_])\.?"

_EN_UNIT: Final = (
    r"(?:[ \t]*,?[ \t]*(?:Apt|APT|Apartment|Suite|SUITE|Ste|Unit|UNIT|Fl|Floor|Room|Rm|#)"
    r"(?![^\W\d_])\.?[ \t]*#?[ \t]*(?:\d{1,5}[A-Za-z]?|[A-Za-z])(?![^\W_]))"
)
"""An apartment, suite or unit after the street ("Apt 4B", "Suite 210", "#7")."""

_EN_STREET_NUMBER_FIRST: Final = re.compile(
    r"(?<![\w.,/\-])(?P<number>\d{1,6}[A-Za-z]?)[ \t]+(?:[NSEW]\.?[ \t]+)?"
    + _EN_NAME
    + _EN_UNIT
    + r"?"
)
"""RN-204: "123 Maple Street", "45 N. Cedar Ave, Apt 4B"."""

_EN_STREET_NAME_FIRST: Final = re.compile(
    r"(?<![^\W_])"
    + _EN_NAME
    + r"(?:[ \t]*,[ \t]*|[ \t]+)(?:(?:No|Nº|n[º°]|#)\.?[ \t]*)?"
    + r"(?P<number>\d{1,6}[A-Za-z]?)(?![^\W_]|[.,]\d)"
    + _NOT_A_MEASURE
    + _EN_UNIT
    + r"?"
)
"""RN-204: the street before its number, as an English resume of a person in Brazil writes it
("Maple Street, 123")."""

_CEP_LAYOUT: Final = re.compile(r"(?<![\d.\-])(?:\d{5}|\d{2}\.\d{3})-\d{3}(?![\d\-])")
"""RN-204: a CEP in its usual layout, "01310-100" or "01.310-100" (a 5-3 layout no other datum
here has)."""

_POSTAL_CODE_AFTER_WORD: Final = re.compile(
    r"(?i:"
    + _words(
        r"cep",
        r"c\.e\.p\.?",
        r"c[óo]digo postal",
        r"zip/postal code",
        r"postal code",
        r"post code",
        r"postcode",
        r"zip code",
        r"zip",
    )
    + r")"
    + _GAP
    + r"(?P<value>\d{2}\.?\d{3}[ \t.\-]?\d{3}|\d{5}(?:-\d{4})?)(?!\d)"
)
"""RN-204: a postal code after its word: a CEP in any layout ("CEP 01310100", "CEP: 01 310
100" is not one) or a five-digit ZIP code ("ZIP code 80202", "ZIP 80202-1234")."""


def _starts_a_year_range(text: str, start: int) -> bool:
    return _YEAR_RANGE.match(text, start) is not None


class AddressRecognizer(GradusRecognizer):
    """RN-204: street, number (with its complement) and postal code; the neighbourhood, the city
    and the state stay. A street needs its type ("Rua", "Av.") or its suffix ("Street", "Ave")
    and a number; a CEP is recognized by its 5-3 layout or after its word."""

    ENTITY = ADDRESS_ENTITY

    def find(self, text: str) -> Iterator[tuple[int, int, float]]:
        for pattern in (_PT_STREET, _EN_STREET_NUMBER_FIRST, _EN_STREET_NAME_FIRST):
            for match in pattern.finditer(text):
                name = match.groupdict().get("name")
                if name is not None and not any(c.isalpha() for c in name):
                    continue  # "Rua 15" without a name
                if _starts_a_year_range(text, match.start("number")):
                    continue  # "Rua Comunicação Ltda, 2019-2022": a period, not a number
                yield match.start(), match.end(), CONTEXT_SCORE
        for match in _CEP_LAYOUT.finditer(text):
            yield match.start(), match.end(), LAYOUT_SCORE
        for match in _POSTAL_CODE_AFTER_WORD.finditer(text):
            yield match.start("value"), match.end("value"), CONTEXT_SCORE


# ---------------------------------------------------------------- birth date and age (04.9)

_BIRTH_WORDS: Final = re.compile(
    _words(
        r"data de nascimento",
        r"ano de nascimento",
        r"nascimento",
        r"nascid[oa]s?",
        r"nasci",
        r"nasc\.?",
        r"d\.n\.?",
        r"dn",
        r"date of birth",
        r"year of birth",
        r"birth ?date",
        r"birthday",
        r"birth",
        r"born",
        r"d\.o\.b\.?",
        r"dob",
    ),
    re.IGNORECASE,
)
"""The words that say a date is the date of birth (pt and en)."""

_BIRTH_WINDOW: Final = 40
"""How many characters before a full date, on the same line, are searched for a birth word
("Nascida em Campinas, SP, em 12/03/1990")."""

_MONTHS: Final = (
    r"(?<![^\W\d_])(?:janeiro|fevereiro|março|marco|abril|maio|junho|julho|agosto|setembro"
    r"|outubro|novembro|dezembro|january|february|march|april|may|june|july|august|september"
    r"|october|november|december|jan|fev|feb|mar|abr|apr|mai|jun|jul|ago|aug|set|sept|sep|out"
    r"|oct|nov|dez|dec)(?![^\W\d_])\.?"
)

_ORDINAL: Final = r"(?:[º°o]|st|nd|rd|th)?"

_FULL_DATE: Final = re.compile(
    r"(?i:"
    r"(?<![\d/.\-])\d{1,2}[/.\-]\d{1,2}[/.\-](?:\d{4}|\d{2})(?![\d]|[/.\-]\d)"
    r"|(?<![\d/.\-])(?:19|20)\d\d[/.\-]\d{1,2}[/.\-]\d{1,2}(?![\d]|[/.\-]\d)"
    r"|(?<!\d)\d{1,2}" + _ORDINAL + r"[ \t]+de[ \t]+" + _MONTHS + r"[ \t]+(?:de[ \t]+)?\d{4}"
    r"|" + _MONTHS + r"[ \t]+\d{1,2}" + _ORDINAL + r",?[ \t]+\d{4}"
    r"|(?<!\d)\d{1,2}" + _ORDINAL + r"[ \t]+(?:of[ \t]+)?" + _MONTHS + r",?[ \t]+\d{4}"
    r")(?!\d)"
)
"""A date with day, month and year: "12/03/1990", "12.03.90", "1990-03-12", "12 de março de
1990", "March 12, 1990", "12 March 1990"."""

_PARTIAL_DATE: Final = re.compile(
    r"(?i:" + _MONTHS + r"[ \t]+(?:de[ \t]+)?,?\d{4}"
    r"|(?<![\d/.\-])\d{1,2}/\d{4}"
    r"|(?<![\d/.\-])" + _YEAR + r")(?![\d/.\-]\d|\d)"
)
"""A month and year ("março de 1990", "03/1990") or a lone year: the date of birth only right
after a birth word ("Ano de nascimento: 1990", "Born in 1990")."""

_TIGHT_BIRTH_GAP: Final = re.compile(r"[ \t]*[:\-]?[ \t]*(?:(?i:em|in|on|no|na)[ \t]+)?")
"""What may come between a birth word and a month or a lone year."""


def _birth_word_before(text: str, start: int, *, tight: bool) -> bool:
    """Whether a birth word comes before `start`: on the same line, within `_BIRTH_WINDOW`
    characters and with no digit in between (a full date; `tight` asks for only a colon, a dash
    or "em"/"in"/"on"), or ending the line before, with only whitespace before `start`."""
    line_start = text.rfind("\n", 0, start) + 1
    last: re.Match[str] | None = None
    for match in _BIRTH_WORDS.finditer(text, max(line_start, start - _BIRTH_WINDOW), start):
        last = match
    if last is not None:
        between = text[last.end() : start]
        if tight:
            return _TIGHT_BIRTH_GAP.fullmatch(between) is not None
        return not any(c.isdigit() for c in between)
    if line_start == 0 or text[line_start:start].strip():
        return False
    previous_start = text.rfind("\n", 0, line_start - 1) + 1
    window_start = max(previous_start, line_start - 1 - _BIRTH_WINDOW)
    for match in _BIRTH_WORDS.finditer(text, window_start, line_start - 1):
        last = match
    return last is not None and _GAP_TO_END.match(text[last.end() : start]) is not None


_AGE_UNIT: Final = (
    r"(?:anos?(?:[ \t]+de[ \t]+idade)?|years?(?:[ \t\-]+old|[ \t]+of[ \t]+age)?"
    r"|yrs?\.?(?:[ \t\-]+old)?)(?![^\W_])"
)

_AGE_WITH_UNIT: Final = re.compile(
    r"(?<![\w.,/])\d{1,3}[ \t]*(?i:anos?[ \t]+de[ \t]+idade|years?[ \t\-]+old|years?[ \t]+of"
    r"[ \t]+age|yrs?\.?[ \t\-]+old|y/o|y\.o\.)(?![^\W_])"
)
"""An age by its own words, wherever it is: "32 anos de idade", "32 years old", "32 y/o"."""

_AGE_AFTER_LABEL: Final = re.compile(
    r"(?i:"
    + _words(r"idade", r"age", r"aged")
    + r")"
    + _GAP
    + r"(?P<value>\d{1,3}(?:[ \t]*(?i:"
    + _AGE_UNIT
    + r"))?)(?![\d]|[.,/]\d)"
)
"""An age after its label: "Idade: 32 anos", "Idade: 32", "Age: 32", "Aged 32"; the label
stays."""

_AGE_AFTER_SELF: Final = re.compile(
    r"(?i:" + _words(r"tenho", r"i am", r"i'm", r"i’m") + r")[ \t]+"
    r"(?P<value>\d{1,3}(?:[ \t]*(?i:" + _AGE_UNIT + r"))?)"
    r"(?=[ \t]*(?:\Z|[\r\n,.;:!?)|/]|(?i:e|and)[ \t]+(?!(?i:meio|a half))))"
)
"""An age said of oneself, "Tenho 32 anos." or "I am 32, ...": only when the sentence or the
item ends after it, so "Tenho 5 anos de experiência" and "I am 5 years into my career" stay
(RN-210)."""


class BirthRecognizer(GradusRecognizer):
    """RN-204: the date of birth and the age become `[NASCIMENTO]` (RN-209 and RN-210: the age is
    removed, never used). Both only by context: a date is the birth date after a birth word, and
    a number is an age after an age word or with "anos de idade" / "years old"; dates of
    experience and education and "anos de experiência" stay."""

    ENTITY = BIRTH_ENTITY

    def find(self, text: str) -> Iterator[tuple[int, int, float]]:
        for pattern, tight in ((_FULL_DATE, False), (_PARTIAL_DATE, True)):
            for match in pattern.finditer(text):
                if _birth_word_before(text, match.start(), tight=tight):
                    yield match.start(), match.end(), CONTEXT_SCORE
        for match in _AGE_WITH_UNIT.finditer(text):
            yield match.start(), match.end(), CONTEXT_SCORE
        for pattern in (_AGE_AFTER_LABEL, _AGE_AFTER_SELF):
            for match in pattern.finditer(text):
                yield match.start("value"), match.end("value"), CONTEXT_SCORE


ADDRESS_AND_BIRTH_RECOGNIZERS: Final = (AddressRecognizer, BirthRecognizer)
"""The recognizers of address and birth, in decision 7 order (after documents and phones)."""


def address_and_birth_recognizers(language: str) -> list[EntityRecognizer]:
    """One instance of each address and birth recognizer for a Presidio language (the same
    patterns for pt and en)."""
    return [recognizer(supported_language=language) for recognizer in ADDRESS_AND_BIRTH_RECOGNIZERS]
