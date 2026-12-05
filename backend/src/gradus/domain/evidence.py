"""Evidence: normalization, verification and location of the excerpt in the source (RN-302), the
short-excerpt cap (RN-303), the conversation's example (RN-305) and the accepted level (RN-304,
RN-301).

Evidence is checked by code, never by the LLM. This module holds normalization (task 01.5),
verification and location of the excerpt in the source (task 01.6), the short-excerpt cap
(RN-303, task 01.7) and what makes evidence support a level, with the conversation's concrete
example (RN-305 and RN-509 (partial), task 01.8) and the accepted level, in stage 1 and against the
matrix (RN-304 and RN-301, task 01.9).
Standard library only.

What depends on Q-01-2 (issue #2), with option 1 as the provisional reading, sits in three
places: `QUOTE_AND_DASH_UNIFICATION`, `SPACES` and the decision to keep invisible characters.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Set
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import chain
from types import MappingProxyType
from typing import Final

from gradus.domain.models import (
    MAX_LEVEL,
    MIN_LEVEL,
    ConcreteExample,
    Evidence,
    EvidenceOrigin,
    Matrix,
    StructuredAnswer,
    context_supports_level,
    generic_indicator_level,
)

QUOTE_AND_DASH_UNIFICATION: Final[Mapping[str, str]] = MappingProxyType(
    {
        "\N{LEFT DOUBLE QUOTATION MARK}": '"',
        "\N{RIGHT DOUBLE QUOTATION MARK}": '"',
        "\N{LEFT SINGLE QUOTATION MARK}": "'",
        "\N{RIGHT SINGLE QUOTATION MARK}": "'",
        "\N{EN DASH}": "-",
        "\N{EM DASH}": "-",
    }
)
"""RN-302: quotes and dashes unified by normalization.

Provisional: option 1 of Q-01-2. Single and double quotes remain different, the plain hyphen is
where dashes end up, and the other variants (« » „ ‚ ′ ″ ‐ ‑ ‒ ― −) are left as they are.
"""

SPACES: Final = frozenset(
    map(
        chr,
        chain(
            range(0x0009, 0x000E),  # tab, line breaks, vertical tab, form feed
            (0x0020, 0x0085, 0x00A0, 0x1680),
            range(0x2000, 0x200B),  # typographic spaces (EN QUAD to HAIR SPACE)
            (0x2028, 0x2029, 0x202F, 0x205F, 0x3000),
        ),
    )
)
"""RN-302: characters that count as space when collapsing.

