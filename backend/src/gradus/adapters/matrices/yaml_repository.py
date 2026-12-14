"""`MatrixRepository` over the YAML files of `dados/matrizes/`.

RN-403, RN-404 and RN-410 (partial: every version stays available).
"""

import logging
from pathlib import Path

from gradus.adapters.matrices.reader import (
    ErrorLayer,
    MatrixFileError,
    read_matrix_file,
)
from gradus.domain.models import Matrix, MatrixSource
from gradus.ports.references import References

logger = logging.getLogger(__name__)

CURATION_FOLDER = "curadoria"
"""Curation material (Q-02-4 (B)), next to the matrices; the application never reads it."""


def _version_key(version: str) -> tuple[int, int]:
    major, minor = version.split(".")
    return int(major), int(minor)


def _visible(path: Path) -> bool:
    return not path.name.startswith(".") and not path.is_symlink()


class YamlMatrixRepository:
    """Reads `<directory>/<ID>/<version>.yaml` once, at construction (Q-02-3 (A)), and keeps
    only the valid curated matrices.

    Read: the `.yaml` files of each first-level folder, except `curadoria/` (Q-02-4 (B)).
    Hidden files and folders, symbolic links and other extensions are ignored. A `.yaml` file
    directly in `<directory>` is misplaced (`misplaced_file`) and a DRAFT matrix is refused
    (`not_curated`): drafts are generated (stage 11), never kept here.

    Each file that is not loaded logs one warning with the matrix folder, the file name and the
    error codes, and nothing else (RN-804); `errors` keeps the details for the validation
    command. A missing directory is a configuration error (`NotADirectoryError`).
    """

    def __init__(
        self,
        directory: Path,
        *,
        references: References,
        min_competencies: int,
        max_competencies: int,
    ) -> None:
        if not directory.is_dir():
            raise NotADirectoryError(f"matrix directory not found: {directory.name}")
        versions: dict[str, dict[str, Matrix]] = {}
        errors: list[MatrixFileError] = []

        def refuse(file_errors: list[MatrixFileError], label: str) -> None:
            codes = ",".join(sorted({error.code for error in file_errors}))
            logger.warning("matrix file %s not loaded: %s", label, codes)
            errors.extend(file_errors)

        for entry in sorted(directory.iterdir()):
            if not _visible(entry):
                continue
            if entry.is_file() and entry.suffix == ".yaml":
                misplaced = MatrixFileError(
                    file=entry.name, path=(), code="misplaced_file", layer=ErrorLayer.SCHEMA
                )
                refuse([misplaced], entry.name)
                continue
            if not entry.is_dir() or entry.name == CURATION_FOLDER:
                continue
            for path in sorted(entry.glob("*.yaml")):
                if not _visible(path) or not path.is_file():
                    continue
                result = read_matrix_file(
                    path,
                    references=references,
                    min_competencies=min_competencies,
                    max_competencies=max_competencies,
                )
                file_errors = list(result.errors)
                matrix = result.matrix
                if matrix is not None and matrix.source is not MatrixSource.CURATED:
                    file_errors.append(
                        MatrixFileError(
                            file=f"{entry.name}/{path.name}",
                            path=("source",),
                            code="not_curated",
                            layer=ErrorLayer.SCHEMA,
                        )
                    )
                if file_errors:
                    refuse(file_errors, f"{entry.name}/{path.name}")
                elif matrix is not None:
                    versions.setdefault(matrix.id, {})[matrix.version] = matrix
        self._versions = {
            matrix_id: dict(sorted(by_version.items(), key=lambda item: _version_key(item[0])))
            for matrix_id, by_version in sorted(versions.items())
        }
        self.errors: tuple[MatrixFileError, ...] = tuple(errors)

    def get(self, matrix_id: str, version: str) -> Matrix | None:
        return self._versions.get(matrix_id, {}).get(version)

    def latest(self, matrix_id: str) -> Matrix | None:
        by_version = self._versions.get(matrix_id)
        return None if not by_version else list(by_version.values())[-1]

    def list_matrices(self) -> tuple[Matrix, ...]:
        return tuple(list(by_version.values())[-1] for by_version in self._versions.values())
