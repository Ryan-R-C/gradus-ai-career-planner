"""YAML matrix repository (RN-403, RN-404, RN-410; task 02.2).

One folder per matrix and one file per version, never deleted (Q-02-3 (A)): only valid curated
matrices are loaded, and every version stays available.
"""

import copy
import logging
import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml

from gradus.adapters.matrices.yaml_repository import YamlMatrixRepository
from gradus.config import Parameters
from gradus.domain.models import BilingualText
from gradus.ports.matrix_repository import MatrixRepository
from tests.adapters.matrices.test_reader import EXPECTED, FIXTURE, FictitiousReferences

PARAMETERS = Parameters()


def _repository(directory: Path) -> YamlMatrixRepository:
    return YamlMatrixRepository(
        directory,
        references=FictitiousReferences(),
        min_competencies=PARAMETERS.min_matrix_competencies,
        max_competencies=PARAMETERS.max_matrix_competencies,
    )


def _document() -> dict[str, Any]:
    return copy.deepcopy(yaml.safe_load(FIXTURE.read_text(encoding="utf-8")))


def _save(directory: Path, document: dict[str, Any], folder: str, version: str) -> None:
    path = directory / folder / f"{version}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")


def _version(version: str) -> dict[str, Any]:
    document = _document()
    document["version"] = version
    document["role"]["en"] = f"Fictitious role {version} (en)"
    return document