Provisional: option 1 of Q-01-2 ("every Unicode space becomes one space"). These are the 25
characters with the Unicode White_Space property. Differs from `str.isspace()`, which also
includes the information separators U+001C to U+001F. The zero-width space (U+200B) and the
soft hyphen (U+00AD) are not spaces and stay in the text.
"""

_TRANSLATION: Final = str.maketrans(dict(QUOTE_AND_DASH_UNIFICATION))


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _can_cut_before(segment: str, character: str) -> bool:
    """Tells whether NFC treats `character` separately from the `segment` before it.

    Every space sits alone in its piece: no canonical composition starts with a space, so a space
    that disappears when collapsing does not take along the combining accent that follows it.
    Otherwise, a cut is only made before a character whose decomposition starts with a base
    character (combining class 0), because a combining accent may be reordered with the previous
    ones. And only if composition does not join both sides, like "e" + accent or the Hangul jamo,
    which compose in a chain (L + V and then LV + T).
    """
    if segment in SPACES:
        return True
    if unicodedata.combining(unicodedata.normalize("NFD", character)[0]) != 0:
        return False
    return _nfc(segment + character) == _nfc(segment) + _nfc(character)


def _segments(text: str) -> list[tuple[int, int]]:
    """Splits the text into `[start, end)` pieces that NFC normalizes independently."""
    bounds: list[tuple[int, int]] = []
    start = 0
    for position in range(1, len(text)):
        if _can_cut_before(text[start:position], text[position]):
            bounds.append((start, position))
            start = position
    if text:
        bounds.append((start, len(text)))
    return bounds


def _normalize_segment(segment: str) -> str:
    """NFC, lowercase, NFC again and the quote and dash table.

    The second NFC is needed because lowercasing can create a sequence that composes: "J" +
    caron has no composed form, but "j" + caron does ("ǰ").
    """
    return _nfc(_nfc(segment).lower()).translate(_TRANSLATION)


def normalize_with_map(text: str) -> tuple[str, tuple[int, ...]]:
    """RN-302: normalizes the text and also returns the map of positions back to the original.

    The normalization is RN-302's: NFC, lowercase, collapsed spaces, unified quotes and dashes
    (`QUOTE_AND_DASH_UNIFICATION`). Each run of `SPACES` characters becomes a single " ", without
    trimming the ends (literal reading of "collapsed spaces"). Invisible characters such as the
    soft hyphen and the zero-width space are kept.

    The text is handled in pieces that NFC normalizes independently. So lowercasing does not
    depend on context: "Σ" always becomes "σ", and the normalization of a piece of the original
    is the matching piece of the normalization.

    `position_map[k]` is the position, in the original, of the start of the piece that produced
    character `k` of the normalized text. A character that becomes two when lowercased ("İ") gives
    two equal entries, and a collapsed space points to the start of the run of spaces. The map
    has one extra entry at the end, equal to `len(text)`, and never decreases. Positions count
    characters (code points), as in Python slicing.

    Only the positions in `piece_boundaries(position_map)` match a cut in the original: an
    excerpt `[a, b)` of the normalized text is the piece `[position_map[a], position_map[b])` of
    the original only when `a` and `b` are boundaries. Cutting at another position would
    separate, for instance, "e" from the accent that goes with it.
    """
    characters: list[str] = []
    position_map: list[int] = []
    for start, end in _segments(text):
        for character in _normalize_segment(text[start:end]):
            if character in SPACES:
                if characters and characters[-1] == " ":
                    continue
                character = " "
            characters.append(character)
            position_map.append(start)
    position_map.append(len(text))
    return "".join(characters), tuple(position_map)


def piece_boundaries(position_map: tuple[int, ...]) -> tuple[int, ...]:
    """RN-302: positions of the normalized text where a cut matches a cut in the original.

    They are the start, the end and every position `k` where the map changes
    (`position_map[k] != position_map[k - 1]`). Between two boundaries `a < b`,
    `normalize_text(original[position_map[a]:position_map[b]])` equals the piece `[a, b)` of the
    normalized text. Each piece that NFC normalizes together is treated as indivisible: outside
    the boundaries, the cut falls inside one of those pieces (a composed character or a
    two-character lowercase) and does not always have a counterpart in the original. The
    exclusion is conservative: it sometimes refuses a cut that would have a counterpart, like "q"
    in "q" + combining accent, but never accepts one that does not.
    """
    end = len(position_map) - 1
    return tuple(
        k for k in range(end + 1) if k in (0, end) or position_map[k] != position_map[k - 1]
    )


def normalize_text(text: str) -> str:
    """RN-302: normalization used to compare excerpt and source (see `normalize_with_map`)."""
    return normalize_with_map(text)[0]


def _has_letter_or_digit(text: str) -> bool:
    """RN-302, provisional (option 1 of Q-01-2): an excerpt with no letter or digit is not evidence.

    Without this check, an empty excerpt, one of only spaces or only punctuation ("—") would be a
    "contiguous piece" of almost any source and, under the short-excerpt cap, would support
    level 1. A letter is Unicode category L*; a digit is Nd. Different from `str.isalnum()`,
    which also accepts numbers such as "①", "½", "²" and "Ⅳ", common as list markers in PDFs.
    """
    return any(
        unicodedata.category(character)[0] == "L" or unicodedata.category(character) == "Nd"
        for character in text
    )


def _cuts(text: str) -> frozenset[int]:
    """Positions of the original where a cut does not split a composed character.

    They are the starts of the pieces that NFC normalizes independently, plus the end of the
    text. Cutting at another position would separate, for instance, "e" from the combining
    accent that goes with it.
    """
    return frozenset(start for start, _ in _segments(text)) | {len(text)}


def _valid_positions(source_text: str, start: int, end: int) -> bool:
    if not 0 <= start < end <= len(source_text):
        return False
    cuts = _cuts(source_text)
    return start in cuts and end in cuts


def verify_excerpt(source_text: str, excerpt: str, start: int, end: int) -> bool:
    """RN-302: tells whether the excerpt is a contiguous piece of the source at `[start, end)`.

    The check is strict: the normalized excerpt (`normalize_text`) must equal the normalized
    piece `source_text[start:end]`. Positions count characters of the source text (the
    anonymized text), must be inside it, with `start < end`, and cannot cut a composed character
    in half. An excerpt with no letter or digit is invalid (provisional, Q-01-2). An invalid
    position returns `False`, never raises an exception.
    """
    if not _has_letter_or_digit(normalize_text(excerpt)):
        return False
    if not _valid_positions(source_text, start, end):
        return False
    return normalize_text(source_text[start:end]) == normalize_text(excerpt)


def locate_excerpt(source_text: str, excerpt: str) -> tuple[tuple[int, int], ...]:
    """RN-302: one `(start, end)` position per occurrence of the excerpt in the source, in order.

    The search compares the normalized texts and returns positions in the original, including
    overlapping occurrences. Only occurrences that start and end on a piece boundary count
    (`piece_boundaries`); an occurrence inside a composed character or inside the two-character
    lowercase ("İ") does not count. Every returned position passes `verify_excerpt`.

    One occurrence in the normalized text gives a single position in the original. When the
    excerpt starts or ends on a collapsed space, the position covers the whole run of spaces,
    although `verify_excerpt` also accepts cuts in the middle of it. An excerpt with no letter or
    digit is not located (provisional, Q-01-2). Which occurrence becomes the evidence is up to
    the caller (Q-01-1).
    """
    target = normalize_text(excerpt)
    if not _has_letter_or_digit(target):
        return ()
    normalized, position_map = normalize_with_map(source_text)
    boundaries = frozenset(piece_boundaries(position_map))
    occurrences: list[tuple[int, int]] = []
    start = normalized.find(target)
    while start != -1:
        end = start + len(target)
        if start in boundaries and end in boundaries:
            occurrences.append((position_map[start], position_map[end]))
        start = normalized.find(target, start + 1)
    return tuple(occurrences)


def literal_excerpt(source_text: str, start: int, end: int) -> str:
    """RN-302: the stored excerpt is the literal piece of the source, not the LLM's text.

    After verification, "the stored excerpt is the evidence itself". Storing the piece of the
    source, and not what the LLM wrote, keeps the original's case, quotes and accents. Raises
    `ValueError` if the positions are outside the text or cut a character.
    """
    if not _valid_positions(source_text, start, end):
        msg = f"RN-302: positions [{start}, {end}) invalid for a text of {len(source_text)}"
        raise ValueError(msg)
    return source_text[start:end]


ANONYMIZER_MARKERS: Final = re.compile(
    r"\[(?:nome|email|telefone|endereco|documento|nascimento|link_[0-9]+)\]"
)
"""Markers the anonymizer puts in the text (table in section 5), already normalized.

