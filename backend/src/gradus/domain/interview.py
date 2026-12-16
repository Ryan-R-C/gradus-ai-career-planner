"""Interview: next question, answer classification and end of the interview
(RN-507, RN-508, RN-510, RN-511).

Task 01.14 brings the next gap and the end by the question limit, the person's request and the
lack of gaps. Task 01.15 classifies the answer (RN-510, RN-509, RN-511). Task 01.16 applies the
classification to the gap map (RN-510 steps 1, 3, 4, 5 and 6). Condition (a) of RN-508, with the
answer to Q-01-7 (issue #2), comes in task 01.18. The limit (`MAX_QUESTIONS`) is a
section 13 parameter and reaches the domain as an argument. Standard library only.
"""

from dataclasses import dataclass
from enum import StrEnum

from gradus.domain.evidence import (
    AcceptedLevel,
    TextSource,
    accept_generic_level,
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


@dataclass(frozen=True, kw_only=True)
class Classification:
    """RN-510: the classification result.

    - `kind`: the classification type (INFORMATION, EVIDENCE, COMPETENCY, PENDING, UNCLASSIFIED).
    - `follow_up`: whether to ask a follow-up question (RN-511).
    - `accepted_level`: the accepted level from evidence (RN-304), or None if not applicable.
    - `accepted_evidence`: the valid evidence that was accepted, empty if none.
    """

    kind: ClassificationType
    follow_up: bool
    accepted_level: int | None
    accepted_evidence: tuple[AcceptedLevel, ...]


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


def classify_answer(
    *,
    gap: Gap,
    matrix: Matrix,
    answer: StructuredAnswer | None,
    evidence: tuple[AcceptedLevel, ...],
    sources: dict[str, str],
    skipped: bool,
    min_evidence_words_for_level: int,
    max_follow_ups: int,
) -> Classification:
    """RN-510: classifies the person's answer for a gap.

    Steps (RN-510):
    1. If the gap is for another competency → PENDING (error).
    2. If there's no valid schema (answer is None or lacks required fields) → INFORMATION.
    3. If there's a valid example at expected level → INFORMATION, follow-up=0.
    4. If there's a valid example below expected level → COMPETENCY,
       follow-up = max_follow_ups - questions_asked.
    5. If no example and declares knows → EVIDENCE.
    6. If no example and doesn't know → COMPETENCY.
    7. If vague with follow-up available → asks for follow-up (UNCLASSIFIED).
    8. If vague without follow-up → PENDING.

    Args:
        gap: The gap being answered.
        matrix: The matrix defining indicators and levels.
        answer: The structured answer from the person, or None if invalid/missing.
        evidence: The accepted levels from evidence verification (RN-304).
        sources: Mapping of source_id to anonymized text (resume or conversation messages).
        skipped: Whether the person skipped the question.
        min_evidence_words_for_level: Minimum words for evidence to support level > 1 (RN-303).
        max_follow_ups: Maximum follow-up questions allowed (RN-511).

    Returns:
        Classification with kind, follow_up, accepted_level, accepted_evidence.
    """
    if not isinstance(gap, Gap):
        raise ValueError(f"gap must be a Gap: {type(gap).__name__}")
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")
    if answer is not None and not isinstance(answer, StructuredAnswer):
        raise ValueError(f"answer must be a StructuredAnswer or None: {type(answer).__name__}")
    if not isinstance(evidence, tuple):
        raise ValueError(f"evidence must be a tuple of AcceptedLevel: {type(evidence).__name__}")
    for item in evidence:
        if not isinstance(item, AcceptedLevel):
            raise ValueError(f"evidence items must be AcceptedLevel: {type(item).__name__}")
    if not isinstance(sources, dict):
        raise ValueError(f"sources must be a dict: {type(sources).__name__}")
    if not isinstance(skipped, bool):
        raise ValueError(f"skipped must be a bool: {skipped!r}")
    if (
        isinstance(min_evidence_words_for_level, bool)
        or not isinstance(min_evidence_words_for_level, int)
        or min_evidence_words_for_level < 1
    ):
        raise ValueError(
            "min_evidence_words_for_level must be an integer of at least 1: "
            f"{min_evidence_words_for_level!r}"
        )
    if (
        isinstance(max_follow_ups, bool)
        or not isinstance(max_follow_ups, int)
        or max_follow_ups < 0
    ):
        raise ValueError(f"max_follow_ups must be an integer of at least 0: {max_follow_ups!r}")

    # Step 1: If the person skipped → PENDING
    if skipped:
        return Classification(
            kind=ClassificationType.PENDING,
            follow_up=False,
            accepted_level=None,
            accepted_evidence=(),
        )

    # Step 2: No valid schema (answer is None or lacks required fields)
    if answer is None or answer.indicator_id is None or answer.proposed_level is None:
        return Classification(
            kind=ClassificationType.INFORMATION,
            follow_up=False,
            accepted_level=None,
            accepted_evidence=(),
        )

    # Check if there's a valid example in the answer
    has_valid_example = False
    accepted_level_for_example: int | None = None
    valid_evidence_for_example: tuple[AcceptedLevel, ...] = ()

    example_supported = (
        answer.has_example and answer.example is not None and example_supports_level(answer.example)
    )
    if example_supported:
        # Find the excerpt position in the message
        # We need the message text - assume it's in sources with key "message_current"
        message_text = sources.get("message_current", "")
        if message_text:
            excerpt_pos = answer_excerpt_in_message(answer, message_text)
            if excerpt_pos is not None:
                # Create evidence from the answer
                evidence_item = Evidence(
                    id=f"ev-{answer.indicator_id}",
                    source_id="message_current",
                    origin=EvidenceOrigin.CONVERSATION,
                    excerpt=answer.excerpt,
                    start=excerpt_pos[0],
                    end=excerpt_pos[1],
                    example=answer.example,
                )

                # Build sources map
                sources_map: dict[str, TextSource] = {}
                for source_id, text in sources.items():
                    origin = EvidenceOrigin.CONVERSATION
                    if source_id == "resume":
                        origin = EvidenceOrigin.RESUME
                    sources_map[source_id] = TextSource(origin=origin, text=text)

                # Check if evidence supports a level
                accepted = accept_generic_level(
                    proposed_level=answer.proposed_level,
                    indicator_id=answer.indicator_id,
                    evidence=(evidence_item,),
                    sources=sources_map,
                    min_evidence_words_for_level=min_evidence_words_for_level,
                )

                if accepted.level > 0:
                    has_valid_example = True
                    accepted_level_for_example = accepted.level
                    valid_evidence_for_example = (accepted,)

    # Step 3: Valid example at or above expected level → INFORMATION, no follow-up
    if (
        has_valid_example
        and accepted_level_for_example is not None
        and accepted_level_for_example >= gap.expected_level
    ):
        return Classification(
            kind=ClassificationType.INFORMATION,
            follow_up=False,
            accepted_level=accepted_level_for_example,
            accepted_evidence=valid_evidence_for_example,
        )

    # Step 4: Valid example below expected level → COMPETENCY,
    # follow-up = max_follow_ups - questions_asked
    if (
        has_valid_example
        and accepted_level_for_example is not None
        and accepted_level_for_example < gap.expected_level
    ):
        follow_ups_remaining = max_follow_ups - gap.follow_ups
        return Classification(
            kind=ClassificationType.COMPETENCY,
            follow_up=follow_ups_remaining > 0,
            accepted_level=accepted_level_for_example,
            accepted_evidence=valid_evidence_for_example,
        )

    # Step 5: No valid example and declares knows (knowledge_claim = YES) → EVIDENCE
    if not has_valid_example and answer.knowledge_claim is KnowledgeClaim.YES:
        return Classification(
            kind=ClassificationType.EVIDENCE,
            follow_up=False,
            accepted_level=None,
            accepted_evidence=(),
        )

    # Step 6: No valid example and doesn't know (knowledge_claim = NO) → COMPETENCY
    if not has_valid_example and answer.knowledge_claim is KnowledgeClaim.NO:
        return Classification(
            kind=ClassificationType.COMPETENCY,
            follow_up=False,
            accepted_level=None,
            accepted_evidence=(),
        )

    # Step 7: Vague (knowledge_claim = UNDETERMINED, no valid example) with follow-up
    # available → UNCLASSIFIED, follow_up=True
    if answer.knowledge_claim is KnowledgeClaim.UNDETERMINED and not has_valid_example:
        follow_ups_remaining = max_follow_ups - gap.follow_ups
        if follow_ups_remaining > 0:
            return Classification(
                kind=ClassificationType.UNCLASSIFIED,
                follow_up=True,
                accepted_level=None,
                accepted_evidence=(),
            )

    # Step 8: Vague without follow-up → PENDING
    return Classification(
        kind=ClassificationType.PENDING,
        follow_up=False,
        accepted_level=None,
        accepted_evidence=(),
    )


def apply_classification(
    map: GapMap,
    assessments: dict[str, CompetencyAssessment],
    competency_id: str,
    classification: Classification,
    matrix: Matrix,
) -> tuple[GapMap, dict[str, CompetencyAssessment]]:
    """RN-510 steps 1, 3, 4, 5 and 6: applies the classification to the gap map and assessments.

    Updates the assessment (level and evidence) and the gap (level, distance, type, follow-ups)
    and reorders the gaps (RN-505).

    Args:
        map: The gap map to update.
        assessments: Dictionary of competency_id -> CompetencyAssessment.
        competency_id: The competency being updated.
        classification: The classification result.
        matrix: The matrix (needed for reordering gaps).

    Returns:
        Tuple of (updated GapMap, updated assessments).

    Raises:
        ValueError: If classification is INFORMATION (until 01.17) or competency not found.
    """
    if not isinstance(map, GapMap):
        raise ValueError(f"map must be a GapMap: {type(map).__name__}")
    if not isinstance(assessments, dict):
        raise ValueError(f"assessments must be a dict: {type(assessments).__name__}")
    for v in assessments.values():
        if not isinstance(v, CompetencyAssessment):
            raise ValueError(f"assessments values must be CompetencyAssessment: {type(v).__name__}")
    if not isinstance(competency_id, str):
        raise ValueError(f"competency_id must be a string: {type(competency_id).__name__}")
    if not isinstance(classification, Classification):
        raise ValueError(
            f"classification must be a Classification: {type(classification).__name__}"
        )
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")

    # Find the gap
    gap_index = None
    for i, gap in enumerate(map.gaps):
        if gap.competency_id == competency_id:
            gap_index = i
            break

    if gap_index is None:
        raise ValueError(f"Competency {competency_id!r} not found in gap map")

    gap = map.gaps[gap_index]

    # Create updated gap based on classification
    new_gaps = list(map.gaps)
    new_assessments = dict(assessments)

    if classification.kind is ClassificationType.COMPETENCY:
        # Step 3 (accepted_level < expected), Step 5 (no example, declares knows → EVIDENCE),
        # Step 6 (no example, doesn't know → COMPETENCY)
        # Update gap: current_level becomes max(current, accepted),
        # distance recalculated, type = COMPETENCY
        new_level = gap.current_level
        if classification.accepted_level is not None:
            new_level = max(gap.current_level, classification.accepted_level)

        new_distance = gap.expected_level - new_level
        new_kind = GapType.COMPETENCY
        new_follow_ups = gap.follow_ups + (1 if classification.follow_up else 0)

        new_gap = Gap(
            competency_id=gap.competency_id,
            current_level=new_level,
            expected_level=gap.expected_level,
            distance=new_distance,
            importance=gap.importance,
            priority=gap.priority,
            order=gap.order,
            kind=new_kind,
            follow_ups=new_follow_ups,
        )
        new_gaps[gap_index] = new_gap

        # Update assessment
        old_assessment = new_assessments.get(competency_id)
        if old_assessment is not None:
            new_evidence_ids = list(old_assessment.evidence_ids)
            if classification.accepted_evidence:
                for accepted in classification.accepted_evidence:
                    for evidence in accepted.valid_evidence:
                        new_evidence_ids.append(evidence.id)
            new_assessments[competency_id] = CompetencyAssessment(
                competency_id=competency_id,
                current_level=new_level,
                evidence_ids=tuple(new_evidence_ids),
                indicator_id=old_assessment.indicator_id,
                has_public_proof=old_assessment.has_public_proof,
                edited_by_person=old_assessment.edited_by_person,
            )

    elif classification.kind is ClassificationType.EVIDENCE:
        # Step 5: No example, declares knows → EVIDENCE
        # Gap type becomes EVIDENCE, follow_ups = 0, distance stays
        new_gap = Gap(
            competency_id=gap.competency_id,
            current_level=gap.current_level,
            expected_level=gap.expected_level,
            distance=gap.distance,
            importance=gap.importance,
            priority=gap.priority,
            order=gap.order,
            kind=GapType.EVIDENCE,
            follow_ups=0,
        )
        new_gaps[gap_index] = new_gap

        # Assessment unchanged (no level change, no evidence accepted)

    elif classification.kind is ClassificationType.INFORMATION:
        # Step 2: Valid example at expected level → INFORMATION, follow_up=False
        # Gap stays INFORMATION, current_level = accepted_level, distance = 0, follow_ups = 0
        new_level = (
            classification.accepted_level
            if classification.accepted_level is not None
            else gap.current_level
        )
        new_distance = 0
        new_kind = GapType.INFORMATION
        new_follow_ups = 0

        new_gap = Gap(
            competency_id=gap.competency_id,
            current_level=new_level,
            expected_level=gap.expected_level,
            distance=new_distance,
            importance=gap.importance,
            priority=gap.priority,
            order=gap.order,
            kind=new_kind,
            follow_ups=new_follow_ups,
        )
        new_gaps[gap_index] = new_gap

        # Update assessment: current_level becomes accepted_level, add accepted evidence
        old_assessment = new_assessments.get(competency_id)
        if old_assessment is not None:
            new_evidence_ids = list(old_assessment.evidence_ids)
            if classification.accepted_evidence:
                for accepted in classification.accepted_evidence:
                    for evidence in accepted.valid_evidence:
                        new_evidence_ids.append(evidence.id)
            new_assessments[competency_id] = CompetencyAssessment(
                competency_id=competency_id,
                current_level=new_level,
                evidence_ids=tuple(new_evidence_ids),
                indicator_id=old_assessment.indicator_id,
                has_public_proof=old_assessment.has_public_proof,
                edited_by_person=old_assessment.edited_by_person,
            )

    elif classification.kind is ClassificationType.PENDING:
        # Step 1 or 8: Gap becomes PENDING
        new_gap = Gap(
            competency_id=gap.competency_id,
            current_level=gap.current_level,
            expected_level=gap.expected_level,
            distance=gap.distance,
            importance=gap.importance,
            priority=gap.priority,
            order=gap.order,
            kind=GapType.PENDING,
            follow_ups=gap.follow_ups,
        )
        new_gaps[gap_index] = new_gap

    elif classification.kind is ClassificationType.UNCLASSIFIED:
        # Step 7: Vague with follow-up available → stays UNCLASSIFIED, follow_ups + 1
        new_gap = Gap(
            competency_id=gap.competency_id,
            current_level=gap.current_level,
            expected_level=gap.expected_level,
            distance=gap.distance,
            importance=gap.importance,
            priority=gap.priority,
            order=gap.order,
            kind=GapType.UNCLASSIFIED,
            follow_ups=gap.follow_ups + 1,
        )
        new_gaps[gap_index] = new_gap

    # Reorder gaps (RN-505)
    new_gaps = list(sort_gaps(new_gaps, matrix))

    new_map = GapMap(
        matrix_id=map.matrix_id,
        matrix_version=map.matrix_version,
        rung_id=map.rung_id,
        gaps=tuple(new_gaps),
    )

    return new_map, new_assessments
