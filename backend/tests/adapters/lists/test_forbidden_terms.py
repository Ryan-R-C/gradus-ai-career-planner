"""Reading and validating `data/forbidden_terms.yaml` (RN-808, RN-607 step 5, RN-605; task 07.9).

Each case writes a changed copy of a valid document to `tmp_path`. The terms and patterns of the
fixtures are made up for the tests, not proposed content (task 07.10).
"""

import copy
import re
import unicodedata
from pathlib import Path
from typing import Any

import pytest
import yaml

from gradus.adapters.lists import __main__ as command
from gradus.adapters.lists import forbidden_terms
from gradus.adapters.lists.forbidden_terms import (
    CATEGORY_KINDS,
    DEFAULT_FILE,
    YamlForbiddenTerms,
    read_forbidden_terms,
)
from gradus.domain.models import ContentLanguage
from gradus.domain.safeguards import ViolationType, violations
from gradus.ports.forbidden_terms import InvalidForbiddenTerms

CATEGORIES = (
    "promise",
    "market",
    "derogatory",
    "price_duration_rating",
    "learning_time",
    "certification",
)


def _language(**entries: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    document: dict[str, list[dict[str, Any]]] = {category: [] for category in CATEGORIES}
    document.update(entries)
    return document


VALID: dict[str, Any] = {
    "version": "1.0",
    "pt": _language(
        promise=[{"term": "termo de teste", "justification": "Test fixture."}],
        learning_time=[{"term": "aprenda rapidinho", "justification": "Test fixture."}],
    ),
    "en": _language(
        derogatory=[{"term": "test word", "justification": "Test fixture."}],
        market=[{"pattern": r"\bzzz+\b", "justification": "Test fixture."}],
        certification=[{"pattern": r"Fictional Cert \d", "justification": "Test fixture."}],
        price_duration_rating=[{"term": "R$ (x)", "justification": "Test fixture."}],
    ),
}


def _write(tmp_path: Path, document: Any) -> Path:
    path = tmp_path / "forbidden_terms.yaml"
    path.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")
    return path


def _changed(**entry: Any) -> dict[str, Any]:
    """VALID with the first `pt.promise` entry replaced by `entry`."""
    document = copy.deepcopy(VALID)
    document["pt"]["promise"][0] = entry
    return document


def _codes(path: Path) -> set[tuple[tuple[str, ...], str]]:
    result = read_forbidden_terms(path)
    assert result.terms is None
    return {(error.path, error.code) for error in result.errors}


FIRST = ("pt", "promise", "[0]")


# ---------------------------------------------------------------- valid file


def test_rn808_valid_list_loads_with_version(tmp_path: Path) -> None:
    result = read_forbidden_terms(_write(tmp_path, VALID))

    assert result.errors == ()
    assert result.terms is not None
    assert result.terms.version == "1.0"
    portuguese = result.terms.for_language(ContentLanguage.PT)
    english = result.terms.for_language(ContentLanguage.EN)
    assert portuguese.terms == ("termo de teste",)
    assert portuguese.typed_terms == ((ViolationType.LEARNING_TIME, "aprenda rapidinho"),)
    assert portuguese.patterns == ()
    assert english.terms == ("test word",)
    assert english.typed_terms == ((ViolationType.PRICE_DURATION_RATING, "R$ (x)"),)
    assert [item.kind for item in english.patterns] == [
        ViolationType.FORBIDDEN_TERM,
        ViolationType.CERTIFICATION_NAME,
    ]


def test_rn808_loaded_list_feeds_violations_by_language(tmp_path: Path) -> None:
    terms = YamlForbiddenTerms(_write(tmp_path, VALID)).load()

    def found(language: ContentLanguage, text: str) -> tuple[ViolationType, ...]:
        term_set = terms.for_language(language)
        return violations(
            text,
            terms=term_set.terms,
            typed_terms=term_set.typed_terms,
            patterns=term_set.patterns,
            accepted_titles=(),
        )

    assert found(ContentLanguage.PT, "Um TERMO de teste aqui") == (ViolationType.FORBIDDEN_TERM,)
    assert found(ContentLanguage.PT, "Aprenda rapidinho") == (ViolationType.LEARNING_TIME,)
    assert found(ContentLanguage.PT, "aprendá rápidinho") == (ViolationType.LEARNING_TIME,)
    assert found(ContentLanguage.EN, "A test word") == (ViolationType.FORBIDDEN_TERM,)
    assert found(ContentLanguage.EN, "zzzz") == (ViolationType.FORBIDDEN_TERM,)
    assert found(ContentLanguage.EN, "Fictional Cert 3") == (ViolationType.CERTIFICATION_NAME,)
    assert found(ContentLanguage.EN, "costs r$ (x)") == (ViolationType.PRICE_DURATION_RATING,)
    assert found(ContentLanguage.EN, "Aprenda rapidinho") == ()


def test_rn808_categories_map_to_the_violation_types() -> None:
    assert dict(CATEGORY_KINDS) == {
        "promise": ViolationType.FORBIDDEN_TERM,
        "market": ViolationType.FORBIDDEN_TERM,
        "derogatory": ViolationType.FORBIDDEN_TERM,
        "price_duration_rating": ViolationType.PRICE_DURATION_RATING,
        "learning_time": ViolationType.LEARNING_TIME,
        "certification": ViolationType.CERTIFICATION_NAME,
    }


def test_rn808_every_category_of_the_schema_has_a_violation_type() -> None:
    language_fields = forbidden_terms._Language.model_fields

    assert tuple(language_fields) == tuple(CATEGORY_KINDS) == CATEGORIES


def test_rn808_list_with_empty_categories_is_valid(tmp_path: Path) -> None:
    document = {"version": "1.0", "pt": _language(), "en": _language()}
    result = read_forbidden_terms(_write(tmp_path, document))

    assert result.terms is not None
    assert result.terms.for_language(ContentLanguage.PT).terms == ()


def test_rn808_valid_list_keeps_its_version(tmp_path: Path) -> None:
    document = copy.deepcopy(VALID)
    document["version"] = "2.3"

    assert YamlForbiddenTerms(_write(tmp_path, document)).load().version == "2.3"


def test_rn808_repository_file_is_valid() -> None:
    """The versioned `data/forbidden_terms.yaml` validates."""
    result = read_forbidden_terms(DEFAULT_FILE)

    assert result.errors == ()
    assert result.terms is not None


def test_rn808_repository_file_holds_only_the_examples_of_rn808() -> None:
    """Task 07.9: the initial content is RN-808's own examples; task 07.10 proposes the rest."""
    terms = YamlForbiddenTerms().load()

    assert terms.for_language(ContentLanguage.PT).terms == ("garantido", "fraco", "ruim")
    assert terms.for_language(ContentLanguage.EN).terms == ("guaranteed", "weak", "bad")
    for language in ContentLanguage:
        assert terms.for_language(language).typed_terms == ()
        assert terms.for_language(language).patterns == ()


# ---------------------------------------------------------------- invalid file


@pytest.mark.parametrize("language", ["pt", "en"])
def test_rn808_list_without_pt_or_without_en_is_refused(tmp_path: Path, language: str) -> None:
    document = copy.deepcopy(VALID)
    del document[language]

    assert _codes(_write(tmp_path, document)) == {((language,), "missing")}


@pytest.mark.parametrize("pattern", ["(unclosed", "[a-", "*x", "(?P<n>a)(?P<n>b)"])
def test_rn808_invalid_pattern_is_refused(tmp_path: Path, pattern: str) -> None:
    path = _write(tmp_path, _changed(pattern=pattern, justification="Test fixture."))

    assert _codes(path) == {((*FIRST, "pattern"), "invalid_pattern")}


@pytest.mark.parametrize("pattern", ["x*", "(?:abc)?", "a|", "^$"])
def test_rn808_pattern_that_matches_empty_text_is_refused(tmp_path: Path, pattern: str) -> None:
    path = _write(tmp_path, _changed(pattern=pattern, justification="Test fixture."))

    assert _codes(path) == {((*FIRST, "pattern"), "matches_empty_text")}


def test_rn808_entry_without_justification_is_refused(tmp_path: Path) -> None:
    assert _codes(_write(tmp_path, _changed(term="termo de teste"))) == {
        ((*FIRST, "justification"), "missing")
    }


def test_rn808_entry_with_blank_justification_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, _changed(term="termo de teste", justification="  "))

    assert _codes(path) == {((*FIRST, "justification"), "blank_text")}


