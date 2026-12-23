"""Evidence: text normalization with a position map (RN-302; tasks 01.5 and 01.25).

The quote and dash table, the removed invisible characters and the trimmed ends follow the
answer to Q-01-2 (issue #2): option (2), wide, and item (d2). Invisible or look-alike characters
appear as named escapes (\\N{...}). Sources and excerpts are Portuguese on purpose: they stand
in for what a person writes.
"""

import dataclasses
import re
import sys
import unicodedata
from itertools import pairwise

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from gradus.domain.evidence import (
    INVISIBLE_CHARACTERS,
    QUOTE_AND_DASH_UNIFICATION,
    SPACES,
    DiscardReason,
    TextSource,
    answer_excerpt_in_message,
    count_words,
    example_supports_level,
    literal_excerpt,
    locate_excerpt,
    normalize_text,
    normalize_with_map,
    piece_boundaries,
    reason_not_to_support,
    short_excerpt_cap,
    verify_excerpt,
)
from gradus.domain.models import (
    Evidence,
    EvidenceOrigin,
    ExampleContext,
    KnowledgeClaim,
    StructuredAnswer,
)
from tests.domain import factories

I_WITH_DOT = "\N{LATIN CAPITAL LETTER I WITH DOT ABOVE}"  # its lowercase has two characters
ACUTE_ACCENT = "\N{COMBINING ACUTE ACCENT}"
CARON = "\N{COMBINING CARON}"
HANGUL_L = "\N{HANGUL CHOSEONG KIYEOK}"
HANGUL_V = "\N{HANGUL JUNGSEONG A}"
HANGUL_T = "\N{HANGUL JONGSEONG KIYEOK}"
SIGMA = "\N{GREEK CAPITAL LETTER SIGMA}"  # str.lower() picks "σ" or "ς" by context
INFORMATION_SEPARATORS = ["\x1c", "\x1d", "\x1e", "\x1f"]  # str.isspace() says yes
ZERO_WIDTH_SPACE = "\N{ZERO WIDTH SPACE}"

# Q-01-2, option (2): every variant of quotes and dashes is unified. Double and single quotes
# stay apart (the answer only says "unified"); primes go with the quotes they look like.
DOUBLE_QUOTES = [
    "\N{LEFT DOUBLE QUOTATION MARK}",
    "\N{RIGHT DOUBLE QUOTATION MARK}",
    "\N{DOUBLE LOW-9 QUOTATION MARK}",
    "\N{DOUBLE HIGH-REVERSED-9 QUOTATION MARK}",
    "\N{LEFT-POINTING DOUBLE ANGLE QUOTATION MARK}",
    "\N{RIGHT-POINTING DOUBLE ANGLE QUOTATION MARK}",
    "\N{DOUBLE PRIME}",
    "\N{FULLWIDTH QUOTATION MARK}",
]
SINGLE_QUOTES = [
    "\N{LEFT SINGLE QUOTATION MARK}",
    "\N{RIGHT SINGLE QUOTATION MARK}",
    "\N{SINGLE LOW-9 QUOTATION MARK}",
    "\N{SINGLE HIGH-REVERSED-9 QUOTATION MARK}",
    "\N{SINGLE LEFT-POINTING ANGLE QUOTATION MARK}",
    "\N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK}",
    "\N{PRIME}",
    "\N{FULLWIDTH APOSTROPHE}",
]
DASHES = [
    "\N{HYPHEN}",
    "\N{NON-BREAKING HYPHEN}",
    "\N{FIGURE DASH}",
    "\N{EN DASH}",
    "\N{EM DASH}",
    "\N{HORIZONTAL BAR}",
    "\N{MINUS SIGN}",
    "\N{TWO-EM DASH}",
    "\N{THREE-EM DASH}",
    "\N{SMALL EM DASH}",
    "\N{SMALL HYPHEN-MINUS}",
    "\N{FULLWIDTH HYPHEN-MINUS}",
]
# Q-01-2, option (2): invisible characters common in PDF and DOCX text are removed.
INVISIBLES = [
    "\N{SOFT HYPHEN}",
    ZERO_WIDTH_SPACE,
    "\N{ZERO WIDTH NON-JOINER}",
    "\N{ZERO WIDTH JOINER}",
    "\N{WORD JOINER}",
    "\N{ZERO WIDTH NO-BREAK SPACE}",
]
EDGES = frozenset(SPACES) | frozenset(INVISIBLES)  # what (d2) trims at the ends

# Characters that tend to break normalization and the position map: NFC composition, lowercase
# that changes length, composition that only shows up after lowercasing ("J" + caron), Hangul
# jamo that compose in a chain, signs with a canonical decomposition, Unicode spaces, separators
# that are not spaces, the table's quotes and dashes and invisible characters common in PDFs.
TRICKY = [
    I_WITH_DOT,
    "e",
    "E",
    "J",
    ACUTE_ACCENT,
    CARON,
    "\N{COMBINING CEDILLA}",
    HANGUL_L,
    HANGUL_V,
    HANGUL_T,
    "\N{HANGUL SYLLABLE GA}",
    SIGMA,
    "\N{ANGSTROM SIGN}",
    "\N{OHM SIGN}",
    " ",
    "\n",
    "\t",
    "\r",
    "\N{NO-BREAK SPACE}",
    "\N{EN QUAD}",
    "\N{EM SPACE}",
    "\N{IDEOGRAPHIC SPACE}",
    *INFORMATION_SEPARATORS,
    "\N{LEFT DOUBLE QUOTATION MARK}",
    "\N{RIGHT DOUBLE QUOTATION MARK}",
    "\N{LEFT SINGLE QUOTATION MARK}",
    "\N{RIGHT SINGLE QUOTATION MARK}",
    "\N{EN DASH}",
    "\N{EM DASH}",
    "\N{DOUBLE LOW-9 QUOTATION MARK}",
    "\N{LEFT-POINTING DOUBLE ANGLE QUOTATION MARK}",
    "\N{PRIME}",
    "\N{MINUS SIGN}",
    "\N{NON-BREAKING HYPHEN}",
    "-",
    '"',
    "'",
    *INVISIBLES,
    "a",
    "Ç",
]

texts = st.text(alphabet=st.one_of(st.characters(), st.sampled_from(TRICKY)), max_size=40)


# ---------------------------------------------------------------- examples


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Migrei o Sistema de COBRANÇA", "migrei o sistema de cobrança"),
        (f"cafe{ACUTE_ACCENT}", "café"),  # the combining accent becomes the composed character
        ("CAFÉ", "café"),
        (I_WITH_DOT, "i\N{COMBINING DOT ABOVE}"),
        (f"J{CARON}", "\N{LATIN SMALL LETTER J WITH CARON}"),  # composes after lowercasing
        ("a  b", "a b"),
        ("a   b  c", "a b c"),
        ("", ""),
    ],
)
def test_rn302_normalizes_nfc_lowercase_and_spaces(text: str, expected: str) -> None:
    assert normalize_text(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("a \t\n\r  b", "a b"),
        ("a\N{NO-BREAK SPACE}b", "a b"),
        ("a\N{EM SPACE}\N{IDEOGRAPHIC SPACE}b", "a b"),
        ("a\N{LINE SEPARATOR}\N{NARROW NO-BREAK SPACE}b", "a b"),
        ("  início e fim  ", " início e fim "),  # collapses; the ends are trimmed only to compare
    ],
)
def test_rn302_unicode_spaces_become_one_space(text: str, expected: str) -> None:
    """Q-01-2: every Unicode space becomes one space. Normalizing does not trim the ends;
    `verify_excerpt` and `locate_excerpt` do, item (d2)."""
    assert normalize_text(text) == expected


