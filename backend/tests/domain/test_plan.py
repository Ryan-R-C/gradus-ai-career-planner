"""Plan horizon (RN-603); task 01.11.

`horizon_weeks` = min(`HORIZON_WEEKS`, `deadline_months` × 4). The parameter comes from section 13
(`config.py`) and reaches the domain as an argument.
"""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.plan import WEEKS_PER_MONTH, compute_horizon_weeks

HORIZON_WEEKS = Parameters().horizon_weeks  # 13 in section 13


@pytest.mark.parametrize(("deadline", "expected"), [(1, 4), (3, 12), (4, 13), (60, 13)])
def test_rn603_horizon_is_the_lowest_of_parameter_and_deadline_times_4(
    deadline: int, expected: int
) -> None:
    assert HORIZON_WEEKS == 13
    assert compute_horizon_weeks(deadline, horizon_weeks=HORIZON_WEEKS) == expected


def test_rn603_horizon_follows_the_parameter() -> None:
    assert compute_horizon_weeks(60, horizon_weeks=26) == 26
    assert compute_horizon_weeks(5, horizon_weeks=26) == 20


def test_section9_weeks_per_month_is_the_rules_factor() -> None:
    """The factor is written in RN-603 (section 9); it is not a section 13 parameter."""
    assert WEEKS_PER_MONTH == 4


@pytest.mark.parametrize(
    ("deadline", "horizon", "name"),
    [
        (0, 13, "deadline_months"),
        (-1, 13, "deadline_months"),
        (True, 13, "deadline_months"),
        (2.0, 13, "deadline_months"),
        (2, 0, "horizon_weeks"),
        (2, True, "horizon_weeks"),
        (2, "13", "horizon_weeks"),
    ],
)
def test_rn603_invalid_input_is_a_programming_error(
    deadline: object, horizon: object, name: str
) -> None:
    with pytest.raises(ValueError, match=name):
        compute_horizon_weeks(deadline, horizon_weeks=horizon)  # type: ignore[arg-type]


@given(deadline=st.integers(1, 120), horizon=st.integers(1, 120))
def test_rn603_property_horizon_never_exceeds_parameter_or_deadline(
    deadline: int, horizon: int
) -> None:
    weeks = compute_horizon_weeks(deadline, horizon_weeks=horizon)
    assert 1 <= weeks <= horizon
    assert weeks <= deadline * WEEKS_PER_MONTH
    assert weeks in (horizon, deadline * WEEKS_PER_MONTH)
    assert compute_horizon_weeks(deadline + 1, horizon_weeks=horizon) >= weeks
