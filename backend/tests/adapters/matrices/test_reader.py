"""Matrix YAML reader: schema, entities and content (RN-404, RN-403, section 4; task 02.2).

The fixture `fixtures/FICTITIOUS_MATRIX/1.0.yaml` mirrors `factories.complete_curated_matrix()`
with version "1.0" (synthetic, RN-901; one file per version, Q-02-3 (A)). Each error case
dumps a changed copy of it to `tmp_path/<folder>/<version>.yaml`.
"""

import copy
import dataclasses
import datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from gradus.adapters.matrices.reader import (
    ErrorLayer,
    MatrixFileError,
    MatrixFileResult,
    read_matrix_file,
)
from gradus.config import Parameters
from gradus.domain.matrix import MatrixErrorCode
from gradus.domain.models import ReferenceSystem
from gradus.ports.references import MissingLocalCopy
from tests.domain import factories

FIXTURE = Path(__file__).parent / "fixtures" / "FICTITIOUS_MATRIX" / "1.0.yaml"
EXPECTED = dataclasses.replace(factories.complete_curated_matrix(), version="1.0")
PARAMETERS = Parameters()


class FictitiousReferences:
    """Plays the `References` port with the fictitious local copies of the domain tests."""

    def exists(self, system: ReferenceSystem, identifier: str) -> bool:
        return factories.fictitious_reference_exists(system, identifier)

    def esco_skill_exists(self, uri: str) -> bool:
        return factories.fictitious_esco_skill_exists(uri)


class MissingCopies(FictitiousReferences):
    def exists(self, system: ReferenceSystem, identifier: str) -> bool:
        raise MissingLocalCopy("run scripts/download_references.py")


def _read(path: Path, references: Any = None) -> MatrixFileResult:
    return read_matrix_file(
        path,
        references=references or FictitiousReferences(),
        min_competencies=PARAMETERS.min_matrix_competencies,
        max_competencies=PARAMETERS.max_matrix_competencies,
    )


def _document() -> dict[str, Any]:
    document = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    assert isinstance(document, dict)
    return copy.deepcopy(document)


def _write_text(
    tmp_path: Path, text: str, folder: str = "FICTITIOUS_MATRIX", version: str = "1.0"
) -> Path:
    path = tmp_path / folder / f"{version}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _write(
    tmp_path: Path, document: object, folder: str = "FICTITIOUS_MATRIX", version: str = "1.0"
) -> Path:
    text = yaml.safe_dump(document, sort_keys=False, allow_unicode=True)
    return _write_text(tmp_path, text, folder, version)


def _replace_in_fixture(tmp_path: Path, old: str, new: str) -> Path:
    text = FIXTURE.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    return _write_text(tmp_path, text.replace(old, new))


def _errors(result: MatrixFileResult) -> set[tuple[tuple[str, ...], str]]:
    return {(error.path, error.code) for error in result.errors}


def _competency(document: dict[str, Any], competency_id: str) -> dict[str, Any]:
    return next(c for c in document["competencies"] if c["id"] == competency_id)


# ---------------------------------------------------------------- valid file


def test_rn404_valid_yaml_becomes_the_domain_matrix() -> None:
    result = _read(FIXTURE)
    assert result.errors == ()
    assert result.matrix == EXPECTED


def test_rn404_optional_fields_take_their_section_4_default(tmp_path: Path) -> None:
    """`added_by_person` may be left out (false), and so may `esco_reference` (None)."""
    document = _document()
    for competency in document["competencies"]:
        del competency["added_by_person"]
    result = _read(_write(tmp_path, document))
    assert result.errors == ()
    assert result.matrix == EXPECTED

    del _competency(document, "COMP-FIC-B")["esco_reference"]
    result = _read(_write(tmp_path, document))
    assert result.errors == ()
    assert result.matrix is not None
    competency = result.matrix.competency("COMP-FIC-B")
    assert competency is not None
    assert competency.esco_reference is None


def test_rn404_curation_key_is_required_even_if_it_may_be_null(tmp_path: Path) -> None:
    document = _document()
    del document["curation"]
    assert _errors(_read(_write(tmp_path, document))) == {(("curation",), "missing")}


# ---------------------------------------------------------------- schema errors