def test_rn302_spaces_are_the_unicode_white_space() -> None:
    """The 25 White_Space characters, that is, `str.isspace()` minus U+001C-1F."""
    isspace = {chr(c) for c in range(sys.maxunicode + 1) if chr(c).isspace()}
    assert len(SPACES) == 25
    assert set(SPACES) == isspace - set(INFORMATION_SEPARATORS)


@pytest.mark.parametrize("separator", INFORMATION_SEPARATORS)
def test_rn302_information_separators_are_not_spaces(separator: str) -> None:
    assert normalize_text(f"a{separator}b") == f"a{separator}b"


@pytest.mark.parametrize(
    ("character", "expected"),
    [
        *((quote, '"') for quote in DOUBLE_QUOTES),
        *((quote, "'") for quote in SINGLE_QUOTES),
        *((dash, "-") for dash in DASHES),
    ],
)
def test_rn302_unifies_all_quotes_and_dashes(character: str, expected: str) -> None:
    """Q-01-2, option (2): every variant of quotes and dashes is unified."""
    assert normalize_text(f"{character}Filas{character}2021") == f"{expected}filas{expected}2021"


def test_rn302_unification_table_is_the_decided_set() -> None:
    """The list decided in task 01.25; issue #50 asks the author to confirm it."""
    assert dict(QUOTE_AND_DASH_UNIFICATION) == {
        **dict.fromkeys(DOUBLE_QUOTES, '"'),
        **dict.fromkeys(SINGLE_QUOTES, "'"),
        **dict.fromkeys(DASHES, "-"),
    }


@pytest.mark.parametrize(
    "character",
    [
        "\N{ACUTE ACCENT}",  # a symbol (Sk), sometimes typed as an apostrophe
        "\N{GRAVE ACCENT}",
        "\N{MODIFIER LETTER APOSTROPHE}",  # a letter (Lm): unifying it would change a word
        "\N{BULLET}",
        "_",
    ],
)
def test_rn302_lookalikes_that_are_not_quotes_or_dashes_stay(character: str) -> None:
    assert normalize_text(f"a{character}b") == f"a{character}b"


@pytest.mark.parametrize("invisible", INVISIBLES)
def test_rn302_invisible_pdf_characters_are_removed(invisible: str) -> None:
    """Q-01-2, option (2). The map skips the removed character."""
    assert normalize_text(f"inter{invisible}net") == "internet"
    assert normalize_with_map(f"a{invisible}b") == ("ab", (0, 2, 3))
    assert normalize_with_map(f"{invisible}a{invisible}") == ("a", (1, 3))


def test_rn302_invisible_set_is_the_decided_one() -> None:
    """The list decided in task 01.25; issue #50 asks the author to confirm it."""
    assert frozenset(INVISIBLES) == INVISIBLE_CHARACTERS
    assert not INVISIBLE_CHARACTERS & frozenset(SPACES)


@pytest.mark.parametrize(
    ("source", "start", "end"),
    [
        ("\N{ZERO WIDTH NO-BREAK SPACE}Python", 0, 7),  # a byte order mark at the start
        ("\N{ZERO WIDTH NO-BREAK SPACE}Python", 1, 7),
        (f"Sei {ZERO_WIDTH_SPACE}\N{WORD JOINER}Python", 4, 12),
        (f"Sei {ZERO_WIDTH_SPACE}\N{WORD JOINER}Python", 5, 12),  # in the middle of the run
        (f"Sei {ZERO_WIDTH_SPACE}\N{WORD JOINER}Python", 6, 12),
        (f"Python{ZERO_WIDTH_SPACE}{ZERO_WIDTH_SPACE}", 0, 7),  # in the trailing run
    ],
)
def test_rn302_any_position_in_a_run_of_invisibles_is_a_cut(
    source: str, start: int, end: int
) -> None:
    assert verify_excerpt(source, "Python", start, end)
    assert normalize_text(literal_excerpt(source, start, end)) == "python"


def test_rn302_invisible_inside_a_composed_character_does_not_open_a_cut() -> None:
    """Removing comes before NFC: "e" + invisible + accent is "é", and no cut splits it."""
    source = f"Fiz o cafe{ZERO_WIDTH_SPACE}{ACUTE_ACCENT} da equipe"
    start = source.index("cafe")
    assert normalize_text(source) == "fiz o café da equipe"
    assert verify_excerpt(source, "café", start, start + 6)
    assert not verify_excerpt(source, "cafe", start, start + 4)
    assert not verify_excerpt(source, "cafe", start, start + 5)
    assert locate_excerpt(source, "café") == ((start, start + 6),)
    assert locate_excerpt(source, "cafe") == ()


def test_rn302_map_of_composition_and_of_a_lowercase_that_becomes_two() -> None:
    text = f"É{'e' + ACUTE_ACCENT}{I_WITH_DOT}"  # positions: É 0, e 1, accent 2, İ 3
    normalized, position_map = normalize_with_map(text)
    assert normalized == "éé" + "i\N{COMBINING DOT ABOVE}"
    assert position_map == (0, 1, 3, 3, 4)


def test_rn302_map_of_collapsed_spaces_points_to_the_start_of_the_run() -> None:
    normalized, position_map = normalize_with_map("a \n\t b")
    assert normalized == "a b"
    assert position_map == (0, 1, 5, 6)


def test_rn302_map_of_empty_text() -> None:
    assert normalize_with_map("") == ("", (0,))


def test_rn302_piece_boundaries_exclude_a_cut_in_the_middle_of_a_character() -> None:
    """Between "i" and the combining dot (lowercase of "İ") there is no cut in the original."""
    _, position_map = normalize_with_map(f"{I_WITH_DOT}x")
    assert position_map == (0, 0, 1, 2)
    assert piece_boundaries(position_map) == (0, 2, 3)


# ---------------------------------------------------------------- properties


@given(texts)
@example(f"ΟΔΟ{SIGMA}")
@example(HANGUL_L + HANGUL_V + HANGUL_T)
def test_rn302_property_normalizing_is_idempotent(text: str) -> None:
    normalized = normalize_text(text)
    assert normalize_text(normalized) == normalized


@given(texts)
@example(I_WITH_DOT)
@example(f"e{ACUTE_ACCENT}\n")
def test_rn302_property_map_points_to_the_original_text(text: str) -> None:
    normalized, position_map = normalize_with_map(text)
    assert normalized == normalize_text(text)
    assert len(position_map) == len(normalized) + 1
    assert position_map[-1] == len(text)
    assert all(0 <= position < len(text) for position in position_map[:-1])
    assert all(a <= b for a, b in pairwise(position_map))


