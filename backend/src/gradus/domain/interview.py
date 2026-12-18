"""Interview: next question, answer classification and end of the interview
(RN-507, RN-508, RN-510, RN-511).

Task 01.14 brings the next gap and the end by the question limit, the person's request and the
lack of gaps. Task 01.15 classifies the answer against the target matrix (RN-510 steps 1 to 6,
RN-509, RN-511, RN-512). Task 01.16 applies the classification to the gap map and the
assessments (RN-510 steps 1, 3, 4, 5 and 6); step 2 comes in task 01.17. Condition (a) of
RN-508, with the answer to Q-01-7 (issue #2), comes in task 01.18. The limit (`MAX_QUESTIONS`)
is a section 13 parameter and reaches the domain as an argument. Standard library only.
"""

from dataclasses import dataclass, replace
from enum import StrEnum

from gradus.domain.evidence import (
    AcceptedLevel,
    TextSource,
    accept_level_in_matrix,
    answer_excerpt_in_message,
    example_supports_level,
)
from gradus.domain.gaps import GapMap, sort_gaps
from gradus.domain.models import (
    CompetencyAssessment,
    Evidence,
    EvidenceOrigin,
    Gap,
    GapType,
    KnowledgeClaim,
    Matrix,
    StructuredAnswer,
)


class InterviewEndReason(StrEnum):
    """RN-508: why the interview ends, checked in this order when several hold at once.

    The order is a plan choice, not the rule's: no gaps first (nothing was asked), then the
    limit (b), then the person's request (c). Condition (a), in task 01.18, goes right after
    NO_GAPS.
    """

    NO_GAPS = "NO_GAPS"
    QUESTION_LIMIT = "QUESTION_LIMIT"
    PERSON_REQUEST = "PERSON_REQUEST"


class ClassificationType(StrEnum):
    """RN-510: the classification of the person's answer."""

    INFORMATION = "INFORMATION"
    EVIDENCE = "EVIDENCE"
    COMPETENCY = "COMPETENCY"
    PENDING = "PENDING"
    UNCLASSIFIED = "UNCLASSIFIED"


CURRENT_MESSAGE_SOURCE_ID = "message_current"
"""Key of `classify_answer`'s `sources` that holds the anonymized message being classified: the
source of the conversation evidence that the answer creates (RN-509, RN-302)."""

_KINDS_WITH_LEVEL = frozenset({ClassificationType.INFORMATION, ClassificationType.COMPETENCY})


@dataclass(frozen=True, kw_only=True)
class Classification:
    """RN-510: the classification result.

    - `kind`: INFORMATION (step 2), COMPETENCY (steps 3 and 5), EVIDENCE (step 4), PENDING
      (steps 1 and 6) or UNCLASSIFIED (step 6, waiting for the follow-up).
    - `follow_up`: whether to ask the follow-up question; true only with UNCLASSIFIED (step 6,
      RN-511).
    - `accepted_level`: the level accepted against the matrix (RN-304) in steps 2 and 3, 0
      included; None in the other steps. INFORMATION always has one.
    - `accepted_evidence`: the conversation evidence accepted in steps 2 and 3 (RN-512). Empty
      with accepted level 0: by Q-01-6, option (A), "accepted" means level 1 or above.
    - `indicator_id`: the matrix indicator that justifies `accepted_level` when it is 1 or above;
      None otherwise.

    A level of 1 or above needs accepted evidence (RN-301) and the indicator (RN-304).
    """

    kind: ClassificationType
    follow_up: bool
    accepted_level: int | None
    accepted_evidence: tuple[AcceptedLevel, ...]
    indicator_id: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", ClassificationType(self.kind))
        if not isinstance(self.follow_up, bool):
            raise ValueError(f"follow_up must be true or false: {self.follow_up!r}")
        if self.follow_up is not (self.kind is ClassificationType.UNCLASSIFIED):
            raise ValueError("RN-511: follow_up is true exactly when the kind is UNCLASSIFIED")
        level = self.accepted_level
        if level is not None and (isinstance(level, bool) or not isinstance(level, int)):
            raise ValueError(f"accepted_level must be an integer or None: {level!r}")
        if level is not None and self.kind not in _KINDS_WITH_LEVEL:
            raise ValueError(f"RN-510: {self.kind} has no accepted level")
        if level is None and self.kind is ClassificationType.INFORMATION:
            raise ValueError("RN-510, step 2: INFORMATION needs the accepted level")
        if not isinstance(self.accepted_evidence, tuple) or not all(
            isinstance(item, AcceptedLevel) for item in self.accepted_evidence
        ):
            raise ValueError("accepted_evidence must be a tuple of AcceptedLevel")
        if self.indicator_id is not None and not isinstance(self.indicator_id, str):
            raise ValueError(f"indicator_id must be text or None: {self.indicator_id!r}")
        if level is not None and level >= 1:
            if not self.accepted_evidence:
                raise ValueError(f"RN-301: accepted level {level} without accepted evidence")
            if self.indicator_id is None:
                raise ValueError(f"RN-304: accepted level {level} without an indicator")
        elif self.accepted_evidence or self.indicator_id is not None:
            raise ValueError("Q-01-6 (A): evidence and indicator come only with level 1 or above")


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