def test_rn404_invalid_curated_matrix_is_not_loaded_by_the_repository(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _save(tmp_path, _document(), "FICTITIOUS_MATRIX", "1.0")
    invalid = _document()
    invalid["id"] = "OTHER_MATRIX"
    del invalid["role"]
    _save(tmp_path, invalid, "OTHER_MATRIX", "1.0")
    (tmp_path / "BROKEN_MATRIX").mkdir()
    (tmp_path / "BROKEN_MATRIX" / "1.0.yaml").write_text("version: 2026-02-30\n", encoding="utf-8")
    shapeless = _document()
    shapeless["id"] = "SHAPELESS_MATRIX"
    shapeless["competencies"][0]["id"] = {"pt": "COMP-FIC-A"}  # an indentation slip
    _save(tmp_path, shapeless, "SHAPELESS_MATRIX", "1.0")
    with caplog.at_level(logging.WARNING):
        repository = _repository(tmp_path)
    assert repository.get("FICTITIOUS_MATRIX", "1.0") == EXPECTED
    assert repository.get("OTHER_MATRIX", "1.0") is None
    assert repository.latest("OTHER_MATRIX") is None
    assert repository.list_matrices() == (EXPECTED,)
    assert {(error.file, error.code) for error in repository.errors} >= {
        ("OTHER_MATRIX/1.0.yaml", "missing"),
        ("BROKEN_MATRIX/1.0.yaml", "invalid_yaml"),
        ("SHAPELESS_MATRIX/1.0.yaml", "string_type"),
    }
    # RN-804: the log has only the matrix folder, the file name and the error codes.
    assert [record.getMessage() for record in caplog.records] == [
        "matrix file BROKEN_MATRIX/1.0.yaml not loaded: invalid_yaml",
        "matrix file OTHER_MATRIX/1.0.yaml not loaded: missing",
        "matrix file SHAPELESS_MATRIX/1.0.yaml not loaded: string_type,unknown_competency",
    ]


def test_rn410_every_version_stays_available_and_the_latest_compares_as_numbers(
    tmp_path: Path,
) -> None:
    """Q-02-3 (A): a goal records `matrix_version`, so old versions are still served."""
    for version in ("1.0", "1.2", "1.10", "1.9"):
        _save(tmp_path, _version(version), "FICTITIOUS_MATRIX", version)
    repository = _repository(tmp_path)
    old = repository.get("FICTITIOUS_MATRIX", "1.0")
    assert old is not None
    assert old.role == BilingualText(pt="Fictitious role (pt)", en="Fictitious role 1.0 (en)")
    latest = repository.latest("FICTITIOUS_MATRIX")
    assert latest is not None
    assert latest.version == "1.10"
    assert repository.list_matrices() == (latest,)
    assert repository.get("FICTITIOUS_MATRIX", "2.0") is None
    assert repository.latest("NONEXISTENT") is None


def test_rn410_an_invalid_new_version_does_not_hide_the_valid_ones(tmp_path: Path) -> None:
    _save(tmp_path, _document(), "FICTITIOUS_MATRIX", "1.0")
    broken = _version("1.1")
    del broken["rungs"]
    _save(tmp_path, broken, "FICTITIOUS_MATRIX", "1.1")
    repository = _repository(tmp_path)
    assert repository.latest("FICTITIOUS_MATRIX") == EXPECTED
    assert [(error.file, error.code) for error in repository.errors] == [
        ("FICTITIOUS_MATRIX/1.1.yaml", "missing")
    ]


def test_rn403_repository_reads_only_the_version_files_of_each_matrix_folder(
    tmp_path: Path,
) -> None:
    """Curation material (Q-02-4 (B)), hidden files, other extensions and links are not read;
    a `.yaml` directly in the folder is misplaced."""
    (tmp_path / "curadoria").mkdir()
    shutil.copy(FIXTURE, tmp_path / "curadoria" / "FICTITIOUS_MATRIX.yaml")
    (tmp_path / ".hidden").mkdir()
    shutil.copy(FIXTURE, tmp_path / ".hidden" / "1.0.yaml")
    (tmp_path / "FICTITIOUS_MATRIX").mkdir()
    shutil.copy(FIXTURE, tmp_path / "FICTITIOUS_MATRIX" / "1.0.yml")
    shutil.copy(FIXTURE, tmp_path / "FICTITIOUS_MATRIX" / ".1.0.yaml")
    (tmp_path / "FICTITIOUS_MATRIX" / "notes.md").write_text("not a matrix", encoding="utf-8")
    (tmp_path / "LINKED_MATRIX").symlink_to(FIXTURE.parent)
    (tmp_path / "README.md").write_text("not a matrix", encoding="utf-8")
    shutil.copy(FIXTURE, tmp_path / "FICTITIOUS_MATRIX.yaml")
    repository = _repository(tmp_path)
    assert repository.list_matrices() == ()
    assert [(error.file, error.code) for error in repository.errors] == [
        ("FICTITIOUS_MATRIX.yaml", "misplaced_file")
    ]


def test_repository_refuses_a_draft_matrix_in_the_curated_folder(tmp_path: Path) -> None:
    """Adapter decision backed by RN-407: a draft lives in the person's account, and promoting
    it means a curated file."""
    document = _document()
    document["source"] = "DRAFT"
    document["curation"] = None
    document["formal_requirements"] = []
    _save(tmp_path, document, "FICTITIOUS_MATRIX", "1.0")
    repository = _repository(tmp_path)
    assert repository.latest("FICTITIOUS_MATRIX") is None
    assert [(error.path, error.code) for error in repository.errors] == [
        (("source",), "not_curated")
    ]


def test_repository_with_an_empty_folder_is_empty(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    assert repository.list_matrices() == ()
    assert repository.latest("FICTITIOUS_MATRIX") is None


def test_repository_with_a_missing_folder_is_a_configuration_error(tmp_path: Path) -> None:
    with pytest.raises(NotADirectoryError) as raised:
        _repository(tmp_path / "missing")
    assert str(tmp_path) not in str(raised.value)  # no absolute path (user names)


def test_repository_follows_the_port(tmp_path: Path) -> None:
    _save(tmp_path, _document(), "FICTITIOUS_MATRIX", "1.0")
    repository: MatrixRepository = _repository(tmp_path)
    assert repository.get("FICTITIOUS_MATRIX", "1.0") == repository.latest("FICTITIOUS_MATRIX")
    assert repository.list_matrices() == (EXPECTED,)
