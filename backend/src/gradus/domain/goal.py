"""Goal: validation of what the person asks for (RN-401), the matrix recorded with it (RN-410),
and transition type derivation (RN-104).

Task 01.11. The caps (`MAX_DEADLINE_MONTHS`, `MAX_WEEKLY_HOURS`) are section 13 parameters and
reach the domain as arguments, read from `config.py` by the caller. Standard library only.
"""

from enum import StrEnum

from gradus.domain.models import CurrentRole, Goal, Matrix, TransitionType


class GoalError(StrEnum):
    """RN-401: why a goal is refused, in the order they are reported.

    The values are codes for the interface's translation files, never texts.
    """

    TARGET_ROLE_MISSING = "TARGET_ROLE_MISSING"
    RUNG_NOT_FOUND = "RUNG_NOT_FOUND"
    DEADLINE_OUT_OF_RANGE = "DEADLINE_OUT_OF_RANGE"
    HOURS_OUT_OF_RANGE = "HOURS_OUT_OF_RANGE"


class InvalidGoal(ValueError):
    """RN-401: the goal has errors and was not built; `errors` lists them in `GoalError` order."""

    def __init__(self, errors: tuple[GoalError, ...]) -> None:
        super().__init__(f"invalid goal: {', '.join(errors)}")
        self.errors = errors


def _require_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer: {value!r}")
    return value


def _require_cap(name: str, value: object) -> int:
    if _require_int(name, value) < 1:
        raise ValueError(f"{name} must be at least 1: {value!r}")
    return value  # type: ignore[return-value]


def validate_goal(
    matrix: Matrix | None,
    *,
    rung_id: str | None,
    deadline_months: int,
    weekly_hours: int,
    max_deadline_months: int,
    max_weekly_hours: int,
) -> tuple[GoalError, ...]:
    """RN-401: the goal's errors, empty when it is valid.

    Required: target role (`matrix`, the one of the confirmed role; None means no role yet),
    target rung (it must be a rung of that matrix; without a matrix it is not checked), deadline
    from 1 to `max_deadline_months` and hours from 1 to `max_weekly_hours`. Any rung is
    accepted, skipping rungs included: the current rung is not looked at. The deadline is never
    judged as viable or not; it only shortens the horizon (RN-603). A rung that is missing or
    blank is RUNG_NOT_FOUND. Values of another type are programming errors (`ValueError`): the
    form layer delivers integers and text, and the form's schema makes deadline and hours
    required. The use case catches `InvalidGoal`, not `ValueError`, so that a bug does not turn
    into an answer to the person.
    """
    if matrix is not None and not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix or None: {type(matrix).__name__}")
    if rung_id is not None and not isinstance(rung_id, str):
        raise ValueError(f"rung_id must be text or None: {type(rung_id).__name__}")
    deadline = _require_int("deadline_months", deadline_months)
    hours = _require_int("weekly_hours", weekly_hours)
    max_deadline = _require_cap("max_deadline_months", max_deadline_months)
    max_hours = _require_cap("max_weekly_hours", max_weekly_hours)

    errors: list[GoalError] = []
    if matrix is None:
        errors.append(GoalError.TARGET_ROLE_MISSING)
    elif rung_id is None or matrix.rung(rung_id) is None:
        errors.append(GoalError.RUNG_NOT_FOUND)
    if not 1 <= deadline <= max_deadline:
        errors.append(GoalError.DEADLINE_OUT_OF_RANGE)
    if not 1 <= hours <= max_hours:
        errors.append(GoalError.HOURS_OUT_OF_RANGE)
    return tuple(errors)


def build_goal(
    matrix: Matrix | None,
    *,
    rung_id: str | None,
    deadline_months: int,
    weekly_hours: int,
    company_type: str | None,
    transition_type: TransitionType,
    max_deadline_months: int,
    max_weekly_hours: int,
) -> Goal:
    """RN-401 and RN-410 (partial: the goal; gaps in `gaps.py`, plans in stage 7): the valid
    goal, with the matrix's ID and version recorded.

    Raises `InvalidGoal` with the errors of `validate_goal`. The company type is optional and
    only shapes the wording: blank text is the same as not answering (None). The transition type
    is derived by the caller (task 01.12).
    """
    if company_type is not None and not isinstance(company_type, str):
        raise ValueError(f"company_type must be text or None: {type(company_type).__name__}")
    errors = validate_goal(
        matrix,
        rung_id=rung_id,
        deadline_months=deadline_months,
        weekly_hours=weekly_hours,
        max_deadline_months=max_deadline_months,
        max_weekly_hours=max_weekly_hours,
    )
    if errors or matrix is None or rung_id is None:  # without errors, both are set
        raise InvalidGoal(errors)
    return Goal(
        matrix_id=matrix.id,
        matrix_version=matrix.version,
        rung_id=rung_id,
        deadline_months=deadline_months,
        weekly_hours=weekly_hours,
        company_type=company_type if company_type and company_type.strip() else None,
        transition_type=transition_type,
    )


# ---------------------------------------------------------------- RN-104 (task 01.12)


def derive_transition_type(current_role: CurrentRole, target_matrix: Matrix) -> TransitionType:
    """RN-104: derive the transition type by comparing the confirmed current role with the target.

    The decision table is processed top-to-bottom (Q-01-4 option B):

    1. LEVEL_UP: same curated role → identical non-empty `matrix_id`.
    2. AREA_CHANGE: current role area is OTHER.
    3. AREA_CHANGE: current role area differs from target matrix area.
    4. ROLE_CHANGE: same area, different role (different `matrix_id` or typed current role).

    The type only affects texts and metrics; no calculation rule depends on it.
    """
    if not isinstance(current_role, CurrentRole):
        raise ValueError("current_role must be a CurrentRole")
    if not isinstance(target_matrix, Matrix):
        raise ValueError("target_matrix must be a Matrix")

    # Row 1: same curated role (identical non-empty matrix_id) -> LEVEL_UP
    if current_role.matrix_id is not None and current_role.matrix_id == target_matrix.id:
        return TransitionType.LEVEL_UP

    # Row 2: current role in OTHER area -> AREA_CHANGE
    if current_role.area == current_role.area.OTHER:
        return TransitionType.AREA_CHANGE

    # Row 3: different area -> AREA_CHANGE
    if current_role.area != target_matrix.area:
        return TransitionType.AREA_CHANGE

    # Row 4: same area, different role -> ROLE_CHANGE
    return TransitionType.ROLE_CHANGE
