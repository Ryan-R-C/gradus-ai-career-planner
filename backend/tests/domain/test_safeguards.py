"""Pure safeguards for generated text (task 07.8): RN-604, RN-605, RN-607 step 5, RN-610, RN-808.

The terms and patterns below are test fixtures, not the content of `data/forbidden_terms.yaml`
(tasks 07.9 and 07.10). Certification names are obviously fictitious, and URLs use only reserved
domains (example.org, .test).
"""

import re
import unicodedata

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from gradus.domain.safeguards import (
    TextPattern,
    ViolationType,
    check_numbers,
    number_tokens,
    violations,
)

FILL_IN = "[preencher]"

PRICE = TextPattern(kind=ViolationType.PRICE_DURATION_RATING, pattern=re.compile(r"R\$\s?\d+"))
DURATION = TextPattern(
    kind=ViolationType.PRICE_DURATION_RATING, pattern=re.compile(r"\d+\s?horas", re.IGNORECASE)
)
RATING = TextPattern(
    kind=ViolationType.PRICE_DURATION_RATING, pattern=re.compile(r"\d(?:[.,]\d)?\s?estrelas")
)
LEARNING = TextPattern(
    kind=ViolationType.LEARNING_TIME,
    pattern=re.compile(r"\blearn\b.{0,40}\bin \d+ (?:days|weeks|months)\b", re.IGNORECASE),
)
CERTIFICATION = TextPattern(
    kind=ViolationType.CERTIFICATION_NAME,
    pattern=re.compile(r"Fictitious Cert [A-Z]\b"),
)


def _violations(
    text: str,
    *,
    terms: tuple[str, ...] = (),
    patterns: tuple[TextPattern, ...] = (),
    accepted_titles: tuple[str, ...] = (),
) -> tuple[ViolationType, ...]:
    return violations(text, terms=terms, patterns=patterns, accepted_titles=accepted_titles)


# RN-604: numbers in the suggested text


def test_rn604_number_in_words_outside_the_excerpt() -> None:
    """Q-07-7 (a): only digits are numbers; a number written out in words stays as written."""
    excerpt = "Reduzi o tempo de deploy da equipe."
    for text in (
        "Reduzi em três semanas o tempo de deploy.",
        "Led ten engineers through the migration.",
        "Atendi mil clientes por mês.",
    ):
        assert check_numbers(text, excerpt, fill_in=FILL_IN) == (text, 0)
    assert check_numbers("Liderei três equipes em 2023.", excerpt, fill_in=FILL_IN) == (
        f"Liderei três equipes em {FILL_IN}.",
        1,
    )


def test_rn604_number_missing_from_the_excerpt_becomes_fill_in() -> None:
    excerpt = "Cut the deploy time of the team's services."
    text = "Cut the deploy time by 40% across 12 services."
    assert check_numbers(text, excerpt, fill_in=FILL_IN) == (
        f"Cut the deploy time by {FILL_IN}% across {FILL_IN} services.",
        2,
    )


@pytest.mark.parametrize(
    ("excerpt", "text"),
    [
        ("Reduzi custos em 30% no projeto.", "Reduziu custos em 30% no projeto."),
        ("Atendi 1.200 clientes por mês.", "Atendeu 1.200 clientes por mês."),
        ("Liderei a migração em 2023.", "Liderou a migração em 2023, com sucesso."),
        ("Projeto de R$ 99 mil.", "Conduziu um projeto de R$ 99 mil."),
        ("Nota 2,5 no indicador.", "Elevou o indicador a 2,5."),
    ],
)
def test_rn604_number_present_in_the_excerpt_stays(excerpt: str, text: str) -> None:
    assert check_numbers(text, excerpt, fill_in=FILL_IN) == (text, 0)


def test_rn604_sentence_final_punctuation_does_not_change_the_token() -> None:
    assert check_numbers("Since 2023, I lead it.", "Lead since 2023.", fill_in=FILL_IN) == (
        "Since 2023, I lead it.",
        0,
    )


@pytest.mark.parametrize(
    ("excerpt", "text", "expected"),
    [
        ("Atendi 1.200 clientes.", "Atendeu 1200 clientes.", f"Atendeu {FILL_IN} clientes."),
        ("Atendi 1200 clientes.", "Atendeu 1.200 clientes.", f"Atendeu {FILL_IN} clientes."),
        ("Nota 2.5.", "Nota 2,5.", f"Nota {FILL_IN}."),
    ],
)
def test_rn604_comparison_is_literal_and_not_by_value(
    excerpt: str, text: str, expected: str
) -> None:
    """Answer to Q-07-7, option (a): the same token, not the same value."""
    assert check_numbers(text, excerpt, fill_in=FILL_IN) == (expected, 1)


