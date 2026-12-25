"""The loaded forbidden terms list as a domain value (task 07.9): RN-808, RN-607 step 5, RN-605.

The terms below are test fixtures, not the content of `data/forbidden_terms.yaml`.
"""

import re
import unicodedata

import pytest

from gradus.domain.models import ContentLanguage
from gradus.domain.safeguards import (
    ForbiddenTermList,
    ForbiddenTermSet,
    TextPattern,
    ViolationType,
    term_key,
    violations,
)

EMPTY = ForbiddenTermSet(terms=(), typed_terms=(), patterns=())


def test_rn808_list_keeps_version_and_the_set_of_each_language() -> None:
    english = ForbiddenTermSet(terms=("forbidden phrase",), typed_terms=(), patterns=())
    term_list = ForbiddenTermList(
        version="1.0", by_language={ContentLanguage.PT: EMPTY, ContentLanguage.EN: english}
    )

    assert term_list.version == "1.0"
    assert term_list.for_language(ContentLanguage.EN) == english
    assert term_list.for_language(ContentLanguage.PT) == EMPTY


def test_rn808_list_needs_every_language() -> None:
    with pytest.raises(ValueError, match="language"):
        ForbiddenTermList(version="1.0", by_language={ContentLanguage.PT: EMPTY})


def test_rn808_list_needs_a_version() -> None:
    with pytest.raises(ValueError, match="version"):
        ForbiddenTermList(
            version=" ", by_language={ContentLanguage.PT: EMPTY, ContentLanguage.EN: EMPTY}
        )


def test_rn808_list_languages_cannot_change_after_loading() -> None:
    languages = {ContentLanguage.PT: EMPTY, ContentLanguage.EN: EMPTY}
    term_list = ForbiddenTermList(version="1.0", by_language=languages)
    languages.pop(ContentLanguage.EN)

    assert term_list.for_language(ContentLanguage.EN) == EMPTY


@pytest.mark.parametrize("term", ["", "  ", "-"])
def test_rn808_blank_term_is_refused(term: str) -> None:
    with pytest.raises(ValueError, match="blank"):
        ForbiddenTermSet(terms=(term,), typed_terms=(), patterns=())


def _typed(
    text: str, *typed: tuple[ViolationType, str], titles: tuple[str, ...] = ()
) -> tuple[ViolationType, ...]:
    return violations(text, terms=(), patterns=(), accepted_titles=titles, typed_terms=typed)


def test_rn605_typed_term_keeps_its_kind_and_matches_whole_words_ignoring_case() -> None:
    cert = (ViolationType.CERTIFICATION_NAME, "Fictional Cert-Pro")

    assert _typed("I hold the fictional cert pro badge", cert) == (
        ViolationType.CERTIFICATION_NAME,
    )
    assert _typed("FICTIONAL CERT-PRO", cert) == (ViolationType.CERTIFICATION_NAME,)
    assert _typed("fictional cert-professional", cert) == ()
    assert _typed("unfictional cert-pro", cert) == ()


def test_rn610_typed_term_matches_unaccented_text_against_an_accented_term() -> None:
    term = (ViolationType.LEARNING_TIME, "aprendizado rápido")

    assert _typed("Um aprendizado rapido garantido", term) == (ViolationType.LEARNING_TIME,)
    assert _typed("Um APRENDIZADO RÁPIDO", term) == (ViolationType.LEARNING_TIME,)


def test_rn610_typed_term_written_in_nfd_matches_composed_text() -> None:
    term = (ViolationType.LEARNING_TIME, unicodedata.normalize("NFD", "aprendizado rápido"))

    assert _typed("aprendizado rápido", term) == (ViolationType.LEARNING_TIME,)


def test_rn607_5_typed_term_with_compatibility_characters_matches_plain_text() -> None:
    term = (ViolationType.PRICE_DURATION_RATING, "\uff46\uff52\uff45\uff45 course")  # full width

    assert _typed("A free course", term) == (ViolationType.PRICE_DURATION_RATING,)
    assert _typed("A fr\u200bee course", (ViolationType.PRICE_DURATION_RATING, "free course")) == (
        ViolationType.PRICE_DURATION_RATING,
    )


def test_rn605_certification_typed_term_is_cleared_by_an_accepted_title() -> None:
    cert = (ViolationType.CERTIFICATION_NAME, "Fictional Cert-Pro")

    assert _typed("Take the Fictional Cert Pro", cert, titles=("Fictional Cert-Pro guide",)) == ()
    assert _typed("Take the Fictional Cert Pro", cert, titles=("Another guide",)) == (
        ViolationType.CERTIFICATION_NAME,
    )


def test_rn607_5_typed_term_escapes_regex_characters() -> None:
    term = (ViolationType.PRICE_DURATION_RATING, "R$ (x)")

    assert _typed("costs r$ (x) today", term) == (ViolationType.PRICE_DURATION_RATING,)
    assert _typed("costs R  x today", term) == ()


@pytest.mark.parametrize("kind", [ViolationType.URL, ViolationType.FORBIDDEN_TERM])
def test_rn808_typed_term_kind_must_not_be_url_or_forbidden_term(kind: ViolationType) -> None:
    with pytest.raises(ValueError, match="kind"):
        _typed("anything", (kind, "anything"))
    with pytest.raises(ValueError, match="kind"):
        ForbiddenTermSet(terms=(), typed_terms=((kind, "anything"),), patterns=())


def test_rn808_blank_typed_term_is_refused() -> None:
    with pytest.raises(ValueError, match="blank"):
        ForbiddenTermSet(terms=(), typed_terms=((ViolationType.LEARNING_TIME, " - "),), patterns=())


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("fraco", "FRÁCO"),
        ("fraco", unicodedata.normalize("NFD", "fráco")),
        ("pós-graduação", "pos graduacao"),
        ("  two   words ", "two-words"),
        ("\uff46ree", "free"),
    ],
)
def test_rn808_term_key_folds_case_accents_compatibility_and_hyphens(
    first: str, second: str
) -> None:
    assert term_key(first) == term_key(second)


def test_rn808_term_key_keeps_different_terms_apart() -> None:
    assert term_key("fraco") != term_key("fracos")


def test_rn808_set_feeds_violations() -> None:
    term_set = ForbiddenTermSet(
        terms=("forbidden phrase",),
        typed_terms=((ViolationType.LEARNING_TIME, "quick learning"),),
        patterns=(TextPattern(kind=ViolationType.FORBIDDEN_TERM, pattern=re.compile(r"\bzz+\b")),),
    )

    def found(text: str) -> tuple[ViolationType, ...]:
        return violations(
            text,
            terms=term_set.terms,
            typed_terms=term_set.typed_terms,
            patterns=term_set.patterns,
            accepted_titles=(),
        )

    assert found("A Forbidden-Phrase here") == (ViolationType.FORBIDDEN_TERM,)
    assert found("Quick learning ahead") == (ViolationType.LEARNING_TIME,)
    assert found("zzz") == (ViolationType.FORBIDDEN_TERM,)
    assert found("Nothing to see") == ()
