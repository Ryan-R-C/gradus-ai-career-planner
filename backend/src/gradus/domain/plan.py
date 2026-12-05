"""Plan: the 90-day plan's deterministic structure (section 9 of the rules; stage 7).

Task 01.11 brings only the horizon (RN-603); the rest of the plan comes in stage 7. The
parameter (`HORIZON_WEEKS`) is a section 13 parameter and reaches the domain as an argument.
Standard library only.
"""

from typing import Final

WEEKS_PER_MONTH: Final = 4
"""RN-603: the factor written in the rule (`deadline_months` × 4), not a section 13 parameter."""


def _require_positive_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be an integer of at least 1: {value!r}")
    return value


def compute_horizon_weeks(deadline_months: int, *, horizon_weeks: int) -> int:
    """RN-603: `horizon_weeks` = min(`HORIZON_WEEKS`, `deadline_months` × 4).

    The deadline only shortens the horizon; it is never judged (RN-401). Both values are
    integers of at least 1, otherwise `ValueError`.
    """
    deadline = _require_positive_int("deadline_months", deadline_months)
    horizon = _require_positive_int("horizon_weeks", horizon_weeks)
    return min(horizon, deadline * WEEKS_PER_MONTH)
