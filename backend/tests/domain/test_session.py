"""Session state machine: the flow of stages 1 to 4 (section 4, `Session`; task 01.22).

COMPLETED and the check-in session come in task 01.23, which depends on Q-01-11 (issue #2).
Until then, no event leaves or reaches those stages.
"""

import dataclasses
from itertools import product

import pytest
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from gradus.domain.models import SessionStage
from gradus.domain.session import (
    Event,
    InvalidTransition,
    Session,
    allowed_events,
    new_analysis_session,
    transition,
)

RESUME, GOAL, GAPS, PLAN = (
    SessionStage.RESUME,
    SessionStage.GOAL,
    SessionStage.GAPS,
    SessionStage.PLAN,
)

# This task's specification: (stage, event) → next stage. GOAL_CONFIRMED depends on whether there
# are gaps (RN-508: without gaps, stage 3 is skipped) and is left out of this table.
ALLOWED = {
    (RESUME, Event.PROFILE_CONFIRMED): GOAL,  # RN-309
    (GAPS, Event.QUESTION_ASKED): GAPS,  # RN-511
    (GAPS, Event.INTERVIEW_ENDED): PLAN,  # RN-508
    (GAPS, Event.BACK_TO_GOAL): GOAL,  # RN-514
    (PLAN, Event.BACK_TO_GOAL): GOAL,  # RN-514
}


def _session(stage: SessionStage = RESUME, questions_asked: int = 0) -> Session:
    return Session(
        id="session-1", account_id="account-1", stage=stage, questions_asked=questions_asked
    )


def test_section4_analysis_session_starts_at_resume_without_questions() -> None:
    session = new_analysis_session(id="session-1", account_id="account-1")
    assert (session.stage, session.questions_asked) == (RESUME, 0)


def test_rn309_profile_confirmed_goes_from_resume_to_goal() -> None:
    assert transition(_session(RESUME), Event.PROFILE_CONFIRMED).stage is GOAL


def test_rn508_goal_confirmed_with_gaps_goes_to_gaps() -> None:
    session = transition(_session(GOAL), Event.GOAL_CONFIRMED, has_gaps=True)
    assert session.stage is GAPS


def test_rn508_goal_confirmed_without_gaps_skips_to_plan() -> None:
    session = transition(_session(GOAL), Event.GOAL_CONFIRMED, has_gaps=False)
    assert session.stage is PLAN


@pytest.mark.parametrize("has_gaps", [None, 1, 0, "yes", ""])
def test_rn508_goal_confirmed_requires_saying_whether_there_are_gaps(has_gaps: object) -> None:
    """Only True or False: a 0 or an empty text would skip the interview without anyone deciding."""
    with pytest.raises(ValueError, match="has_gaps") as error:
        transition(
            _session(GOAL),
            Event.GOAL_CONFIRMED,
            has_gaps=has_gaps,  # type: ignore[arg-type]
        )
    assert not isinstance(error.value, InvalidTransition)


def test_section4_invalid_transition_is_a_value_error_and_keeps_stage_and_event() -> None:
    assert issubclass(InvalidTransition, ValueError)
    with pytest.raises(ValueError, match="RESUME") as error:
        transition(_session(RESUME), Event.INTERVIEW_ENDED)
    assert isinstance(error.value, InvalidTransition)
    assert (error.value.stage, error.value.event) == (RESUME, Event.INTERVIEW_ENDED)


def test_section4_unknown_event_is_an_input_error_and_not_a_refused_transition() -> None:
    with pytest.raises(ValueError, match="SKIP_STAGE") as error:
        transition(_session(RESUME), "SKIP_STAGE")  # type: ignore[arg-type]
    assert not isinstance(error.value, InvalidTransition)
    as_text = transition(_session(RESUME), "PROFILE_CONFIRMED")  # type: ignore[arg-type]
    assert as_text.stage is GOAL


@pytest.mark.parametrize(
    ("event", "has_gaps"),
    list(product([e for e in Event if e is not Event.GOAL_CONFIRMED], [True, False])),
)
def test_section4_has_gaps_only_applies_to_goal_confirmed(event: Event, has_gaps: bool) -> None:
    with pytest.raises(ValueError, match="has_gaps"):
        transition(_session(GAPS), event, has_gaps=has_gaps)


def test_rn508_interview_ended_goes_to_plan() -> None:
    session = transition(_session(GAPS, 4), Event.INTERVIEW_ENDED)
    assert (session.stage, session.questions_asked) == (PLAN, 4)


@pytest.mark.parametrize("stage", [GAPS, PLAN])
def test_rn514_back_to_goal_from_gaps_or_plan_resets_questions_asked(stage: SessionStage) -> None:
    session = transition(_session(stage, 7), Event.BACK_TO_GOAL)
    assert (session.stage, session.questions_asked) == (GOAL, 0)


