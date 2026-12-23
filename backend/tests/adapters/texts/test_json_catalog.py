"""`TextCatalog` port and the JSON adapter over the translation files (RN-812; task 07.7).

The real catalogs are `frontend/src/i18n/pt-BR.json` and `frontend/src/i18n/en.json` (ADR 0004).
Every text that a rule quotes is compared, character by character, with the rules documents:
`docs/regras-de-negocio.md` is the reference for pt-BR and `docs/business-rules.md` for en
(RN-812; the note at the top of each document). The adapter's own behavior is tested on
fictitious catalogs in a temporary directory.
"""

import json
import re
from pathlib import Path

import pytest

from gradus.adapters.texts.json_catalog import DEFAULT_DIRECTORY, JsonTextCatalog
from gradus.domain.models import PlanItemType
from gradus.ports.text_catalog import (
    TEXT_LANGUAGES,
    InvalidTextCatalog,
    MissingText,
    TextCatalog,
    TextLanguage,
    TextParameterError,
)
from tests.specification import BUSINESS_RULES, PORTUGUESE_RULES

ROOT = Path(__file__).resolve().parents[4]
I18N = ROOT / "frontend" / "src" / "i18n"
RULES: dict[TextLanguage, Path] = {"pt-BR": PORTUGUESE_RULES, "en": BUSINESS_RULES}
"""The reference for each language's interface texts (RN-812)."""

COMPETENCY = "Competência fictícia"

SECTIONS = (
    "formal_requirements",
    "gap_map",
    "strengths",
    "resume_adjustments",
    "proofs_to_build",
    "study_track",
    "to_confirm",
    "overview",
)
"""RN-601: the plan's sections that have a title (the draft notice and RN-807's notice are the
texts themselves)."""

BACKEND_KEYS: dict[str, dict[str, str | int]] = {
    **{f"plan.sections.{section}": {} for section in SECTIONS},
    "plan.hours_per_week": {"hours": 6, "first_week": 2, "last_week": 5},
    "plan.no_verified_resource": {},
    "plan.fill_in": {},
    "plan.recognized_certification": {},
    "plan.draft_matrix_label": {},
    "plan.draft_formal_requirements_notice": {},
    "plan.fixed_notice": {},
    "plan.neutral_item.resume_adjustment.text": {"competency": COMPETENCY},
    "plan.neutral_item.proof.text": {"competency": COMPETENCY},
    "plan.neutral_item.proof.done_criterion": {},
    "plan.neutral_item.study.text": {"competency": COMPETENCY},
    "plan.neutral_item.study.done_criterion": {},
    "export.date": {},
    "export.version": {},
    "export.matrix_used": {},
}
"""Every key the backend reads, with the parameters its text takes."""

NEUTRAL_KEYS = tuple(key for key in BACKEND_KEYS if key.startswith("plan.neutral_item."))


@pytest.fixture(scope="module")
def catalog() -> TextCatalog:
    return JsonTextCatalog()


def _rule_block(rule: str, document: Path) -> str:
    """A rule's text in a rules document: from its bold ID to the next rule, rule line or
    heading, list items included."""
    text = document.read_text(encoding="utf-8")
    start = text.index(f"**{rule} ")
    following = re.compile(r"^(\*\*RN-\d{3}|---|## )", re.MULTILINE).search(text, start + 1)
    return text[start : following.start() if following else len(text)]


def _only_quote(rule: str, language: TextLanguage) -> str:
    """The single text in double quotes in the rule, in the language's rules document."""
    quotes = re.findall(r'"([^"\n]+)"', _rule_block(rule, RULES[language]))
    assert len(quotes) == 1, f"{rule} should quote exactly one text: {quotes}"
    return quotes[0]


def _flatten(tree: dict[str, object], prefix: str = "") -> dict[str, object]:
    flat: dict[str, object] = {}
    for key, value in tree.items():
        if isinstance(value, dict):
            flat.update(_flatten(value, f"{prefix}{key}."))
        else:
            flat[f"{prefix}{key}"] = value
    return flat


