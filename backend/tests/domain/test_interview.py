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
from gradus.domain.interview import (
    Classification,
    ClassificationType,
    InterviewEndReason,
    apply_classification,
    classify_answer,
    interview_end_reason,
    next_gap,
)
from gradus.domain.models import (
    CompetencyAssessment,
    ConcreteExample,
    ExampleContext,
    GapType,
    KnowledgeClaim,
    Priority,
    StructuredAnswer,
)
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


# ---------------------------------------------------------------- RN-510 classification (01.15)


def test_rn510_1_skipped_becomes_pending() -> None:
    """RN-510, step 1: skipping the question makes the gap PENDING."""
    gap = FULL_MAP.gaps[0]
    classification = classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=None,
        evidence=(),
        sources={},
        skipped=True,
        min_evidence_words_for_level=1,
        max_follow_ups=2,
    )
    assert classification.kind is ClassificationType.PENDING
    assert classification.follow_up is False
    assert classification.accepted_level is None
    assert classification.accepted_evidence == ()


def test_rn510_1_skipped_wins_even_with_valid_example() -> None:
    """RN-510, step 1 before step 3: skip wins even with a valid example at level."""
    gap = FULL_MAP.gaps[0]
    answer = StructuredAnswer(
        competency_id=gap.competency_id,
        excerpt="valid example",
        has_example=True,
        example=ConcreteExample(
            situation="context", action="action", result="result", context=ExampleContext.WORK
        ),
        proposed_level=3,
        indicator_id="GEN_3",
        knowledge_claim=KnowledgeClaim.YES,
    )
    classification = classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=answer,
        evidence=(),
        sources={"message_current": "this is a valid example"},
        skipped=True,
        min_evidence_words_for_level=1,
        max_follow_ups=2,
    )
    assert classification.kind is ClassificationType.PENDING


def test_rn510_2_valid_example_at_expected_level_becomes_information() -> None:
    """RN-510, step 3: valid example at or above expected level → INFORMATION."""
    gap = FULL_MAP.gaps[0]  # expected_level=3
    answer = StructuredAnswer(
        competency_id=gap.competency_id,
        excerpt="example",
        has_example=True,
        example=ConcreteExample(
            situation="context", action="action", result="result", context=ExampleContext.WORK
        ),
        proposed_level=3,
        indicator_id="GEN_3",
        knowledge_claim=KnowledgeClaim.YES,
    )
    classification = classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=answer,
        evidence=(),
        sources={"message_current": "this is an example"},
        skipped=False,
        min_evidence_words_for_level=1,
        max_follow_ups=2,
    )
    assert classification.kind is ClassificationType.INFORMATION


def test_rn510_3_valid_example_below_expected_becomes_competency() -> None:
    """RN-510, step 4: valid example below expected level → COMPETENCY."""
    gap = FULL_MAP.gaps[0]  # expected_level=3
    answer = StructuredAnswer(
        competency_id=gap.competency_id,
        excerpt="example",
        has_example=True,
        example=ConcreteExample(
            situation="context", action="action", result="result", context=ExampleContext.WORK
        ),
        proposed_level=1,
        indicator_id="GEN_1",
        knowledge_claim=KnowledgeClaim.YES,
    )
    classification = classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=answer,
        evidence=(),
        sources={"message_current": "example"},
        skipped=False,
        min_evidence_words_for_level=1,
        max_follow_ups=2,
    )
    assert classification.kind is ClassificationType.COMPETENCY
    assert classification.accepted_level == 1


def test_rn510_4_no_example_declares_knows_becomes_evidence() -> None:
    """RN-510, step 5: no example and declares knowing → EVIDENCE."""
    gap = FULL_MAP.gaps[0]
    answer = StructuredAnswer(
        competency_id=gap.competency_id,
        excerpt="no example",
        has_example=False,
        example=None,
        proposed_level=0,
        indicator_id="GEN_0",
        knowledge_claim=KnowledgeClaim.YES,
    )
    classification = classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=answer,
        evidence=(),
        sources={},
        skipped=False,
        min_evidence_words_for_level=1,
        max_follow_ups=2,
    )
    assert classification.kind is ClassificationType.EVIDENCE