@pytest.mark.parametrize(
    "entry",
    [
        {"term": "termo", "pattern": "termo", "justification": "Test fixture."},
        {"justification": "Test fixture."},
    ],
)
def test_rn808_entry_needs_exactly_one_of_term_or_pattern(
    tmp_path: Path, entry: dict[str, Any]
) -> None:
    assert _codes(_write(tmp_path, _changed(**entry))) == {(FIRST, "term_or_pattern")}


@pytest.mark.parametrize("term", [" ", "- -", "..."])
def test_rn808_term_without_a_word_is_refused(tmp_path: Path, term: str) -> None:
    path = _write(tmp_path, _changed(term=term, justification="Test fixture."))

    assert _codes(path) == {((*FIRST, "term"), "blank_text")}


def test_rn808_unknown_category_is_refused(tmp_path: Path) -> None:
    document = copy.deepcopy(VALID)
    document["en"]["salary"] = []

    assert _codes(_write(tmp_path, document)) == {(("en", "salary"), "extra_forbidden")}


def test_rn808_missing_category_is_refused(tmp_path: Path) -> None:
    document = copy.deepcopy(VALID)
    del document["en"]["certification"]

    assert _codes(_write(tmp_path, document)) == {(("en", "certification"), "missing")}


@pytest.mark.parametrize(
    ("document_change", "expected"),
    [
        (
            lambda document: document["pt"]["promise"][0].update(source="x"),
            {((*FIRST, "source"), "extra_forbidden")},
        ),
        (lambda document: document.update(es=_language()), {(("es",), "extra_forbidden")}),
        (
            lambda document: document["pt"]["promise"][0].update(term=7),
            {((*FIRST, "term"), "string_type")},
        ),
    ],
)
def test_rn808_extra_keys_and_wrong_types_are_refused(
    tmp_path: Path, document_change: Any, expected: set[tuple[tuple[str, ...], str]]
) -> None:
    document = copy.deepcopy(VALID)
    document_change(document)

    assert _codes(_write(tmp_path, document)) == expected


