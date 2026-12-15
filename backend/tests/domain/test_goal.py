"""Goal validation (RN-401) and the matrix recorded in the goal (RN-410); task 01.11.

Transition type derivation (RN-104); task 01.12.

The limits come from section 13 (`config.py`) and reach the domain as arguments. The matrix is
the fictitious one of `factories` (RN-901).
"""

from typing import Any

import pytest

from gradus.config import Parameters
from gradus.domain.goal import (
    GoalError,
    InvalidGoal,
    build_goal,
    derive_transition_type,
    validate_goal,
)
from gradus.domain.models import Goal, Rung, TransitionType
from tests.domain import factories

PARAMETERS = Parameters()
MAX_DEADLINE = PARAMETERS.max_deadline_months
MAX_HOURS = PARAMETERS.max_weekly_hours
MATRIX = factories.fictitious_matrix()  # rungs RUNG-FIC-1 and RUNG-FIC-2


def _errors(**changes: Any) -> tuple[GoalError, ...]:
    values: dict[str, Any] = {
        "matrix": MATRIX,
        "rung_id": "RUNG-FIC-2",
        "deadline_months": 6,
        "weekly_hours": 5,
        "max_deadline_months": MAX_DEADLINE,
        "max_weekly_hours": MAX_HOURS,
    }
    values.update(changes)
    matrix = values.pop("matrix")
    return validate_goal(matrix, **values)


def _goal(**changes: Any) -> Goal:
    values: dict[str, Any] = {
        "matrix": MATRIX,
        "rung_id": "RUNG-FIC-2",
        "deadline_months": 6,
        "weekly_hours": 5,
        "company_type": None,
        "transition_type": TransitionType.LEVEL_UP,
        "max_deadline_months": MAX_DEADLINE,
        "max_weekly_hours": MAX_HOURS,
    }
    values.update(changes)
    matrix = values.pop("matrix")
    return build_goal(matrix, **values)


# ---------------------------------------------------------------- RN-401


@pytest.mark.parametrize("deadline", [1, MAX_DEADLINE])
@pytest.mark.parametrize("hours", [1, MAX_HOURS])
def test_rn401_deadline_and_hours_limits_are_accepted(deadline: int, hours: int) -> None:
    assert _errors(deadline_months=deadline, weekly_hours=hours) == ()


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"deadline_months": 0}, (GoalError.DEADLINE_OUT_OF_RANGE,)),
        ({"deadline_months": MAX_DEADLINE + 1}, (GoalError.DEADLINE_OUT_OF_RANGE,)),
        ({"deadline_months": -3}, (GoalError.DEADLINE_OUT_OF_RANGE,)),
        ({"weekly_hours": 0}, (GoalError.HOURS_OUT_OF_RANGE,)),
        ({"weekly_hours": MAX_HOURS + 1}, (GoalError.HOURS_OUT_OF_RANGE,)),
        (
            {"deadline_months": 0, "weekly_hours": 0},
            (GoalError.DEADLINE_OUT_OF_RANGE, GoalError.HOURS_OUT_OF_RANGE),
        ),
    ],
)
def test_rn401_out_of_limits_is_refused(
    changes: dict[str, int], expected: tuple[GoalError, ...]
) -> None:
    assert _errors(**changes) == expected


def test_rn401_limits_come_from_the_parameters() -> None:
    """Section 13: the caps are arguments, never fixed in the domain."""
    assert _errors(deadline_months=13, max_deadline_months=12) == (GoalError.DEADLINE_OUT_OF_RANGE,)
    assert _errors(weekly_hours=11, max_weekly_hours=10) == (GoalError.HOURS_OUT_OF_RANGE,)
    assert (
        _errors(deadline_months=12, weekly_hours=10, max_deadline_months=12, max_weekly_hours=10)
        == ()
    )


@pytest.mark.parametrize("rung", ["RUNG-NONEXISTENT", "rung-fic-1", "", " RUNG-FIC-1", None])
def test_rn401_rung_not_in_the_matrix_is_refused(rung: str | None) -> None:
    assert _errors(rung_id=rung) == (GoalError.RUNG_NOT_FOUND,)


THREE_RUNGS = factories.fictitious_matrix(
    rungs=tuple(
        Rung(
            id=f"RUNG-FIC-{order}",
            name=factories.text(f"Fictitious rung {order}"),
            order=order,
            expected_level={"COMP-FIC-A": order + 1, "COMP-FIC-B": order},
        )
        for order in (1, 2, 3)
    )
)


