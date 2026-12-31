"""The person's name anywhere in the text (RN-204, RN-803, RN-804; task 04.12; docs/adr/0006).

Two steps, both deterministic and in memory only (nothing is logged or written):

1. `learn_name_parts`: the parts of the person's name, learned from the start of the resume,
   before the first section title (at most `MAX_HEADER_LINES` non-blank lines). A candidate is
   a header line shaped like a name (two to six words, each capitalized or the whole line in
   capitals, no digits) or a person entity that spaCy marks in a header line (the line is also
   read title-cased when it is all capitals, because the small models miss names in capitals).
   When the text has an email, a candidate is only accepted if the email's local part confirms
   it (a part of three letters or more inside the local part, ignoring case and accents); without
   an email, the first person entity of the header is accepted. A candidate needs two name parts
   or more. Particles ("de", "da", "dos"...)
   and suffixes ("Filho", "Júnior"...) are never name parts on their own.
2. `replace_learned_name`: each occurrence of the learned name becomes `[NOME]`, ignoring case and
   accents. Following the author's answer to Q-04-2, option (c) (issue #5): two or more parts in
   a row, with particles between them ("Conceição de ARAÚJO"); the first name alone; and handles
   and joined-up forms derived from the parts ("@joaoaraujo", "JoaoDeAraujo", "joao.araujo",
   "jaraujo", with an optional "@" before and digits after). Another part alone (a surname
   that may be a city, "Assunção") is left to spaCy: it becomes `[NOME]` only when spaCy marks a
   person there (pass 3 of `presidio_anonymizer.py`). An English possessive stays after the
   marker ("[NOME]'s team").

The name parts go only into the `AnonymizationContext` the anonymizer returns (RN-803); nothing
here keeps them between calls.
"""

import itertools
import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from typing import Final

from gradus.domain.resume import MarkerType

PersonFinder = Callable[[str], Iterable[tuple[int, int]]]
"""The (start, end) spans of the person entities that entity recognition finds in one line."""

MAX_HEADER_LINES: Final = 8
"""Technical (not an RN parameter): how many non-blank lines, at most, before the first section
title are read as the header where the name is learned."""

_MAX_NAME_WORDS: Final = 6
_MIN_NAME_PARTS: Final = 2
"""A name is learned only with two parts or more, so a lone word spaCy takes for a person
("CPF", a job title) never becomes a name part replaced everywhere."""
_MIN_PART_LETTERS: Final = 2
_MIN_CONFIRMING_LETTERS: Final = 3
_MIN_JOINED_LETTERS: Final = 4

PARTICLES: Final = frozenset(
    {"d", "da", "das", "de", "del", "della", "der", "di", "do", "dos", "du", "e", "van", "von"}
)
"""Words between the parts of a name that are not name parts on their own (folded)."""

SUFFIXES: Final = frozenset(
    {"filha", "filho", "ii", "iii", "iv", "jr", "junior", "neta", "neto", "sobrinho", "sr"}
)
"""Words after a name ("Filho", "Júnior") that are not name parts on their own (folded)."""

_SECTION_TITLES: Final = frozenset(
    {
        # pt
        "resumo",
        "resumo profissional",
        "perfil",
        "perfil profissional",
        "objetivo",
        "objetivos",
        "sobre",
        "sobre mim",
        "experiencia",
        "experiencias",
        "experiencia profissional",
        "historico profissional",
        "formacao",
        "formacao academica",
        "educacao",
        "escolaridade",
        "habilidades",
        "competencias",
        "conhecimentos",
        "idiomas",
        "cursos",
        "certificacoes",
        "projetos",
        # en
        "summary",
        "professional summary",
        "profile",
        "objective",
        "about",
        "about me",
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "education",
        "skills",
        "technical skills",
        "languages",
        "courses",
        "certifications",
        "projects",
    }
)
"""Section titles of a resume (folded); the header ends at the first one."""

_LINE: Final = re.compile(r"[^\r\n]+")
_EMAIL_LOCAL: Final = re.compile(r"([\w.%+-]+)@[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,}")
_WORD: Final = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_NAME_WORD: Final = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*")


# ---------------------------------------------------------------- folding