def _write(directory: Path, language: str, content: object) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
    (directory / f"{language}.json").write_text(text, encoding="utf-8")


# ---------------------------------------------------------------- texts the rules quote


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
@pytest.mark.parametrize("document", [PORTUGUESE_RULES, BUSINESS_RULES], ids=["pt", "en"])
def test_rn807_fixed_notice_is_exact_in_pt_br_and_en(
    catalog: TextCatalog, language: TextLanguage, document: Path
) -> None:
    """Both rules documents give RN-807's notice word for word in both languages."""
    block = _rule_block("RN-807", document)
    quoted = re.search(rf'^- {re.escape(language)}: "([^"\n]+)"$', block, re.MULTILINE)
    assert quoted, f"RN-807 has no {language} text in {document.name}"
    assert catalog.text("plan.fixed_notice", language) == quoted.group(1)


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
def test_rn408_draft_requirements_notice_is_exact_in_pt_br_and_en(
    catalog: TextCatalog, language: TextLanguage
) -> None:
    expected = _only_quote("RN-408", language)
    assert catalog.text("plan.draft_formal_requirements_notice", language) == expected


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
def test_rn407_draft_matrix_label_is_exact_in_pt_br_and_en(
    catalog: TextCatalog, language: TextLanguage
) -> None:
    assert catalog.text("plan.draft_matrix_label", language) == _only_quote("RN-407", language)


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
def test_rn607_7_no_verified_resource_note_is_exact_in_pt_br_and_en(
    catalog: TextCatalog, language: TextLanguage
) -> None:
    expected = _only_quote("RN-607", language)
    assert catalog.text("plan.no_verified_resource", language) == expected


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
def test_rn812_rn605_recognized_certification_text_is_exact_in_pt_br_and_en(
    catalog: TextCatalog, language: TextLanguage
) -> None:
    expected = _only_quote("RN-605", language)
    assert catalog.text("plan.recognized_certification", language) == expected


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
def test_rn610_hours_sentence_has_x_a_and_b_in_both_languages(
    catalog: TextCatalog, language: TextLanguage
) -> None:
    """The rule's sentence with X, A and B replaced by the hours and the first and last weeks."""
    values = {"X": "6", "A": "2", "B": "5"}
    expected = re.sub(r"\b[XAB]\b", lambda m: values[m.group()], _only_quote("RN-610", language))
    rendered = catalog.text("plan.hours_per_week", language, hours=6, first_week=2, last_week=5)
    assert rendered == expected


def test_rn610_hours_sentence_takes_the_hours_as_already_formatted_text(
    catalog: TextCatalog,
) -> None:
    rendered = catalog.text("plan.hours_per_week", "pt-BR", hours="2,5", first_week=1, last_week=3)
    assert rendered == "dedique 2,5 h por semana, nas semanas 1 a 3"


def test_rn812_fill_in_marker_is_rn604s_marker_in_pt_br_and_translated_in_en(
    catalog: TextCatalog,
) -> None:
    """Q-07-12 (issue #8): the marker is translated in an English plan."""
    assert "`[preencher]`" in _rule_block("RN-604", PORTUGUESE_RULES)
    assert catalog.text("plan.fill_in", "pt-BR") == "[preencher]"
    english = catalog.text("plan.fill_in", "en")
    assert english.startswith("[")
    assert english.endswith("]")
    assert english != "[preencher]"


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
def test_rn812_to_confirm_title_is_rn609s_name_with_a_capital_letter(
    catalog: TextCatalog, language: TextLanguage
) -> None:
    quoted = _only_quote("RN-609", language)
    assert catalog.text("plan.sections.to_confirm", language) == quoted[0].upper() + quoted[1:]


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
@pytest.mark.parametrize("section", SECTIONS)
def test_rn812_section_titles_are_rn601s_names_in_both_languages(
    catalog: TextCatalog, language: TextLanguage, section: str
) -> None:
    """Each title is the section's name in RN-601, starting with a capital letter."""
    title = catalog.text(f"plan.sections.{section}", language)
    assert title[0].isupper()
    assert title[0].lower() + title[1:] in _rule_block("RN-601", RULES[language])


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
@pytest.mark.parametrize("key", ["export.date", "export.version", "export.matrix_used"])
def test_rn812_export_labels_are_rn613s_words_in_both_languages(
    catalog: TextCatalog, language: TextLanguage, key: str
) -> None:
    label = catalog.text(key, language)
    assert label[0].isupper()
    assert label[0].lower() + label[1:] in _rule_block("RN-613", RULES[language])


