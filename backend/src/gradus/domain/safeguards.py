"""Pure safeguards for generated text (task 07.8).

Checks applied by the code to every text the LLM writes for the plan, before it is shown:

- `check_numbers` (RN-604): a number that is not in the evidence excerpt is replaced with the
  fill-in marker. The marker (`[preencher]` in pt, `[fill in]` in en) comes from the backend
  text catalog (ADR 0004, Q-07-12), so it is an argument here.
- `violations` (RN-607 step 5, RN-605, RN-610, RN-808): the types of violation found in a text,
  never the matched text. The forbidden terms and the patterns come from
  `data/forbidden_terms.yaml` (tasks 07.9 and 07.10) as arguments; this module holds no list
  content.
- `ForbiddenTermList` and `ForbiddenTermSet` (task 07.9): the loaded list, with its version and,
  per language, the `terms`, `typed_terms` and `patterns` that `violations` takes. `term_key` is
  the folded form under which two terms are the same term.

When in doubt, the checks err on the safe side: a false positive costs one regeneration (and at
worst the neutral template), a false negative lets a forbidden text through.

Standard library only; no I/O.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from gradus.domain.models import ContentLanguage

__all__ = [
    "PATTERN_KINDS",
    "TYPED_TERM_KINDS",
    "ForbiddenTermList",
    "ForbiddenTermSet",
    "TextPattern",
    "ViolationType",
    "check_numbers",
    "number_tokens",
    "term_key",
    "violations",
]


class ViolationType(StrEnum):
    """Kinds of violation a generated text can have (RN-607 step 5, RN-605, RN-610, RN-808)."""

    URL = "URL"
    FORBIDDEN_TERM = "FORBIDDEN_TERM"
    PRICE_DURATION_RATING = "PRICE_DURATION_RATING"
    LEARNING_TIME = "LEARNING_TIME"
    CERTIFICATION_NAME = "CERTIFICATION_NAME"


PATTERN_KINDS: frozenset[ViolationType] = frozenset(
    {
        ViolationType.FORBIDDEN_TERM,
        ViolationType.PRICE_DURATION_RATING,
        ViolationType.LEARNING_TIME,
        ViolationType.CERTIFICATION_NAME,
    }
)
"""The violation types a pattern of the list may signal; URL is detected by fixed code only."""

TYPED_TERM_KINDS: frozenset[ViolationType] = PATTERN_KINDS - {ViolationType.FORBIDDEN_TERM}
"""The violation types a typed term may signal: a FORBIDDEN_TERM term goes in `terms`."""


@dataclass(frozen=True, kw_only=True)
class TextPattern:
    """RN-808, RN-607 step 5, RN-605, RN-610: one pattern of the list and the violation it signals.

    The pattern is applied, with its own flags, to the text after NFKC and without format (Cf)
    characters, but keeping case and accents: a certification name, for instance, may depend on
    capital letters.
    """

    kind: ViolationType
    pattern: re.Pattern[str]

    def __post_init__(self) -> None:
        if self.kind not in PATTERN_KINDS:
            raise ValueError(
                f"pattern kind must be one of {sorted(PATTERN_KINDS)}, got {self.kind}"
            )


# RN-604: numbers.


def _is_digit(character: str) -> bool:
    return unicodedata.category(character) == "Nd"


def _is_numeric(character: str) -> bool:
    return unicodedata.numeric(character, None) is not None


def _number_spans(text: str) -> list[tuple[int, int]]:
    """Positions of the numbers in `text`, in order.

    A number is either a run of decimal digits (category Nd) with "." or "," only between two
    digits, or one other character with a numeric value ("½", "²", "Ⅻ", "①"). A separator that
    is not followed by a digit ("2023.", "2023,") is not part of the number, and a space splits
    it ("1 200" is "1" and "200").
    """
    spans: list[tuple[int, int]] = []
    position, size = 0, len(text)
    while position < size:
        character = text[position]
        if _is_digit(character):
            end = position + 1
            while end < size:
                if _is_digit(text[end]):
                    end += 1
                elif text[end] in ".," and end + 1 < size and _is_digit(text[end + 1]):
                    end += 2
                else:
                    break
            spans.append((position, end))
            position = end
        else:
            if _is_numeric(character):
                spans.append((position, position + 1))
            position += 1
    return spans


def _token(raw: str) -> str:
    """The normalized token, compared literally (Q-07-7, option (a)).

    A digit run goes through NFKC, which maps compatibility digits (full width "３０",
    mathematical "𝟑") to ASCII and keeps the separators, so "1.200" and "1200" stay different.
    Digits of other scripts are not compatibility forms: the Arabic-Indic "٣" stays "٣" and
    does not match "3". Any other numeric character ("½", "²") is compared as written.
    """
    return unicodedata.normalize("NFKC", raw) if _is_digit(raw[0]) else raw


def number_tokens(text: str) -> tuple[str, ...]:
    """RN-604: the normalized tokens of the numbers in `text`, in order."""
    return tuple(_token(text[start:end]) for start, end in _number_spans(text))


def check_numbers(text: str, excerpt: str, *, fill_in: str) -> tuple[str, int]:
    """RN-604: replaces every number of `text` that does not appear in `excerpt` with `fill_in`.

    With the answer to Q-07-7 (option (a)): numbers written with digits ("30%" gives the token
    "30", "R$ 99" gives "99", "1.200" and "2,5" stay whole) and characters with a numeric value
    ("½", "²"), compared literally as normalized tokens. Digits inside a word count too ("S3"
    holds the number "3"), so no numeric character the excerpt does not hold remains. Numbers
    written out in words ("três", "ten") are not numbers and stay as written (Q-07-7 (a),
    task 07.16).

    Returns the new text and the number of replacements. `fill_in` comes from the text catalog
    in the plan's language and must not contain numeric characters.
    """
    if any(_is_numeric(character) for character in fill_in):
        raise ValueError("fill_in must not contain numeric characters")
    allowed = frozenset(number_tokens(excerpt))
    pieces: list[str] = []
    previous = swaps = 0
    for start, end in _number_spans(text):
        pieces.append(text[previous:start])
        if _token(text[start:end]) in allowed:
            pieces.append(text[start:end])
        else:
            pieces.append(fill_in)
            swaps += 1
        previous = end
    pieces.append(text[previous:])
    return "".join(pieces), swaps


# RN-607 step 5, RN-808, RN-605: violations.


def _clean(text: str) -> str:
    """NFKC and without format characters (Cf: zero-width space, joiners, soft hyphen)."""
    normalized = unicodedata.normalize("NFKC", text)
    return "".join(c for c in normalized if unicodedata.category(c) != "Cf")


def _fold(text: str) -> str:
    """Case- and accent-insensitive form of `_clean`: no combining marks, casefold, one space.

    Used by RN-808 (terms) and RN-605 (accepted titles).
    """
    decomposed = unicodedata.normalize("NFKD", _clean(text))
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(_clean(stripped.casefold()).split())


# A word boundary made of letters and digits only: "_" and punctuation do not join words.
_NOT_AFTER_WORD = r"(?<![^\W_])"
_NOT_BEFORE_WORD = r"(?![^\W_])"


def _words(folded: str) -> list[str]:
    return [word for word in re.split(r"[\s\-]+", folded) if word]


def term_key(term: str) -> str:
    """RN-808: the form under which two terms of the list are the same term.

    The term folded like the text `violations` reads (NFKC, without format characters, case and
    accents), with its words split by spaces or hyphens and joined by one space: "fraco",
    "FRÁCO" and "pós-graduação" / "pos graduacao" give the same key.
    """
    return " ".join(_words(_fold(term)))


def _whole_words(folded: str) -> re.Pattern[str]:
    """Whole-word pattern for a folded phrase; its words may be split by spaces or hyphens."""
    words = _words(folded)
    if not words:
        raise ValueError("a forbidden term must not be blank")
    return re.compile(_NOT_AFTER_WORD + r"[\s\-]+".join(map(re.escape, words)) + _NOT_BEFORE_WORD)


# RN-607 step 5. Applied, ignoring case, to the text after `_clean`. Forms:
# - any "scheme://";
# - a protocol-relative "//host.tld";
# - "www." followed by something;
# - a dotted host followed by "/", "?x", "#x" or ":port";
# - an IPv4 address followed by "/", ":", "?" or "#".
# A bare domain without any of those ("example.org") is not flagged, and neither is an e-mail
# address. Known false positive, accepted on the safe side: a dotted name followed by "/"
# ("Node.js/Express").
_HOST = r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}"
_URL = re.compile(
    "|".join(
        (
            r"(?<![\w.+-])[a-z][a-z0-9+.-]*://\S",
            r"(?<![\w:/])//" + _HOST,
            r"(?<![\w.@-])www\d{0,3}\.[^\s.]",
            r"(?<![\w.@/-])" + _HOST + r"(?:/|[?#]\S|:\d{1,5}(?!\d))",
            r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?=[/:?#])",
        )
    ),
    re.IGNORECASE,
)


def _typed_term_pattern(kind: ViolationType, term: str) -> re.Pattern[str]:
    if kind not in TYPED_TERM_KINDS:
        raise ValueError(f"typed term kind must be one of {sorted(TYPED_TERM_KINDS)}, got {kind}")
    return _whole_words(_fold(term))


def _matches(pattern: re.Pattern[str], text: str) -> Iterable[str]:
    return (match.group(0) for match in pattern.finditer(text) if match.group(0))


def _in_accepted_title(matched: str, titles: tuple[str, ...]) -> bool:
    """RN-605: the name appears as whole words in an accepted title (case and accents ignored)."""
    pattern = _whole_words(_fold(matched))
    return any(pattern.search(title) for title in titles)


def violations(
    text: str,
    *,
    terms: Iterable[str],
    patterns: Iterable[TextPattern],
    accepted_titles: Iterable[str],
    typed_terms: Iterable[tuple[ViolationType, str]] = (),
) -> tuple[ViolationType, ...]:
    """RN-607 step 5, RN-605, RN-610, RN-808: the types of violation in `text`.

    - URL (RN-607 step 5): the LLM must not write URLs.
    - FORBIDDEN_TERM (RN-808): a term of the list, as whole words (letters and digits as word
      characters; the words of a phrase split by spaces or hyphens), ignoring case, accents and
      format characters; or a match of a FORBIDDEN_TERM pattern.
    - PRICE_DURATION_RATING (RN-607 step 5), LEARNING_TIME (RN-610) and CERTIFICATION_NAME
      (RN-605): a non-empty match of a pattern of that kind. A certification name only counts
      when it does not appear, as whole words and ignoring case and accents, in one of
      `accepted_titles` (the titles of the resources accepted by RN-607); a match that is empty
      once folded is ignored.
    - `typed_terms` (task 07.9): a literal term of one of `TYPED_TERM_KINDS`, matched like a
      FORBIDDEN_TERM term (whole words, ignoring case, accents, compatibility forms and format
      characters), that signals its own kind. A CERTIFICATION_NAME term is subject to the same
      accepted-title exemption as a pattern.

    Returns only the types, sorted and without repetition, never the matched text (RN-804). Every
    term is checked, so a blank term, or a typed term of a kind outside `TYPED_TERM_KINDS`, is
    refused even when another one already matched.
    """
    cleaned = _clean(text)
    folded = _fold(text)
    found: set[ViolationType] = set()
    if _URL.search(cleaned):
        found.add(ViolationType.URL)
    term_patterns = [_whole_words(_fold(term)) for term in terms]
    if any(pattern.search(folded) for pattern in term_patterns):
        found.add(ViolationType.FORBIDDEN_TERM)
    titles = tuple(_fold(title) for title in accepted_titles)
    typed = [(kind, term, _typed_term_pattern(kind, term)) for kind, term in typed_terms]
    for kind, term, pattern in typed:
        if not pattern.search(folded):
            continue
        if kind is ViolationType.CERTIFICATION_NAME and _in_accepted_title(term, titles):
            continue
        found.add(kind)
    for item in patterns:
        for matched in _matches(item.pattern, cleaned):
            if item.kind is ViolationType.CERTIFICATION_NAME and (
                not _fold(matched) or _in_accepted_title(matched, titles)
            ):
                continue
            found.add(item.kind)
            break
    return tuple(sorted(found))


# RN-808, RN-607 step 5, RN-605, RN-610: the loaded list (task 07.9).


@dataclass(frozen=True, kw_only=True)
class ForbiddenTermSet:
    """RN-808, RN-607 step 5, RN-605, RN-610: the list of one language, as `violations` takes it.

    `terms` are the FORBIDDEN_TERM phrases and `typed_terms` the literal terms of the other
    categories, with their kind; both are compared as whole words on the folded text. `patterns`
    are the list's regular expressions.
    """

    terms: tuple[str, ...]
    typed_terms: tuple[tuple[ViolationType, str], ...]
    patterns: tuple[TextPattern, ...]

    def __post_init__(self) -> None:
        for term in self.terms:
            _whole_words(_fold(term))
        for kind, term in self.typed_terms:
            _typed_term_pattern(kind, term)


@dataclass(frozen=True, kw_only=True)
class ForbiddenTermList:
    """RN-808: the list of `data/forbidden_terms.yaml`, for pt and en, with its version (task 07.9).

    Every `ContentLanguage` has a set (it may be empty): no generated text goes unchecked because
    its language is missing from the list.
    """

    version: str
    by_language: Mapping[ContentLanguage, ForbiddenTermSet]

    def __post_init__(self) -> None:
        if not self.version.strip():
            raise ValueError("the list needs a version")
        if set(self.by_language) != set(ContentLanguage):
            raise ValueError("the list needs exactly one set per content language")
        object.__setattr__(self, "by_language", MappingProxyType(dict(self.by_language)))

    def for_language(self, language: ContentLanguage) -> ForbiddenTermSet:
        """RN-808: the terms and patterns applied to a text in `language`."""
        return self.by_language[language]