def _fold_character(character: str) -> str:
    """The character lowercase and without accents; a combining mark folds to nothing."""
    if unicodedata.combining(character):
        return ""
    lower = character.lower()
    if len(lower) != 1:
        lower = character
    return "".join(c for c in unicodedata.normalize("NFD", lower) if not unicodedata.combining(c))


def fold(text: str) -> str:
    """The text lowercase and without accents ("Conceição" -> "conceicao")."""
    return "".join(_fold_character(c) for c in text)


def _folded_with_origin(text: str) -> tuple[str, list[int]]:
    """The folded text and, for each of its characters, the offset of its source in `text`."""
    pieces: list[str] = []
    origin: list[int] = []
    for index, character in enumerate(text):
        folded = _fold_character(character)
        pieces.append(folded)
        origin.extend([index] * len(folded))
    return "".join(pieces), origin


def _letters(text: str) -> str:
    return "".join(c for c in fold(text) if c.isalpha())


# ---------------------------------------------------------------- step 1: learning the name


def _header_lines(text: str) -> list[str]:
    """The non-blank lines before the first section title, at most `MAX_HEADER_LINES`."""
    lines: list[str] = []
    for match in _LINE.finditer(text):
        line = match.group()
        if not line.strip():
            continue
        if fold(line).strip().rstrip(":").strip() in _SECTION_TITLES:
            break
        lines.append(line)
        if len(lines) == MAX_HEADER_LINES:
            break
    return lines


def _parts_of(words: Iterable[str]) -> tuple[str, ...]:
    """The name parts among `words`: no particle, no suffix, no initial, no repeated part."""
    parts: list[str] = []
    seen: set[str] = set()
    for word in words:
        folded = fold(word)
        if folded in PARTICLES or folded in SUFFIXES or len(_letters(word)) < _MIN_PART_LETTERS:
            continue
        if folded not in seen:
            seen.add(folded)
            parts.append(word)
    return tuple(parts)


def _name_shaped(line: str) -> tuple[str, ...]:
    """The parts of `line` when the whole line is shaped like a name, otherwise ()."""
    words = line.split()
    if not 2 <= len(words) <= _MAX_NAME_WORDS:
        return ()
    if not all(_NAME_WORD.fullmatch(word) for word in words):
        return ()
    all_capitals = not any(c.islower() for c in line)
    for word in words:
        folded = fold(word)
        if folded in PARTICLES:
            continue
        if not (all_capitals or word[0].isupper()):
            return ()
    parts = _parts_of(words)
    return parts if len(parts) >= _MIN_NAME_PARTS else ()


def _person_candidates(line: str, find_persons: PersonFinder) -> list[tuple[str, ...]]:
    """The name parts of each person entity in `line`, in order; an all-capitals line is also
    read title-cased."""
    readings = [line]
    if not any(c.islower() for c in line) and len(line.title()) == len(line):
        readings.append(line.title())
    candidates: list[tuple[str, ...]] = []
    for reading in readings:
        for start, end in sorted(find_persons(reading)):
            piece = line[start:end]
            if "@" in piece or "/" in piece:
                continue
            parts = _parts_of(_WORD.findall(piece))
            if len(parts) >= _MIN_NAME_PARTS and parts not in candidates:
                candidates.append(parts)
    return candidates


def _confirmed(parts: Sequence[str], email_locals: Sequence[str]) -> bool:
    """Whether a part of three letters or more is inside the local part of an email."""
    return any(
        len(letters) >= _MIN_CONFIRMING_LETTERS and letters in local
        for letters in (_letters(part) for part in parts)
        for local in email_locals
    )


def learn_name_parts(text: str, find_persons: PersonFinder) -> tuple[str, ...]:
    """RN-204 (task 04.12): the parts of the person's name, as written at the start of the
    resume, or () when no name is found there.

    With an email in the text, the first header candidate the email confirms; without one, the
    first person entity of the header (the whole line when the line is shaped like a name).
    """
    email_locals = [_letters(m.group(1)) for m in _EMAIL_LOCAL.finditer(text)]
    for line in _header_lines(text):
        shaped = _name_shaped(line)
        persons = _person_candidates(line, find_persons)
        if email_locals:
            for candidate in (shaped, *persons):
                if candidate and _confirmed(candidate, email_locals):
                    return candidate
        elif persons:
            return shaped or persons[0]
    return ()


