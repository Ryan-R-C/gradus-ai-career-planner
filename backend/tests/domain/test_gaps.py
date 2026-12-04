"""Gaps, priority, order and strengths (RN-502 to RN-506, RN-410; task 01.13).

Fictitious curated matrix from the factory: COMP-FIC-A to COMP-FIC-H, with importance
ESSENTIAL, IMPORTANT and DESIRABLE in a cycle (A, D, G essential; B, E, H important; C, F
desirable). At rung RUNG-FIC-2, the expected level is 2 for A, C, E, G and 3 for B, D, F, H.
"""

import dataclasses

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.domain.gaps import GapMap, compute_gaps, sort_gaps, strengths
from gradus.domain.models import (
    CompetencyAssessment,
    Gap,
    GapType,
    Importance,
    Matrix,
    Priority,
    Rung,
)
from tests.domain import factories

MATRIX = factories.complete_curated_matrix()
RUNG = "RUNG-FIC-2"
LETTERS = "ABCDEFGH"


def _assessment(letter: str, level: int) -> CompetencyAssessment:
    """Fictitious assessment; level ≥ 1 carries evidence and the matrix indicator of that level."""
    return CompetencyAssessment(
        competency_id=f"COMP-FIC-{letter}",
        current_level=level,
        evidence_ids=(f"ev-fictitious-{letter}",) if level else (),
        indicator_id=f"IND-FIC-{letter}-{level}" if level else None,
    )


def _all(**levels: int) -> list[CompetencyAssessment]:
    """One assessment per competency; those not in `levels` stay at level 4."""
    return [_assessment(letter, levels.get(letter, 4)) for letter in LETTERS]


def _strong(assessments: list[CompetencyAssessment], rung: str = RUNG) -> frozenset[str]:
    """Strengths with the map computed from the same assessments."""
    return strengths(MATRIX, compute_gaps(MATRIX, rung, assessments), assessments)


def _empty_map(matrix: Matrix = MATRIX, rung: str = RUNG) -> GapMap:
    return GapMap(matrix_id=matrix.id, matrix_version=matrix.version, rung_id=rung, gaps=())


def _by_id(gap_map: GapMap) -> dict[str, Gap]:
    return {gap.competency_id: gap for gap in gap_map.gaps}


# ---------------------------------------------------------------- RN-503


def test_rn503_is_a_gap_when_expected_is_higher_than_current() -> None:
    gap_map = compute_gaps(MATRIX, RUNG, _all(A=1, B=1))
    gaps = _by_id(gap_map)
    assert set(gaps) == {"COMP-FIC-A", "COMP-FIC-B"}
    assert (gaps["COMP-FIC-A"].current_level, gaps["COMP-FIC-A"].expected_level) == (1, 2)
    assert gaps["COMP-FIC-A"].distance == 1
    assert gaps["COMP-FIC-B"].distance == 2


@pytest.mark.parametrize("level", [2, 3, 4])
def test_rn503_current_at_or_above_expected_is_not_a_gap(level: int) -> None:
    """COMP-FIC-A expects 2 at RUNG-FIC-2."""
    assert compute_gaps(MATRIX, RUNG, _all(A=level)).gaps == ()


def test_rn503_competency_without_assessment_counts_as_level_0() -> None:
    without_b = [a for a in _all() if a.competency_id != "COMP-FIC-B"]
    (gap,) = compute_gaps(MATRIX, RUNG, without_b).gaps
    assert (gap.competency_id, gap.current_level, gap.distance) == ("COMP-FIC-B", 0, 3)
    every = compute_gaps(MATRIX, RUNG, [])
    assert len(every.gaps) == 8


def test_rn503_assessment_of_a_competency_outside_the_matrix_is_refused() -> None:
    stray = dataclasses.replace(_assessment("A", 1), competency_id="COMP-NONEXISTENT")
    with pytest.raises(ValueError, match="COMP-NONEXISTENT"):
        compute_gaps(MATRIX, RUNG, [*_all(), stray])
    with pytest.raises(ValueError, match="COMP-NONEXISTENT"):
        strengths(MATRIX, _empty_map(), [*_all(), stray])


