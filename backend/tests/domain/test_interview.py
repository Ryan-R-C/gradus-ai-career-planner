"""Next question and end of the interview (RN-507, RN-508 (b) and (c), RN-511; task 01.14).

Condition (a) of RN-508, with the answer to Q-01-7 in issue #2, comes in task 01.18. The map is
computed from the fictitious curated matrix of `factories` (RN-901); without assessments, all 8
competencies are gaps at rung RUNG-FIC-2.
"""

import dataclasses

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.gaps import GapMap, compute_gaps
from gradus.domain.interview import InterviewEndReason, interview_end_reason, next_gap
from gradus.domain.models import GapType, Priority
from tests.domain import factories

MATRIX = factories.complete_curated_matrix()
FULL_MAP = compute_gaps(MATRIX, "RUNG-FIC-2", [])
EMPTY_MAP = GapMap(
    matrix_id=MATRIX.id, matrix_version=MATRIX.version, rung_id="RUNG-FIC-2", gaps=()
)
MAX_QUESTIONS = Parameters().max_questions
CLASSIFIED = (GapType.INFORMATION, GapType.EVIDENCE, GapType.COMPETENCY, GapType.PENDING)


def _with_kinds(*kinds: GapType, follow_ups: dict[int, int] | None = None) -> GapMap:
    """The full map with the first gaps, in order, set to `kinds`; the rest stay UNCLASSIFIED."""
    follow_ups = follow_ups or {}
    gaps = tuple(
        dataclasses.replace(
            gap,
            kind=kinds[i] if i < len(kinds) else gap.kind,
            follow_ups=follow_ups.get(gap.order, gap.follow_ups),
        )
        for i, gap in enumerate(FULL_MAP.gaps)
    )
    return dataclasses.replace(FULL_MAP, gaps=gaps)


def _reason(
    gap_map: GapMap = FULL_MAP,
    *,
    questions_asked: int = 0,
    wants_to_stop: bool = False,
    max_questions: int = MAX_QUESTIONS,
) -> InterviewEndReason | None:
    return interview_end_reason(
        gap_map,
        questions_asked=questions_asked,
        wants_to_stop=wants_to_stop,
        max_questions=max_questions,
    )


# ---------------------------------------------------------------- RN-507


def test_rn507_picks_the_first_unclassified_in_order() -> None:
    assert len(FULL_MAP.gaps) == 8
    assert next_gap(FULL_MAP) == FULL_MAP.gaps[0]
    gap_map = _with_kinds(GapType.INFORMATION, GapType.EVIDENCE)
    assert next_gap(gap_map) == gap_map.gaps[2]
    assert next_gap(gap_map).order == 3  # type: ignore[union-attr]


def test_rn507_without_unclassified_there_is_no_next() -> None:
    assert next_gap(EMPTY_MAP) is None
    assert next_gap(_with_kinds(*(CLASSIFIED * 2))) is None


def test_rn507_gap_in_follow_up_is_still_the_next() -> None:
    """RN-510, step 6 and RN-511: after a vague answer the gap stays UNCLASSIFIED, so the
    follow-up is asked before moving on."""
    gap_map = _with_kinds(GapType.COMPETENCY, follow_ups={2: 1})
    assert next_gap(gap_map) == gap_map.gaps[1]
    assert next_gap(gap_map).follow_ups == 1  # type: ignore[union-attr]


def test_rn507_skipped_question_is_not_asked_again() -> None:
    """RN-508 and RN-510, step 1: a skipped gap becomes PENDING and the interview moves on."""
    gap_map = _with_kinds(GapType.PENDING)
    assert next_gap(gap_map) == gap_map.gaps[1]


def test_rn507_follows_the_rn505_order_of_the_map() -> None:
    """The map keeps the RN-505 order: HIGH priority first, then the largest distance. At level
    0, the essential competencies A, D and G expect 2, 3 and 2, so D comes first."""
    gap = next_gap(FULL_MAP)
    assert gap is not None
    assert (gap.order, gap.competency_id, gap.priority) == (1, "COMP-FIC-D", Priority.HIGH)
    high = [other for other in FULL_MAP.gaps if other.priority is Priority.HIGH]
    assert gap.distance == max(other.distance for other in high)


_SIZE = len(FULL_MAP.gaps)


@given(kinds=st.lists(st.sampled_from(GapType), min_size=_SIZE, max_size=_SIZE))
def test_rn507_property_next_is_the_first_unclassified(kinds: list[GapType]) -> None:
    gap_map = _with_kinds(*kinds)
    gap = next_gap(gap_map)
    if GapType.UNCLASSIFIED not in kinds:
        assert gap is None
    else:
        assert gap == gap_map.gaps[kinds.index(GapType.UNCLASSIFIED)]


# ---------------------------------------------------------------- RN-508