# ---------------------------------------------------------------- neutral templates (for RN-808)


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
@pytest.mark.parametrize("kind", list(PlanItemType))
def test_rn812_every_plan_item_type_has_a_neutral_template(
    catalog: TextCatalog, language: TextLanguage, kind: PlanItemType
) -> None:
    """The neutral text that RN-808 falls back to, for each plan item type."""
    key = f"plan.neutral_item.{kind.value.lower()}.text"
    assert catalog.text(key, language, competency=COMPETENCY)


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
@pytest.mark.parametrize("kind", [PlanItemType.PROOF, PlanItemType.STUDY])
def test_rn812_proof_and_study_neutral_templates_have_a_done_criterion(
    catalog: TextCatalog, language: TextLanguage, kind: PlanItemType
) -> None:
    """RN-605 and RN-606: proofs and study topics carry a `done_criterion`."""
    assert catalog.text(f"plan.neutral_item.{kind.value.lower()}.done_criterion", language)


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
@pytest.mark.parametrize("key", NEUTRAL_KEYS)
def test_rn812_neutral_templates_state_no_number(
    catalog: TextCatalog, language: TextLanguage, key: str
) -> None:
    """A neutral text has no excerpt to take a number from."""
    assert not re.search(r"\d", catalog.text(key, language, **BACKEND_KEYS[key]))


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
@pytest.mark.parametrize("key", NEUTRAL_KEYS)
def test_rn812_neutral_templates_have_no_url(
    catalog: TextCatalog, language: TextLanguage, key: str
) -> None:
    text = catalog.text(key, language, **BACKEND_KEYS[key])
    assert not re.search(r"https?:|www\.|\.(com|org|br)\b", text, re.IGNORECASE)


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
@pytest.mark.parametrize("key", [k for k in NEUTRAL_KEYS if BACKEND_KEYS[k]])
def test_rn812_neutral_item_text_names_the_competency(
    catalog: TextCatalog, language: TextLanguage, key: str
) -> None:
    assert COMPETENCY in catalog.text(key, language, **BACKEND_KEYS[key])


# ---------------------------------------------------------------- the real translation files


def test_rn812_default_directory_is_the_frontend_i18n_folder() -> None:
    assert DEFAULT_DIRECTORY == I18N


@pytest.mark.parametrize("language", TEXT_LANGUAGES)
@pytest.mark.parametrize("key", list(BACKEND_KEYS))
def test_rn812_backend_keys_exist_in_both_languages(
    catalog: TextCatalog, language: TextLanguage, key: str
) -> None:
    """The same parameters work in both languages: a placeholder that exists in only one of them
    would fail as missing or unknown."""
    text = catalog.text(key, language, **BACKEND_KEYS[key])
    assert text.strip()
    assert "{{" not in text


def test_rn812_both_translation_files_are_valid_json_with_the_same_keys() -> None:
    trees = {
        language: json.loads((I18N / f"{language}.json").read_text(encoding="utf-8"))
        for language in TEXT_LANGUAGES
    }
    assert all(isinstance(tree, dict) for tree in trees.values())
    keys = {language: set(_flatten(tree)) for language, tree in trees.items()}
    assert keys["pt-BR"] == keys["en"]


# ---------------------------------------------------------------- the adapter


def test_rn812_nested_keys_are_joined_with_dots(tmp_path: Path) -> None:
    _write(tmp_path, "pt-BR", {"a": {"b": {"c": "Texto fixo"}}})
    assert JsonTextCatalog(tmp_path).text("a.b.c", "pt-BR") == "Texto fixo"