@pytest.mark.parametrize("repeated_level", [1, 4], ids=["different-level", "identical"])
def test_rn503_repeated_assessment_of_the_same_competency_is_refused(repeated_level: int) -> None:
    """Two assessments of the same competency would make the current level ambiguous."""
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        compute_gaps(MATRIX, RUNG, [*_all(), _assessment("A", repeated_level)])
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        strengths(MATRIX, _empty_map(), [*_all(), _assessment("A", repeated_level)])


def test_rn503_nonexistent_or_incomplete_rung_is_refused() -> None:
    with pytest.raises(ValueError, match="RUNG-NONEXISTENT"):
        compute_gaps(MATRIX, "RUNG-NONEXISTENT", _all())
    with pytest.raises(ValueError, match="RUNG-NONEXISTENT"):
        strengths(MATRIX, _empty_map(rung="RUNG-NONEXISTENT"), _all())
    rung = MATRIX.rungs[1]
    incomplete = dataclasses.replace(
        rung, expected_level={c: n for c, n in rung.expected_level.items() if c != "COMP-FIC-E"}
    )
    matrix = dataclasses.replace(MATRIX, rungs=(MATRIX.rungs[0], incomplete))
    with pytest.raises(ValueError, match="COMP-FIC-E"):
        compute_gaps(matrix, RUNG, _all())
    with pytest.raises(ValueError, match="COMP-FIC-E"):
        strengths(matrix, _empty_map(matrix), _all())


def test_rn503_new_gap_starts_unclassified_and_without_follow_ups() -> None:
    for gap in compute_gaps(MATRIX, RUNG, []).gaps:
        assert gap.kind is GapType.UNCLASSIFIED
        assert gap.follow_ups == 0


# ---------------------------------------------------------------- RN-504 and RN-505


def test_rn504_gap_priority_from_importance() -> None:
    gaps = _by_id(compute_gaps(MATRIX, RUNG, []))
    expected = {
        "COMP-FIC-A": (Importance.ESSENTIAL, Priority.HIGH),
        "COMP-FIC-B": (Importance.IMPORTANT, Priority.MEDIUM),
        "COMP-FIC-C": (Importance.DESIRABLE, Priority.LOW),
    }
    for competency_id, (importance, priority) in expected.items():
        gap = gaps[competency_id]
        assert (gap.importance, gap.priority) == (importance, priority)


def test_rn505_order_by_priority_distance_and_position_in_the_matrix() -> None:
    """Ties at each criterion:

    - HIGH: A (dist. 2), D (dist. 3), G (dist. 2): D first by distance; A before G by position
      in the matrix;
    - MEDIUM: B (dist. 1), E (dist. 1), H (dist. 3): H by distance; B before E by position;
    - LOW: C (dist. 1), F (dist. 3): F by distance.
    A LOW of distance 3 comes after a HIGH of distance 2: priority first.
    """
    assessments = _all(A=0, B=2, C=1, D=0, E=1, F=0, G=0, H=0)
    gap_map = compute_gaps(MATRIX, RUNG, assessments)
    order = [gap.competency_id[-1] for gap in gap_map.gaps]
    assert order == ["D", "A", "G", "H", "B", "E", "F", "C"]
    assert [gap.order for gap in gap_map.gaps] == list(range(1, 9))


def test_rn505_order_follows_the_position_in_the_matrix_not_the_id() -> None:
    """In the reversed matrix, G comes before A in a tie of priority and distance."""
    reversed_matrix = dataclasses.replace(MATRIX, competencies=tuple(reversed(MATRIX.competencies)))
    gap_map = compute_gaps(reversed_matrix, RUNG, _all(A=0, G=0))
    assert [gap.competency_id for gap in gap_map.gaps] == ["COMP-FIC-G", "COMP-FIC-A"]


def test_rn505_order_starts_at_1_and_has_no_holes() -> None:
    for assessments in (_all(B=0), _all(B=0, F=1, H=2), []):
        gap_map = compute_gaps(MATRIX, RUNG, assessments)
        assert [gap.order for gap in gap_map.gaps] == list(range(1, len(gap_map.gaps) + 1))