@given(texts)
@example(f"{HANGUL_L}{HANGUL_V}{HANGUL_T} x")
@example(f"a  {ACUTE_ACCENT} b")
@example(f"a\N{NO-BREAK SPACE}\N{NO-BREAK SPACE}{ACUTE_ACCENT} b")  # non-ASCII space
def test_rn302_property_each_map_piece_normalizes_to_the_same_excerpt(text: str) -> None:
    """Between two map boundaries, the piece of the original normalizes to the same piece.

    Checks every piece between neighboring boundaries, every prefix and every suffix.
    """
    normalized, position_map = normalize_with_map(text)
    boundaries = piece_boundaries(position_map)
    end = len(normalized)
    assert boundaries[0] == 0
    assert boundaries[-1] == end
    pairs = [*pairwise(boundaries), *((0, k) for k in boundaries), *((k, end) for k in boundaries)]
    for a, b in pairs:
        assert normalize_text(text[position_map[a] : position_map[b]]) == normalized[a:b]


@given(texts)
@example(f"J{CARON}")
@example("c\N{TIBETAN VOWEL SIGN II}\N{COMBINING CEDILLA}")  # NFD starts with an accent
def test_rn302_property_result_is_in_nfc(text: str) -> None:
    assert unicodedata.is_normalized("NFC", normalize_text(text))


def _normalize_whole(text: str) -> str:
    """Reference: the same sequence applied to the whole text at once."""
    text = "".join(character for character in text if character not in INVISIBLES)
    text = unicodedata.normalize("NFC", unicodedata.normalize("NFC", text).lower())
    text = text.translate(str.maketrans(dict(QUOTE_AND_DASH_UNIFICATION)))
    output: list[str] = []
    for character in text:
        if character in SPACES:
            if not output or output[-1] != " ":
                output.append(" ")
        else:
            output.append(character)
    return "".join(output)


@given(texts.filter(lambda text: SIGMA not in text))
@example(HANGUL_L + HANGUL_V + HANGUL_T)
@example(f"J{CARON} e{ACUTE_ACCENT} {I_WITH_DOT}")
@example("c\N{TIBETAN VOWEL SIGN II}\N{COMBINING CEDILLA}")
def test_rn302_property_equal_to_normalizing_the_whole_text(text: str) -> None:
    """Normalizing by pieces gives the same as normalizing the whole text at once.

    The exception is "Σ": str.lower() chooses "ς" or "σ" by context, and normalization is by piece
    precisely so as not to depend on context.
    """
    assert normalize_text(text) == _normalize_whole(text)


@given(texts, st.lists(st.tuples(st.integers(0, 40), st.sampled_from(INVISIBLES)), max_size=5))
@example(f"cafe{ACUTE_ACCENT}", [(4, ZERO_WIDTH_SPACE)])
def test_rn302_property_invisibles_never_change_the_normalization(
    text: str, insertions: list[tuple[int, str]]
) -> None:
    with_invisibles = text
    for position, invisible in insertions:
        position = min(position, len(with_invisibles))
        with_invisibles = with_invisibles[:position] + invisible + with_invisibles[position:]
    assert normalize_text(with_invisibles) == normalize_text(text)


# --------------------------------------------------------------------------------------------
# Verifying and locating the excerpt in the source (RN-302; task 01.6).
#
# `verify_excerpt` is strict: the normalized excerpt must equal the normalized [start, end)
# piece of the source, and the positions must fall on character boundaries of the original.
# `locate_excerpt` finds the occurrences. Both serve any answer to Q-01-1. By the answer to
# Q-01-2, an excerpt with no letter or digit is invalid, and both trim spaces and invisible
# characters at the ends before comparing (d2).
# --------------------------------------------------------------------------------------------

SOURCE = (
    "Em 2023, migrei o sistema de cobrança para filas \N{EM DASH} e reduzi o tempo de "
    "\N{LEFT DOUBLE QUOTATION MARK}fechamento\N{RIGHT DOUBLE QUOTATION MARK} em 30%."
)
EXCERPT = "migrei o sistema de cobrança para filas"
DOT_ABOVE = "\N{COMBINING DOT ABOVE}"


def _positions(source: str, piece: str) -> tuple[int, int]:
    start = source.index(piece)
    return start, start + len(piece)


def _has_letter_or_digit(text: str) -> bool:
    """Test oracle, independent of the implementation: category L* or Nd."""
    return any(unicodedata.category(c)[0] == "L" or unicodedata.category(c) == "Nd" for c in text)


def _compared(text: str) -> str:
    """Test oracle: what (d2) compares, the normalized text without the space at the ends."""
    return normalize_text(text).strip(" ")


def _trimmed(text: str, start: int, end: int) -> tuple[int, int]:
    """Test oracle: the positions without spaces and invisible characters at the ends."""
    while start < end and text[start] in EDGES:
        start += 1
    while end > start and text[end - 1] in EDGES:
        end -= 1
    return start, end


def _cuts_in_the_original(text: str) -> list[int]:
    """Test oracle: positions of the original where a cut does not split a character.

    The starts of the map's pieces (01.5) and, going back from each of them, every position in
    the run of invisible characters right before it: the leading run, the runs between pieces and
    the trailing run (the map's last entry is `len(text)`).
    """
    _, position_map = normalize_with_map(text)
    cuts = {position_map[k] for k in piece_boundaries(position_map)}
    for position in list(cuts):
        while position > 0 and text[position - 1] in INVISIBLES:
            position -= 1
            cuts.add(position)
    return sorted(cuts)


def test_rn302_excerpt_at_the_right_positions_is_valid() -> None:
    start, end = _positions(SOURCE, EXCERPT)
    assert verify_excerpt(SOURCE, EXCERPT, start, end)


@pytest.mark.parametrize(
    ("excerpt", "source_piece"),
    [
        ("MIGREI O SISTEMA DE COBRANÇA", "migrei o sistema de cobrança"),
        ("migrei  o\nsistema\N{NO-BREAK SPACE}de", "migrei o sistema de"),
        ("cobranc\N{COMBINING CEDILLA}a para filas", "cobrança para filas"),
        ("filas \N{EN DASH} e reduzi", "filas \N{EM DASH} e reduzi"),
        ("filas - e reduzi", "filas \N{EM DASH} e reduzi"),
        (
            'de "fechamento" em 30%',
            "de \N{LEFT DOUBLE QUOTATION MARK}fechamento\N{RIGHT DOUBLE QUOTATION MARK} em 30%",
        ),
    ],
)
def test_rn302_difference_only_in_case_spaces_quotes_or_dash_is_still_valid(
    excerpt: str, source_piece: str
) -> None:
    start, end = _positions(SOURCE, source_piece)
    assert verify_excerpt(SOURCE, excerpt, start, end)


