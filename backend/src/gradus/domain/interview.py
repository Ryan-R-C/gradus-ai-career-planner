"""Interview: next question and end of the interview (RN-507, RN-508, RN-511).

Task 01.14 brings the next gap and the end by the question limit, the person's request and the
lack of gaps. Condition (a) of RN-508, with the answer to Q-01-7 (issue #2), comes in task
01.18, and the classification of the answer in task 01.15. The limit (`MAX_QUESTIONS`) is a
section 13 parameter and reaches the domain as an argument. Standard library only.
"""

from enum import StrEnum

from gradus.domain.gaps import GapMap
from gradus.domain.models import Gap, GapType


class InterviewEndReason(StrEnum):
    """RN-508: why the interview ends, checked in this order when several hold at once.

    The order is a plan choice, not the rule's: no gaps first (nothing was asked), then the
    limit (b), then the person's request (c). Condition (a), in task 01.18, goes right after
    NO_GAPS.
    """

    NO_GAPS = "NO_GAPS"
    QUESTION_LIMIT = "QUESTION_LIMIT"
    PERSON_REQUEST = "PERSON_REQUEST"


def _require_gap_map(gap_map: object) -> GapMap:
    if not isinstance(gap_map, GapMap):
        raise ValueError(f"gap_map must be a GapMap: {type(gap_map).__name__}")
    return gap_map


def next_gap(gap_map: GapMap) -> Gap | None:
    """RN-507: the first UNCLASSIFIED gap in the map's order (RN-505), or None, in stage 3.

    The map keeps the RN-505 order (`compute_gaps` and `sort_gaps`). A gap waiting for its
    follow-up is still UNCLASSIFIED (tasks 01.15 and 01.16), so it stays the next one (RN-511);
    a skipped gap is PENDING and is not asked again in stage 3 (the check-in, in stage 12, may
    ask it again). The LLM only words the question.
    """
    for gap in _require_gap_map(gap_map).gaps:
        if gap.kind is GapType.UNCLASSIFIED:
            return gap
    return None


def interview_end_reason(
    gap_map: GapMap, *, questions_asked: int, wants_to_stop: bool, max_questions: int
) -> InterviewEndReason | None:
    """RN-508 (b) and (c), and stage 3 skipped without gaps: why the interview ends, or None.

    Order when several hold: no gaps (nothing was asked), then (b) `questions_asked` reached
    `max_questions`, then (c) the person asked to stop. `questions_asked` counts every question,
    follow-ups included (RN-511), so the limit holds even for a gap waiting for its follow-up.
    Condition (a) comes in task 01.18. Until then, a map whose gaps are all classified, below
    the limit and without a request, returns None while `next_gap` also returns None: the
    caller must not loop waiting for a next question.
    """
    gap_map = _require_gap_map(gap_map)
    if (
        isinstance(questions_asked, bool)
        or not isinstance(questions_asked, int)
        or questions_asked < 0
    ):
        raise ValueError(f"questions_asked must be an integer of at least 0: {questions_asked!r}")
    if isinstance(max_questions, bool) or not isinstance(max_questions, int) or max_questions < 1:
        raise ValueError(f"max_questions must be an integer of at least 1: {max_questions!r}")
    if not isinstance(wants_to_stop, bool):
        raise ValueError(f"wants_to_stop must be true or false: {wants_to_stop!r}")
    if not gap_map.gaps:
        return InterviewEndReason.NO_GAPS
    if questions_asked >= max_questions:
        return InterviewEndReason.QUESTION_LIMIT
    if wants_to_stop:
        return InterviewEndReason.PERSON_REQUEST
    return None