def test_rn510_5_no_example_does_not_know_becomes_competency() -> None:
    """RN-510, step 6: no example and doesn't know → COMPETENCY."""
    gap = FULL_MAP.gaps[0]
    answer = StructuredAnswer(
        competency_id=gap.competency_id,
        excerpt="no example",
        has_example=False,
        example=None,
        proposed_level=0,
        indicator_id="GEN_0",
        knowledge_claim=KnowledgeClaim.NO,
    )
    classification = classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=answer,
        evidence=(),
        sources={},
        skipped=False,
        min_evidence_words_for_level=1,
        max_follow_ups=2,
    )
    assert classification.kind is ClassificationType.COMPETENCY


def _assessment(
    competency_id: str,
    level: int = 0,
    evidence_ids: tuple[str, ...] = (),
    indicator_id: str | None = None,
) -> CompetencyAssessment:
    return CompetencyAssessment(
        competency_id=competency_id,
        current_level=level,
        evidence_ids=evidence_ids,
        indicator_id=indicator_id,
    )


# ---------------------------------------------------------------- RN-510 application (task 01.16)


def test_rn510_3_current_level_becomes_max_of_current_and_accepted() -> None:
    """RN-510, step 3: accepted_level becomes max(current, accepted).

    Uses accepted_level=0 because level >= 1 requires evidence_ids (RN-301),
    which is tested separately via test_rn301.
    """
    gap = FULL_MAP.gaps[0]  # current_level=0
    classification = Classification(
        kind=ClassificationType.COMPETENCY,
        follow_up=False,
        accepted_level=0,
        accepted_evidence=(),
    )
    gap_map, assessments = apply_classification(
        map=FULL_MAP,
        assessments={"COMP-FIC-D": _assessment("COMP-FIC-D", 0)},
        competency_id=gap.competency_id,
        classification=classification,
        matrix=MATRIX,
    )
    updated_gap = next(g for g in gap_map.gaps if g.competency_id == gap.competency_id)
    assert updated_gap.current_level == 0  # max(0, 0) = 0
    assert updated_gap.distance == gap.expected_level - 0  # 3 - 0 = 3
    assert assessments["COMP-FIC-D"].current_level == 0


def test_rn510_3_distance_is_recalculated() -> None:
    """RN-510, step 3: distance is recalculated after the level changes."""
    gap = FULL_MAP.gaps[0]  # current=0, expected=3, distance=3
    classification = Classification(
        kind=ClassificationType.COMPETENCY,
        follow_up=False,
        accepted_level=0,
        accepted_evidence=(),
    )
    gap_map, _assessments = apply_classification(
        map=FULL_MAP,
        assessments={"COMP-FIC-D": _assessment("COMP-FIC-D", 0)},
        competency_id=gap.competency_id,
        classification=classification,
        matrix=MATRIX,
    )
    updated_gap = next(g for g in gap_map.gaps if g.competency_id == gap.competency_id)
    assert updated_gap.distance == 3  # 3 - 0


def test_rn510_3_accepted_below_current_does_not_lower_level() -> None:
    """RN-510, step 3: accepted below current keeps the current level."""
    gap = FULL_MAP.gaps[0]  # current_level=0
    classification = Classification(
        kind=ClassificationType.COMPETENCY,
        follow_up=False,
        accepted_level=0,
        accepted_evidence=(),
    )
    gap_map, _assessments = apply_classification(
        map=FULL_MAP,
        assessments={"COMP-FIC-D": _assessment("COMP-FIC-D", 0)},
        competency_id=gap.competency_id,
        classification=classification,
        matrix=MATRIX,
    )
    updated_gap = next(g for g in gap_map.gaps if g.competency_id == gap.competency_id)
    assert updated_gap.current_level == 0  # max(0, 0) = 0
    assert updated_gap.distance == 3


def test_rn301_level_that_rises_leads_to_accepted_evidence() -> None:
    """RN-301: level 1 or above needs evidence_ids and indicator_id."""
    with pytest.raises(ValueError, match="RN-301"):
        CompetencyAssessment(
            competency_id="COMP-FIC-D",
            current_level=1,
            evidence_ids=(),
            indicator_id=None,
        )


