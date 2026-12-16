"""Session state machine (section 4, `Session.stage`): the flow of stages 1 to 4.

Transitions live in the domain, in a single table; whoever composes the application only applies
events and asks which ones are allowed. COMPLETED and the check-in session come later, per
Q-01-11 (issue #2): until then, no event leaves or reaches those stages. Standard library only.
"""

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final

from gradus.domain.models import SessionStage


class Event(StrEnum):
    """What makes the session change stage."""

    PROFILE_CONFIRMED = "PROFILE_CONFIRMED"
    GOAL_CONFIRMED = "GOAL_CONFIRMED"
    QUESTION_ASKED = "QUESTION_ASKED"
    INTERVIEW_ENDED = "INTERVIEW_ENDED"
    BACK_TO_GOAL = "BACK_TO_GOAL"
    SESSION_COMPLETED = "SESSION_COMPLETED"
    START_CHECKIN = "START_CHECKIN"
    CHANGE_GOAL = "CHANGE_GOAL"


class InvalidTransition(ValueError):
    """The event is not expected at the session's current stage.

    It is a `ValueError`, like the domain's other input errors; whoever only wants to tell a
    refused transition apart from an unknown event catches this class.
    """

    def __init__(self, stage: SessionStage, event: Event) -> None:
        super().__init__(f"unexpected transition: {stage} with {event}")
        self.stage = stage
        self.event = event


_TRANSITIONS: Final[Mapping[tuple[SessionStage, Event], SessionStage]] = MappingProxyType(
    {
        (SessionStage.RESUME, Event.PROFILE_CONFIRMED): SessionStage.GOAL,
        # GOAL_CONFIRMED goes to GAPS or PLAN, depending on `has_gaps`.
        (SessionStage.GOAL, Event.GOAL_CONFIRMED): SessionStage.GAPS,
        (SessionStage.GAPS, Event.QUESTION_ASKED): SessionStage.GAPS,
        (SessionStage.GAPS, Event.INTERVIEW_ENDED): SessionStage.PLAN,
        (SessionStage.GAPS, Event.BACK_TO_GOAL): SessionStage.GOAL,
        (SessionStage.PLAN, Event.BACK_TO_GOAL): SessionStage.GOAL,
        (SessionStage.PLAN, Event.SESSION_COMPLETED): SessionStage.COMPLETED,
        (SessionStage.COMPLETED, Event.BACK_TO_GOAL): SessionStage.GOAL,  # RN-514
        (SessionStage.COMPLETED, Event.START_CHECKIN): SessionStage.CHECKIN,  # RN-705
        (SessionStage.CHECKIN, Event.CHANGE_GOAL): SessionStage.GOAL,  # RN-708
    }
)


@dataclass(frozen=True, kw_only=True)
class Session:
    """Section 4. One run of stages 1 to 4 for an account."""

    id: str
    account_id: str
    stage: SessionStage
    questions_asked: int = 0

    def __post_init__(self) -> None:
        for name in ("id", "account_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty text: {value!r}")
        object.__setattr__(self, "stage", SessionStage(self.stage))
        if (
            not isinstance(self.questions_asked, int)
            or isinstance(self.questions_asked, bool)
            or self.questions_asked < 0
        ):
            raise ValueError(
                f"questions_asked must be a non-negative integer: {self.questions_asked!r}"
            )


def new_analysis_session(*, id: str, account_id: str) -> Session:
    """A new analysis session: starts at the resume (stage 1), with no questions asked."""
    return Session(id=id, account_id=account_id, stage=SessionStage.RESUME, questions_asked=0)


def new_checkin_session(*, id: str, account_id: str) -> Session:
    """A new check-in session: starts at CHECKIN (stage 12), with no questions asked."""
    return Session(id=id, account_id=account_id, stage=SessionStage.CHECKIN, questions_asked=0)


def allowed_events(stage: SessionStage) -> frozenset[Event]:
    """Events the stage accepts, so the API and the interface do not copy the rule.

    For instance, going back to the goal (RN-514) only shows up in GAPS and PLAN.
    """
    stage = SessionStage(stage)
    return frozenset(event for source, event in _TRANSITIONS if source is stage)


def transition(session: Session, event: Event, *, has_gaps: bool | None = None) -> Session:
    """Applies an event and returns the next session; the original does not change.

    - RN-309: RESUME + PROFILE_CONFIRMED → GOAL.
    - RN-508: GOAL + GOAL_CONFIRMED → GAPS, or PLAN when there are no gaps (stage 3 is
      skipped). `has_gaps` says whether the list of gaps computed against the target rung is not
      empty, the literal reading of "no gaps"; it is not "there is a HIGH gap to ask about"
      (condition (a), task 01.18). It is required for this event and forbidden for the others.
    - RN-511: GAPS + QUESTION_ASKED → GAPS, with one more question (follow-up included).
      Whether the interview is over is decided elsewhere, by the RN-508 conditions.
    - RN-508: GAPS + INTERVIEW_ENDED → PLAN.
    - RN-514: GAPS or PLAN or COMPLETED + BACK_TO_GOAL → GOAL, and `questions_asked` starts over.
    - RN-705: PLAN + SESSION_COMPLETED → COMPLETED. COMPLETED + START_CHECKIN → CHECKIN.
    - RN-708: CHECKIN + CHANGE_GOAL → GOAL, and `questions_asked` starts over.

    Any other combination raises `InvalidTransition`.
    """
    event = Event(event)
    if event is Event.GOAL_CONFIRMED:
        if not isinstance(has_gaps, bool):
            raise ValueError(
                "GOAL_CONFIRMED requires has_gaps True or False "
                f"(RN-508: without gaps, stage 3 is skipped): {has_gaps!r}"
            )
    elif has_gaps is not None:
        raise ValueError(f"has_gaps only applies to GOAL_CONFIRMED, not to {event}")

    next_stage = _TRANSITIONS.get((session.stage, event))
    if next_stage is None:
        raise InvalidTransition(session.stage, event)
    if event is Event.GOAL_CONFIRMED and not has_gaps:
        next_stage = SessionStage.PLAN
    questions = session.questions_asked
    if event is Event.QUESTION_ASKED:
        questions += 1
    elif event in (Event.BACK_TO_GOAL, Event.CHANGE_GOAL):
        questions = 0
    return dataclasses.replace(session, stage=next_stage, questions_asked=questions)