def test_rn604_digits_inside_a_word_are_checked_too() -> None:
    assert check_numbers("Used S3 daily.", "Used storage daily.", fill_in=FILL_IN) == (
        f"Used S{FILL_IN} daily.",
        1,
    )
    assert check_numbers("Used S3 daily.", "Worked with S3.", fill_in=FILL_IN) == (
        "Used S3 daily.",
        0,
    )


def test_rn604_full_width_digits_compare_with_ascii_digits() -> None:
    assert check_numbers("Led ３０ people.", "Led 30 people.", fill_in=FILL_IN) == (
        "Led ３０ people.",
        0,
    )


def test_rn604_text_without_numbers_is_unchanged() -> None:
    assert check_numbers("Led the team.", "Led the team in 2023.", fill_in=FILL_IN) == (
        "Led the team.",
        0,
    )


def test_rn604_fill_in_marker_with_a_digit_is_refused() -> None:
    with pytest.raises(ValueError, match="fill_in"):
        check_numbers("Led 3 people.", "Led people.", fill_in="[fill 1n]")


def test_rn604_english_marker_comes_from_the_argument() -> None:
    assert check_numbers("Led 3 people.", "Led people.", fill_in="[fill in]") == (
        "Led [fill in] people.",
        1,
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Cut costs by ½.", f"Cut costs by {FILL_IN}."),
        ("Grew to 10².", f"Grew to 10{FILL_IN}."),
        ("Section Ⅻ.", f"Section {FILL_IN}."),
        ("Step ① done.", f"Step {FILL_IN} done."),
    ],
)
def test_rn604_other_numeric_characters_outside_the_excerpt_become_fill_in(
    text: str, expected: str
) -> None:
    assert check_numbers(text, "Grew to 10.", fill_in=FILL_IN) == (expected, 1)


def test_rn604_other_numeric_character_in_the_excerpt_stays() -> None:
    assert check_numbers("Cut costs by ½.", "Cut ½ of costs.", fill_in=FILL_IN) == (
        "Cut costs by ½.",
        0,
    )


def test_rn604_arabic_indic_digit_is_not_the_ascii_digit() -> None:
    assert check_numbers("Led ٣ teams.", "Led 3 teams.", fill_in=FILL_IN) == (
        f"Led {FILL_IN} teams.",
        1,
    )


def test_rn604_number_with_a_space_inside_gives_two_tokens() -> None:
    """Q-07-7 reading (open question for the author): "1 200" is "1" and "200"."""
    assert check_numbers("Served 1 200 clients.", "Served 200 clients.", fill_in=FILL_IN) == (
        f"Served {FILL_IN} 200 clients.",
        1,
    )


def _numeric(character: str) -> bool:
    return unicodedata.numeric(character, None) is not None


_NUMBER_TEXT = st.text(alphabet="0123456789.,% aR$x\u0663½²①", max_size=40)


@given(text=_NUMBER_TEXT, excerpt=_NUMBER_TEXT)
@example(text="1.200 1200 2,5", excerpt="1.200")
@example(text="2023.", excerpt="2023")
@example(text="1..2,,3", excerpt="2")
@example(text="½ 2 ²", excerpt="2")
@example(text="10²", excerpt="10")
def test_rn604_property_no_number_outside_the_excerpt_remains(text: str, excerpt: str) -> None:
    result, swaps = check_numbers(text, excerpt, fill_in=FILL_IN)
    allowed = set(number_tokens(excerpt))
    remaining = number_tokens(result)
    assert all(token in allowed for token in remaining)
    kept = [token for token in number_tokens(text) if token in allowed]
    assert remaining == tuple(kept)
    assert swaps == len(number_tokens(text)) - len(kept)
    assert result.count(FILL_IN) == swaps
    # Independent oracle: every numeric character left in the result also exists, as the same
    # character or the same NFKC form, among the numeric characters of the excerpt.
    excerpt_numeric = {c for c in excerpt if _numeric(c)}
    excerpt_numeric |= {unicodedata.normalize("NFKC", c) for c in excerpt_numeric}
    for character in result:
        if _numeric(character):
            assert character in excerpt_numeric or (
                unicodedata.category(character) == "Nd"
                and unicodedata.normalize("NFKC", character) in excerpt_numeric
            )