@pytest.mark.parametrize(
    "excerpt",
    [
        "migrei o sistema de pagamentos para filas",
        "migrei o sistema de cobranca para filas",  # without the cedilla: it is another word
        "migrei o sistema de cobrança para as filas",
        "migrei o sistema de cobrança para filas.",  # a period that is not in the source
    ],
)
def test_rn302_excerpt_not_in_the_source_is_invalid(excerpt: str) -> None:
    start, end = _positions(SOURCE, EXCERPT)
    assert not verify_excerpt(SOURCE, excerpt, start, end)
    assert locate_excerpt(SOURCE, excerpt) == ()


@pytest.mark.parametrize("shift", [(-2, -2), (2, 2), (0, -1), (0, 3), (1, 0), (-3, 0)])
def test_rn302_positions_that_do_not_match_invalidate(shift: tuple[int, int]) -> None:
    """Shifts that take in or leave out a character that is not a space; a shift over a space
    alone is trimmed (d2) and still valid."""
    start, end = _positions(SOURCE, EXCERPT)
    assert not verify_excerpt(SOURCE, EXCERPT, start + shift[0], end + shift[1])


@pytest.mark.parametrize(
    ("excerpt", "start", "end"),
    [
        ("30%.", -4, len(SOURCE)),  # SOURCE[-4:] is "30%.": a negative index does not count
        ("em 30%.", -7, len(SOURCE)),
        ("Em 2023", 0, len(SOURCE) + 1),  # end past the text
        ("Em 2023", 7, 0),  # start after the end
        ("Em 2023", 7, 7),  # empty piece
        ("30%.", len(SOURCE), len(SOURCE) + 4),
    ],
)
def test_rn302_positions_outside_the_text_invalidate(excerpt: str, start: int, end: int) -> None:
    assert _has_letter_or_digit(excerpt)  # the case fails because of the positions, not the check
    assert not verify_excerpt(SOURCE, excerpt, start, end)
    with pytest.raises(ValueError, match="RN-302"):
        literal_excerpt(SOURCE, start, end)


@pytest.mark.parametrize(
    "excerpt",
    [
        "\N{EM DASH}",
        " ",
        "%.",
        '"',
        "\N{SOFT HYPHEN}",
        "\N{CIRCLED DIGIT ONE}",  # a number (No), not a digit: a list marker
        "\N{VULGAR FRACTION ONE HALF}",
        "\N{SUPERSCRIPT TWO}",
        "\N{ROMAN NUMERAL FOUR}",  # number (Nl)
    ],
)
def test_rn302_excerpt_without_letter_or_digit_is_invalid(excerpt: str) -> None:
    source = f"Python {excerpt} SQL"
    start, end = _positions(source, excerpt)
    assert not verify_excerpt(source, excerpt, start, end)
    assert locate_excerpt(source, excerpt) == ()


def test_rn302_empty_excerpt_is_invalid() -> None:
    assert not verify_excerpt(SOURCE, "", 3, 3)
    assert locate_excerpt(SOURCE, "") == ()


def test_rn302_cut_in_the_middle_of_a_composed_character_invalidates_at_the_end() -> None:
    source = "Ganhei o prêmio de cafe" + ACUTE_ACCENT + " do ano"  # "café" decomposed (NFD)
    start = source.index("cafe")
    assert not verify_excerpt(source, "cafe", start, start + 4)
    assert verify_excerpt(source, "café", start, start + 5)
    with pytest.raises(ValueError, match="RN-302"):
        literal_excerpt(source, start, start + 4)


@pytest.mark.parametrize(
    ("source", "excerpt", "start", "end"),
    [
        ("e" + ACUTE_ACCENT + "x", ACUTE_ACCENT + "x", 1, 3),  # the source says "éx"
        (HANGUL_L + HANGUL_V + " ok", HANGUL_V + " ok", 1, 5),  # jamo that compose "가"
    ],
)
def test_rn302_cut_in_the_middle_of_a_composed_character_invalidates_at_the_start(
    source: str, excerpt: str, start: int, end: int
) -> None:
    assert normalize_text(excerpt) not in normalize_text(source)
    assert not verify_excerpt(source, excerpt, start, end)
    with pytest.raises(ValueError, match="RN-302"):
        literal_excerpt(source, start, end)


@pytest.mark.parametrize(
    ("source", "excerpt"),
    [
        (I_WITH_DOT + "stanbul", "i"),  # "İ" becomes "i" + dot: the "i" alone is not the source
        ("x" + I_WITH_DOT + "y", "xi"),
        ("x" + I_WITH_DOT + "y", DOT_ABOVE + "y"),
        (
            "\N{LATIN SMALL LETTER E WITH DOT BELOW}" + ACUTE_ACCENT + " ok",
            "\N{LATIN SMALL LETTER E WITH DOT BELOW}",
        ),
    ],
)
def test_rn302_does_not_locate_inside_a_composed_character(source: str, excerpt: str) -> None:
    assert normalize_text(excerpt) in normalize_text(source)  # matches in the normalized text...
    assert locate_excerpt(source, excerpt) == ()  # ...but is not a piece of the source


def test_rn302_locates_every_occurrence_in_order() -> None:
    source = "Liderei o time de vendas. Depois, liderei o  TIME de dados."
    first = source.index("Liderei o time")
    second = source.index("liderei o  TIME")
    assert locate_excerpt(source, "liderei o time") == (
        (first, first + len("Liderei o time")),
        (second, second + len("liderei o  TIME")),
    )


def test_rn302_locates_overlapping_occurrences() -> None:
    assert locate_excerpt("banana", "ana") == ((1, 4), (3, 6))


def test_rn302_locates_with_a_difference_in_quotes_and_dash() -> None:
    excerpt = 'filas - e reduzi o tempo de "fechamento"'
    piece = (
        "filas \N{EM DASH} e reduzi o tempo de "
        "\N{LEFT DOUBLE QUOTATION MARK}fechamento\N{RIGHT DOUBLE QUOTATION MARK}"
    )
    assert locate_excerpt(SOURCE, excerpt) == (_positions(SOURCE, piece),)


def test_rn302_ends_with_spaces_are_trimmed_before_comparing() -> None:
    """Q-01-2 (d2): `Python` matches the source piece `Python\\n`, and ` Python ` matches
    `Python`."""
    source = "Linguagens: Python\nSQL"
    start = source.index("Python")
    assert verify_excerpt(source, "Python", start, start + 7)
    assert verify_excerpt(source, " Python ", start, start + 6)
    assert verify_excerpt(source, "\tPYTHON", start - 1, start + 6)
    assert not verify_excerpt(source, "PythonSQL", start, len(source))  # inner spaces still count
    assert not verify_excerpt(source, "Python", start - 2, start + 6)  # ":" is not a space
    excerpt_start, excerpt_end = _positions(SOURCE, EXCERPT)
    assert verify_excerpt(SOURCE, EXCERPT, excerpt_start - 1, excerpt_end + 1)  # the spaces around