def test_rn404_missing_required_field_is_a_schema_error(tmp_path: Path) -> None:
    document = _document()
    del document["version"]
    del _competency(document, "COMP-FIC-B")["importance"]
    result = _read(_write(tmp_path, document))
    assert result.matrix is None
    assert _errors(result) == {
        (("version",), "missing"),
        (("competencies", "COMP-FIC-B", "importance"), "missing"),
    }
    assert {error.layer for error in result.errors} == {ErrorLayer.SCHEMA}


def test_rn404_unknown_field_is_a_schema_error(tmp_path: Path) -> None:
    document = _document()
    document["alt_label"] = "x"
    _competency(document, "COMP-FIC-C")["notes"] = "x"
    result = _read(_write(tmp_path, document))
    assert result.matrix is None
    assert _errors(result) == {
        (("alt_label",), "extra_forbidden"),
        (("competencies", "COMP-FIC-C", "notes"), "extra_forbidden"),
    }


@pytest.mark.parametrize(
    "tag",
    [
        '!!python/object/apply:os.mkdir ["{marker}"]',  # runs with yaml.UnsafeLoader
        "!!python/tuple [a, b]",  # accepted by yaml.FullLoader
        "!!python/name:os.system",
    ],
    ids=["apply", "tuple", "name"],
)
def test_rn404_python_object_yaml_tag_is_refused(tmp_path: Path, tag: str) -> None:
    """The safe loader refuses Python tags before constructing anything."""
    marker = tmp_path / "executed"
    path = _replace_in_fixture(tmp_path, 'version: "1.0"', f"version: {tag.format(marker=marker)}")
    result = _read(path)
    assert result.matrix is None
    assert [(error.code, error.line) for error in result.errors] == [("invalid_yaml", 5)]
    assert not marker.exists()


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (
            lambda d: d["competencies"][1].update(id="COMP-FIC-A"),
            {(("competencies", "COMP-FIC-A"), "duplicate_id")},
        ),
        (
            lambda d: d["competencies"][1]["indicators"][2][0].update(id="IND-FIC-A-1"),
            {(("competencies", "COMP-FIC-B", "indicators", "2", "IND-FIC-A-1"), "duplicate_id")},
        ),
        (
            lambda d: d["rungs"][1].update(id="RUNG-FIC-1"),
            {(("rungs", "RUNG-FIC-1"), "duplicate_id")},
        ),
        (
            lambda d: d["proof_types"].append(copy.deepcopy(d["proof_types"][0])),
            {(("proof_types", "PROOF-FIC-1"), "duplicate_id")},
        ),
        (
            lambda d: d["formal_requirements"].append(copy.deepcopy(d["formal_requirements"][0])),
            {(("formal_requirements", "REQ-FIC-1"), "duplicate_id")},
        ),
    ],
    ids=["competency", "indicator-across-competencies", "rung", "proof-type", "requirement"],
)
def test_rn404_duplicate_ids_become_errors_and_not_exceptions(
    tmp_path: Path, change: Any, expected: set[tuple[tuple[str, ...], str]]
) -> None:
    document = _document()
    change(document)
    result = _read(_write(tmp_path, document))
    assert result.matrix is None
    assert expected <= _errors(result)


def test_rn404_id_different_from_the_folder_name_is_an_error(tmp_path: Path) -> None:
    """Q-02-3 (A): the matrix lives in `<ID>/<version>.yaml`."""
    result = _read(_write(tmp_path, _document(), folder="OTHER_MATRIX"))
    assert result.matrix is None
    assert _errors(result) == {(("id",), "id_differs_from_folder_name")}


def test_rn404_version_different_from_the_file_name_is_an_error(tmp_path: Path) -> None:
    result = _read(_write(tmp_path, _document(), version="1.1"))
    assert result.matrix is None
    assert _errors(result) == {(("version",), "version_differs_from_file_name")}


@pytest.mark.parametrize(
    "version",
    ["1", "1.0.0", "v1.0", "1.a", "0.0.0-fictitious", "01.0", "1.00", "\u0661.\u0660", "１.１０"],
)
def test_rn404_version_must_be_major_minor(tmp_path: Path, version: str) -> None:
    """The version is also the file name, so it has one format and one spelling per number
    (stage 2 decision): "1.00" or Arabic-Indic digits would compare equal to "1.0"."""
    document = _document()
    document["version"] = version
    result = _read(_write(tmp_path, document, version=version))
    assert _errors(result) == {(("version",), "invalid_version_format")}