@pytest.mark.parametrize("rung", ["RUNG-FIC-1", "RUNG-FIC-2", "RUNG-FIC-3"])
def test_rn401_any_rung_is_accepted_even_skipping(rung: str) -> None:
    """The goal does not look at the current rung: aiming at the third rung, two rungs above the
    first, is as valid as aiming at the first."""
    assert _errors(matrix=THREE_RUNGS, rung_id=rung) == ()
    goal = _goal(matrix=THREE_RUNGS, rung_id=rung, transition_type=TransitionType.LEVEL_UP)
    assert goal.rung_id == rung


def test_rn401_short_deadline_is_not_judged() -> None:
    """One month to the highest rung, with one hour a week: accepted, without any warning."""
    assert _errors(rung_id="RUNG-FIC-2", deadline_months=1, weekly_hours=1) == ()
    goal = _goal(rung_id="RUNG-FIC-2", deadline_months=1, weekly_hours=1)
    assert (goal.deadline_months, goal.weekly_hours) == (1, 1)


@pytest.mark.parametrize(
    ("company_type", "recorded"),
    [(None, None), ("", None), ("   ", None), ("Startup", "Startup")],
)
def test_rn401_company_type_is_optional(company_type: str | None, recorded: str | None) -> None:
    """Blank text is the same as not answering; the text itself only shapes the wording."""
    assert _goal(company_type=company_type).company_type == recorded


def test_rn401_missing_target_role_is_refused() -> None:
    """Without a confirmed role there is no matrix, so the rung cannot be checked."""
    assert _errors(matrix=None) == (GoalError.TARGET_ROLE_MISSING,)
    assert _errors(matrix=None, rung_id=None, deadline_months=0, weekly_hours=0) == (
        GoalError.TARGET_ROLE_MISSING,
        GoalError.DEADLINE_OUT_OF_RANGE,
        GoalError.HOURS_OUT_OF_RANGE,
    )


def test_rn401_all_errors_come_together_in_a_fixed_order() -> None:
    errors = _errors(rung_id="RUNG-NONEXISTENT", deadline_months=0, weekly_hours=MAX_HOURS + 1)
    assert errors == (
        GoalError.RUNG_NOT_FOUND,
        GoalError.DEADLINE_OUT_OF_RANGE,
        GoalError.HOURS_OUT_OF_RANGE,
    )


def test_rn401_invalid_goal_is_not_built() -> None:
    with pytest.raises(InvalidGoal) as raised:
        _goal(rung_id="RUNG-NONEXISTENT", weekly_hours=0)
    assert raised.value.errors == (GoalError.RUNG_NOT_FOUND, GoalError.HOURS_OUT_OF_RANGE)
    with pytest.raises(InvalidGoal):
        _goal(matrix=None)


@pytest.mark.parametrize(
    "changes",
    [
        {"deadline_months": True},
        {"deadline_months": 6.0},
        {"deadline_months": "6"},
        {"weekly_hours": None},
        {"rung_id": 1},
        {"matrix": "FICTITIOUS_MATRIX"},
        {"max_deadline_months": 0},
        {"max_weekly_hours": True},
    ],
    ids=lambda changes: next(iter(changes)) + "=" + repr(next(iter(changes.values()))),
)
def test_rn401_input_of_another_type_is_a_programming_error(changes: dict[str, object]) -> None:
    """The form layer delivers integers and text; anything else is a bug, not a person's answer."""
    with pytest.raises(ValueError, match=next(iter(changes))):
        _errors(**changes)


def test_rn401_company_type_of_another_type_is_a_programming_error() -> None:
    with pytest.raises(ValueError, match="company_type"):
        _goal(company_type=3)


def test_goal_errors_are_the_plan_ones() -> None:
    assert [error.value for error in GoalError] == [
        "TARGET_ROLE_MISSING",
        "RUNG_NOT_FOUND",
        "DEADLINE_OUT_OF_RANGE",
        "HOURS_OUT_OF_RANGE",
    ]
    assert all(error.name == error.value for error in GoalError)


# ---------------------------------------------------------------- RN-410


def test_rn410_valid_goal_carries_matrix_id_and_version() -> None:
    goal = _goal(deadline_months=3, weekly_hours=8, transition_type=TransitionType.ROLE_CHANGE)
    assert goal == Goal(
        matrix_id=MATRIX.id,
        matrix_version=MATRIX.version,
        rung_id="RUNG-FIC-2",
        deadline_months=3,
        weekly_hours=8,
        company_type=None,
        transition_type=TransitionType.ROLE_CHANGE,
    )


# ---------------------------------------------------------------- RN-104 (task 01.12)


def _current_role(
    *,
    matrix_id: str | None = None,
    rung_id: str | None = None,
    text: str = "Current role",
    area: str = "TECHNOLOGY",
):
    from gradus.domain.models import Area, CurrentRole

    return CurrentRole(
        matrix_id=matrix_id,
        rung_id=rung_id,
        text=text,
        area=Area(area),
    )