def test_rn812_parameters_fill_the_placeholders(tmp_path: Path) -> None:
    _write(tmp_path, "en", {"items": "{{count}} items in {{ place }}"})
    rendered = JsonTextCatalog(tmp_path).text("items", "en", count=3, place="week 1")
    assert rendered == "3 items in week 1"


def test_rn812_parameters_are_inserted_as_given(tmp_path: Path) -> None:
    """No second pass and no escaping: the HTML export escapes (RN-613)."""
    _write(tmp_path, "en", {"echo": "[{{value}}]"})
    rendered = JsonTextCatalog(tmp_path).text("echo", "en", value="{{other}} <b>")
    assert rendered == "[{{other}} <b>]"


def test_rn812_interpolation_with_missing_parameter_fails(tmp_path: Path) -> None:
    _write(tmp_path, "en", {"items": "{{count}} items in {{place}}"})
    with pytest.raises(TextParameterError, match="place"):
        JsonTextCatalog(tmp_path).text("items", "en", count=3)


def test_rn812_interpolation_with_missing_parameter_fails_in_the_real_catalog(
    catalog: TextCatalog,
) -> None:
    with pytest.raises(TextParameterError, match="last_week"):
        catalog.text("plan.hours_per_week", "en", hours=6, first_week=2)


def test_rn812_unknown_parameter_fails(tmp_path: Path) -> None:
    _write(tmp_path, "en", {"plain": "No placeholder"})
    with pytest.raises(TextParameterError, match="extra"):
        JsonTextCatalog(tmp_path).text("plain", "en", extra="x")


def test_rn812_unsupported_placeholder_fails(tmp_path: Path) -> None:
    """Only `{{name}}`: i18next formatters such as `{{count, number}}` are not supported."""
    _write(tmp_path, "en", {"formatted": "{{count, number}} items"})
    with pytest.raises(InvalidTextCatalog, match="formatted"):
        JsonTextCatalog(tmp_path).text("formatted", "en", count=3)


def test_rn812_missing_key_fails(tmp_path: Path) -> None:
    _write(tmp_path, "en", {"a": {"b": "Text"}})
    catalog = JsonTextCatalog(tmp_path)
    with pytest.raises(MissingText, match=r"'a\.c'"):
        catalog.text("a.c", "en")
    with pytest.raises(MissingText, match="'a'"):
        catalog.text("a", "en")


def test_rn812_value_that_is_not_text_fails(tmp_path: Path) -> None:
    _write(tmp_path, "en", {"count": 3, "list": ["a", "b"]})
    catalog = JsonTextCatalog(tmp_path)
    with pytest.raises(InvalidTextCatalog, match="count"):
        catalog.text("count", "en")
    with pytest.raises(InvalidTextCatalog, match="list"):
        catalog.text("list", "en")


def test_rn812_unknown_language_fails(tmp_path: Path) -> None:
    _write(tmp_path, "en", {"a": "Text"})
    with pytest.raises(ValueError, match="fr"):
        JsonTextCatalog(tmp_path).text("a", "fr")  # type: ignore[arg-type]


def test_rn812_missing_file_fails_with_its_name(tmp_path: Path) -> None:
    _write(tmp_path, "pt-BR", {"a": "Texto"})
    with pytest.raises(InvalidTextCatalog, match=r"en\.json"):
        JsonTextCatalog(tmp_path).text("a", "en")


@pytest.mark.parametrize(
    "content",
    ['{"a": "Text",}', '["a"]', '{"a": "Text", "a": "Other"}', '{"a.b": "Text"}'],
    ids=["invalid-json", "not-an-object", "duplicate-key", "dot-in-key"],
)
def test_rn812_malformed_file_fails_with_its_name(tmp_path: Path, content: str) -> None:
    _write(tmp_path, "en", content)
    with pytest.raises(InvalidTextCatalog, match=r"en\.json"):
        JsonTextCatalog(tmp_path).text("a", "en")