@pytest.mark.parametrize(
    "copy_of_the_term",
    [
        "Termo de Teste",
        "termo de tésté",
        unicodedata.normalize("NFD", "termo de tésté"),
        "termo-de-teste",
        "  termo   de teste ",
    ],
)
def test_rn808_repeated_entry_in_a_language_is_refused(
    tmp_path: Path, copy_of_the_term: str
) -> None:
    document = copy.deepcopy(VALID)
    document["pt"]["derogatory"] = [{"term": copy_of_the_term, "justification": "Test fixture."}]

    assert _codes(_write(tmp_path, document)) == {
        (("pt", "derogatory", "[0]", "term"), "duplicate_entry")
    }


@pytest.mark.parametrize(
    ("document", "expected"),
    [
        ({"pt": _language(), "en": _language()}, {(("version",), "missing")}),
        ({"version": " ", "pt": _language(), "en": _language()}, {(("version",), "blank_text")}),
        ({"version": 1.0, "pt": _language(), "en": _language()}, {(("version",), "string_type")}),
        (["not", "a", "mapping"], {((), "model_type")}),
    ],
)
def test_rn808_top_level_is_checked(
    tmp_path: Path, document: Any, expected: set[tuple[tuple[str, ...], str]]
) -> None:
    assert _codes(_write(tmp_path, document)) == expected


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("version: '1.0'\nversion: '1.1'\n", "duplicate_key"),
        ("version: [\n", "invalid_yaml"),
    ],
)
def test_rn808_yaml_problems_are_errors(tmp_path: Path, text: str, code: str) -> None:
    path = tmp_path / "forbidden_terms.yaml"
    path.write_text(text, encoding="utf-8")

    assert _codes(path) == {((), code)}


def test_rn808_repeated_entry_across_term_kinds_is_refused(tmp_path: Path) -> None:
    document = copy.deepcopy(VALID)
    document["pt"]["certification"] = [{"term": "Termo-de-teste", "justification": "Fixture."}]

    assert _codes(_write(tmp_path, document)) == {
        (("pt", "certification", "[0]", "term"), "duplicate_entry")
    }


def test_rn808_same_term_in_two_languages_is_allowed(tmp_path: Path) -> None:
    document = copy.deepcopy(VALID)
    document["en"]["promise"] = [{"term": "termo de teste", "justification": "Test fixture."}]

    assert read_forbidden_terms(_write(tmp_path, document)).errors == ()


def test_rn808_domain_refusal_becomes_a_file_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(**_: object) -> None:
        raise ValueError("refused by the domain")

    monkeypatch.setattr(forbidden_terms, "ForbiddenTermSet", refuse)
    path = _write(tmp_path, VALID)

    assert _codes(path) == {(("pt",), "invalid_list"), (("en",), "invalid_list")}
    with pytest.raises(InvalidForbiddenTerms, match=r"pt: invalid_list"):
        YamlForbiddenTerms(path).load()


def test_rn808_missing_file_is_an_error(tmp_path: Path) -> None:
    assert _codes(tmp_path / "forbidden_terms.yaml") == {((), "missing_file")}


def test_rn808_invalid_list_is_never_loaded_as_empty(tmp_path: Path) -> None:
    path = _write(tmp_path, _changed(pattern="(", justification="Test fixture."))

    with pytest.raises(InvalidForbiddenTerms, match=r"pt\.promise\.\[0\]\.pattern"):
        YamlForbiddenTerms(path).load()


def test_rn808_patterns_keep_their_own_flags(tmp_path: Path) -> None:
    document = _changed(pattern=r"(?i)\bshouty\b", justification="Test fixture.")
    terms = YamlForbiddenTerms(_write(tmp_path, document)).load()
    (item,) = [
        item
        for item in terms.for_language(ContentLanguage.PT).patterns
        if item.kind is ViolationType.FORBIDDEN_TERM
    ]

    assert item.pattern.flags & re.IGNORECASE
    assert item.pattern.search("SHOUTY")


# ---------------------------------------------------------------- command


def test_rn808_command_validates_both_lists_by_default(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert command.main([]) == 0
    out = capsys.readouterr().out
    assert "allowed_domains.yaml: valid" in out
    assert "forbidden_terms.yaml: valid" in out


def test_rn808_command_checks_a_given_forbidden_terms_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert command.main(["--forbidden-terms", str(_write(tmp_path, VALID))]) == 0
    assert "forbidden_terms.yaml: valid, version 1.0" in capsys.readouterr().out


def test_rn808_command_reports_errors_and_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(tmp_path, _changed(pattern="(", justification="Test fixture."))

    assert command.main(["--forbidden-terms", str(path)]) == 1
    assert "pt.promise.[0].pattern: invalid_pattern" in capsys.readouterr().err