def test_rn302_locating_returns_the_positions_without_the_ends() -> None:
    source = "a   migrei\n\n o sistema  "
    assert locate_excerpt(source, " migrei") == ((4, 10),)
    assert locate_excerpt(source, "migrei o sistema ") == ((4, 22),)
    # Verification still accepts the run of spaces at the ends, and cuts in its middle.
    assert all(verify_excerpt(source, " migrei", i, 10) for i in (1, 2, 3, 4))
    assert all(verify_excerpt(source, "migrei o sistema ", 4, f) for f in (22, 23, 24))


def test_rn302_located_positions_leave_out_invisible_characters_at_the_ends() -> None:
    source = f"Sei {ZERO_WIDTH_SPACE}Python\N{SOFT HYPHEN} e SQL"
    start = source.index("Python")
    assert locate_excerpt(source, "Python") == ((start, start + 6),)
    assert literal_excerpt(source, start, start + 6) == "Python"
    assert verify_excerpt(source, "Python", start - 2, start + 7)  # the ends are trimmed


def test_rn302_stored_excerpt_is_the_source_literal() -> None:
    llm_excerpt = 'De "FECHAMENTO" em 30%'
    [(start, end)] = locate_excerpt(SOURCE, llm_excerpt)
    stored = literal_excerpt(SOURCE, start, end)
    assert stored == SOURCE[start:end]
    assert stored == (
        "de \N{LEFT DOUBLE QUOTATION MARK}fechamento\N{RIGHT DOUBLE QUOTATION MARK} em 30%"
    )
    assert verify_excerpt(SOURCE, stored, start, end)


# ---------------------------------------------------------------- anonymizer markers (01.26)
# Q-01-12 (issue #2), option (b): a marker is text the anonymizer wrote, not the person, so it is
# not a letter for the letter-or-digit check; and positions that cut a marker are refused.


@pytest.mark.parametrize(
    "excerpt",
    ["[NOME]", "[NOME] [EMAIL]", "[LINK_1]", "[NOME], [EMAIL]", "[nome]", " [TELEFONE] "],
)
def test_rn302_excerpt_of_only_markers_is_invalid(excerpt: str) -> None:
    source = f"Contato: {excerpt} Python"
    start, end = _positions(source, excerpt)
    assert not verify_excerpt(source, excerpt, start, end)
    assert locate_excerpt(source, excerpt) == ()


def test_rn302_excerpt_with_a_marker_and_text_of_the_person_is_valid() -> None:
    source = "Em 2024 apresentei o projeto a [NOME] e à diretoria."
    excerpt = "apresentei o projeto a [NOME] e à diretoria"
    start, end = _positions(source, excerpt)
    assert verify_excerpt(source, excerpt, start, end)
    assert locate_excerpt(source, excerpt) == ((start, end),)
    assert literal_excerpt(source, start, end) == excerpt


def test_rn302_marker_stuck_to_letters_is_whole_and_the_excerpt_is_valid() -> None:
    source = "Projeto dev[NOME]bot em Python"
    for excerpt in ("dev[NOME]bot", "dev[NOME]", "[NOME]bot"):
        start, end = _positions(source, excerpt)
        assert verify_excerpt(source, excerpt, start, end), excerpt
        assert locate_excerpt(source, excerpt) == ((start, end),), excerpt


MARKER_SOURCES = (
    "Habilidades: Python, Django, SQL, Docker [LINK_1]",
    "[NOME] [EMAIL] Python Django SQL Docker AWS",
)


@pytest.mark.parametrize(
    ("source", "excerpt"),
    [
        (MARKER_SOURCES[0], "Docker [LINK_1"),
        (MARKER_SOURCES[0], "Python, Django, SQL, Docker [L"),
        (MARKER_SOURCES[0], "Habilidades: Python, Django, SQL, Docker [LINK_"),
        (MARKER_SOURCES[0], "NK_1]"),
        (MARKER_SOURCES[1], "IL] Python"),
        (MARKER_SOURCES[1], "ME] [EMAIL] Python Django SQL Docker AWS"),
        (MARKER_SOURCES[1], "[NOME] [EM"),
    ],
)
def test_rn302_position_that_cuts_a_marker_is_refused(source: str, excerpt: str) -> None:
    start, end = _positions(source, excerpt)
    assert not verify_excerpt(source, excerpt, start, end)
    assert locate_excerpt(source, excerpt) == ()
    with pytest.raises(ValueError, match="RN-302"):
        literal_excerpt(source, start, end)


def test_rn302_a_cut_marker_written_with_invisibles_or_other_case_is_still_a_marker() -> None:
    """The marker is found in the normalized source, so the original's case and invisible
    characters inside it do not hide it."""
    source = "Python [No\N{ZERO WIDTH SPACE}me] SQL"
    cut = source.index("me]")
    assert not verify_excerpt(source, "me] SQL", cut, len(source))
    assert locate_excerpt(source, "me] SQL") == ()
    assert verify_excerpt(source, "Python [NOME] SQL", 0, len(source))


def test_rn302_positions_at_the_edges_of_a_marker_are_not_a_cut() -> None:
    source = MARKER_SOURCES[0]
    start = source.index("Python")
    marker_start = source.index("[LINK_1]")
    assert verify_excerpt(source, "Python, Django, SQL, Docker", start, marker_start - 1)
    assert verify_excerpt(source, "Python, Django, SQL, Docker [LINK_1]", start, len(source))


MARKER_PARTS = (
    "[NOME]",
    "[EMAIL]",
    "[TELEFONE]",
    "[ENDERECO]",
    "[DOCUMENTO]",
    "[NASCIMENTO]",
    "[LINK_7]",
)
"""Section 5's markers as the anonymizer writes them (test oracle)."""


MARKER_PATTERN = re.compile(
    r"\[(?:nome|email|telefone|endereco|documento|nascimento|link_[0-9]+)\]"
)
"""Section 5's markers in the normalized text, any link number (test oracle)."""


def _without_markers(text: str) -> str:
    """Test oracle: the normalized text without the markers."""
    return MARKER_PATTERN.sub(" ", normalize_text(text))


def _cuts_outside_markers(text: str) -> list[int]:
    """Test oracle (Q-01-12): the cuts of `_cuts_in_the_original` that fall in no marker.

    A cut is placed in the normalized text by the length of the normalized text before it, and
    it is inside a marker when it falls strictly between the marker's ends there. A piece that
    cuts a marker is never valid, so the properties about normalization draw only these cuts.
    """
    markers = [(m.start(), m.end()) for m in MARKER_PATTERN.finditer(normalize_text(text))]
    return [
        cut
        for cut in _cuts_in_the_original(text)
        if not any(start < len(normalize_text(text[:cut])) < end for start, end in markers)
    ]