def test_rn505_sort_gaps_reorders_and_renumbers() -> None:
    gap_map = compute_gaps(MATRIX, RUNG, _all(A=0, B=2, C=1))
    shuffled = tuple(
        dataclasses.replace(gap, order=9 - i) for i, gap in enumerate(reversed(gap_map.gaps))
    )
    assert sort_gaps(shuffled, MATRIX) == gap_map.gaps


def test_rn505_sort_gaps_keeps_each_gap_type_and_follow_ups() -> None:
    gap_map = compute_gaps(MATRIX, RUNG, _all(A=0, C=0, H=0))
    marks = {
        "COMP-FIC-A": (GapType.PENDING, 0),
        "COMP-FIC-C": (GapType.COMPETENCY, 2),
        "COMP-FIC-H": (GapType.EVIDENCE, 1),
    }
    classified = tuple(
        dataclasses.replace(
            gap,
            kind=marks[gap.competency_id][0],
            follow_ups=marks[gap.competency_id][1],
        )
        for gap in reversed(gap_map.gaps)
    )
    reordered = sort_gaps(classified, MATRIX)
    assert [gap.competency_id for gap in reordered] == [gap.competency_id for gap in gap_map.gaps]
    for gap in reordered:
        assert (gap.kind, gap.follow_ups) == marks[gap.competency_id]


def test_rn505_sort_gaps_refuses_a_competency_outside_the_matrix_or_repeated() -> None:
    (gap,) = compute_gaps(MATRIX, RUNG, _all(A=0)).gaps
    with pytest.raises(ValueError, match="COMP-NONEXISTENT"):
        sort_gaps((dataclasses.replace(gap, competency_id="COMP-NONEXISTENT"),), MATRIX)
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        sort_gaps((gap, gap), MATRIX)


# ---------------------------------------------------------------- RN-506


def test_rn506_essential_or_important_at_or_above_expected_is_a_strength() -> None:
    """A (ESSENTIAL) expects 2; B (IMPORTANT) expects 3. At and above the expected count."""
    strong = _strong(_all(A=2, B=4, D=0, E=1, G=0, H=0))
    assert strong == frozenset({"COMP-FIC-A", "COMP-FIC-B"})


def test_rn506_desirable_is_never_a_strength() -> None:
    strong = _strong(_all())
    assert "COMP-FIC-C" not in strong
    assert "COMP-FIC-F" not in strong
    assert strong == frozenset(
        {"COMP-FIC-A", "COMP-FIC-B", "COMP-FIC-D", "COMP-FIC-E", "COMP-FIC-G", "COMP-FIC-H"}
    )


def test_rn506_information_gap_is_not_a_strength() -> None:
    """Q-01-5 (A), issue #2: a gap that becomes INFORMATION remains a gap, with the accepted level
    and distance 0, and does not count as a strength, even with a current level above expected."""
    gap_map = compute_gaps(MATRIX, RUNG, _all(A=1))
    (gap,) = gap_map.gaps
    information = dataclasses.replace(gap, kind=GapType.INFORMATION, current_level=4, distance=0)
    gap_map = dataclasses.replace(gap_map, gaps=(information,))
    strong = strengths(MATRIX, gap_map, _all(A=4))
    assert "COMP-FIC-A" not in strong
    assert "COMP-FIC-D" in strong


def test_rn503_gap_and_strength_depend_on_the_target_rung() -> None:
    """A (ESSENTIAL) expects 1 at RUNG-FIC-1 and 2 at RUNG-FIC-2."""
    assessments = _all(A=1)
    assert compute_gaps(MATRIX, "RUNG-FIC-1", assessments).gaps == ()
    assert "COMP-FIC-A" in _strong(assessments, "RUNG-FIC-1")
    (gap,) = compute_gaps(MATRIX, RUNG, assessments).gaps
    assert (gap.competency_id, gap.distance) == ("COMP-FIC-A", 1)
    assert "COMP-FIC-A" not in _strong(assessments, RUNG)


