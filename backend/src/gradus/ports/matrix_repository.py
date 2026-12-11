"""Port for the curated matrices (RN-403, RN-410 (partial: every version stays available))."""

from typing import Protocol

from gradus.domain.models import Matrix


class MatrixRepository(Protocol):
    """The curated matrices that passed the schema and the content rules (RN-403, RN-404).

    Every version stays available (Q-02-3 (A)): a goal records `matrix_id` and
    `matrix_version` (RN-410 (partial)), and changing a curated matrix does not change existing
    plans. An invalid matrix is never returned: it is as if it did not exist. Versions are
    `MAJOR.MINOR` and compare as numbers ("1.10" comes after "1.9").
    """

    def get(self, matrix_id: str, version: str) -> Matrix | None:
        """That version of the matrix, or None."""
        ...

    def latest(self, matrix_id: str) -> Matrix | None:
        """The highest valid version of the matrix, or None."""
        ...

    def list_matrices(self) -> tuple[Matrix, ...]:
        """The latest version of each matrix, ordered by ID."""
        ...