@given(st.lists(st.one_of(texts, st.sampled_from(MARKER_PARTS)), min_size=1, max_size=6), st.data())
def test_rn302_property_no_valid_position_cuts_a_marker(
    parts: list[str], data: st.DataObject
) -> None:
    """Whatever the source around the markers, no verified or located position falls strictly
    inside a marker, and a piece that cuts no marker and has a letter or digit outside the
    markers verifies."""
    source = "".join(parts)
    inside: set[int] = set()
    offset = 0
    for part in parts:
        if part in MARKER_PARTS:
            inside.update(range(offset + 1, offset + len(part)))
        offset += len(part)
    cuts = _cuts_in_the_original(source)
    pairs = [(i, f) for i in cuts for f in cuts if i < f]
    for start, end in data.draw(st.lists(st.sampled_from(pairs), max_size=10)) if pairs else []:
        piece = source[start:end]
        cuts_a_marker = start in inside or end in inside
        valid = verify_excerpt(source, piece, start, end)
        assert valid == (not cuts_a_marker and _has_letter_or_digit(_without_markers(piece)))
        for i, f in locate_excerpt(source, piece):
            assert i not in inside
            assert f not in inside


def _variation(piece: str, choice: int) -> str:
    """Variations that normalization should absorb (or not), to draw excerpts."""
    variations = [
        piece,
        piece.upper(),
        unicodedata.normalize("NFD", piece),
        piece.replace(" ", "\n\N{NO-BREAK SPACE}"),
        piece.replace("\N{EM DASH}", "-").replace("\N{LEFT DOUBLE QUOTATION MARK}", '"'),
        " " + piece + " ",
    ]
    return variations[choice % len(variations)]


@given(texts, st.data())
@example("Liderei o time", None)
@example("[NASCIMENTO]", None)
@example("Docker [NASCIMENTO] SQL", None)
@example("a" + ACUTE_ACCENT + "b  c" + SIGMA + "d", None)
def test_rn302_property_every_source_piece_with_a_letter_is_valid_at_its_positions(
    text: str, data: st.DataObject | None
) -> None:
    cuts = _cuts_outside_markers(text)
    pairs = [(i, f) for i in cuts for f in cuts if i < f]
    if data is not None and pairs:
        pairs = [data.draw(st.sampled_from(pairs))]
    for start, end in pairs:
        piece = text[start:end]
        if _has_letter_or_digit(_without_markers(piece)):
            assert verify_excerpt(text, piece, start, end)
            assert literal_excerpt(text, start, end) == piece


@given(texts, st.data())
@example("banana", None)
@example("[NASCIMENTO]", None)
@example("Docker [NASCIMENTO] SQL", None)
@example("x  y" + I_WITH_DOT + "z", None)
def test_rn302_property_a_source_piece_is_always_located(
    text: str, data: st.DataObject | None
) -> None:
    cuts = _cuts_outside_markers(text)
    pairs = [(i, f) for i in cuts for f in cuts if i < f]
    if data is not None and pairs:
        pairs = [data.draw(st.sampled_from(pairs))]
    for start, end in pairs:
        excerpt = text[start:end]
        if _has_letter_or_digit(_without_markers(excerpt)):
            assert _trimmed(text, start, end) in locate_excerpt(text, excerpt)


@given(texts, st.data())
@example("x" + I_WITH_DOT + "y", None)
def test_rn302_property_located_positions_always_verify(
    text: str, data: st.DataObject | None
) -> None:
    cuts = _cuts_in_the_original(text)
    pairs = [(i, f) for i in cuts for f in cuts if i < f] or [(0, 0)]
    if data is None:
        excerpts = ["i", "xi", DOT_ABOVE + "y", "x" + I_WITH_DOT]
    else:
        start, end = data.draw(st.sampled_from(pairs))
        excerpts = [
            _variation(text[start:end], data.draw(st.integers(0, 5))),
            data.draw(texts),
        ]
    for excerpt in excerpts:
        occurrences = locate_excerpt(text, excerpt)
        assert list(occurrences) == sorted(set(occurrences))
        for i, f in occurrences:
            assert verify_excerpt(text, excerpt, i, f)
            assert _compared(text[i:f]) == _compared(excerpt)
            assert text[i] not in EDGES
            assert text[f - 1] not in EDGES


@given(texts, st.data())
@example("e" + ACUTE_ACCENT + "x", None)
@example(HANGUL_L + HANGUL_V + " ok", None)
def test_rn302_property_accepted_excerpt_is_in_the_normalized_source(
    text: str, data: st.DataObject | None
) -> None:
    """Golden rule 1: a true verification implies the excerpt is inside the normalized source."""
    n = len(text)
    if data is None:
        excerpts = [text[i:] for i in range(n)]
        pairs = [(i, f) for i in range(-2, n + 3) for f in range(-2, n + 3)]
    else:
        cuts = _cuts_in_the_original(text)
        base = data.draw(st.sampled_from([(i, f) for i in cuts for f in cuts if i < f] or [(0, 0)]))
        excerpts = [
            _variation(text[base[0] : base[1]], data.draw(st.integers(0, 5))),
            data.draw(texts),
        ]
        pairs = data.draw(
            st.lists(st.tuples(st.integers(-2, n + 2), st.integers(-2, n + 2)), max_size=25)
        )
    normalized_source = normalize_text(text)
    for excerpt in excerpts:
        for start, end in pairs:
            if verify_excerpt(text, excerpt, start, end):
                assert _compared(excerpt) in normalized_source
                assert _compared(text[start:end]) == _compared(excerpt)


letters_or_digits = st.characters(categories=["Lu", "Ll", "Nd"])


@given(texts, texts, letters_or_digits, st.data())
def test_rn302_property_excerpt_with_a_character_missing_from_the_source_is_never_valid(
    source: str, prefix: str, missing: str, data: st.DataObject
) -> None:
    normal = normalize_text(missing)
    if not normal or normal in normalize_text(source):
        return
    excerpt = prefix + missing
    if normal not in normalize_text(excerpt):
        return  # the character composed with the prefix; the case does not test what we want
    cuts = _cuts_in_the_original(source)
    pairs = [(i, f) for i in cuts for f in cuts if i < f]
    for start, end in data.draw(st.lists(st.sampled_from(pairs), max_size=10)) if pairs else []:
        assert not verify_excerpt(source, excerpt, start, end)
    assert locate_excerpt(source, excerpt) == ()


# --------------------------------------------------------------------------------------------
# Short-excerpt cap (RN-303; task 01.7).
#
# Provisional reading of Q-01-3 (issue #2): a word is a sequence without spaces, in the
# normalized text, with at least one letter or digit; anonymizer markers do not count (a1);
# with several pieces of evidence, the best one counts (b1).
# --------------------------------------------------------------------------------------------

MIN_WORDS = 6  # initial value of MIN_EVIDENCE_WORDS_FOR_LEVEL (section 13)


@pytest.mark.parametrize(
    "excerpt",
    ["Python", "SQL, Docker", "desenvolvi a API em Python"],  # 1, 2 and 5 words
)
def test_rn303_fewer_than_min_words_caps_at_1(excerpt: str) -> None:
    assert count_words(excerpt) < MIN_WORDS
    assert short_excerpt_cap([excerpt], min_evidence_words_for_level=MIN_WORDS) == 1


def test_rn303_exactly_min_words_does_not_cap() -> None:
    excerpt = "desenvolvi a API de pagamentos sozinho"
    assert count_words(excerpt) == MIN_WORDS
    assert short_excerpt_cap([excerpt], min_evidence_words_for_level=MIN_WORDS) == 4