@pytest.mark.parametrize("name", ["id", "version"])
def test_rn410_strengths_refuses_a_map_from_another_matrix_or_version(name: str) -> None:
    gap_map = compute_gaps(MATRIX, RUNG, _all())
    other = dataclasses.replace(MATRIX, **{name: "OTHER_FICTITIOUS"})
    with pytest.raises(ValueError, match="OTHER_FICTITIOUS"):
        strengths(other, gap_map, _all())


def test_rn506_without_assessment_is_not_a_strength() -> None:
    assert _strong([]) == frozenset()


# ---------------------------------------------------------------- RN-410 and the map


def test_rn410_gap_map_records_matrix_id_and_version() -> None:
    gap_map = compute_gaps(MATRIX, RUNG, [])
    assert (gap_map.matrix_id, gap_map.matrix_version, gap_map.rung_id) == (
        MATRIX.id,
        MATRIX.version,
        RUNG,
    )


def test_section4_gap_map_requires_order_without_holes_and_unique_competencies() -> None:
    gaps = compute_gaps(MATRIX, RUNG, _all(A=0, B=0)).gaps
    base = {"matrix_id": MATRIX.id, "matrix_version": MATRIX.version, "rung_id": RUNG}
    assert GapMap(**base, gaps=list(gaps)).gaps == gaps  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="order"):
        GapMap(**base, gaps=(dataclasses.replace(gaps[0], order=2), gaps[1]))
    with pytest.raises(ValueError, match="order"):
        GapMap(
            **base,
            gaps=(
                dataclasses.replace(gaps[0], order=2),
                dataclasses.replace(gaps[1], order=1),
            ),
        )
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        GapMap(**base, gaps=(gaps[0], dataclasses.replace(gaps[0], order=2)))
    with pytest.raises(ValueError, match="Gap"):
        GapMap(**base, gaps=("COMP-FIC-A",))  # type: ignore[arg-type]
    for name in base:
        with pytest.raises(ValueError, match=name):
            GapMap(**{**base, name: " "}, gaps=())


def test_section4_compute_gaps_refuses_input_that_is_not_an_assessment() -> None:
    with pytest.raises(ValueError, match="CompetencyAssessment"):
        compute_gaps(MATRIX, RUNG, [*_all(), "COMP-FIC-A"])  # type: ignore[list-item]
    with pytest.raises(ValueError, match="CompetencyAssessment"):
        compute_gaps(MATRIX, RUNG, None)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Matrix"):
        compute_gaps("MATRIX", RUNG, [])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Matrix"):
        sort_gaps((), "MATRIX")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Gap"):
        sort_gaps(("COMP-FIC-A",), MATRIX)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Gap"):
        sort_gaps(None, MATRIX)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Matrix"):
        strengths("MATRIX", _empty_map(), [])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="GapMap"):
        strengths(MATRIX, RUNG, [])  # type: ignore[arg-type]


# ---------------------------------------------------------------- RN-502


@given(
    levels=st.lists(st.integers(min_value=0, max_value=4), min_size=8, max_size=8),
    present=st.lists(st.booleans(), min_size=8, max_size=8),
    permutation=st.permutations(range(8)),
)
def test_rn502_property_gaps_do_not_depend_on_the_order_of_assessments(
    levels: list[int], present: list[bool], permutation: list[int]
) -> None:
    assessments = [
        _assessment(letter, level)
        for letter, level, is_present in zip(LETTERS, levels, present, strict=True)
        if is_present
    ]
    shuffled = [assessments[i] for i in permutation if i < len(assessments)]
    gap_map = compute_gaps(MATRIX, RUNG, assessments)
    assert compute_gaps(MATRIX, RUNG, shuffled) == gap_map
    assert _strong(shuffled) == _strong(assessments)
    rung: Rung | None = MATRIX.rung(RUNG)
    assert rung is not None
    current = {a.competency_id: a.current_level for a in assessments}
    for competency in MATRIX.competencies:
        current_level = current.get(competency.id, 0)
        expected = rung.expected_level[competency.id]
        gap = _by_id(gap_map).get(competency.id)
        assert (gap is not None) == (expected > current_level)
        is_strong = competency.id in _strong(assessments)
        assert is_strong == (
            current_level >= expected and competency.importance is not Importance.DESIRABLE
        )