def _target_matrix(
    *,
    id: str = "TARGET_MATRIX",
    version: str = "1.0.0",
    area: str = "TECHNOLOGY",
    references: tuple = (),
):
    from gradus.domain.models import (
        Area,
        BilingualText,
        Matrix,
        MatrixSource,
    )

    return Matrix(
        id=id,
        version=version,
        source=MatrixSource.CURATED,
        role=BilingualText(pt="Target role (pt)", en="Target role (en)"),
        area=Area(area),
        references=references,
        rungs=(
            Rung(
                id="RUNG-1",
                name=BilingualText(pt="Rung 1 (pt)", en="Rung 1 (en)"),
                order=1,
                expected_level={},
            ),
        ),
        competencies=(),
        formal_requirements=(),
        proof_types=(),
        curation=None,
    )


# Row 1: same curated role -> LEVEL_UP
def test_rn104_same_curated_role_is_level_up() -> None:
    current = _current_role(matrix_id="MATRIX-A", rung_id="RUNG-1", area="TECHNOLOGY")
    target = _target_matrix(id="MATRIX-A", area="TECHNOLOGY")
    assert derive_transition_type(current, target) is TransitionType.LEVEL_UP


# Row 1 (same matrix_id) wins over area OTHER
def test_rn104_same_matrix_id_wins_over_current_role_other_area() -> None:
    current = _current_role(matrix_id="MATRIX-A", rung_id="RUNG-1", area="OTHER")
    target = _target_matrix(id="MATRIX-A", area="OTHER")
    assert derive_transition_type(current, target) is TransitionType.LEVEL_UP


# Row 2: current role in OTHER area -> AREA_CHANGE (even if area differs from target)
def test_rn104_current_role_other_area_is_area_change() -> None:
    current = _current_role(matrix_id="MATRIX-B", rung_id="RUNG-1", area="OTHER")
    target = _target_matrix(id="MATRIX-A", area="TECHNOLOGY")
    assert derive_transition_type(current, target) is TransitionType.AREA_CHANGE


# Row 3: different area -> AREA_CHANGE
def test_rn104_different_area_is_area_change() -> None:
    current = _current_role(matrix_id="MATRIX-B", rung_id="RUNG-1", area="TECHNOLOGY")
    target = _target_matrix(id="MATRIX-A", area="NURSING")
    assert derive_transition_type(current, target) is TransitionType.AREA_CHANGE


# Row 4: same area, different matrix_id -> ROLE_CHANGE
def test_rn104_different_curated_role_same_area_is_role_change() -> None:
    current = _current_role(matrix_id="MATRIX-B", rung_id="RUNG-1", area="TECHNOLOGY")
    target = _target_matrix(id="MATRIX-A", area="TECHNOLOGY")
    assert derive_transition_type(current, target) is TransitionType.ROLE_CHANGE


# Typed current role (no matrix_id) falls through to area comparison
def test_rn104_typed_current_role_same_area_is_role_change() -> None:
    current = _current_role(matrix_id=None, rung_id=None, area="TECHNOLOGY")
    target = _target_matrix(id="MATRIX-A", area="TECHNOLOGY")
    assert derive_transition_type(current, target) is TransitionType.ROLE_CHANGE


def test_rn104_typed_current_role_different_area_is_area_change() -> None:
    current = _current_role(matrix_id=None, rung_id=None, area="TECHNOLOGY")
    target = _target_matrix(id="MATRIX-A", area="NURSING")
    assert derive_transition_type(current, target) is TransitionType.AREA_CHANGE


# None matrix_id and None area (should be OTHER by validation) -> AREA_CHANGE
def test_rn104_typed_current_role_other_area_is_area_change() -> None:
    current = _current_role(matrix_id=None, rung_id=None, area="OTHER")
    target = _target_matrix(id="MATRIX-A", area="TECHNOLOGY")
    assert derive_transition_type(current, target) is TransitionType.AREA_CHANGE


def test_rn104_invalid_current_role_type_raises() -> None:
    _current_role(matrix_id="MATRIX-B", rung_id="RUNG-1", area="TECHNOLOGY")
    target = _target_matrix(id="MATRIX-A", area="TECHNOLOGY")
    with pytest.raises(ValueError, match="current_role must be a CurrentRole"):
        derive_transition_type("not a current role", target)  # type: ignore[arg-type]


def test_rn104_invalid_target_matrix_type_raises() -> None:
    current = _current_role(matrix_id="MATRIX-B", rung_id="RUNG-1", area="TECHNOLOGY")
    with pytest.raises(ValueError, match="target_matrix must be a Matrix"):
        derive_transition_type(current, "not a matrix")  # type: ignore[arg-type]