def test_rn303_uses_the_parameter_received() -> None:
    excerpt = "desenvolvi a API em Python"  # 5 words
    assert short_excerpt_cap([excerpt], min_evidence_words_for_level=5) == 4
    assert short_excerpt_cap([excerpt], min_evidence_words_for_level=6) == 1


@pytest.mark.parametrize(
    ("excerpt", "words"),
    [
        ("desenvolvi  a\nAPI", 3),  # spaces of any kind separate
        ("full-stack Node.js C#", 3),  # punctuation inside the word does not separate
        ("Python \N{EN DASH} Django \N{BULLET} Flask", 3),  # stray punctuation does not count
        ("de 2019 a 2023", 4),  # digits count
        ("apresentei a [NOME] o projeto [LINK_1]", 4),  # markers do not count
        ("[NOME], [EMAIL] e [TELEFONE]", 1),  # only the "e" is left
        ("e-mail:[EMAIL]", 1),
        ("", 0),
        ("  \N{EM DASH}  ", 0),
        ("[CARGO] não é marcador da RN-204", 6),  # only RN-204's markers are removed
        ("dev[NOME]bot", 1),  # a marker stuck between letters does not split the word
        ("[ENDERECO] [DOCUMENTO] [NASCIMENTO] [LINK_12]", 0),
        ("[LINK_\N{ARABIC-INDIC DIGIT THREE}]", 1),  # the anonymizer only generates ASCII digits
        ("a\x1cb", 1),  # an information separator is not a space
        ("a\N{ZERO WIDTH SPACE}b", 1),  # nor is the zero-width space
    ],
)
def test_rn303_counts_words_of_the_normalized_text_provisional(excerpt: str, words: int) -> None:
    assert count_words(excerpt) == words


def test_rn303_several_pieces_of_evidence_the_best_counts_provisional() -> None:
    excerpts = ["Python", "desenvolvi a API de pagamentos em Python com testes automatizados"]
    assert short_excerpt_cap(excerpts, min_evidence_words_for_level=MIN_WORDS) == 4
    assert short_excerpt_cap(excerpts[:1], min_evidence_words_for_level=MIN_WORDS) == 1


def test_rn303_no_evidence_is_an_error() -> None:
    with pytest.raises(ValueError, match="RN-303"):
        short_excerpt_cap([], min_evidence_words_for_level=MIN_WORDS)


@given(st.lists(texts, min_size=1, max_size=4), st.integers(1, 12))
def test_rn303_property_cap_is_1_or_4(excerpts: list[str], minimum: int) -> None:
    cap = short_excerpt_cap(excerpts, min_evidence_words_for_level=minimum)
    assert cap in (1, 4)
    assert (cap == 4) == (max(count_words(e) for e in excerpts) >= minimum)


@given(texts)
def test_rn303_property_count_does_not_change_with_normalization(excerpt: str) -> None:
    assert count_words(excerpt) == count_words(normalize_text(excerpt))


LIST_WITH_LINK = "Habilidades: Python, Django, SQL, Docker [LINK_1]"


@pytest.mark.parametrize(
    ("excerpt", "words", "verifies"),
    [
        ("Python, Django, SQL, Docker [LINK_1]", 4, True),
        ("Python, Django, SQL, Docker [LINK_1", 4, False),  # cuts the "]"
        ("Python, Django, SQL, Docker [L", 4, False),
        ("Habilidades: Python, Django, SQL, Docker [LINK_", 5, False),
        ("NK_1]", 0, False),
    ],
)
def test_rn303_marker_piece_at_the_edge_does_not_count_provisional(
    excerpt: str, words: int, verifies: bool
) -> None:
    """Q-01-12: verification refuses cutting a marker at the edge (task 01.26); counted on its
    own, the piece is still not a word."""
    start, end = _positions(LIST_WITH_LINK, excerpt)
    assert verify_excerpt(LIST_WITH_LINK, excerpt, start, end) is verifies
    assert count_words(excerpt) == words
    assert short_excerpt_cap([excerpt], min_evidence_words_for_level=5) == (4 if words >= 5 else 1)


def test_rn303_marker_piece_at_the_start_does_not_count_provisional() -> None:
    source = "[NOME] [EMAIL] Python Django SQL Docker AWS"
    excerpt = "ME] [EMAIL] Python Django SQL Docker AWS"
    start, end = _positions(source, excerpt)
    assert not verify_excerpt(source, excerpt, start, end)  # Q-01-12, task 01.26
    assert count_words(excerpt) == 5


def test_rn303_excerpt_of_only_a_marker_caps_at_1_provisional() -> None:
    """Q-01-12: an excerpt that is only a marker is not valid evidence (task 01.26); counted on
    its own, it has no word and the cap is 1."""
    assert count_words("[NOME]") == 0
    assert short_excerpt_cap(["[NOME]"], min_evidence_words_for_level=MIN_WORDS) == 1


def test_rn303_the_best_evidence_counts_not_the_sum_provisional() -> None:
    excerpts = ["Python, Django, SQL", "Docker, Kubernetes, AWS"]  # 3 + 3 words
    assert short_excerpt_cap(excerpts, min_evidence_words_for_level=MIN_WORDS) == 1


@pytest.mark.parametrize("minimum", [0, -1, True, 6.0, "6"])
def test_rn303_minimum_words_below_1_is_an_error(minimum: object) -> None:
    with pytest.raises(ValueError, match="RN-303"):
        short_excerpt_cap(["[NOME]"], min_evidence_words_for_level=minimum)  # type: ignore[arg-type]


# ---------------------------------------------------------------- RN-305 and RN-509 (01.8)

SOURCES = {
    "message-1": TextSource(origin=EvidenceOrigin.CONVERSATION, text=factories.SYNTHETIC_MESSAGE),
    "resume-session-1": TextSource(
        origin=EvidenceOrigin.RESUME, text=factories.SYNTHETIC_SENTENCES[0]
    ),
}


def test_rn305_complete_work_example_supports_a_level() -> None:
    assert example_supports_level(factories.example())
    assert reason_not_to_support(factories.conversation_evidence(), SOURCES) is None


@pytest.mark.parametrize(
    "context",
    [
        ExampleContext.WORK,
        ExampleContext.INTERNSHIP,
        ExampleContext.VOLUNTEERING,
        ExampleContext.PERSONAL_PROJECT,
    ],
)
def test_rn305_each_accepted_context_supports(context: ExampleContext) -> None:
    concrete = factories.example(context=context)
    assert example_supports_level(concrete)
    evidence = factories.conversation_evidence(concrete_example=concrete)
    assert reason_not_to_support(evidence, SOURCES) is None


@pytest.mark.parametrize("context", [ExampleContext.COURSE, ExampleContext.OTHER])
def test_rn305_course_or_other_does_not_support(context: ExampleContext) -> None:
    concrete = factories.example(context=context)
    assert not example_supports_level(concrete)
    evidence = factories.conversation_evidence(concrete_example=concrete)
    assert reason_not_to_support(evidence, SOURCES) is DiscardReason.INSUFFICIENT_EXAMPLE