def test_rn508_b_ends_when_questions_asked_reaches_the_limit() -> None:
    assert _reason(questions_asked=MAX_QUESTIONS - 1) is None
    assert _reason(questions_asked=MAX_QUESTIONS) is InterviewEndReason.QUESTION_LIMIT
    assert _reason(questions_asked=MAX_QUESTIONS + 1) is InterviewEndReason.QUESTION_LIMIT


def test_rn508_b_limit_comes_from_the_parameter() -> None:
    """Section 13: the limit is an argument, never fixed in the domain."""
    assert _reason(questions_asked=2, max_questions=3) is None
    assert _reason(questions_asked=3, max_questions=3) is InterviewEndReason.QUESTION_LIMIT


def test_rn511_follow_ups_count_towards_the_limit() -> None:
    """RN-511: `questions_asked` already counts follow-ups, so a gap waiting for its follow-up
    does not keep the interview open past the limit."""
    gap_map = _with_kinds(follow_ups={1: 1})
    assert next_gap(gap_map) == gap_map.gaps[0]
    assert _reason(gap_map, questions_asked=MAX_QUESTIONS - 1) is None  # counted once, not twice
    reason = _reason(gap_map, questions_asked=MAX_QUESTIONS)
    assert reason is InterviewEndReason.QUESTION_LIMIT


def test_rn508_b_limit_ends_even_with_every_gap_classified() -> None:
    """To be reviewed in task 01.18, when condition (a) may hold at the same time."""
    gap_map = _with_kinds(*(CLASSIFIED * 2))
    assert _reason(gap_map, questions_asked=MAX_QUESTIONS) is InterviewEndReason.QUESTION_LIMIT


def test_rn508_c_ends_when_the_person_asks() -> None:
    assert _reason(wants_to_stop=True) is InterviewEndReason.PERSON_REQUEST
    assert (
        _reason(questions_asked=MAX_QUESTIONS - 1, wants_to_stop=True)
        is InterviewEndReason.PERSON_REQUEST
    )


def test_rn508_without_gaps_stage_3_is_skipped() -> None:
    assert _reason(EMPTY_MAP) is InterviewEndReason.NO_GAPS


def test_rn508_open_gaps_below_the_limit_keep_the_interview_going() -> None:
    assert _reason(questions_asked=MAX_QUESTIONS - 1) is None
    assert _reason(_with_kinds(GapType.EVIDENCE), questions_asked=1) is None


def test_rn508_simultaneous_conditions_follow_a_fixed_order() -> None:
    """No gaps, then the limit (b), then the person's request (c): a plan order, not the
    rule's (RN-508 lists "no gaps" last)."""
    assert (
        _reason(EMPTY_MAP, questions_asked=MAX_QUESTIONS, wants_to_stop=True)
        is InterviewEndReason.NO_GAPS
    )
    assert (
        _reason(questions_asked=MAX_QUESTIONS, wants_to_stop=True)
        is InterviewEndReason.QUESTION_LIMIT
    )


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="task 01.18 (Q-01-7 a, option B): nothing left to ask",
)
def test_pending_01_18_interview_ends_when_no_gap_is_left_to_ask() -> None:
    """With every gap classified there is no next question, so the interview must end."""
    gap_map = _with_kinds(*(CLASSIFIED * 2))
    assert next_gap(gap_map) is None
    assert _reason(gap_map, questions_asked=8) is not None


# ---------------------------------------------------------------- input


@pytest.mark.parametrize(
    ("changes", "name"),
    [
        ({"questions_asked": -1}, "questions_asked"),
        ({"questions_asked": True}, "questions_asked"),
        ({"questions_asked": 1.0}, "questions_asked"),
        ({"max_questions": 0}, "max_questions"),
        ({"max_questions": True}, "max_questions"),
        ({"max_questions": "15"}, "max_questions"),
        ({"wants_to_stop": 1}, "wants_to_stop"),
        ({"wants_to_stop": None}, "wants_to_stop"),
    ],
)
def test_interview_end_reason_refuses_invalid_input(changes: dict[str, object], name: str) -> None:
    with pytest.raises(ValueError, match=name):
        _reason(**changes)  # type: ignore[arg-type]


def test_interview_refuses_input_that_is_not_a_gap_map() -> None:
    with pytest.raises(ValueError, match="GapMap"):
        next_gap(FULL_MAP.gaps)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="GapMap"):
        _reason(FULL_MAP.gaps)  # type: ignore[arg-type]


def test_interview_end_reasons_are_the_plan_ones() -> None:
    assert [reason.value for reason in InterviewEndReason] == [
        "NO_GAPS",
        "QUESTION_LIMIT",
        "PERSON_REQUEST",
    ]
    assert all(reason.name == reason.value for reason in InterviewEndReason)