def _require_count(name: str, value: object, minimum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer of at least {minimum}: {value!r}")


def _conversation_level(
    *,
    gap: Gap,
    matrix: Matrix,
    answer: StructuredAnswer,
    message: str | None,
    evidence_id: str,
    min_evidence_words_for_level: int,
) -> AcceptedLevel | None:
    """RN-509 and RN-305: the level accepted for the answer's example, or None without a valid
    example.

    The example is valid when the excerpt is found in the message (`answer_excerpt_in_message`,
    which also refuses `has_example` false and a missing example) and the example supports a
    level (RN-305: COURSE and OTHER do not). The level is accepted against the target matrix
    (RN-304, `accept_level_in_matrix`): `GEN_n`, an indicator of another competency or no
    indicator gives level 0.
    """
    if message is None or not example_supports_level(answer.example):
        return None
    position = answer_excerpt_in_message(answer, message)
    if position is None:
        return None
    start, end = position
    evidence = Evidence(
        id=evidence_id,
        origin=EvidenceOrigin.CONVERSATION,
        excerpt=answer.excerpt,
        source_id=CURRENT_MESSAGE_SOURCE_ID,
        start=start,
        end=end,
        example=answer.example,
    )
    return accept_level_in_matrix(
        matrix,
        gap.competency_id,
        proposed_level=answer.proposed_level,
        indicator_id=answer.indicator_id,
        evidence=(evidence,),
        sources={
            CURRENT_MESSAGE_SOURCE_ID: TextSource(origin=EvidenceOrigin.CONVERSATION, text=message)
        },
        min_evidence_words_for_level=min_evidence_words_for_level,
    )


def classify_answer(
    *,
    gap: Gap,
    matrix: Matrix,
    answer: StructuredAnswer | None,
    evidence: tuple[AcceptedLevel, ...],
    sources: dict[str, str],
    evidence_id: str,
    skipped: bool,
    min_evidence_words_for_level: int,
    max_follow_ups: int,
) -> Classification:
    """RN-510, steps 1 to 6, with RN-509, RN-511 and RN-512: classifies the answer for a gap.

    The first step that holds wins:

    1. The person skipped → PENDING.
    2. Valid example and accepted level ≥ expected → INFORMATION, with the evidence, the level
       and the indicator.
    3. Valid example and accepted level < expected → COMPETENCY, with the accepted level, 0
       included. The evidence and the indicator are returned only from level 1 on (Q-01-6,
       option (A)). There is no follow-up: RN-510 only follows up a vague answer.
    4. No valid example and `knowledge_claim` YES → EVIDENCE.
    5. No valid example and `knowledge_claim` NO → COMPETENCY.
    6. Vague answer (`knowledge_claim` UNDETERMINED without a valid example, or `answer` None,
       the invalid schema after the retry, RN-509): UNCLASSIFIED with a follow-up while
       `gap.follow_ups` is below `max_follow_ups` (RN-511); PENDING otherwise.

    The example is checked against `sources[CURRENT_MESSAGE_SOURCE_ID]`, the anonymized message;
    without that key there is no valid example. `evidence` is not read: the conversation
    evidence is built here from the answer (Q-01-1, option (A)), with the id `evidence_id` given
    by the caller (for example, the message id), so two answers about the same competency never
    share an id, even after RN-514 resets the follow-ups. An answer for another
    competency is a programming error (`ValueError`; the stage 6 adapter treats it as an invalid
    schema). Parameters come from the caller, read from `config.py`.
    """
    if not isinstance(gap, Gap):
        raise ValueError(f"gap must be a Gap: {type(gap).__name__}")
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")
    if answer is not None and not isinstance(answer, StructuredAnswer):
        raise ValueError(f"answer must be a StructuredAnswer or None: {type(answer).__name__}")
    if answer is not None and answer.competency_id != gap.competency_id:
        raise ValueError(
            f"answer for competency {answer.competency_id!r} given to the gap of "
            f"{gap.competency_id!r}"
        )
    if not isinstance(evidence, tuple) or not all(
        isinstance(item, AcceptedLevel) for item in evidence
    ):
        raise ValueError("evidence must be a tuple of AcceptedLevel")
    if not isinstance(sources, dict) or not all(
        isinstance(key, str) and isinstance(text, str) for key, text in sources.items()
    ):
        raise ValueError("sources must be a {source_id: text} dict")
    if not isinstance(evidence_id, str) or not evidence_id.strip():
        raise ValueError(f"evidence_id must be a non-empty string: {evidence_id!r}")
    if not isinstance(skipped, bool):
        raise ValueError(f"skipped must be true or false: {skipped!r}")
    _require_count("min_evidence_words_for_level", min_evidence_words_for_level, 1)
    _require_count("max_follow_ups", max_follow_ups, 0)

    # Step 1.
    if skipped:
        return Classification(
            kind=ClassificationType.PENDING,
            follow_up=False,
            accepted_level=None,
            accepted_evidence=(),
        )

    accepted = None
    if answer is not None:
        accepted = _conversation_level(
            gap=gap,
            matrix=matrix,
            answer=answer,
            message=sources.get(CURRENT_MESSAGE_SOURCE_ID),
            evidence_id=evidence_id,
            min_evidence_words_for_level=min_evidence_words_for_level,
        )

    # Steps 2 and 3.
    if answer is not None and accepted is not None:
        linked = accepted.level >= 1
        return Classification(
            kind=(
                ClassificationType.INFORMATION
                if accepted.level >= gap.expected_level
                else ClassificationType.COMPETENCY
            ),
            follow_up=False,
            accepted_level=accepted.level,
            accepted_evidence=(accepted,) if linked else (),
            indicator_id=answer.indicator_id if linked else None,
        )

    # Steps 4 and 5.
    if answer is not None and answer.knowledge_claim is KnowledgeClaim.YES:
        return Classification(
            kind=ClassificationType.EVIDENCE,
            follow_up=False,
            accepted_level=None,
            accepted_evidence=(),
        )
    if answer is not None and answer.knowledge_claim is KnowledgeClaim.NO:
        return Classification(
            kind=ClassificationType.COMPETENCY,
            follow_up=False,
            accepted_level=None,
            accepted_evidence=(),
        )

    # Step 6.
    if gap.follow_ups < max_follow_ups:
        return Classification(
            kind=ClassificationType.UNCLASSIFIED,
            follow_up=True,
            accepted_level=None,
            accepted_evidence=(),
        )
    return Classification(
        kind=ClassificationType.PENDING,
        follow_up=False,
        accepted_level=None,
        accepted_evidence=(),
    )


def _assessment_after_step_3(
    old: CompetencyAssessment | None,
    competency_id: str,
    classification: Classification,
    new_level: int,
    level_rose: bool,
) -> CompetencyAssessment:
    """RN-510, step 3, and RN-301: links the accepted evidence to the competency's assessment.

    The assessment takes the new level and, when the level rose, the accepted indicator, which is
    the one that justifies it (RN-304); otherwise it keeps its own. Without an assessment, the
    competency was at level 0 (RN-301) and one is created.
    """
    new_ids = tuple(
        item.id for accepted in classification.accepted_evidence for item in accepted.valid_evidence
    )
    if old is None:
        return CompetencyAssessment(
            competency_id=competency_id,
            current_level=new_level,
            evidence_ids=new_ids,
            indicator_id=classification.indicator_id,
        )
    return replace(
        old,
        current_level=new_level,
        evidence_ids=old.evidence_ids + new_ids,
        indicator_id=classification.indicator_id if level_rose else old.indicator_id,
    )


def apply_classification(
    map: GapMap,
    assessments: dict[str, CompetencyAssessment],
    competency_id: str,
    classification: Classification,
    matrix: Matrix,
) -> tuple[GapMap, dict[str, CompetencyAssessment]]:
    """RN-510, steps 1, 3, 4, 5 and 6, on the gap map and the assessments (task 01.16).

    - Step 3 (COMPETENCY with an accepted level): the current level becomes the highest of the
      current and the accepted one, the distance is recalculated and the type is COMPETENCY.
      With accepted level 1 or above the evidence is linked to the assessment (RN-301, Q-01-6
      (A)); with level 0 nothing is linked.
    - Steps 1, 4, 5 and 6 (PENDING, EVIDENCE, COMPETENCY without level): only the type changes.
    - Step 6 with a follow-up (UNCLASSIFIED): the gap stays UNCLASSIFIED with one more follow-up
      (RN-511).

    INFORMATION (step 2) is refused with ValueError until task 01.17 (Q-01-5). The map must be
    of `matrix`, same ID and version (RN-410); the gaps are reordered (RN-505). The input is
    not changed.
    """
    if not isinstance(map, GapMap):
        raise ValueError(f"map must be a GapMap: {type(map).__name__}")
    if not isinstance(assessments, dict):
        raise ValueError(f"assessments must be a dict: {type(assessments).__name__}")
    for key, value in assessments.items():
        if not isinstance(value, CompetencyAssessment) or value.competency_id != key:
            raise ValueError(f"assessments must map each competency to its assessment: {key!r}")
    if not isinstance(competency_id, str):
        raise ValueError(f"competency_id must be a string: {type(competency_id).__name__}")
    if not isinstance(classification, Classification):
        raise ValueError(
            f"classification must be a Classification: {type(classification).__name__}"
        )
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")
    if (map.matrix_id, map.matrix_version) != (matrix.id, matrix.version):
        raise ValueError(
            f"RN-410: the map is of matrix {map.matrix_id} {map.matrix_version}, "
            f"not {matrix.id} {matrix.version}"
        )
    if classification.kind is ClassificationType.INFORMATION:
        raise ValueError("INFORMATION classification is only applied from task 01.17 (Q-01-5)")

    gap_index = next(
        (i for i, gap in enumerate(map.gaps) if gap.competency_id == competency_id), None
    )
    if gap_index is None:
        raise ValueError(f"competency {competency_id!r} is not in the gap map")
    gap = map.gaps[gap_index]
    new_assessments = dict(assessments)

    if classification.kind is ClassificationType.UNCLASSIFIED:
        new_gap = replace(gap, follow_ups=gap.follow_ups + 1)
    elif classification.kind is ClassificationType.COMPETENCY and classification.accepted_level:
        new_level = max(gap.current_level, classification.accepted_level)
        new_gap = replace(
            gap,
            current_level=new_level,
            distance=gap.expected_level - new_level,
            kind=GapType.COMPETENCY,
        )
        new_assessments[competency_id] = _assessment_after_step_3(
            assessments.get(competency_id),
            competency_id,
            classification,
            new_level,
            level_rose=new_level > gap.current_level,
        )
    else:
        new_gap = replace(gap, kind=GapType(classification.kind.value))

    new_gaps = list(map.gaps)
    new_gaps[gap_index] = new_gap
    return replace(map, gaps=sort_gaps(new_gaps, matrix)), new_assessments