@pytest.mark.parametrize("field", ["situation", "action", "result"])
@pytest.mark.parametrize("empty", ["", "   ", "\n\t", "\N{NO-BREAK SPACE}"])
def test_rn305_empty_or_only_spaces_field_does_not_support(field: str, empty: str) -> None:
    concrete = factories.example(**{field: empty})
    assert not example_supports_level(concrete)
    evidence = factories.conversation_evidence(concrete_example=concrete)
    assert reason_not_to_support(evidence, SOURCES) is DiscardReason.INSUFFICIENT_EXAMPLE


def test_rn305_conversation_without_an_example_does_not_support() -> None:
    without_example = dataclasses.replace(factories.conversation_evidence(), example=None)
    assert not example_supports_level(None)
    assert reason_not_to_support(without_example, SOURCES) is DiscardReason.INSUFFICIENT_EXAMPLE


def test_rn305_resume_needs_no_example() -> None:
    assert reason_not_to_support(factories.resume_evidence(), SOURCES) is None


def test_rn302_unknown_source_discards_the_evidence() -> None:
    for evidence in (factories.resume_evidence(), factories.conversation_evidence()):
        other_source = dataclasses.replace(evidence, source_id="missing-source")
        reason = reason_not_to_support(other_source, SOURCES)
        assert reason is DiscardReason.UNKNOWN_SOURCE
    assert reason_not_to_support(factories.resume_evidence(), {}) is (DiscardReason.UNKNOWN_SOURCE)


def test_rn302_excerpt_that_does_not_match_discards_the_evidence() -> None:
    evidence = factories.resume_evidence(excerpt="migração do Sistema Fictício Alfa")
    shifted = dataclasses.replace(evidence, start=evidence.start + 1, end=evidence.end + 1)
    assert shifted.end < len(factories.SYNTHETIC_SENTENCES[0])
    invented = dataclasses.replace(evidence, excerpt="liderei a migração do sistema fictício")
    for invalid in (shifted, invented):
        assert reason_not_to_support(invalid, SOURCES) is DiscardReason.INVALID_EXCERPT


def test_rn302_invalid_excerpt_comes_before_insufficient_example() -> None:
    """One reason per piece of evidence, in order: source, excerpt, example."""
    course = factories.conversation_evidence(concrete_example=factories.example(context="COURSE"))
    invalid = dataclasses.replace(course, excerpt="trecho que a pessoa não escreveu")
    assert reason_not_to_support(invalid, SOURCES) is DiscardReason.INVALID_EXCERPT
    without_source = dataclasses.replace(invalid, source_id="missing-source")
    assert reason_not_to_support(without_source, SOURCES) is DiscardReason.UNKNOWN_SOURCE


def test_rn305_message_excerpt_labeled_resume_does_not_skip_the_example() -> None:
    """Only the source says whether the evidence comes from the resume; its label is not enough."""
    sentence = "migrei o processamento para filas de mensagens"
    start = factories.SYNTHETIC_MESSAGE.index(sentence)
    labeled_resume = Evidence(
        id="ev-wrong-label",
        origin=EvidenceOrigin.RESUME,
        excerpt=sentence,
        source_id="message-1",
        start=start,
        end=start + len(sentence),
    )
    assert reason_not_to_support(labeled_resume, SOURCES) is DiscardReason.UNKNOWN_SOURCE
    conversation_in_resume = dataclasses.replace(
        factories.conversation_evidence(factories.SYNTHETIC_SENTENCES[0]),
        source_id="resume-session-1",
    )
    assert reason_not_to_support(conversation_in_resume, SOURCES) is (DiscardReason.UNKNOWN_SOURCE)


def test_reason_not_to_support_refuses_input_of_another_type() -> None:
    with pytest.raises(ValueError, match="Evidence"):
        reason_not_to_support("ev-cv-1", SOURCES)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="sources"):
        reason_not_to_support(factories.resume_evidence(), ["text"])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="TextSource"):
        reason_not_to_support(
            factories.resume_evidence(),
            {"resume-session-1": factories.SYNTHETIC_SENTENCES[0]},  # type: ignore[dict-item]
        )
    with pytest.raises(ValueError, match="OTHER"):
        TextSource(origin="OTHER", text="x")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="text"):
        TextSource(origin=EvidenceOrigin.CONVERSATION, text=None)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="ConcreteExample"):
        example_supports_level("example")  # type: ignore[arg-type]


def _answer(**changes: object) -> StructuredAnswer:
    values: dict[str, object] = {
        "competency_id": "COMP-FIC-A",
        "excerpt": "migrei o processamento para filas de mensagens",
        "has_example": True,
        "example": factories.example(),
        "proposed_level": 3,
        "indicator_id": "IND-FIC-A-3",
        "knowledge_claim": KnowledgeClaim.YES,
    }
    values.update(changes)
    return StructuredAnswer(**values)  # type: ignore[arg-type]


def test_rn509_invalid_excerpt_in_the_message_counts_as_no_example() -> None:
    message = factories.SYNTHETIC_MESSAGE
    assert answer_excerpt_in_message(_answer(), message) is not None
    for excerpt in ("liderei a migração do sistema fictício", "", "   ", "—"):
        assert answer_excerpt_in_message(_answer(excerpt=excerpt), message) is None


def test_rn509_excerpt_is_located_by_the_code_at_the_first_occurrence() -> None:
    """Q-01-1 (A), issue #2: the LLM returns only the excerpt; the code locates it in the message,
    at the first occurrence, and the returned position verifies (RN-302)."""
    message = "Usei filas no Sistema Fictício Alfa. Depois usei filas no Sistema Fictício Beta."
    assert answer_excerpt_in_message(_answer(excerpt="usei FILAS"), message) == (0, 10)
    varied = _answer(excerpt="MIGREI  o processamento\npara filas de mensagens")
    start_end = answer_excerpt_in_message(varied, factories.SYNTHETIC_MESSAGE)
    assert start_end is not None
    assert verify_excerpt(factories.SYNTHETIC_MESSAGE, varied.excerpt, *start_end)


def test_rn509_without_a_declared_or_structured_example_there_is_no_example() -> None:
    message = factories.SYNTHETIC_MESSAGE
    assert answer_excerpt_in_message(_answer(has_example=False), message) is None
    assert answer_excerpt_in_message(_answer(example=None), message) is None


def test_answer_excerpt_refuses_input_of_another_type() -> None:
    with pytest.raises(ValueError, match="StructuredAnswer"):
        answer_excerpt_in_message("answer", factories.SYNTHETIC_MESSAGE)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="message"):
        answer_excerpt_in_message(_answer(), None)  # type: ignore[arg-type]


def test_discard_reasons_are_the_plan_ones() -> None:
    assert [reason.name for reason in DiscardReason] == [
        "INVALID_EXCERPT",
        "UNKNOWN_SOURCE",
        "INSUFFICIENT_EXAMPLE",
        "INVALID_INDICATOR",
        "NO_VALID_EVIDENCE",
    ]
