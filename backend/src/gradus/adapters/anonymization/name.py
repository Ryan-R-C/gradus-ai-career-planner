"""The person's name anywhere in the text (RN-204, RN-803, RN-804; task 04.12; docs/adr/0006).

Two steps, both deterministic and in memory only (nothing is logged or written):

1. `learn_name_parts`: the parts of the person's name, learned from the start of the resume,
   before the first section title (at most `MAX_HEADER_LINES` non-blank lines). Each header line
   loses a leading label ("Nome:", "Full name:") and is cut into columns (a tab or three spaces
   or more); two consecutive short lines of name words are also read joined, when one of them
   is a single word ("SÉRGIO" / "GONÇALVES ASSUNÇÃO"). A candidate is a unit shaped like a name
   (two to six capitalized or all-capitals words, no digits) or a person entity that spaCy marks
   in it (runs of words in capitals are also read title-cased, because the small models miss
   names in capitals). A unit with a document title ("Currículo"), a section title or a job-title
   word ("Engenheira", "Developer") is never a candidate.

   The email breaks ties: the first candidate that an email's local part confirms (a part of
   three letters or more inside it, ignoring case and accents) is the name. When no email
   confirms a candidate (or there is none), the name is the union of the name-shaped units that
   a person entity covers, or, if spaCy covers none, of every name-shaped unit (replacing too
   much is the safe side); the first unit's first part stays the first name. Failing both, the
   first person entity of two parts or more. Particles ("de", "da", "dos"...) are never name
   parts; a suffix ("Neto", "Filho", "Júnior"...) is one only when it is the only other word
   ("Caio Neto").
2. `replace_learned_name`: each occurrence of the learned name becomes `[NOME]`, on a folded copy
   of the text (NFKD, lowercase, no accents, Unicode spaces, apostrophes and dashes made ASCII).
   Following the author's answer to Q-04-2, option (c) (issue #5): two or more parts in a row,
   with particles between them ("Conceição de ARAÚJO"); the first name alone (and each half of a
   hyphenated first name); the inverted form of citations ("ASSUNÇÃO, S. G.", "Assunção, Sérgio
   Gonçalves") when the initials are those of the parts; and handles and joined-up forms derived
   from the parts ("@joaoaraujo", "JoaoDeAraujo", "joao.araujo", "jaraujo", with an optional "@"
   before and digits after). Another part alone (a surname that may be a city, "Assunção") is
   left to spaCy: it becomes `[NOME]` only when spaCy marks a person there (pass 3 of
   `presidio_anonymizer.py`). An English possessive stays after the marker ("[NOME]'s team").

`has_learned_name_left` is the safety net of the final check (decision 8): the same forms, but
no isolated part, looked for in the output.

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
_MAX_SPLIT_LINE_WORDS: Final = 3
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
"""Words after a name ("Filho", "Júnior") that are name parts only when they are the only other
word (folded)."""

_DOCUMENT_TITLES: Final = frozenset({"curriculo", "curriculum", "vitae", "resume", "cv"})

_JOB_TITLE_STEMS: Final = (
    # pt
    "administrador",
    "analista",
    "arquitet",
    "assistente",
    "auxiliar",
    "cientista",
    "consultor",
    "coordenador",
    "dados",
    "desenvolvedor",
    "diretor",
    "enfermeir",
    "engenheir",
    "especialista",
    "estagiari",
    "gerente",
    "lider",
    "pleno",
    "programador",
    "supervisor",
    "tecnic",
    # en
    "administrator",
    "analyst",
    "architect",
    "backend",
    "consultant",
    "coordinator",
    "data",
    "designer",
    "developer",
    "director",
    "engineer",
    "frontend",
    "intern",
    "manager",
    "nurse",
    "officer",
    "programmer",
    "scientist",
    "senior",
    "software",
    "specialist",
    "technician",
)
"""Technical: beginnings of common job-title words (folded). A header unit with one of them is
not taken as the name, so a job title above the name never wins over it."""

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
_NAME_WORD: Final = re.compile(r"[^\W\d_]+(?:['’ʼ-][^\W\d_]+)*")
_LABEL: Final = re.compile(
    r"^[^\S\r\n]*(?:nome(?:[^\S\r\n]+completo)?|full[^\S\r\n]+name|name)[^\S\r\n]*[:：]",
    re.IGNORECASE,
)
_COLUMN_GAP: Final = re.compile(r"\t|[^\S\r\n]{3,}")
_MARKER: Final = re.compile(r"\[[A-Z]+(?:_\d+)?\]")
_SPACE: Final = r"[^\S\r\n]"

_APOSTROPHES: Final = frozenset("’‘ʼ`´")
_DASHES: Final = frozenset("\u2010\u2011\u2012\u2013\u2014\u2015\u2212")


# ---------------------------------------------------------------- folding


def _fold_character(character: str) -> str:
    """The character in compatibility form (NFKD: fullwidth letters, ligatures), lowercase and
    without accents; Unicode spaces become " ", apostrophes "'" and dashes "-"; a combining mark
    folds to nothing."""
    if unicodedata.combining(character):
        return ""
    if character in _APOSTROPHES:
        return "'"
    if character in _DASHES:
        return "-"
    if character.isspace() and character not in "\r\n":
        return " "
    pieces: list[str] = []
    for piece in unicodedata.normalize("NFKD", character):
        if unicodedata.combining(piece):
            continue
        lower = piece.lower()
        pieces.append(lower if len(lower) == 1 else piece)
    return "".join(pieces)


def fold(text: str) -> str:
    """The text folded for comparison ("Conceição" -> "conceicao", "ﬁ" -> "fi")."""
    return "".join(_fold_character(c) for c in text)


def _folded_with_origin(text: str) -> tuple[str, list[int]]:
    """The folded text and, for each of its characters, the offset of its source in `text` (a
    character may fold to several, or to none)."""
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


def _is_section_title(unit: str) -> bool:
    return fold(unit).strip().rstrip(":").strip() in _SECTION_TITLES


def _excluded(unit: str) -> bool:
    """Whether the unit has a document title, a section title or a job-title word."""
    if _is_section_title(unit):
        return True
    for word in _WORD.findall(fold(unit)):
        if word in _DOCUMENT_TITLES or word in _SECTION_TITLES:
            return True
        if any(word.startswith(stem) for stem in _JOB_TITLE_STEMS):
            return True
    return False


def _header_units(text: str) -> list[str]:
    """The pieces of the header lines, without a leading label, cut into columns, before the
    first section title; at most `MAX_HEADER_LINES` non-blank lines."""
    units: list[str] = []
    lines = 0
    for match in _LINE.finditer(text):
        line = match.group()
        if not line.strip():
            continue
        lines += 1
        line = _LABEL.sub("", line, count=1)
        for column in _COLUMN_GAP.split(line):
            if not column.strip():
                continue
            if _is_section_title(column):
                return units
            units.append(column.strip())
        if lines == MAX_HEADER_LINES:
            break
    return units


def _name_words(unit: str) -> list[str] | None:
    """The words of `unit` when all of them are name words (letters, apostrophes, hyphens) and
    each one that is not a particle starts with a capital, otherwise None."""
    words = unit.split()
    if not words or not all(_NAME_WORD.fullmatch(word) for word in words):
        return None
    if any(not word[0].isupper() for word in words if fold(word) not in PARTICLES):
        return None
    return words


def _parts_of(words: Iterable[str]) -> tuple[str, ...]:
    """The name parts among `words`: no particle, no initial, no repeated part; a suffix only
    when it is the only other word."""
    words = [w for w in words if fold(w) not in PARTICLES and len(_letters(w)) >= _MIN_PART_LETTERS]
    core = [w for w in words if fold(w) not in SUFFIXES]
    chosen = words if len(core) == 1 else core
    parts: list[str] = []
    seen: set[str] = set()
    for word in chosen:
        folded = fold(word)
        if folded not in seen:
            seen.add(folded)
            parts.append(word)
    return tuple(parts)


def _name_shaped(unit: str) -> tuple[str, ...]:
    """The parts of `unit` when it is shaped like a name and has no excluded word, else ()."""
    words = _name_words(unit)
    if words is None or len(words) > _MAX_NAME_WORDS or _excluded(unit):
        return ()
    parts = _parts_of(words)
    return parts if len(parts) >= _MIN_NAME_PARTS else ()


def _is_capitals(word: str) -> bool:
    return any(c.isupper() for c in word) and not any(c.islower() for c in word)


def _same_style(first: list[str], second: list[str]) -> bool:
    return all(_is_capitals(w) for w in first + second) or not any(
        _is_capitals(w) for w in first + second
    )


def _candidate_units(units: list[str]) -> list[str]:
    """The units in order, each preceded by its join with the next unit when both are short
    lines of name words in the same style and one of them is a single word."""
    candidates: list[str] = []
    for index, unit in enumerate(units):
        if index + 1 < len(units):
            first, second = _name_words(unit), _name_words(units[index + 1])
            if (
                first is not None
                and second is not None
                and max(len(first), len(second)) <= _MAX_SPLIT_LINE_WORDS
                and min(len(first), len(second)) == 1
                and _same_style(first, second)
                and not _excluded(unit)
                and not _excluded(units[index + 1])
            ):
                candidates.append(f"{unit} {units[index + 1]}")
        candidates.append(unit)
    return candidates


def _title_case_capitals(unit: str) -> str:
    """The unit with each word in capitals title-cased, one character for one character."""

    def title(match: re.Match[str]) -> str:
        word = match.group()
        if len(word) < _MIN_PART_LETTERS or not _is_capitals(word):
            return word
        rest = "".join(c.lower() if len(c.lower()) == 1 else c for c in word[1:])
        return word[0] + rest

    return re.sub(r"[^\W\d_]+", title, unit)


def _person_candidates(unit: str, find_persons: PersonFinder) -> list[tuple[str, ...]]:
    """The name parts of each person entity in `unit`, in order; words in capitals are also
    read title-cased."""
    readings = [unit]
    titled = _title_case_capitals(unit)
    if titled != unit:
        readings.append(titled)
    candidates: list[tuple[str, ...]] = []
    for reading in readings:
        for start, end in sorted(find_persons(reading)):
            piece = unit[start:end]
            if "@" in piece or "/" in piece or _excluded(piece):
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


def _covers(person: Sequence[str], shaped: Sequence[str]) -> bool:
    return {fold(p) for p in shaped} <= {fold(p) for p in person}


def _union(candidates: Iterable[Sequence[str]]) -> tuple[str, ...]:
    return _parts_of(part for candidate in candidates for part in candidate)


def learn_name_parts(text: str, find_persons: PersonFinder) -> tuple[str, ...]:
    """RN-204 (task 04.12): the parts of the person's name, as written at the start of the
    resume, or () when no name is found there (rules in the module docstring)."""
    email_locals = [_letters(m.group(1)) for m in _EMAIL_LOCAL.finditer(text)]
    shaped_units: list[tuple[str, ...]] = []
    covered: list[tuple[str, ...]] = []
    persons_found: list[tuple[str, ...]] = []
    for unit in _candidate_units(_header_units(text)):
        shaped = _name_shaped(unit)
        persons = _person_candidates(unit, find_persons)
        for candidate in (shaped, *persons):
            if candidate and _confirmed(candidate, email_locals):
                return candidate
        if shaped:
            shaped_units.append(shaped)
            if any(_covers(person, shaped) for person in persons):
                covered.append(shaped)
        persons_found.extend(persons)
    if covered:
        return _union(covered)
    if shaped_units:
        return _union(shaped_units)
    return persons_found[0] if persons_found else ()


# ---------------------------------------------------------------- step 2: replacing it


def _alternation(words: Iterable[str]) -> str:
    ordered = sorted(set(words), key=lambda w: (-len(w), w))
    return "(?:" + "|".join(re.escape(w) for w in ordered) + ")"


def _with_halves(part: str) -> list[str]:
    """The folded part and, for a hyphenated part, each half ("ana-clara", "ana", "clara")."""
    folded = fold(part)
    halves = [h for h in folded.split("-") if len(h) >= _MIN_PART_LETTERS]
    return [folded, *halves] if len(halves) > 1 else [folded]


def _patterns(name_parts: Sequence[str]) -> list[re.Pattern[str]]:
    """The patterns, on the folded text, of the learned name (Q-04-2, option (c))."""
    usable = [p for p in name_parts if len(_letters(p)) >= _MIN_PART_LETTERS]
    if not usable:
        return []
    words = [w for part in usable for w in _with_halves(part)]
    part = _alternation(words)
    particle = _alternation(PARTICLES)
    suffix = _alternation(SUFFIXES)
    separator = rf"(?:{_SPACE}+|{_SPACE}*-{_SPACE}*)"
    line_break = rf"{_SPACE}*\r?\n{_SPACE}*"
    # a name may be split over two lines ("SÉRGIO GONÇALVES" / "ASSUNÇÃO"); each line's piece
    # becomes its own marker (find_name_spans), so the line breaks stay
    sequence = (
        rf"(?<!\w){part}(?:(?:{separator}|{line_break})(?:{particle}{separator})*{part})+"
        rf"(?:{separator}{suffix})?(?!\w)"
    )
    first_name = rf"(?<!\w){_alternation(_with_halves(usable[0]))}(?!\w)"
    patterns = [sequence, first_name]

    surnames = [w for p in usable[1:] for w in _with_halves(p)]
    if surnames:
        initials = "".join(sorted({re.escape(w[0]) for w in words}))
        givens = rf"{part}(?:{separator}(?:{particle}{separator})*{part})*(?!\w)"
        given_initials = rf"[{initials}]\.(?:{_SPACE}*[{initials}]\.)*"
        patterns.append(
            rf"(?<!\w){_alternation(surnames)}{_SPACE}*,{_SPACE}*(?:{givens}|{given_initials})"
        )

    letters = [_letters(p) for p in usable[:_MAX_NAME_WORDS]]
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


def _line_pieces(text: str, start: int, end: int) -> Iterable[tuple[int, int]]:
    """The pieces of a span on each line, trimmed of spaces."""
    for match in _LINE.finditer(text, start, end):
        piece_start, piece_end = match.start(), match.end()
        while piece_start < piece_end and text[piece_start].isspace():
            piece_start += 1
        while piece_end > piece_start and text[piece_end - 1].isspace():
            piece_end -= 1
        if piece_start < piece_end:
            yield piece_start, piece_end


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
            found.extend(_line_pieces(text, start, end))
    kept: list[tuple[int, int]] = []
    for start, end in sorted(set(found), key=lambda s: (s[0] - s[1], s[0])):
        if all(end <= other_start or start >= other_end for other_start, other_end in kept):
            kept.append((start, end))
    return sorted(kept)


def has_learned_name_left(text: str, name_parts: Sequence[str]) -> bool:
    """RN-205 (decision 8, safety net): whether the learned first name, a sequence of two parts
    or more, an inverted citation or a joined-up form is still in `text`, outside the markers.
    An isolated part other than the first name does not count (Q-04-2, option (c))."""
    masked = _MARKER.sub(lambda m: " " * len(m.group()), text)
    return bool(find_name_spans(masked, name_parts))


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