`[NOME]`, `[EMAIL]`, `[TELEFONE]`, `[ENDERECO]`, `[DOCUMENTO]`, `[NASCIMENTO]` and `[LINK_n]`,
lowercased because RN-303's word count works on the normalized text. The link number only has
ASCII digits, as the anonymizer generates it. The markers are the ones written in section 5 of
the rules: they are part of the anonymized text format, not code identifiers.
"""

SHORT_EXCERPT_CAP: Final = 1
"""RN-303: the highest level that a short piece of evidence supports."""


def count_words(excerpt: str) -> int:
    """RN-303, provisional (option a1 of Q-01-3): number of words in the excerpt.

    A word is a sequence without spaces, in the normalized text (`normalize_text`), with at
    least one letter (L*) or digit (Nd). Stray punctuation ("–", "•") does not count; punctuation
    inside the word does not split it ("full-stack", "Node.js" and "C#" are one word each).
    Anonymizer markers (`ANONYMIZER_MARKERS`) do not count: the text was put there by the
    anonymizer, not written by the person. A marker stuck between letters disappears without
    splitting the word ("dev[NOME]bot" is one word).

    A piece of a marker does not count either (provisional and strict, Q-01-12): RN-302's
    verification accepts an excerpt that cuts a source marker at the edge, like "Docker [LINK_1"
    or "ME] Python". So the first word with "]" and no "[" and the last one with "[" and no "]"
    are left out. In the middle of the excerpt, a marker is always whole.
    """
    text = ANONYMIZER_MARKERS.sub("", normalize_text(excerpt))
    words = [word for word in text.split(" ") if word]
    if words and "]" in words[0] and "[" not in words[0]:
        words = words[1:]
    if words and "[" in words[-1] and "]" not in words[-1]:
        words = words[:-1]
    return sum(1 for word in words if _has_letter_or_digit(word))


def _require_min_words(min_evidence_words_for_level: int) -> None:
    if (
        isinstance(min_evidence_words_for_level, bool)
        or not isinstance(min_evidence_words_for_level, int)
        or min_evidence_words_for_level < 1
    ):
        msg = (
            "RN-303: MIN_EVIDENCE_WORDS_FOR_LEVEL must be an integer of at least 1, "
            f"not {min_evidence_words_for_level!r}"
        )
        raise ValueError(msg)


def short_excerpt_cap(excerpts: Iterable[str], *, min_evidence_words_for_level: int) -> int:
    """RN-303: the level cap given by a competency's valid evidence.

    Evidence with fewer than `MIN_EVIDENCE_WORDS_FOR_LEVEL` words supports at most level 1.
    With several pieces of evidence, the best one counts (provisional, option b1 of Q-01-3): one
    with enough words is enough for there to be no cap (`MAX_LEVEL`, the top of the scale). The
    parameter comes from the caller, read from `config.py`. With no evidence there is no cap to
    compute, because without valid evidence the level is 0; the call raises `ValueError`.
    """
    _require_min_words(min_evidence_words_for_level)
    counts = [count_words(excerpt) for excerpt in excerpts]
    if not counts:
        msg = "RN-303: short-excerpt cap requested without any evidence"
        raise ValueError(msg)
    if max(counts) >= min_evidence_words_for_level:
        return MAX_LEVEL
    return SHORT_EXCERPT_CAP


# ---------------------------------------------------------------- what supports a level (01.8)


class DiscardReason(StrEnum):
    """RN-304: why the code discards something the LLM proposed, counted without text (RN-804).

    The first three discard a piece of evidence; INVALID_INDICATOR discards the proposed level
    itself, when the cited indicator does not exist or belongs to another competency.
    """

    INVALID_EXCERPT = "INVALID_EXCERPT"
    UNKNOWN_SOURCE = "UNKNOWN_SOURCE"
    INSUFFICIENT_EXAMPLE = "INSUFFICIENT_EXAMPLE"
    INVALID_INDICATOR = "INVALID_INDICATOR"


def example_supports_level(example: ConcreteExample | None) -> bool:
    """RN-305: the example has situation, action and result filled in and a supporting context.

    A field with only spaces counts as empty. A COURSE or OTHER context does not support. Whether
    the fields summarize the excerpt without adding facts is measured by the evaluation (RN-904).
    """
    if example is None:
        return False
    if not isinstance(example, ConcreteExample):
        raise ValueError(f"example must be a ConcreteExample: {type(example).__name__}")
    fields = (example.situation, example.action, example.result)
    return all(field.strip() for field in fields) and context_supports_level(example.context)


@dataclass(frozen=True, kw_only=True)
class TextSource:
    """Anonymized text of a source, with its origin: the resume or one of the person's messages.

    The origin comes from whoever stores the source, never from the evidence's label: it is what
    says whether the evidence needs a concrete example (RN-305).
    """

    origin: EvidenceOrigin
    text: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "origin", EvidenceOrigin(self.origin))
        if not isinstance(self.text, str):
            raise ValueError(f"source text must be text: {type(self.text).__name__}")


def reason_not_to_support(
    evidence: Evidence, sources: Mapping[str, TextSource]
) -> DiscardReason | None:
    """RN-302 and RN-305: why the evidence does not support a level, or None if it does.

    `sources` holds each source by `source_id`. A single reason, in this order: unknown source
    (not in `sources`, or with an origin different from the evidence's), excerpt that does not
    match at its positions (RN-302) and, for CONVERSATION evidence, insufficient example
    (RN-305). Resume evidence needs no example, and only the source decides that it comes from
    the resume: a conversation sentence labeled RESUME is discarded. The indicator is checked
    together with the accepted level (task 01.9).
    """
    if not isinstance(evidence, Evidence):
        raise ValueError(f"evidence must be an Evidence: {type(evidence).__name__}")
    if not isinstance(sources, Mapping):
        raise ValueError("sources must be a {source_id: TextSource} mapping")
    source = sources.get(evidence.source_id)
    if source is None:
        return DiscardReason.UNKNOWN_SOURCE
    if not isinstance(source, TextSource):
        raise ValueError(f"sources only accepts TextSource: {type(source).__name__}")
    if source.origin is not evidence.origin:
        return DiscardReason.UNKNOWN_SOURCE
    if not verify_excerpt(source.text, evidence.excerpt, evidence.start, evidence.end):
        return DiscardReason.INVALID_EXCERPT
    if evidence.origin is EvidenceOrigin.CONVERSATION and not example_supports_level(
        evidence.example
    ):
        return DiscardReason.INSUFFICIENT_EXAMPLE
    return None


def answer_excerpt_in_message(answer: StructuredAnswer, message: str) -> tuple[int, int] | None:
    """RN-509 (partial: the schema retry belongs to stage 5): the example's position in the message.

    Returns `(start, end)` of the first occurrence of the excerpt in the message, which is the
    position of the evidence to create (Q-01-1, option (A), issue #2: the LLM does not report
    positions). Returns None, and the answer counts as having no example, when the LLM did not
    say there is an example, did not bring the example or the excerpt is not in the message.
    Whether the example supports a level is RN-305 (`example_supports_level`), checked on the
    created evidence.
    """
    if not isinstance(answer, StructuredAnswer):
        raise ValueError(f"answer must be a StructuredAnswer: {type(answer).__name__}")
    if not isinstance(message, str):
        raise ValueError(f"message must be text: {type(message).__name__}")
    if not answer.has_example or answer.example is None:
        return None
    occurrences = locate_excerpt(message, answer.excerpt)
    return occurrences[0] if occurrences else None


# ---------------------------------------------------------------- accepted level (01.9)


@dataclass(frozen=True, kw_only=True)
class AcceptedLevel:
    """RN-304: the level the code accepts, the evidence that passed the check and the discards.

    `valid_evidence` keeps the order received and is never empty with level 1 or above (RN-301).
    It may hold evidence with level 0 (for instance, when the indicator does not exist): that
    evidence passed the check but is not accepted. By Q-01-6 (A), "accepted" means level 1 or
    above, so with level 0 the caller neither links the evidence to the competency nor turns it
    into a RESUME_ADJUSTMENT item (RN-512); decide by `level`, never by `valid_evidence` alone.
    `discards` has one count per `DiscardReason`, zero included, and no text (RN-804). Copy and
    pickle work (`__reduce__`).
    """

    level: int
    valid_evidence: tuple[Evidence, ...]
    discards: Mapping[DiscardReason, int] = field(hash=False)

    def __post_init__(self) -> None:
        if isinstance(self.level, bool) or not isinstance(self.level, int):
            raise ValueError(f"level must be an integer: {self.level!r}")
        if not MIN_LEVEL <= self.level <= MAX_LEVEL:
            raise ValueError(f"level must go from {MIN_LEVEL} to {MAX_LEVEL}: {self.level}")
        valid = _evidence_tuple(self.valid_evidence)
        if self.level > MIN_LEVEL and not valid:
            raise ValueError(f"RN-301: level {self.level} without valid evidence")
        if not isinstance(self.discards, Mapping):
            raise ValueError(f"discards must be a mapping: {type(self.discards).__name__}")
        counts = {reason: self.discards.get(reason, 0) for reason in DiscardReason}
        if set(self.discards) - set(DiscardReason) or not all(
            type(count) is int and count >= 0 for count in counts.values()
        ):
            raise ValueError("discards must be a count of at least 0 per DiscardReason")
        object.__setattr__(self, "valid_evidence", valid)
        object.__setattr__(self, "discards", MappingProxyType(counts))

    def __reduce__(self) -> tuple[object, ...]:
        return (_rebuild_accepted_level, (self.level, self.valid_evidence, dict(self.discards)))


def _rebuild_accepted_level(
    level: int, valid_evidence: tuple[Evidence, ...], discards: dict[DiscardReason, int]
) -> AcceptedLevel:
    return AcceptedLevel(level=level, valid_evidence=valid_evidence, discards=discards)


def _evidence_tuple(evidence: Iterable[Evidence]) -> tuple[Evidence, ...]:
    """The evidence as a tuple, refusing what is not an ordered collection of `Evidence` or
    repeats an ID. A set is refused: its order would depend on the hash seed."""
    if isinstance(evidence, str | Mapping | Set | Evidence) or not isinstance(evidence, Iterable):
        raise ValueError(f"evidence must be a collection of Evidence: {type(evidence).__name__}")
    items = tuple(evidence)
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, Evidence):
            raise ValueError(f"evidence only accepts Evidence: {type(item).__name__}")
        if item.id in seen:
            raise ValueError(f"evidence repeats the ID {item.id!r}")
        seen.add(item.id)
    return items


def _require_indicator_id(indicator_id: object) -> None:
    if indicator_id is not None and not isinstance(indicator_id, str):
        raise ValueError(f"indicator_id must be text or None: {type(indicator_id).__name__}")


def _accept(
    *,
    proposed_level: int,
    indicator_level: int | None,
    evidence: Iterable[Evidence],
    sources: Mapping[str, TextSource],
    min_evidence_words_for_level: int,
) -> AcceptedLevel:
    """RN-304 and RN-301: the common core, once the indicator's level is known.

    `indicator_level` None means a nonexistent indicator, or one from another competency: level
    0, counted as INVALID_INDICATOR when a level was proposed. Each piece of evidence goes through
    `reason_not_to_support` (RN-302, RN-305); the discarded ones are counted by reason. Without
    valid evidence the level is 0 (RN-301). Otherwise, the level is the lowest of the proposed
    level, the indicator's level and the RN-303 cap computed over the valid evidence.
    """
    if (
        isinstance(proposed_level, bool)
        or not isinstance(proposed_level, int)
        or not MIN_LEVEL <= proposed_level <= MAX_LEVEL
    ):
        raise ValueError(
            f"proposed_level must be an integer from {MIN_LEVEL} to {MAX_LEVEL}: {proposed_level!r}"
        )
    _require_min_words(min_evidence_words_for_level)
    discards: Counter[DiscardReason] = Counter()
    valid: list[Evidence] = []
    for item in _evidence_tuple(evidence):
        reason = reason_not_to_support(item, sources)
        if reason is None:
            valid.append(item)
        else:
            discards[reason] += 1
    if indicator_level is None and proposed_level > MIN_LEVEL:
        discards[DiscardReason.INVALID_INDICATOR] += 1
    if indicator_level is None or not valid:
        level = MIN_LEVEL
    else:
        cap = short_excerpt_cap(
            [item.excerpt for item in valid],
            min_evidence_words_for_level=min_evidence_words_for_level,
        )
        level = min(proposed_level, indicator_level, cap)
    return AcceptedLevel(level=level, valid_evidence=tuple(valid), discards=dict(discards))


def accept_generic_level(
    *,
    proposed_level: int,
    indicator_id: str | None,
    evidence: Iterable[Evidence],
    sources: Mapping[str, TextSource],
    min_evidence_words_for_level: int,
) -> AcceptedLevel:
    """RN-304 in stage 1: the indicator is `GEN_n`, worth n (section 2.1).

    Any other ID, a matrix indicator included, is a nonexistent indicator and gives level 0.
    The parameter comes from the caller, read from `config.py`.
    """
    _require_indicator_id(indicator_id)
    indicator_level = None if indicator_id is None else generic_indicator_level(indicator_id)
    return _accept(
        proposed_level=proposed_level,
        indicator_level=indicator_level,
        evidence=evidence,
        sources=sources,
        min_evidence_words_for_level=min_evidence_words_for_level,
    )


def accept_level_in_matrix(
    matrix: Matrix,
    competency_id: str,
    *,
    proposed_level: int,
    indicator_id: str | None,
    evidence: Iterable[Evidence],
    sources: Mapping[str, TextSource],
    min_evidence_words_for_level: int,
) -> AcceptedLevel:
    """RN-304 against the target matrix: the indicator's level is where it appears in the matrix.

    An indicator that is not in the matrix (`GEN_n` included) or that belongs to another
    competency gives level 0. A competency outside the matrix is a programming error
    (`ValueError`). The parameter comes from the caller, read from `config.py`.
    """
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")
    if matrix.competency(competency_id) is None:
        raise ValueError(f"{competency_id!r} is not a competency of matrix {matrix.id}")
    _require_indicator_id(indicator_id)
    located = None if indicator_id is None else matrix.locate_indicator(indicator_id)
    indicator_level = located[1] if located is not None and located[0].id == competency_id else None
    return _accept(
        proposed_level=proposed_level,
        indicator_level=indicator_level,
        evidence=evidence,
        sources=sources,
        min_evidence_words_for_level=min_evidence_words_for_level,
    )