# RN-607, step 5: URLs, price, duration and rating


@pytest.mark.parametrize(
    "text",
    [
        "See https://example.org/course for details.",
        "See http://docs.example.test.",
        "Visit www.example.org today.",
        "Read example.org/guide/intro before starting.",
        "Read docs.example.test/path.",
        "Read Example.ORG/Guide.",
        "Open example.org/ now.",
        "Open example.org?page=2 now.",
        "Open example.org#intro now.",
        "Open example.test:8080 now.",
        "Open 192.0.2.10/admin now.",
        "Open 192.0.2.10:8080 now.",
        "Open //cdn.example.test/lib now.",
        "See ｈｔｔｐｓ://example.org now.",
        "See ex\u200bample.org/guide now.",
        "See https\u200b://example.org now.",
        "Visit w\u200bww.example.org today.",
    ],
)
def test_rn607_5_text_with_url_is_a_violation(text: str) -> None:
    assert _violations(text) == (ViolationType.URL,)


@pytest.mark.parametrize(
    "text",
    [
        "Build an API with Node.js and Vue.js.",
        "Use a framework, e.g. Django, i.e. a web one.",
        "Do you know Node.js? Or Vue.js#",
        "Practice TCP/IP and CI/CD.",
        "Contact person@example.org for help.",
        "Version 3.12 of the language.",
    ],
)
def test_rn607_5_text_without_url_is_not_a_url_violation(text: str) -> None:
    assert ViolationType.URL not in _violations(text)


@pytest.mark.parametrize(
    "text", ["Write a service in node.js/express.", "Use Node.js/Express or ASP.NET/C#."]
)
def test_rn607_5_known_false_positive_dotted_name_with_slash_is_a_url(text: str) -> None:
    """Known false positive, accepted on the safe side: a dotted name followed by "/"."""
    assert _violations(text) == (ViolationType.URL,)


def test_rn607_5_bare_domain_without_path_is_not_flagged() -> None:
    """Open question for the author: a bare domain ("example.org") is not flagged."""
    assert _violations("Mention example.org in passing.") == ()


@pytest.mark.parametrize(
    "text",
    ["Um curso por R$ 99.", "Curso de 10 horas.", "Avaliado com 4,5 estrelas."],
)
def test_rn607_5_price_duration_or_rating_is_a_violation(text: str) -> None:
    assert _violations(text, patterns=(PRICE, DURATION, RATING)) == (
        ViolationType.PRICE_DURATION_RATING,
    )


def test_rn607_5_without_patterns_there_is_no_price_violation() -> None:
    assert _violations("Um curso por R$ 99.") == ()


# RN-610: how long it takes to learn


def test_rn610_text_saying_how_long_it_takes_to_learn_is_a_violation() -> None:
    text = "You will learn the whole framework in 3 weeks."
    assert _violations(text, patterns=(LEARNING,)) == (ViolationType.LEARNING_TIME,)


def test_rn610_allocation_sentence_is_not_a_violation() -> None:
    text = "Spend 4 h per week, in weeks 2 to 5."
    assert _violations(text, patterns=(LEARNING, PRICE, DURATION, RATING)) == ()


# RN-808: forbidden terms


@pytest.mark.parametrize("text", ["Seu currículo está FRACO.", "Um texto ruím.", "É GARANTÍDO."])
def test_rn808_forbidden_term_matches_ignoring_case_and_accents(text: str) -> None:
    assert _violations(text, terms=("fraco", "ruim", "garantido")) == (
        ViolationType.FORBIDDEN_TERM,
    )


def test_rn808_term_with_accent_matches_text_without_it() -> None:
    assert _violations("Isto e garantia de exito.", terms=("êxito",)) == (
        ViolationType.FORBIDDEN_TERM,
    )


def test_rn808_matches_whole_word_and_not_part_of_a_word() -> None:
    terms = ("fraco", "bad")
    assert _violations("Um personagem fracote.", terms=terms) == ()
    assert _violations("Badge earned; enfraquecer.", terms=terms) == ()
    assert _violations("Um ponto fraco.", terms=terms) == (ViolationType.FORBIDDEN_TERM,)
    assert _violations("bad, really", terms=terms) == (ViolationType.FORBIDDEN_TERM,)