def test_rn404_error_points_to_file_and_field_path(tmp_path: Path) -> None:
    document = _document()
    _competency(document, "COMP-FIC-C")["name"]["en"] = "   "
    result = _read(_write(tmp_path, document))
    assert result.errors == (
        MatrixFileError(
            file="FICTITIOUS_MATRIX/1.0.yaml",
            path=("competencies", "COMP-FIC-C", "name", "en"),
            code="blank_text",
            layer=ErrorLayer.SCHEMA,
            line=None,
        ),
    )


def _set_reviewed_on_to_a_datetime(document: dict[str, Any]) -> None:
    document["curation"]["reviewed_on"] = datetime.datetime(2026, 1, 1, 10, 0, tzinfo=datetime.UTC)


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda d: d["role"].pop("pt"), (("role", "pt"), "missing")),
        (lambda d: d["role"].update(en=""), (("role", "en"), "blank_text")),
        (
            lambda d: d["formal_requirements"][0].update(official_source="ftp://example.invalid"),
            (("formal_requirements", "REQ-FIC-1", "official_source"), "invalid_url"),
        ),
        (
            lambda d: d["curation"]["sources"].append("https://example.invalid/with space"),
            (("curation", "sources", "1"), "invalid_url"),
        ),
        (lambda d: d.update(version=""), (("version",), "blank_text")),
        (lambda d: d.update(version=1.0), (("version",), "string_type")),
        (
            lambda d: d["rungs"][0]["expected_level"].update({"COMP-FIC-Z": 2}),
            (("rungs", "RUNG-FIC-1", "expected_level", "COMP-FIC-Z"), "unknown_competency"),
        ),
        (
            lambda d: d["rungs"][1].update(order=1),
            (("rungs", "RUNG-FIC-2", "order"), "repeated_order"),
        ),
        (
            lambda d: d["rungs"][0].update(order=0),
            (("rungs", "RUNG-FIC-1", "order"), "greater_than_equal"),
        ),
        (
            lambda d: d["rungs"][0]["expected_level"].update({"COMP-FIC-A": 0}),
            (("rungs", "RUNG-FIC-1", "expected_level", "COMP-FIC-A"), "greater_than_equal"),
        ),
        (
            lambda d: d["competencies"][0]["indicators"].update({5: []}),
            (("competencies", "COMP-FIC-A", "indicators", "5", "[key]"), "less_than_equal"),
        ),
        (
            lambda d: d["competencies"][0]["indicators"][1][0].update(id="GEN_1"),
            (
                ("competencies", "COMP-FIC-A", "indicators", "1", "GEN_1", "id"),
                "reserved_indicator_id",
            ),
        ),
        (
            lambda d: d.update(source="OFFICIAL"),
            (("source",), "enum"),
        ),
        (
            lambda d: d["curation"].update(reviewed_on="2026-01-01"),
            (("curation", "reviewed_on"), "date_type"),
        ),
        (
            _set_reviewed_on_to_a_datetime,
            (("curation", "reviewed_on"), "date_type"),
        ),
    ],
    ids=[
        "text-without-pt",
        "blank-en",
        "url-not-http",
        "url-with-space",
        "empty-version",
        "version-as-number",
        "rung-with-unknown-competency",
        "repeated-rung-order",
        "rung-order-0",
        "expected-level-0",
        "indicator-level-5",
        "reserved-generic-indicator-id",
        "unknown-source",
        "date-as-text",
        "datetime",
    ],
)
def test_rn404_what_the_entity_refuses_is_a_schema_error_first(
    tmp_path: Path, change: Any, expected: tuple[tuple[str, ...], str]
) -> None:
    """What the entity refuses when built (since 02.1) becomes a readable schema error first."""
    document = _document()
    change(document)
    result = _read(_write(tmp_path, document))
    assert result.matrix is None
    assert _errors(result) == {expected}
    assert result.errors[0].layer is ErrorLayer.SCHEMA


