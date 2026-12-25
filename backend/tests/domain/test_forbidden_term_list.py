"""The loaded forbidden terms list as a domain value (task 07.9): RN-808, RN-607 step 5, RN-605.

The terms below are test fixtures, not the content of `data/forbidden_terms.yaml`.
"""

import re

import pytest

from gradus.domain.models import ContentLanguage
from gradus.domain.safeguards import (
    ForbiddenTermList,
    ForbiddenTermSet,
    TextPattern,
    ViolationType,
    term_pattern,
    violations,
)

EMPTY = ForbiddenTermSet(terms=(), patterns=())


def test_rn808_list_keeps_version_and_the_set_of_each_language() -> None:
    english = ForbiddenTermSet(terms=("forbidden phrase",), patterns=())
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
        ForbiddenTermSet(terms=(term,), patterns=())


def test_rn605_term_pattern_keeps_the_kind_and_matches_whole_words_ignoring_case() -> None:
    item = term_pattern(ViolationType.CERTIFICATION_NAME, "Fictional Cert-Pro")

    assert item.kind is ViolationType.CERTIFICATION_NAME
    assert item.pattern.search("I hold the fictional cert pro badge")
    assert item.pattern.search("FICTIONAL CERT-PRO")
    assert not item.pattern.search("fictional cert-professional")
    assert not item.pattern.search("unfictional cert-pro")


def test_rn607_5_term_pattern_escapes_regex_characters() -> None:
    item = term_pattern(ViolationType.PRICE_DURATION_RATING, "R$ (x)")

    assert item.pattern.search("costs r$ (x) today")
    assert not item.pattern.search("costs R  x today")


def test_rn607_5_term_pattern_is_a_pattern_kind_only() -> None:
    with pytest.raises(ValueError, match="kind"):
        term_pattern(ViolationType.URL, "anything")
    with pytest.raises(ValueError, match="blank"):
        term_pattern(ViolationType.LEARNING_TIME, " - ")


def test_rn808_set_feeds_violations() -> None:
    term_set = ForbiddenTermSet(
        terms=("forbidden phrase",),
        patterns=(
            term_pattern(ViolationType.LEARNING_TIME, "quick learning"),
            TextPattern(kind=ViolationType.FORBIDDEN_TERM, pattern=re.compile(r"\bzz+\b")),
        ),
    )

    def found(text: str) -> tuple[ViolationType, ...]:
        return violations(
            text, terms=term_set.terms, patterns=term_set.patterns, accepted_titles=()
        )

    assert found("A Forbidden-Phrase here") == (ViolationType.FORBIDDEN_TERM,)
    assert found("Quick learning ahead") == (ViolationType.LEARNING_TIME,)
    assert found("zzz") == (ViolationType.FORBIDDEN_TERM,)
    assert found("Nothing to see") == ()