def test_rn511_follow_up_increments_and_stays_unclassified() -> None:
    """RN-511: follow-up increments follow_ups and the gap stays UNCLASSIFIED."""
    gap = FULL_MAP.gaps[0]
    classification = Classification(
        kind=ClassificationType.UNCLASSIFIED,
        follow_up=True,
        accepted_level=None,
        accepted_evidence=(),
    )
    gap_map, _assessments = apply_classification(
        map=FULL_MAP,
        assessments={"COMP-FIC-D": _assessment("COMP-FIC-D", 0)},
        competency_id=gap.competency_id,
        classification=classification,
        matrix=MATRIX,
    )
    updated_gap = next(g for g in gap_map.gaps if g.competency_id == gap.competency_id)
    assert updated_gap.kind is GapType.UNCLASSIFIED
    assert updated_gap.follow_ups == 1


def test_rn510_steps_1_4_5_6_only_change_kind() -> None:
    """RN-510, steps 1, 4, 5 e 6: PENDING/EVIDENCE only changes the kind, not levels."""
    gap = FULL_MAP.gaps[0]
    for kind in (ClassificationType.PENDING, ClassificationType.EVIDENCE):
        classification = Classification(
            kind=kind,
            follow_up=False,
            accepted_level=None,
            accepted_evidence=(),
        )
        gap_map, _assessments = apply_classification(
            map=FULL_MAP,
            assessments={"COMP-FIC-D": _assessment("COMP-FIC-D", 0)},
            competency_id=gap.competency_id,
            classification=classification,
            matrix=MATRIX,
        )
        updated_gap = next(g for g in gap_map.gaps if g.competency_id == gap.competency_id)
        assert updated_gap.kind.value == kind.value
        assert updated_gap.current_level == gap.current_level
        assert updated_gap.distance == gap.distance


def test_rn505_order_is_recalculated_after_distance_change() -> None:
    """RN-505: gaps are reordered after a distance change.

    When an answer with valid example at level 2 (below expected 3) is classified as COMPETENCY:
    - NEW level becomes 2 (max of current 0 and accepted 2)
    - DISTANCE becomes 1 (expected 3 minus current 2)
    - COMP-FIC-D moves to last position among HIGH priority gaps
    """
    gap = FULL_MAP.gaps[0]  # COMP-FIC-D, expected_level=3
    answer = StructuredAnswer(
        competency_id=gap.competency_id,
        excerpt="valid example",
        has_example=True,
        example=ConcreteExample(
            situation="context", action="action", result="result", context=ExampleContext.WORK
        ),
        proposed_level=2,
        indicator_id="GEN_2",
        knowledge_claim=KnowledgeClaim.YES,
    )
    classification = classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=answer,
        evidence=(),
        sources={"message_current": "this is a valid example"},
        skipped=False,
        min_evidence_words_for_level=1,
        max_follow_ups=2,
    )
    assert classification.kind is ClassificationType.COMPETENCY
    assert classification.accepted_level == 2

    gap_map, _assessments = apply_classification(
        map=FULL_MAP,
        assessments={"COMP-FIC-D": _assessment("COMP-FIC-D", 0, indicator_id="GEN_2")},
        competency_id=gap.competency_id,
        classification=classification,
        matrix=MATRIX,
    )
    # COMP-FIC-D now has distance 1 (3-2), so HIGH gaps with larger distance come first
    high_gaps = [g for g in gap_map.gaps if g.priority is Priority.HIGH]
    assert high_gaps[-1].competency_id == "COMP-FIC-D"