def test_rn404_schema_errors_come_in_one_pass_and_content_errors_in_the_next(
    tmp_path: Path,
) -> None:
    """Every schema error of a file comes in one pass; once the schema passes, every content
    error comes in one pass (content needs the built matrix)."""
    document = _document()
    document["id"] = "OTHER_MATRIX"
    del document["version"]
    document["alt_label"] = "x"
    document["rungs"][1].update(id="RUNG-FIC-1")
    _competency(document, "COMP-FIC-D")["name"]["pt"] = ""
    result = _read(_write(tmp_path, document))
    assert _errors(result) == {
        (("id",), "id_differs_from_folder_name"),
        (("version",), "missing"),
        (("alt_label",), "extra_forbidden"),
        (("rungs", "RUNG-FIC-1"), "duplicate_id"),
        (("competencies", "COMP-FIC-D", "name", "pt"), "blank_text"),
    }

    document = _document()
    del _competency(document, "COMP-FIC-A")["indicators"][3]
    _competency(document, "COMP-FIC-B")["esco_reference"] = "esco-fictitious:skill-Z"
    document["curation"]["sources"] = []
    result = _read(_write(tmp_path, document))
    assert result.matrix is None
    assert _errors(result) == {
        (("competencies", "COMP-FIC-A", "indicators", "3"), MatrixErrorCode.MISSING_INDICATOR),
        (("competencies", "COMP-FIC-B", "esco_reference"), MatrixErrorCode.NONEXISTENT_CODE),
        (("curation", "sources"), MatrixErrorCode.CURATION_WITHOUT_SOURCES),
    }
    assert {error.layer for error in result.errors} == {ErrorLayer.CONTENT}


def test_section4_curated_does_not_accept_added_by_person(tmp_path: Path) -> None:
    """Section 4: `added_by_person` only in DRAFT."""
    document = _document()
    _competency(document, "COMP-FIC-A")["added_by_person"] = True
    result = _read(_write(tmp_path, document))
    assert _errors(result) == {
        (("competencies", "COMP-FIC-A", "added_by_person"), "added_by_person_in_curated")
    }

    document["source"] = "DRAFT"
    document["curation"] = None
    document["formal_requirements"] = []
    result = _read(_write(tmp_path, document))
    assert "added_by_person_in_curated" not in {error.code for error in result.errors}


# ---------------------------------------------------------------- file errors


def test_rn404_free_text_key_never_reaches_the_error_path(tmp_path: Path) -> None:
    """RN-804: a key that does not look like a key or an ID becomes `<key>`."""
    document = _document()
    _competency(document, "COMP-FIC-B")["nome livre com espaços"] = "x"
    assert _errors(_read(_write(tmp_path, document))) == {
        (("competencies", "COMP-FIC-B", "<key>"), "extra_forbidden")
    }


@pytest.mark.parametrize("bad_id", [{"pt": "COMP-FIC-B"}, ["COMP-FIC-B"]], ids=["map", "list"])
def test_rn404_id_that_is_not_text_is_an_error_not_an_exception(
    tmp_path: Path, bad_id: object
) -> None:
    """An indentation slip can turn an `id` into a mapping; the path must still be built."""
    document = _document()
    document["competencies"][1]["id"] = bad_id
    del document["competencies"][2]["importance"]
    errors = _errors(_read(_write(tmp_path, document)))
    assert (("competencies", "1", "id"), "string_type") in errors
    assert (("competencies", "COMP-FIC-C", "importance"), "missing") in errors


def test_rn404_boolean_key_shows_as_a_key_in_the_path(tmp_path: Path) -> None:
    path = _replace_in_fixture(
        tmp_path, "  expected_level:\n    COMP-FIC-A: 1\n", "  expected_level:\n    yes: 1\n"
    )
    errors = _errors(_read(path))
    assert (("rungs", "RUNG-FIC-1", "expected_level", "<key>", "[key]"), "string_type") in errors