def test_rn511_question_asked_adds_1_only_in_gaps() -> None:
    session = transition(_session(GAPS, 2), Event.QUESTION_ASKED)
    assert (session.stage, session.questions_asked) == (GAPS, 3)
    for stage in (RESUME, GOAL, PLAN):
        with pytest.raises(InvalidTransition):
            transition(_session(stage), Event.QUESTION_ASKED)


@pytest.mark.parametrize(
    ("stage", "event"),
    [
        (RESUME, Event.INTERVIEW_ENDED),  # RESUME → PLAN
        (RESUME, Event.GOAL_CONFIRMED),
        (RESUME, Event.BACK_TO_GOAL),  # stage 1 only ends by confirming (RN-309)
        (GOAL, Event.BACK_TO_GOAL),  # already at the goal
        (GOAL, Event.PROFILE_CONFIRMED),
        (PLAN, Event.INTERVIEW_ENDED),
        (SessionStage.COMPLETED, Event.BACK_TO_GOAL),  # 01.23, Q-01-11
        (SessionStage.CHECKIN, Event.QUESTION_ASKED),  # 01.23, Q-01-11
    ],
)
def test_section4_unexpected_transition_is_refused(stage: SessionStage, event: Event) -> None:
    has_gaps = True if event is Event.GOAL_CONFIRMED else None
    with pytest.raises(InvalidTransition, match=f"{stage}.*{event}"):
        transition(_session(stage), event, has_gaps=has_gaps)


@pytest.mark.parametrize(
    ("stage", "event", "has_gaps"),
    [
        (stage, event, has)
        for stage, event in product(SessionStage, Event)
        for has in ([True, False] if event is Event.GOAL_CONFIRMED else [None])
    ],
)
def test_section4_every_combination_of_stage_and_event_follows_the_table(
    stage: SessionStage, event: Event, has_gaps: bool | None
) -> None:
    """Exhaustive: anything not in the table, leaving COMPLETED and CHECKIN included, is refused."""
    if event is Event.GOAL_CONFIRMED:
        expected = (GAPS if has_gaps else PLAN) if stage is GOAL else None
    else:
        expected = ALLOWED.get((stage, event))
    if expected is None:
        with pytest.raises(InvalidTransition):
            transition(_session(stage), event, has_gaps=has_gaps)
    else:
        assert transition(_session(stage), event, has_gaps=has_gaps).stage is expected


@pytest.mark.parametrize("stage", list(SessionStage))
def test_section4_allowed_events_match_the_table(stage: SessionStage) -> None:
    expected = {event for (source, event) in ALLOWED if source is stage}
    if stage is GOAL:
        expected.add(Event.GOAL_CONFIRMED)
    assert allowed_events(stage) == expected


def test_rn514_back_to_goal_is_only_allowed_in_gaps_and_plan() -> None:
    stages = {s for s in SessionStage if Event.BACK_TO_GOAL in allowed_events(s)}
    assert stages == {GAPS, PLAN}


def test_section4_transition_does_not_change_the_original_session() -> None:
    original = _session(GAPS, 1)
    following = transition(original, Event.QUESTION_ASKED)
    assert (original.questions_asked, following.questions_asked) == (1, 2)
    assert (following.id, following.account_id) == (original.id, original.account_id)


@pytest.mark.parametrize(
    ("name", "value"),
    [("questions_asked", -1), ("questions_asked", True), ("id", ""), ("account_id", " ")],
)
def test_section4_session_with_an_invalid_value_is_rejected(name: str, value: object) -> None:
    with pytest.raises(ValueError, match=name):
        dataclasses.replace(_session(), **{name: value})  # type: ignore[arg-type]


class SessionMachine(RuleBasedStateMachine):
    """Any sequence of events: expected transitions move forward, the others are refused."""

    def __init__(self) -> None:
        super().__init__()
        self.session = new_analysis_session(id="session-1", account_id="account-1")

    @rule(event=st.sampled_from(list(Event)), has_gaps=st.booleans())
    def apply(self, event: Event, has_gaps: bool) -> None:
        before = self.session
        if event is Event.GOAL_CONFIRMED:
            expected = (GAPS if has_gaps else PLAN) if before.stage is GOAL else None
            has: bool | None = has_gaps
        else:
            expected = ALLOWED.get((before.stage, event))
            has = None
        if expected is None:
            with pytest.raises(InvalidTransition):
                transition(before, event, has_gaps=has)
            return
        self.session = transition(before, event, has_gaps=has)
        assert self.session.stage is expected
        if event is Event.QUESTION_ASKED:
            assert self.session.questions_asked == before.questions_asked + 1
        elif event is Event.BACK_TO_GOAL:
            assert self.session.questions_asked == 0
        else:
            assert self.session.questions_asked == before.questions_asked

    @invariant()
    def valid_state(self) -> None:
        assert self.session.stage in SessionStage
        assert self.session.questions_asked >= 0
        assert self.session.stage not in (SessionStage.COMPLETED, SessionStage.CHECKIN)
        if self.session.stage in (RESUME, GOAL):
            assert self.session.questions_asked == 0


test_section4_property_any_sequence_of_events_keeps_a_valid_state = SessionMachine.TestCase