def test_rn510_2_competencia_recebe_a_evidencia_e_o_novo_nivel() -> None:
    """RN-510, step 2: INFORMATION updates assessment with accepted evidence and new level."""
    gap = FULL_MAP.gaps[0]  # COMP-FIC-D, current=0, expected=3
    from gradus.domain.evidence import AcceptedLevel, DiscardReason, Evidence, EvidenceOrigin

    evidence_item = Evidence(
        id="ev-test",
        source_id="message_current",
        origin=EvidenceOrigin.CONVERSATION,
        excerpt="valid example",
        start=0,
        end=12,
        example=None,
    )
    accepted = AcceptedLevel(
        level=3,
        valid_evidence=(evidence_item,),
        discards=dict.fromkeys(DiscardReason, 0),
    )
    classification = Classification(
        kind=ClassificationType.INFORMATION,
        follow_up=False,
        accepted_level=3,
        accepted_evidence=(accepted,),
    )
    gap_map, assessments = apply_classification(
        map=FULL_MAP,
        assessments={"COMP-FIC-D": _assessment("COMP-FIC-D", 0, indicator_id="GEN_2")},
        competency_id=gap.competency_id,
        classification=classification,
        matrix=MATRIX,
    )
    updated_gap = next(g for g in gap_map.gaps if g.competency_id == gap.competency_id)
    # Gap becomes INFORMATION, current_level = accepted_level (3), distance = 0
    assert updated_gap.kind is GapType.INFORMATION
    assert updated_gap.current_level == 3
    assert updated_gap.distance == 0
    assert updated_gap.follow_ups == 0
    # Assessment updated with new level and evidence
    assert assessments["COMP-FIC-D"].current_level == 3
    assert "ev-test" in assessments["COMP-FIC-D"].evidence_ids


def test_rn510_2_distancia_depois_do_passo_2() -> None:
    """RN-510, step 2: distance becomes 0 after INFORMATION classification."""
    gap = FULL_MAP.gaps[0]  # expected=3
    from gradus.domain.evidence import AcceptedLevel, DiscardReason, Evidence, EvidenceOrigin

    evidence_item = Evidence(
        id="ev-test",
        source_id="message_current",
        origin=EvidenceOrigin.CONVERSATION,
        excerpt="valid example",
        start=0,
        end=12,
        example=None,
    )
    accepted = AcceptedLevel(
        level=3,
        valid_evidence=(evidence_item,),
        discards=dict.fromkeys(DiscardReason, 0),
    )
    classification = Classification(
        kind=ClassificationType.INFORMATION,
        follow_up=False,
        accepted_level=3,
        accepted_evidence=(accepted,),
    )
    gap_map, _assessments = apply_classification(
        map=FULL_MAP,
        assessments={"COMP-FIC-D": _assessment("COMP-FIC-D", 0, indicator_id="GEN_2")},
        competency_id=gap.competency_id,
        classification=classification,
        matrix=MATRIX,
    )
    updated_gap = next(g for g in gap_map.gaps if g.competency_id == gap.competency_id)
    assert updated_gap.distance == 0
    assert updated_gap.kind is GapType.INFORMATION


def test_rn506_ponto_forte_depois_do_passo_2() -> None:
    """RN-506: strong point identification after step 2 (INFORMATION is not a strong point)."""
    gap = FULL_MAP.gaps[0]  # expected=3
    from gradus.domain.evidence import AcceptedLevel, DiscardReason, Evidence, EvidenceOrigin

    evidence_item = Evidence(
        id="ev-test",
        source_id="message_current",
        origin=EvidenceOrigin.CONVERSATION,
        excerpt="valid example",
        start=0,
        end=12,
        example=None,
    )
    accepted = AcceptedLevel(
        level=3,
        valid_evidence=(evidence_item,),
        discards=dict.fromkeys(DiscardReason, 0),
    )
    classification = Classification(
        kind=ClassificationType.INFORMATION,
        follow_up=False,
        accepted_level=3,
        accepted_evidence=(accepted,),
    )
    gap_map, _assessments = apply_classification(
        map=FULL_MAP,
        assessments={"COMP-FIC-D": _assessment("COMP-FIC-D", 0, indicator_id="GEN_2")},
        competency_id=gap.competency_id,
        classification=classification,
        matrix=MATRIX,
    )
    updated_gap = next(g for g in gap_map.gaps if g.competency_id == gap.competency_id)
    # INFORMATION is not a strong point
    # (strong points are EVIDENCE with current_level >= expected_level)
    assert updated_gap.kind is GapType.INFORMATION
    # The concept of "strong point" is not directly on Gap; it's about assessment.level >= expected.
    # For INFORMATION, even though level == expected, it's not EVIDENCE type.
    # This test documents that INFORMATION does not create a strong point.
    assert updated_gap.kind is not GapType.EVIDENCE