# ---------------------------------------------------------------- step 2: replacing it


def _alternation(words: Iterable[str]) -> str:
    return (
        "(?:" + "|".join(re.escape(w) for w in sorted(set(words), key=lambda w: (-len(w), w))) + ")"
    )


def _patterns(name_parts: Sequence[str]) -> list[re.Pattern[str]]:
    """The patterns, on the folded text, of the learned name (Q-04-2, option (c))."""
    folded = [fold(part) for part in name_parts]
    folded = [part for part in folded if len(part) >= _MIN_PART_LETTERS]
    if not folded:
        return []
    part = _alternation(folded)
    particle = _alternation(PARTICLES)
    suffix = _alternation(SUFFIXES)
    separator = r"(?:[ \t]+|[ \t]*-[ \t]*)"
    sequence = (
        rf"(?<!\w){part}(?:{separator}(?:{particle}{separator})*{part})+"
        rf"(?:{separator}{suffix})?(?!\w)"
    )
    first_name = rf"(?<!\w){re.escape(folded[0])}(?!\w)"
    patterns = [sequence, first_name]

    letters = [_letters(p) for p in name_parts[:_MAX_NAME_WORDS]]
    letters = [p for p in letters if len(p) >= _MIN_PART_LETTERS]
    joiner = rf"[._-]?(?:{particle}[._-]?)?"
    joined: set[str] = set()
    for size in range(2, len(letters) + 1):
        for combination in itertools.combinations(letters, size):
            if sum(map(len, combination)) >= _MIN_JOINED_LETTERS:
                joined.add(joiner.join(re.escape(p) for p in combination))
    if letters:
        initial = re.escape(letters[0][0])
        joined.update(
            rf"{initial}[._-]?{re.escape(p)}"
            for p in letters[1:]
            if 1 + len(p) >= _MIN_JOINED_LETTERS
        )
    if joined:
        alternatives = "|".join(sorted(joined, key=lambda f: (-len(f), f)))
        patterns.append(rf"(?<![\w@])@?(?:{alternatives})\d*(?!\w)")
    return [re.compile(p, re.IGNORECASE) for p in patterns]


def find_name_spans(text: str, name_parts: Sequence[str]) -> list[tuple[int, int]]:
    """RN-204: the (start, end) spans of `text` where the learned name is, without overlaps (the
    longer span wins, then the earlier one), in order."""
    if not name_parts:
        return []
    folded, origin = _folded_with_origin(text)
    found: list[tuple[int, int]] = []
    for pattern in _patterns(name_parts):
        for match in pattern.finditer(folded):
            if match.end() == match.start():
                continue
            start = origin[match.start()]
            end = origin[match.end() - 1] + 1
            while end < len(text) and unicodedata.combining(text[end]):
                end += 1
            found.append((start, end))
    kept: list[tuple[int, int]] = []
    for start, end in sorted(set(found), key=lambda s: (s[0] - s[1], s[0])):
        if all(end <= other_start or start >= other_end for other_start, other_end in kept):
            kept.append((start, end))
    return sorted(kept)


def replace_learned_name(
    text: str, markers: Sequence[tuple[int, int]], name_parts: Sequence[str]
) -> tuple[str, list[tuple[int, int]], int]:
    """RN-204: the text with each occurrence of the learned name replaced by `[NOME]`, the ranges
    of every marker in the new text (the earlier ones, moved, and the new ones) and how many
    names were replaced. A span that touches an earlier marker is dropped."""
    spans = [
        (start, end)
        for start, end in find_name_spans(text, name_parts)
        if all(end <= m_start or start >= m_end for m_start, m_end in markers)
    ]
    marker = MarkerType.NAME.marker()
    ranges = sorted(
        [(start, end, False) for start, end in markers] + [(s, e, True) for s, e in spans]
    )
    pieces: list[str] = []
    new_markers: list[tuple[int, int]] = []
    position = 0
    shift = 0
    for start, end, is_name in ranges:
        piece = marker if is_name else text[start:end]
        pieces.extend((text[position:start], piece))
        new_markers.append((start + shift, start + shift + len(piece)))
        shift += len(piece) - (end - start)
        position = end
    pieces.append(text[position:])
    return "".join(pieces), new_markers, len(spans)
