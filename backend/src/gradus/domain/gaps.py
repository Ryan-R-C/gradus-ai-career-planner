"""Gaps, priority, order and strengths (RN-503 to RN-506).

Everything here is decided by code, from the accepted assessments, the matrix and the target
rung; no value comes from the LLM. The same inputs always give the same result, whatever the
order of the assessments.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import Final

from gradus.domain.models import (
    MIN_LEVEL,
    CompetencyAssessment,
    Gap,
    GapType,
    Importance,
    Matrix,
    Priority,
    Rung,
    priority_for_importance,
)

_PRIORITY_POSITION: Final = {Priority.HIGH: 0, Priority.MEDIUM: 1, Priority.LOW: 2}
_STRENGTH_IMPORTANCES: Final = frozenset({Importance.ESSENTIAL, Importance.IMPORTANT})


def _require_text(name: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty text: {value!r}")


@dataclass(frozen=True, kw_only=True)
class GapMap:
    """A goal's gaps, with the matrix, version and rung used in the computation.

    The gaps are in question order, with `order` from 1 to n, without holes, and one per
    competency. Keeping matrix and version makes it possible to show the map after the matrix
    changes.
    """

    matrix_id: str
    matrix_version: str
    rung_id: str
    gaps: tuple[Gap, ...]

    def __post_init__(self) -> None:
        _require_text("matrix_id", self.matrix_id)
        _require_text("matrix_version", self.matrix_version)
        _require_text("rung_id", self.rung_id)
        if isinstance(self.gaps, str) or not isinstance(self.gaps, Iterable):
            raise ValueError("gaps must be a collection of Gap")
        gaps = tuple(self.gaps)
        for gap in gaps:
            if not isinstance(gap, Gap):
                raise ValueError(f"gaps only accepts Gap: {type(gap).__name__}")
        _require_unique_competencies(gap.competency_id for gap in gaps)
        orders = [gap.order for gap in gaps]
        if orders != list(range(1, len(gaps) + 1)):
            raise ValueError(f"gap order must go from 1 to {len(gaps)}: {orders}")
        object.__setattr__(self, "gaps", gaps)


def _require_unique_competencies(ids: Iterable[str]) -> None:
    seen: set[str] = set()
    for competency_id in ids:
        if competency_id in seen:
            raise ValueError(f"repeated competency: {competency_id!r}")
        seen.add(competency_id)


def _require_matrix(matrix: object) -> Matrix:
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")
    return matrix


def _rung(matrix: Matrix, rung_id: str) -> Rung:
    rung = matrix.rung(rung_id)
    if rung is None:
        raise ValueError(f"rung {rung_id!r} does not exist in matrix {matrix.id}")
    for competency in matrix.competencies:
        if competency.id not in rung.expected_level:
            raise ValueError(
                f"rung {rung.id} has no expected level for {competency.id}; "
                "the matrix did not go through validation"
            )
    return rung


def _current_levels(matrix: Matrix, assessments: Iterable[CompetencyAssessment]) -> dict[str, int]:
    """Current level per competency; one without an assessment stays at level 0 (RN-301)."""
    if isinstance(assessments, str) or not isinstance(assessments, Iterable):
        raise ValueError("assessments must be a collection of CompetencyAssessment")
    current: dict[str, int] = {}
    for assessment in assessments:
        if not isinstance(assessment, CompetencyAssessment):
            raise ValueError(
                f"assessments only accepts CompetencyAssessment: {type(assessment).__name__}"
            )
        if matrix.competency(assessment.competency_id) is None:
            raise ValueError(
                f"assessment of {assessment.competency_id!r}, which is not a matrix competency"
            )
        if assessment.competency_id in current:
            raise ValueError(f"repeated assessment of {assessment.competency_id!r}")
        current[assessment.competency_id] = assessment.current_level
    return {c.id: current.get(c.id, MIN_LEVEL) for c in matrix.competencies}


def priority_rank(priority: Priority) -> int:
    """RN-505: position of a priority in the order, HIGH first (0), then MEDIUM, then LOW."""
    return _PRIORITY_POSITION[priority]


def _order_key(gap: Gap, position: dict[str, int]) -> tuple[int, int, int]:
    """RN-505: priority (HIGH first), larger distance, position of the competency in the matrix."""
    return (
        _PRIORITY_POSITION[gap.priority],
        -gap.distance,
        position[gap.competency_id],
    )


def sort_gaps(gaps: Iterable[Gap], matrix: Matrix) -> tuple[Gap, ...]:
    """RN-505: returns the gaps in question order, with `order` renumbered from 1 to n.

    Each gap's type, follow-ups and levels do not change.
    """
    matrix = _require_matrix(matrix)
    position = {competency.id: i for i, competency in enumerate(matrix.competencies)}
    if isinstance(gaps, str) or not isinstance(gaps, Iterable):
        raise ValueError("gaps must be a collection of Gap")
    gaps = tuple(gaps)
    for gap in gaps:
        if not isinstance(gap, Gap):
            raise ValueError(f"gaps only accepts Gap: {type(gap).__name__}")
        if gap.competency_id not in position:
            raise ValueError(f"gap for {gap.competency_id!r}, which is not a matrix competency")
    _require_unique_competencies(gap.competency_id for gap in gaps)
    ordered = sorted(gaps, key=lambda gap: _order_key(gap, position))
    return tuple(replace(gap, order=i) for i, gap in enumerate(ordered, start=1))


def compute_gaps(
    matrix: Matrix, rung_id: str, assessments: Iterable[CompetencyAssessment]
) -> GapMap:
    """RN-503, RN-504 and RN-505: gaps for the target rung, already with priority and order.

    Every competency whose expected level is higher than the current one is a gap (RN-503);
    `distance` is the difference. Priority comes from importance (RN-504), and order follows
    RN-505. Every new gap starts UNCLASSIFIED and without follow-ups.
    """
    matrix = _require_matrix(matrix)
    rung = _rung(matrix, rung_id)
    current = _current_levels(matrix, assessments)
    gaps: list[Gap] = []
    for competency in matrix.competencies:
        current_level = current[competency.id]
        expected = rung.expected_level[competency.id]
        if expected > current_level:
            gaps.append(
                Gap(
                    competency_id=competency.id,
                    current_level=current_level,
                    expected_level=expected,
                    distance=expected - current_level,
                    importance=competency.importance,
                    priority=priority_for_importance(competency.importance),
                    order=len(gaps) + 1,
                    kind=GapType.UNCLASSIFIED,
                    follow_ups=0,
                )
            )
    return GapMap(
        matrix_id=matrix.id,
        matrix_version=matrix.version,
        rung_id=rung.id,
        gaps=sort_gaps(gaps, matrix),
    )


def _require_map_of_matrix(gap_map: object, matrix: Matrix) -> GapMap:
    if not isinstance(gap_map, GapMap):
        raise ValueError(f"gap_map must be a GapMap: {type(gap_map).__name__}")
    if (gap_map.matrix_id, gap_map.matrix_version) != (matrix.id, matrix.version):
        raise ValueError(
            f"map computed with {gap_map.matrix_id} {gap_map.matrix_version}, "
            f"but the matrix received is {matrix.id} {matrix.version}"
        )
    return gap_map


def strengths(
    matrix: Matrix, gap_map: GapMap, assessments: Iterable[CompetencyAssessment]
) -> frozenset[str]:
    """RN-506: ESSENTIAL or IMPORTANT competencies with a current level at or above the expected.

    The rung is the map's, and the map must come from the same matrix and version. A competency
    that is in the gap map is not a strength: by the answer to Q-01-5 (issue #2), a gap that
    becomes INFORMATION remains a gap, with the accepted level, and does not count as a
    strength. Returns the set of IDs; display order is decided when the plan is assembled.
    """
    matrix = _require_matrix(matrix)
    gap_map = _require_map_of_matrix(gap_map, matrix)
    rung = _rung(matrix, gap_map.rung_id)
    current = _current_levels(matrix, assessments)
    in_map = {gap.competency_id for gap in gap_map.gaps}
    return frozenset(
        competency.id
        for competency in matrix.competencies
        if competency.importance in _STRENGTH_IMPORTANCES
        and competency.id not in in_map
        and current[competency.id] >= rung.expected_level[competency.id]
    )