def test_rn404_repeated_id_gets_its_position_in_the_path(tmp_path: Path) -> None:
    document = _document()
    document["competencies"][1].update(id="COMP-FIC-A")
    del document["competencies"][1]["importance"]
    assert _errors(_read(_write(tmp_path, document))) == {
        (("competencies", "COMP-FIC-A"), "duplicate_id"),
        (("competencies", "COMP-FIC-A[1]", "importance"), "missing"),
        # COMP-FIC-B no longer exists, but the rungs still name it.
        (("rungs", "RUNG-FIC-1", "expected_level", "COMP-FIC-B"), "unknown_competency"),
        (("rungs", "RUNG-FIC-2", "expected_level", "COMP-FIC-B"), "unknown_competency"),
    }


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('version: "1.0"', "version: !!binary MS4w", (("version",), "string_type")),
        ("source: CURATED", "source: !!binary Q1VSQVRFRA==", (("source",), "string_type")),
        (
            "  sources:\n  - https://example.invalid/fictitious-source",
            "  sources: !!set {https://example.invalid/fictitious-source: null}",
            (("curation", "sources"), "list_type"),
        ),
    ],
    ids=["version-as-bytes", "enum-as-bytes", "list-as-set"],
)
def test_rn404_types_are_strict_beyond_scalars(
    tmp_path: Path, old: str, new: str, expected: tuple[tuple[str, ...], str]
) -> None:
    """A `!!set` would change order between runs; bytes are not text."""
    assert _errors(_read(_replace_in_fixture(tmp_path, old, new))) == {expected}


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("reviewed_on: 2026-01-01", "reviewed_on: 2026-02-30"),  # PyYAML raises ValueError
        ("area: TECHNOLOGY", "area: !!int abc"),
        ("area: TECHNOLOGY", "area: !!bool maybe"),
        ("area: TECHNOLOGY", "area: !!timestamp abc"),
        ("area: TECHNOLOGY", "area: !!map ab"),
        ("area: TECHNOLOGY", "area: !!map [a, b]"),
    ],
    ids=["impossible-date", "int", "bool", "timestamp", "map-of-scalar", "map-of-sequence"],
)
def test_rn404_yaml_that_cannot_be_built_is_an_error_not_an_exception(
    tmp_path: Path, old: str, new: str
) -> None:
    result = _read(_replace_in_fixture(tmp_path, old, new))
    assert [error.code for error in result.errors] == ["invalid_yaml"]


def test_rn404_deep_nesting_is_an_error_not_an_exception(tmp_path: Path) -> None:
    result = _read(_write_text(tmp_path, "id: " + "[" * 5000 + "]" * 5000 + "\n"))
    assert [error.code for error in result.errors] == ["invalid_yaml"]


def test_rn404_merge_key_is_refused(tmp_path: Path) -> None:
    """`<<` would overwrite keys without a word, like a repeated key."""
    path = _replace_in_fixture(tmp_path, "role:\n", "role:\n  <<: {pt: x}\n")
    assert [(e.code, e.line) for e in _read(path).errors] == [("merge_key", 8)]


def test_rn404_yaml_syntax_error_comes_with_its_line(tmp_path: Path) -> None:
    result = _read(_write_text(tmp_path, "id: FICTITIOUS_MATRIX\nrole: [unclosed\nversion: x\n"))
    assert [(error.code, error.path) for error in result.errors] == [("invalid_yaml", ())]
    assert isinstance(result.errors[0].line, int)


def test_rn404_duplicate_yaml_key_is_an_error_not_a_silent_overwrite(tmp_path: Path) -> None:
    """PyYAML keeps the last of two equal keys; the reader refuses them instead."""
    path = _replace_in_fixture(tmp_path, 'version: "1.0"', 'version: "1.0"\nversion: "9.9"')
    assert [(error.code, error.line) for error in _read(path).errors] == [("duplicate_key", 6)]


@pytest.mark.parametrize("text", ["- a\n- b\n", "", "just text\n"], ids=["list", "empty", "scalar"])
def test_rn404_file_that_is_not_a_mapping_is_an_error(tmp_path: Path, text: str) -> None:
    result = _read(_write_text(tmp_path, text))
    assert [error.code for error in result.errors] == ["not_a_mapping"]


def test_rn404_file_that_is_not_utf8_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "FICTITIOUS_MATRIX" / "1.0.yaml"
    path.parent.mkdir()
    path.write_bytes("id: MATRIZ_FICTÍCIA\n".encode("latin-1"))
    result = _read(path)
    assert [error.code for error in result.errors] == ["not_utf8"]


def test_rn404_errors_carry_codes_and_paths_but_no_text_from_the_file(tmp_path: Path) -> None:
    """RN-804: an error may be logged, so it never copies a value from the file."""
    document = _document()
    document["role"]["en"] = "   "
    document["formal_requirements"][0]["official_source"] = "ftp://example.invalid/secret"
    result = _read(_write(tmp_path, document))
    for error in result.errors:
        assert "secret" not in repr(error)
        assert set(vars(error)) == {"file", "path", "code", "layer", "line"}


def test_rn404_missing_local_copy_is_not_a_matrix_error(tmp_path: Path) -> None:
    """Without `dados/referencias/` the codes cannot be checked: the reader stops loudly."""
    with pytest.raises(MissingLocalCopy):
        _read(FIXTURE, references=MissingCopies())