def test_rn808_phrase_term_matches_across_any_spacing() -> None:
    terms = ("you will be senior",)
    assert _violations("Soon You  will\nbe Senior.", terms=terms) == (ViolationType.FORBIDDEN_TERM,)


def test_rn808_invisible_characters_do_not_hide_a_term() -> None:
    assert _violations("Um ponto fr\u200baco.", terms=("fraco",)) == (ViolationType.FORBIDDEN_TERM,)


def test_rn808_word_boundary_uses_letters_and_digits_only() -> None:
    assert _violations("ponto fraco_ aqui", terms=("fraco",)) == (ViolationType.FORBIDDEN_TERM,)
    assert _violations("ponto fraco2 aqui", terms=("fraco",)) == ()


def test_rn808_phrase_term_matches_across_hyphens() -> None:
    assert _violations("Resultado garantido-sempre.", terms=("garantido sempre",)) == (
        ViolationType.FORBIDDEN_TERM,
    )


def test_rn808_forbidden_term_can_also_come_from_a_pattern() -> None:
    pattern = TextPattern(kind=ViolationType.FORBIDDEN_TERM, pattern=re.compile(r"\bsure hire\b"))
    assert _violations("A sure hire.", patterns=(pattern,)) == (ViolationType.FORBIDDEN_TERM,)


def test_rn808_blank_term_is_refused() -> None:
    with pytest.raises(ValueError, match="term"):
        _violations("Any text.", terms=("  ",))


# RN-605: certification names


def test_rn605_certification_name_outside_the_accepted_titles_is_a_violation() -> None:
    text = "Get the Fictitious Cert X to prove it."
    assert _violations(text, patterns=(CERTIFICATION,)) == (ViolationType.CERTIFICATION_NAME,)
    assert _violations(
        text,
        patterns=(CERTIFICATION,),
        accepted_titles=("Preparation guide for Fictitious Cert Y",),
    ) == (ViolationType.CERTIFICATION_NAME,)


def test_rn605_certification_name_from_an_accepted_title_is_not_a_violation() -> None:
    text = "Get the Fictitious Cert X to prove it."
    assert (
        _violations(
            text,
            patterns=(CERTIFICATION,),
            accepted_titles=("Official preparation for FICTITIOUS CERT X",),
        )
        == ()
    )


def test_rn605_accepted_title_must_hold_the_name_as_whole_words() -> None:
    pattern = TextPattern(
        kind=ViolationType.CERTIFICATION_NAME, pattern=re.compile(r"Fictitious Cert X")
    )
    assert _violations(
        "Get the Fictitious Cert X.",
        patterns=(pattern,),
        accepted_titles=("Guide to Fictitious Cert XL",),
    ) == (ViolationType.CERTIFICATION_NAME,)


def test_rn605_match_that_folds_to_empty_is_ignored() -> None:
    pattern = TextPattern(kind=ViolationType.CERTIFICATION_NAME, pattern=re.compile(r"\u0301+"))
    assert _violations("Text with a lone accent \u0301.", patterns=(pattern,)) == ()


def test_rn605_generic_certification_wording_is_not_a_violation() -> None:
    text = "Get a certification recognized in the area."
    assert _violations(text, patterns=(CERTIFICATION,)) == ()


# Shape of the result


def test_violations_result_is_sorted_without_duplicates_and_carries_no_text() -> None:
    text = "Fraco, fraco: veja https://example.org/x e www.example.test, R$ 99 e R$ 10."
    result = _violations(text, terms=("fraco",), patterns=(PRICE, PRICE))
    assert result == tuple(sorted(set(result)))
    assert set(result) == {
        ViolationType.FORBIDDEN_TERM,
        ViolationType.PRICE_DURATION_RATING,
        ViolationType.URL,
    }
    assert all(isinstance(item, ViolationType) for item in result)


def test_rn607_5_url_is_not_a_pattern_kind() -> None:
    with pytest.raises(ValueError, match="kind"):
        TextPattern(kind=ViolationType.URL, pattern=re.compile("x"))


def test_rn607_5_pattern_that_matches_empty_text_does_not_count() -> None:
    empty = TextPattern(kind=ViolationType.LEARNING_TIME, pattern=re.compile(r"x*"))
    assert _violations("No match here.", patterns=(empty,)) == ()


@pytest.mark.parametrize("member", list(ViolationType))
def test_violation_type_member_name_and_value_are_the_same_text(
    member: ViolationType,
) -> None:
    assert member.name == member.value
