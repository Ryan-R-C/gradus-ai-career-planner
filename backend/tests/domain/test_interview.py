"""Next question and end of the interview (RN-507, RN-508, RN-511; tasks 01.14 and 01.18).

Condition (a) of RN-508 follows the answer to Q-01-7 in issue #2 (task 01.18). The map is
computed from the fictitious curated matrix of `factories` (RN-901); without assessments, all 8
competencies are gaps at rung RUNG-FIC-2.
"""

import dataclasses

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.evidence import AcceptedLevel
from gradus.domain.gaps import GapMap, compute_gaps, strengths
from gradus.domain.interview import (
    CURRENT_MESSAGE_SOURCE_ID,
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
    EvidenceOrigin,
    ExampleContext,
    Gap,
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
            # Q-01-5 (A): an INFORMATION gap has the expected level and distance 0.
            **(
                {"current_level": gap.expected_level, "distance": 0}
                if i < len(kinds) and kinds[i] is GapType.INFORMATION
                else {}
            ),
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
    """With every gap classified, RN-508 (a) wins over the limit (b)."""
    gap_map = _with_kinds(*(CLASSIFIED * 2))
    assert _reason(gap_map, questions_asked=MAX_QUESTIONS) is InterviewEndReason.ALL_GAPS_CLASSIFIED
    assert (
        _reason(gap_map, questions_asked=MAX_QUESTIONS - 1)
        is InterviewEndReason.ALL_GAPS_CLASSIFIED
    )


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
    """No gaps, then condition (a), then the limit (b), then the person's request (c): a
    plan order, not the rule's (RN-508 lists 'no gaps' last)."""
    assert (
        _reason(EMPTY_MAP, questions_asked=MAX_QUESTIONS, wants_to_stop=True)
        is InterviewEndReason.NO_GAPS
    )
    gap_map = _with_kinds(*(CLASSIFIED * 2))
    assert (
        _reason(gap_map, questions_asked=MAX_QUESTIONS, wants_to_stop=True)
        is InterviewEndReason.ALL_GAPS_CLASSIFIED
    )
    assert (
        _reason(questions_asked=MAX_QUESTIONS, wants_to_stop=True)
        is InterviewEndReason.QUESTION_LIMIT
    )


def test_rn508_a_ends_when_no_gap_is_unclassified() -> None:
    """Q-01-7 (a), option B: with every gap classified, of any priority, there is no next
    question, so the interview ends below the limit; an empty map is still NO_GAPS."""
    gap_map = _with_kinds(*(CLASSIFIED * 2))
    assert next_gap(gap_map) is None
    assert _reason(gap_map, questions_asked=8) is InterviewEndReason.ALL_GAPS_CLASSIFIED
    assert _reason(gap_map) is InterviewEndReason.ALL_GAPS_CLASSIFIED
    assert _reason(EMPTY_MAP) is InterviewEndReason.NO_GAPS


def test_rn508_a_goes_on_to_medium_and_low_after_high() -> None:
    """Q-01-7 (a), option B: with every HIGH gap classified and one MEDIUM still UNCLASSIFIED,
    the interview does not end and the MEDIUM gap is the next one."""
    kinds = [GapType.COMPETENCY] * len(FULL_MAP.gaps)
    open_index = next(i for i, gap in enumerate(FULL_MAP.gaps) if gap.priority is Priority.MEDIUM)
    kinds[open_index] = GapType.UNCLASSIFIED
    gap_map = _with_kinds(*kinds)
    assert all(
        gap.kind is not GapType.UNCLASSIFIED
        for gap in gap_map.gaps
        if gap.priority is Priority.HIGH
    )
    assert _reason(gap_map, questions_asked=MAX_QUESTIONS - 1) is None
    gap = next_gap(gap_map)
    assert gap == gap_map.gaps[open_index]
    assert gap is not None
    assert gap.priority is Priority.MEDIUM


def test_rn511_limit_reached_with_follow_up_pending_stays_unclassified() -> None:
    """Q-01-7 (b), option B1: a vague answer to the last question asks for a follow-up; the
    limit ends the interview and the gap that waited for the follow-up stays UNCLASSIFIED."""
    kinds = [GapType.COMPETENCY] * len(FULL_MAP.gaps)
    kinds[0] = GapType.UNCLASSIFIED
    gap_map = _with_kinds(*kinds)
    competency_id = gap_map.gaps[0].competency_id
    vague = Classification(
        kind=ClassificationType.UNCLASSIFIED,
        follow_up=True,
        accepted_level=None,
        accepted_evidence=(),
    )
    after, _ = apply_classification(gap_map, {}, competency_id, vague, MATRIX)
    waiting = next(gap for gap in after.gaps if gap.competency_id == competency_id)
    assert (waiting.kind, waiting.follow_ups) == (GapType.UNCLASSIFIED, 1)
    assert _reason(after, questions_asked=MAX_QUESTIONS) is InterviewEndReason.QUESTION_LIMIT
    assert next_gap(after) == waiting  # nothing turns it into PENDING when the limit ends it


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
        "ALL_GAPS_CLASSIFIED",
        "QUESTION_LIMIT",
        "PERSON_REQUEST",
    ]
    assert all(reason.name == reason.value for reason in InterviewEndReason)


# ---------------------------------------------------------------- RN-510 classification (01.15)
#
# The answers cite indicators of the fictitious matrix (`IND-FIC-<letter>-<n>`), never `GEN_n`:
# in stage 3 the indicator's level is where it appears in the target matrix (RN-304), and a
# generic indicator does not exist there. COMP-FIC-D, the first gap of FULL_MAP, expects level 3
# and starts at 0.

PARAMETERS = Parameters()
MIN_WORDS = PARAMETERS.min_evidence_words_for_level
MAX_FOLLOW_UPS = PARAMETERS.max_follow_ups
GAP_D = FULL_MAP.gaps[0]
MESSAGE = factories.SYNTHETIC_MESSAGE
SOURCES = {CURRENT_MESSAGE_SOURCE_ID: MESSAGE}
_KEEP = object()


def _answer(
    *,
    competency_id: str = GAP_D.competency_id,
    indicator_id: str | None = "IND-FIC-D-3",
    proposed_level: int = 3,
    has_example: bool = True,
    example: ConcreteExample | object | None = _KEEP,
    excerpt: str = MESSAGE,
    claim: KnowledgeClaim = KnowledgeClaim.UNDETERMINED,
) -> StructuredAnswer:
    """An answer whose excerpt is the whole synthetic message and whose example summarizes it."""
    return StructuredAnswer(
        competency_id=competency_id,
        excerpt=excerpt,
        has_example=has_example,
        example=factories.example() if example is _KEEP else example,  # type: ignore[arg-type]
        proposed_level=proposed_level,
        indicator_id=indicator_id,
        knowledge_claim=claim,
    )


def _no_example(claim: KnowledgeClaim) -> StructuredAnswer:
    """An answer without example and without indicator, such as "não sei" or a vague reply."""
    return _answer(
        indicator_id=None,
        proposed_level=0,
        has_example=False,
        example=None,
        excerpt="não sei",
        claim=claim,
    )


def _classify(
    answer: StructuredAnswer | None,
    *,
    gap: Gap = GAP_D,
    skipped: bool = False,
    max_follow_ups: int = MAX_FOLLOW_UPS,
    sources: dict[str, str] | None = None,
    evidence_id: str = "ev-msg-1",
) -> Classification:
    return classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=answer,
        evidence=(),
        sources=SOURCES if sources is None else sources,
        evidence_id=evidence_id,
        skipped=skipped,
        min_evidence_words_for_level=MIN_WORDS,
        max_follow_ups=max_follow_ups,
    )


def _without_level(classification: Classification) -> None:
    assert classification.accepted_level is None
    assert classification.accepted_evidence == ()
    assert classification.indicator_id is None


def test_rn510_1_skipped_becomes_pending() -> None:
    classification = _classify(None, skipped=True)
    assert classification.kind is ClassificationType.PENDING
    assert classification.follow_up is False
    _without_level(classification)


def test_rn510_1_skipped_wins_even_with_a_valid_example() -> None:
    """Step 1 comes before step 2: skipping wins even over a valid example at the level."""
    classification = _classify(_answer(), skipped=True)
    assert classification.kind is ClassificationType.PENDING
    _without_level(classification)


@pytest.mark.parametrize(("indicator_id", "level"), [("IND-FIC-D-3", 3), ("IND-FIC-D-4", 4)])
def test_rn510_2_valid_example_at_expected_level_becomes_information(
    indicator_id: str, level: int
) -> None:
    """Step 2: a valid example (RN-305) with accepted level >= expected, against the matrix."""
    classification = _classify(_answer(indicator_id=indicator_id, proposed_level=level))
    assert classification.kind is ClassificationType.INFORMATION
    assert classification.follow_up is False
    assert classification.accepted_level == level
    assert classification.indicator_id == indicator_id


def test_rn510_3_valid_example_below_expected_becomes_competency() -> None:
    """Step 3: no follow-up, because RN-510 only follows up a vague answer (step 6)."""
    classification = _classify(_answer(indicator_id="IND-FIC-D-2", proposed_level=3))
    assert classification.kind is ClassificationType.COMPETENCY
    assert classification.follow_up is False
    assert classification.accepted_level == 2  # min(proposed 3, indicator 2)
    assert classification.indicator_id == "IND-FIC-D-2"


@pytest.mark.parametrize(
    ("indicator_id", "proposed_level"),
    [
        ("GEN_4", 4),  # generic indicator: does not exist in the target matrix
        ("IND-FIC-A-3", 3),  # indicator of another competency
        ("IND-FIC-D-9", 3),  # nonexistent indicator
        (None, 3),  # no indicator
        ("IND-FIC-D-3", 0),  # proposed level 0
    ],
)
def test_rn510_3_example_with_accepted_level_0_becomes_competency_without_accepted_evidence(
    indicator_id: str | None, proposed_level: int
) -> None:
    """Q-01-6, option (A): accepted level 0 is step 3 (0 < expected), and "accepted" means level
    1 or above, so nothing is returned to link to the competency or to adjust the resume."""
    classification = _classify(_answer(indicator_id=indicator_id, proposed_level=proposed_level))
    assert classification.kind is ClassificationType.COMPETENCY
    assert classification.follow_up is False
    assert classification.accepted_level == 0
    assert classification.accepted_evidence == ()
    assert classification.indicator_id is None


def test_rn510_4_no_example_and_claims_to_know_becomes_evidence() -> None:
    classification = _classify(_no_example(KnowledgeClaim.YES))
    assert classification.kind is ClassificationType.EVIDENCE
    assert classification.follow_up is False
    _without_level(classification)


def test_rn510_5_no_example_and_does_not_know_becomes_competency() -> None:
    """ "Não sei", without example and without indicator, is step 5, never INFORMATION."""
    classification = _classify(_no_example(KnowledgeClaim.NO))
    assert classification.kind is ClassificationType.COMPETENCY
    assert classification.follow_up is False
    _without_level(classification)


def test_rn510_6_vague_with_follow_up_available_asks_for_follow_up() -> None:
    classification = _classify(_no_example(KnowledgeClaim.UNDETERMINED))
    assert classification.kind is ClassificationType.UNCLASSIFIED
    assert classification.follow_up is True
    _without_level(classification)


def test_rn510_6_vague_without_follow_up_becomes_pending() -> None:
    gap = dataclasses.replace(GAP_D, follow_ups=MAX_FOLLOW_UPS)
    classification = _classify(_no_example(KnowledgeClaim.UNDETERMINED), gap=gap)
    assert classification.kind is ClassificationType.PENDING
    assert classification.follow_up is False
    _without_level(classification)


@pytest.mark.parametrize("context", [ExampleContext.COURSE, ExampleContext.OTHER])
@pytest.mark.parametrize(
    ("claim", "kind"),
    [
        (KnowledgeClaim.YES, ClassificationType.EVIDENCE),
        (KnowledgeClaim.NO, ClassificationType.COMPETENCY),
        (KnowledgeClaim.UNDETERMINED, ClassificationType.UNCLASSIFIED),
    ],
)
def test_rn510_course_example_falls_into_the_steps_without_example(
    context: ExampleContext, claim: KnowledgeClaim, kind: ClassificationType
) -> None:
    """RN-305: a COURSE or OTHER example supports no level, so steps 2 and 3 do not apply."""
    answer = _answer(example=factories.example(context=context), claim=claim)
    classification = _classify(answer)
    assert classification.kind is kind
    _without_level(classification)


def test_rn509_answer_without_valid_schema_counts_as_vague() -> None:
    """`answer=None` is the invalid schema after the retry: step 6, never INFORMATION."""
    asks = _classify(None)
    assert (asks.kind, asks.follow_up) == (ClassificationType.UNCLASSIFIED, True)
    _without_level(asks)
    gap = dataclasses.replace(GAP_D, follow_ups=MAX_FOLLOW_UPS)
    assert _classify(None, gap=gap).kind is ClassificationType.PENDING


@pytest.mark.parametrize(
    ("claim", "kind"),
    [
        (KnowledgeClaim.YES, ClassificationType.EVIDENCE),
        (KnowledgeClaim.NO, ClassificationType.COMPETENCY),
        (KnowledgeClaim.UNDETERMINED, ClassificationType.UNCLASSIFIED),
    ],
)
def test_rn509_invalid_excerpt_falls_into_the_steps_without_example(
    claim: KnowledgeClaim, kind: ClassificationType
) -> None:
    """An excerpt that is not in the message makes `has_example` false (RN-509)."""
    answer = _answer(excerpt="migrei o Sistema Fictício Ômega para a nuvem", claim=claim)
    classification = _classify(answer)
    assert classification.kind is kind
    _without_level(classification)


def test_rn509_invalid_excerpt_when_the_message_is_missing() -> None:
    classification = _classify(_answer(claim=KnowledgeClaim.YES), sources={})
    assert classification.kind is ClassificationType.EVIDENCE
    _without_level(classification)


def test_rn509_has_example_false_from_the_llm_does_not_become_a_valid_example() -> None:
    """The LLM may remove an example, never add one: `has_example` false wins over the fields."""
    answer = _answer(has_example=False, claim=KnowledgeClaim.YES)
    classification = _classify(answer)
    assert classification.kind is ClassificationType.EVIDENCE
    _without_level(classification)


def test_rn511_max_follow_ups_0_makes_a_vague_answer_pending() -> None:
    classification = _classify(_no_example(KnowledgeClaim.UNDETERMINED), max_follow_ups=0)
    assert (classification.kind, classification.follow_up) == (ClassificationType.PENDING, False)
    assert _classify(None, max_follow_ups=0).kind is ClassificationType.PENDING


@pytest.mark.parametrize(
    ("indicator_id", "kind"),
    [
        ("IND-FIC-D-3", ClassificationType.INFORMATION),
        ("IND-FIC-D-1", ClassificationType.COMPETENCY),
    ],
)
def test_rn512_evidence_accepted_in_steps_2_and_3_is_returned(
    indicator_id: str, kind: ClassificationType
) -> None:
    """The returned evidence is the conversation excerpt, checked in the message (RN-302)."""
    classification = _classify(_answer(indicator_id=indicator_id))
    assert classification.kind is kind
    assert len(classification.accepted_evidence) == 1
    accepted = classification.accepted_evidence[0]
    assert accepted.level == classification.accepted_level
    assert len(accepted.valid_evidence) == 1
    evidence = accepted.valid_evidence[0]
    assert evidence.origin is EvidenceOrigin.CONVERSATION
    assert evidence.source_id == CURRENT_MESSAGE_SOURCE_ID
    assert MESSAGE[evidence.start : evidence.end] == MESSAGE
    assert evidence.example == factories.example()


def test_rn510_answer_for_another_competency_is_refused() -> None:
    """Plan, 01.15: a programming error; the stage 6 adapter treats it as an invalid schema."""
    answer = _answer(competency_id="COMP-FIC-A", indicator_id="IND-FIC-A-3")
    with pytest.raises(ValueError, match="competency"):
        _classify(answer)
    with pytest.raises(ValueError, match="competency"):
        _classify(answer, skipped=True)


def test_rn301_classification_with_level_needs_evidence_and_indicator() -> None:
    with pytest.raises(ValueError, match="RN-301"):
        Classification(
            kind=ClassificationType.COMPETENCY,
            follow_up=False,
            accepted_level=2,
            accepted_evidence=(),
            indicator_id="IND-FIC-D-2",
        )
    accepted = _classify(_answer(indicator_id="IND-FIC-D-2")).accepted_evidence
    with pytest.raises(ValueError, match="RN-304"):
        Classification(
            kind=ClassificationType.COMPETENCY,
            follow_up=False,
            accepted_level=2,
            accepted_evidence=accepted,
            indicator_id=None,
        )


_INDICATORS = st.sampled_from(
    [None, "GEN_1", "GEN_3", "IND-FIC-A-2", "IND-FIC-D-9"]
    + [f"IND-FIC-D-{n}" for n in (1, 2, 3, 4)]
)


@given(
    indicator_id=_INDICATORS,
    proposed_level=st.integers(min_value=0, max_value=4),
    has_example=st.booleans(),
    context=st.sampled_from(ExampleContext),
    claim=st.sampled_from(KnowledgeClaim),
    follow_ups=st.integers(min_value=0, max_value=2),
    skipped=st.booleans(),
    schema_failed=st.booleans(),
)
def test_rn502_property_classification_is_deterministic(
    indicator_id: str | None,
    proposed_level: int,
    has_example: bool,
    context: ExampleContext,
    claim: KnowledgeClaim,
    follow_ups: int,
    skipped: bool,
    schema_failed: bool,
) -> None:
    """Same answer, same classification; and no level comes without a matrix indicator of the
    gap's competency and checked evidence (RN-301, RN-304)."""
    answer = None
    if not schema_failed:
        answer = _answer(
            indicator_id=indicator_id,
            proposed_level=proposed_level,
            has_example=has_example,
            example=factories.example(context=context),
            claim=claim,
        )
    gap = dataclasses.replace(GAP_D, follow_ups=follow_ups)
    first = _classify(answer, gap=gap, skipped=skipped)
    assert first == _classify(answer, gap=gap, skipped=skipped)
    if first.kind is ClassificationType.INFORMATION:
        assert first.accepted_level is not None
        assert first.accepted_level >= gap.expected_level
    if first.accepted_level:
        assert first.indicator_id is not None
        located = MATRIX.locate_indicator(first.indicator_id)
        assert located is not None
        assert located[0].id == gap.competency_id
        assert first.accepted_level <= located[1]
        assert first.accepted_evidence


# ---------------------------------------------------------------- RN-510 application (01.16)


def _assessment(
    competency_id: str = GAP_D.competency_id,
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


def _apply(
    classification: Classification,
    *,
    gap_map: GapMap = FULL_MAP,
    assessments: dict[str, CompetencyAssessment] | None = None,
    competency_id: str = GAP_D.competency_id,
) -> tuple[GapMap, dict[str, CompetencyAssessment]]:
    return apply_classification(
        gap_map,
        {} if assessments is None else assessments,
        competency_id,
        classification,
        MATRIX,
    )


def _gap(gap_map: GapMap, competency_id: str = GAP_D.competency_id) -> Gap:
    return next(gap for gap in gap_map.gaps if gap.competency_id == competency_id)


# COMP-FIC-D at level 2, backed by resume evidence, so that step 3 can accept a lower level.
_D_AT_2 = _assessment(level=2, evidence_ids=("ev-cv-1",), indicator_id="IND-FIC-D-2")
_MAP_D_AT_2 = compute_gaps(MATRIX, "RUNG-FIC-2", [_D_AT_2])


def test_rn510_3_current_level_becomes_the_highest_of_current_and_accepted() -> None:
    classification = _classify(_answer(indicator_id="IND-FIC-D-2"))
    gap_map, assessments = _apply(classification, assessments={"COMP-FIC-D": _assessment()})
    gap = _gap(gap_map)
    assert (gap.kind, gap.current_level) == (GapType.COMPETENCY, 2)
    assessment = assessments["COMP-FIC-D"]
    assert assessment.current_level == 2
    assert assessment.indicator_id == "IND-FIC-D-2"
    evidence_id = classification.accepted_evidence[0].valid_evidence[0].id
    assert assessment.evidence_ids == (evidence_id,)


def test_rn510_3_distance_is_recalculated() -> None:
    gap_map, _ = _apply(_classify(_answer(indicator_id="IND-FIC-D-2")))
    gap = _gap(gap_map)
    assert gap.distance == gap.expected_level - gap.current_level == 1


def test_rn510_3_accepted_below_current_does_not_lower_the_level() -> None:
    """Q-01-6 (A): accepted level 1 is still "accepted", so the evidence is linked, but the
    level and the indicator that justifies it stay."""
    gap_before = _gap(_MAP_D_AT_2)
    classification = _classify(_answer(indicator_id="IND-FIC-D-1"), gap=gap_before)
    assert classification.accepted_level == 1
    gap_map, assessments = _apply(
        classification, gap_map=_MAP_D_AT_2, assessments={"COMP-FIC-D": _D_AT_2}
    )
    gap = _gap(gap_map)
    assert (gap.current_level, gap.distance, gap.kind) == (2, 1, GapType.COMPETENCY)
    assessment = assessments["COMP-FIC-D"]
    assert (assessment.current_level, assessment.indicator_id) == (2, "IND-FIC-D-2")
    new_id = classification.accepted_evidence[0].valid_evidence[0].id
    assert assessment.evidence_ids == ("ev-cv-1", new_id)


def test_rn301_level_that_rises_from_0_takes_the_accepted_evidence_and_indicator() -> None:
    """An assessment at level 0 has no indicator; rising must record the accepted one."""
    classification = _classify(_answer(indicator_id="IND-FIC-D-2"))
    _, assessments = _apply(classification, assessments={"COMP-FIC-D": _assessment()})
    assessment = assessments["COMP-FIC-D"]
    assert assessment.current_level == 2
    assert assessment.indicator_id == "IND-FIC-D-2"
    assert assessment.evidence_ids


def test_rn301_level_that_rises_without_previous_assessment_creates_it() -> None:
    """A competency without assessment is at level 0 (RN-301); the evidence must not be lost."""
    classification = _classify(_answer(indicator_id="IND-FIC-D-2"))
    other = _assessment("COMP-FIC-A")
    gap_map, assessments = _apply(classification, assessments={"COMP-FIC-A": other})
    assert _gap(gap_map).current_level == 2
    assert assessments["COMP-FIC-A"] is other
    created = assessments["COMP-FIC-D"]
    assert created == CompetencyAssessment(
        competency_id="COMP-FIC-D",
        current_level=2,
        evidence_ids=(classification.accepted_evidence[0].valid_evidence[0].id,),
        indicator_id="IND-FIC-D-2",
    )


def test_rn301_conversation_evidence_takes_the_id_given_by_the_caller() -> None:
    classification = _classify(_answer(indicator_id="IND-FIC-D-2"), evidence_id="ev-msg-42")
    assert classification.accepted_evidence[0].valid_evidence[0].id == "ev-msg-42"


@pytest.mark.parametrize("evidence_id", ["", "   ", None, 42])
def test_classify_answer_refuses_an_empty_evidence_id(evidence_id: object) -> None:
    with pytest.raises(ValueError, match="evidence_id"):
        _classify(_answer(indicator_id="IND-FIC-D-2"), evidence_id=evidence_id)  # type: ignore[arg-type]


def test_rn301_two_answers_with_the_same_follow_ups_link_both_evidences() -> None:
    """RN-514 keeps the conversation evidence and resets the follow-ups: a second answer about
    the same competency, with the same follow-ups, must not repeat the evidence id."""
    first = _classify(_answer(indicator_id="IND-FIC-D-1", proposed_level=1), evidence_id="ev-msg-1")
    gap_map, assessments = _apply(first)
    second = _classify(
        _answer(indicator_id="IND-FIC-D-2"), gap=_gap(gap_map), evidence_id="ev-msg-2"
    )
    assert _gap(gap_map).follow_ups == GAP_D.follow_ups
    gap_map, assessments = _apply(second, gap_map=gap_map, assessments=assessments)
    assert assessments["COMP-FIC-D"].evidence_ids == ("ev-msg-1", "ev-msg-2")
    assert assessments["COMP-FIC-D"].indicator_id == "IND-FIC-D-2"
    assert _gap(gap_map).current_level == 2


def test_rn510_3_accepted_level_0_links_nothing() -> None:
    """Q-01-6 (A): the gap becomes COMPETENCY and nothing else changes."""
    before = {"COMP-FIC-D": _assessment()}
    classification = _classify(_answer(indicator_id="GEN_4", proposed_level=4))
    gap_map, assessments = _apply(classification, assessments=before)
    gap = _gap(gap_map)
    assert (gap.kind, gap.current_level, gap.distance) == (
        GapType.COMPETENCY,
        GAP_D.current_level,
        GAP_D.distance,
    )
    assert assessments == before


def test_rn511_follow_up_adds_1_and_keeps_unclassified() -> None:
    gap_map, assessments = _apply(_classify(_no_example(KnowledgeClaim.UNDETERMINED)))
    gap = _gap(gap_map)
    assert (gap.kind, gap.follow_ups) == (GapType.UNCLASSIFIED, 1)
    assert assessments == {}


@pytest.mark.parametrize(
    ("answer", "skipped", "kind"),
    [
        (None, True, GapType.PENDING),  # step 1
        (_no_example(KnowledgeClaim.YES), False, GapType.EVIDENCE),  # step 4
        (_no_example(KnowledgeClaim.NO), False, GapType.COMPETENCY),  # step 5
    ],
)
def test_rn510_steps_1_4_and_5_only_change_the_kind(
    answer: StructuredAnswer | None, skipped: bool, kind: GapType
) -> None:
    before = {"COMP-FIC-D": _assessment()}
    gap_map, assessments = _apply(_classify(answer, skipped=skipped), assessments=before)
    gap = _gap(gap_map)
    assert gap.kind is kind
    assert (gap.current_level, gap.distance, gap.follow_ups) == (
        GAP_D.current_level,
        GAP_D.distance,
        GAP_D.follow_ups,
    )
    assert assessments == before


def test_rn510_6_pending_after_follow_up_only_changes_the_kind() -> None:
    """Step 6 without a follow-up left; steps 1, 4 and 5 are in the test above."""
    gap_map = _with_kinds(follow_ups={1: MAX_FOLLOW_UPS})
    gap_before = gap_map.gaps[0]
    classification = _classify(None, gap=gap_before)
    updated, _ = _apply(classification, gap_map=gap_map)
    gap = _gap(updated)
    assert (gap.kind, gap.follow_ups) == (GapType.PENDING, MAX_FOLLOW_UPS)


def test_rn505_order_is_recalculated_after_the_distance_changes() -> None:
    """COMP-FIC-D goes from distance 3 to 1 and moves behind the other HIGH gaps."""
    assert FULL_MAP.gaps[0].competency_id == "COMP-FIC-D"
    gap_map, _ = _apply(_classify(_answer(indicator_id="IND-FIC-D-2")))
    high = [gap for gap in gap_map.gaps if gap.priority is Priority.HIGH]
    assert high[-1].competency_id == "COMP-FIC-D"
    assert [gap.order for gap in gap_map.gaps] == list(range(1, len(gap_map.gaps) + 1))


def test_rn510_2_competency_takes_the_evidence_and_the_new_level() -> None:
    """Step 2, Q-01-5 (A): the gap stays in the map as INFORMATION with the accepted level."""
    classification = _classify(_answer(indicator_id="IND-FIC-D-3"))
    assert classification.kind is ClassificationType.INFORMATION
    gap_map, assessments = _apply(classification)
    gap = _gap(gap_map)
    assert (gap.kind, gap.current_level, gap.expected_level) == (GapType.INFORMATION, 3, 3)
    assert assessments["COMP-FIC-D"] == CompetencyAssessment(
        competency_id="COMP-FIC-D",
        current_level=3,
        evidence_ids=(classification.accepted_evidence[0].valid_evidence[0].id,),
        indicator_id="IND-FIC-D-3",
    )


@pytest.mark.parametrize(("indicator_id", "level"), [("IND-FIC-D-3", 3), ("IND-FIC-D-4", 4)])
def test_rn510_2_distance_after_step_2_is_0(indicator_id: str, level: int) -> None:
    """Q-01-5 (A): distance 0 also when the accepted level is above the expected one (3)."""
    classification = _classify(_answer(indicator_id=indicator_id, proposed_level=level))
    gap_map, assessments = _apply(classification)
    gap = _gap(gap_map)
    assert (gap.current_level, gap.distance) == (level, 0)
    assert assessments["COMP-FIC-D"].current_level == level


def test_rn506_no_strength_after_step_2() -> None:
    """Q-01-5 (A): an INFORMATION gap is still a gap, so it is not a strength."""
    gap_map, assessments = _apply(_classify(_answer(indicator_id="IND-FIC-D-4", proposed_level=4)))
    assert "COMP-FIC-D" in {gap.competency_id for gap in gap_map.gaps}
    assert "COMP-FIC-D" not in strengths(MATRIX, gap_map, assessments.values())


def test_rn510_2_links_the_evidence_after_the_resume_evidence() -> None:
    gap_before = _gap(_MAP_D_AT_2)
    classification = _classify(_answer(indicator_id="IND-FIC-D-3"), gap=gap_before)
    gap_map, assessments = _apply(
        classification, gap_map=_MAP_D_AT_2, assessments={"COMP-FIC-D": _D_AT_2}
    )
    assessment = assessments["COMP-FIC-D"]
    new_id = classification.accepted_evidence[0].valid_evidence[0].id
    assert assessment.evidence_ids == ("ev-cv-1", new_id)
    assert (assessment.current_level, assessment.indicator_id) == (3, "IND-FIC-D-3")
    assert _gap(gap_map).current_level == 3


def test_rn511_step_2_keeps_the_follow_ups() -> None:
    """RN-511 counts every question; step 2 after a follow-up does not reset the count."""
    gap_map, _ = _apply(_classify(_no_example(KnowledgeClaim.UNDETERMINED)))
    classification = _classify(_answer(indicator_id="IND-FIC-D-3"), gap=_gap(gap_map))
    gap_map, _ = _apply(classification, gap_map=gap_map)
    assert (_gap(gap_map).kind, _gap(gap_map).follow_ups) == (GapType.INFORMATION, 1)


def test_rn505_gap_at_distance_0_goes_after_the_other_high_gaps() -> None:
    gap_map, _ = _apply(_classify(_answer(indicator_id="IND-FIC-D-3")))
    high = [gap for gap in gap_map.gaps if gap.priority is Priority.HIGH]
    assert high[-1].competency_id == "COMP-FIC-D"
    assert [gap.order for gap in gap_map.gaps] == list(range(1, len(gap_map.gaps) + 1))


def test_rn510_2_information_below_the_expected_level_is_refused() -> None:
    """Step 2 needs accepted level >= expected; below it is step 3 (COMPETENCY)."""
    step_3 = _classify(_answer(indicator_id="IND-FIC-D-2"))
    information = dataclasses.replace(step_3, kind=ClassificationType.INFORMATION)
    with pytest.raises(ValueError, match="RN-510, step 2"):
        _apply(information)


def test_rn304_information_needs_an_indicator_of_the_competency() -> None:
    classification = _classify(_answer(indicator_id="IND-FIC-D-3"))
    other = dataclasses.replace(classification, indicator_id="IND-FIC-A-4")
    with pytest.raises(ValueError, match="RN-304"):
        _apply(other)
    with pytest.raises(ValueError, match="RN-304"):
        _apply(classification, competency_id="COMP-FIC-A")


def test_rn410_apply_refuses_a_matrix_other_than_the_map_one() -> None:
    other_version = dataclasses.replace(MATRIX, version=MATRIX.version + "-other")
    with pytest.raises(ValueError, match="matrix"):
        apply_classification(
            FULL_MAP, {}, "COMP-FIC-D", _classify(_no_example(KnowledgeClaim.NO)), other_version
        )


def test_apply_classification_refuses_a_competency_outside_the_map() -> None:
    classification = _classify(_no_example(KnowledgeClaim.NO))
    with pytest.raises(ValueError, match="COMP-FIC-Z"):
        _apply(classification, competency_id="COMP-FIC-Z")


# ---------------------------------------------------------------- invariants and matrix checks


_LEVEL_1 = _classify(_answer(indicator_id="IND-FIC-D-1")).accepted_evidence
_LEVEL_2 = _classify(_answer(indicator_id="IND-FIC-D-2")).accepted_evidence
_LEVEL_3 = _classify(_answer(indicator_id="IND-FIC-D-3")).accepted_evidence
_LEVEL_0 = (AcceptedLevel(level=0, valid_evidence=(), discards={}),)


def _competency_at(
    level: int, accepted: tuple[AcceptedLevel, ...], indicator_id: str | None
) -> Classification:
    """A step 3 classification built by hand, as a caller other than `classify_answer` would."""
    return Classification(
        kind=ClassificationType.COMPETENCY,
        follow_up=False,
        accepted_level=level,
        accepted_evidence=accepted,
        indicator_id=indicator_id,
    )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"follow_up": 1}, "follow_up"),
        ({"follow_up": True}, "RN-511"),
        ({"kind": ClassificationType.UNCLASSIFIED}, "RN-511"),
        ({"accepted_level": True}, "accepted_level"),
        ({"accepted_level": 2.0}, "accepted_level"),
        ({"accepted_level": 5}, "accepted_level"),
        (
            {"accepted_level": -1, "accepted_evidence": (), "indicator_id": None},
            "accepted_level",
        ),
        ({"kind": ClassificationType.EVIDENCE}, "RN-510"),
        (
            {
                "kind": ClassificationType.INFORMATION,
                "accepted_level": None,
                "accepted_evidence": (),
                "indicator_id": None,
            },
            "RN-510, step 2",
        ),
        ({"accepted_evidence": list(_LEVEL_2)}, "accepted_evidence"),
        ({"accepted_evidence": ("ev-msg-1",)}, "accepted_evidence"),
        ({"indicator_id": 42}, "indicator_id"),
        ({"indicator_id": ""}, "indicator_id"),
        ({"indicator_id": "   "}, "indicator_id"),
        ({"accepted_evidence": ()}, "RN-301"),
        ({"accepted_evidence": _LEVEL_0}, "RN-301"),
        ({"accepted_evidence": _LEVEL_1}, "RN-301"),
        ({"accepted_evidence": _LEVEL_2 + _LEVEL_1}, "RN-301"),
        ({"indicator_id": None}, "RN-304"),
        ({"accepted_level": 0}, "Q-01-6"),
        ({"accepted_level": None}, "Q-01-6"),
    ],
)
def test_rn301_classification_refuses_invalid_construction(
    changes: dict[str, object], message: str
) -> None:
    """Every invariant of `Classification`, from a valid step 3 classification at level 2."""
    fields: dict[str, object] = {
        "kind": ClassificationType.COMPETENCY,
        "follow_up": False,
        "accepted_level": 2,
        "accepted_evidence": _LEVEL_2,
        "indicator_id": "IND-FIC-D-2",
    }
    Classification(**fields)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match=message):
        Classification(**(fields | changes))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("indicator_id", "competency_id"),
    [
        ("IND-FIC-A-3", "COMP-FIC-D"),  # indicator of another competency
        ("IND-FIC-D-9", "COMP-FIC-D"),  # nonexistent indicator
        ("IND-FIC-D-1", "COMP-FIC-D"),  # indicator below the accepted level
        ("IND-FIC-D-2", "COMP-FIC-A"),  # classification of D applied to A
    ],
)
def test_rn304_apply_checks_the_indicator_against_the_matrix(
    indicator_id: str, competency_id: str
) -> None:
    classification = _competency_at(2, _LEVEL_2, indicator_id)
    with pytest.raises(ValueError, match="RN-304"):
        _apply(classification, competency_id=competency_id)


def _information_at(
    level: int, accepted: tuple[AcceptedLevel, ...], indicator_id: str | None
) -> Classification:
    """A step 2 classification built by hand, as a caller other than `classify_answer` would."""
    return dataclasses.replace(
        _competency_at(level, accepted, indicator_id), kind=ClassificationType.INFORMATION
    )


_LEVEL_4 = _classify(_answer(indicator_id="IND-FIC-D-4", proposed_level=4)).accepted_evidence


@pytest.mark.parametrize(
    "indicator_id",
    [
        "IND-FIC-A-4",  # indicator of another competency
        "IND-FIC-D-9",  # nonexistent indicator
        "IND-FIC-D-3",  # indicator below the accepted level 4
    ],
)
def test_rn304_apply_checks_the_step_2_indicator_against_the_matrix(indicator_id: str) -> None:
    with pytest.raises(ValueError, match="RN-304"):
        _apply(_information_at(4, _LEVEL_4, indicator_id))


@pytest.mark.parametrize(
    "answer",
    [
        _answer(indicator_id="IND-FIC-D-4", proposed_level=4),
        _answer(indicator_id="IND-FIC-D-2"),
        _no_example(KnowledgeClaim.NO),
    ],
)
def test_rn705_apply_refuses_a_gap_already_information(answer: StructuredAnswer) -> None:
    """Q-01-5 (A) closes the gap as INFORMATION; RN-705 only asks PENDING or UNCLASSIFIED gaps
    again, so nothing more is applied to it."""
    gap_map, assessments = _apply(_classify(_answer(indicator_id="IND-FIC-D-3")))
    classification = _classify(answer, gap=_gap(gap_map), evidence_id="ev-msg-2")
    with pytest.raises(ValueError, match="RN-705"):
        _apply(classification, gap_map=gap_map, assessments=assessments)


def test_rn301_apply_refuses_a_map_level_without_assessment() -> None:
    """Without an assessment the level is 0 (RN-301): a map at 2 does not match."""
    with pytest.raises(ValueError, match="RN-301"):
        _apply(_classify(None, skipped=True), gap_map=_MAP_D_AT_2)


def test_rn301_apply_refuses_an_assessment_that_disagrees_with_the_map() -> None:
    with pytest.raises(ValueError, match="RN-301"):
        _apply(_classify(None, skipped=True), assessments={"COMP-FIC-D": _D_AT_2})


def test_rn511_follow_up_on_a_pending_gap_makes_it_unclassified() -> None:
    """A PENDING gap asked again (check-in) with a vague answer waits for its follow-up."""
    gap_map = _with_kinds(GapType.PENDING)
    classification = _classify(None, gap=gap_map.gaps[0])
    assert classification.kind is ClassificationType.UNCLASSIFIED
    updated, _ = _apply(classification, gap_map=gap_map)
    gap = _gap(updated)
    assert (gap.kind, gap.follow_ups) == (GapType.UNCLASSIFIED, 1)


def test_rn510_3_competency_at_or_above_expected_is_refused() -> None:
    classification = _competency_at(3, _LEVEL_3, "IND-FIC-D-3")
    with pytest.raises(ValueError, match="RN-510, step 3"):
        _apply(classification)


def test_rn514_apply_refuses_evidence_already_linked() -> None:
    first = _classify(_answer(indicator_id="IND-FIC-D-1", proposed_level=1), evidence_id="ev-msg-1")
    gap_map, assessments = _apply(first)
    again = _classify(
        _answer(indicator_id="IND-FIC-D-2"), gap=_gap(gap_map), evidence_id="ev-msg-1"
    )
    with pytest.raises(ValueError, match="RN-514"):
        _apply(again, gap_map=gap_map, assessments=assessments)


@pytest.mark.parametrize("skipped", [True, False])
def test_classify_answer_refuses_a_gap_outside_the_matrix(skipped: bool) -> None:
    gap = dataclasses.replace(GAP_D, competency_id="COMP-FIC-Z")
    with pytest.raises(ValueError, match="COMP-FIC-Z"):
        _classify(None, gap=gap, skipped=skipped)


def test_rn804_answer_for_another_competency_does_not_echo_the_llm_text() -> None:
    """The answer's `competency_id` comes from the LLM and may hold the person's text."""
    leaked = "migrei o Sistema Fictício Alfa"
    with pytest.raises(ValueError, match="another competency") as error:
        _classify(_answer(competency_id=leaked))
    assert leaked not in str(error.value)
    assert GAP_D.competency_id in str(error.value)


def test_rn302_conversation_evidence_stores_the_literal_excerpt() -> None:
    """The LLM's excerpt, in another case and with extra spaces, is located in the message, but
    what is stored is the piece of the anonymized message (section 4)."""
    excerpt = "  " + MESSAGE.upper().replace(" ", "   ") + " "
    classification = _classify(_answer(indicator_id="IND-FIC-D-2", excerpt=excerpt))
    assert classification.accepted_level == 2
    evidence = classification.accepted_evidence[0].valid_evidence[0]
    assert evidence.excerpt == MESSAGE[evidence.start : evidence.end] == MESSAGE


def test_apply_classification_takes_the_gap_map_by_keyword() -> None:
    gap_map, _ = apply_classification(
        gap_map=FULL_MAP,
        assessments={},
        competency_id=GAP_D.competency_id,
        classification=_classify(_no_example(KnowledgeClaim.NO)),
        matrix=MATRIX,
    )
    assert _gap(gap_map).kind is GapType.COMPETENCY


def test_rn510_3_accepted_level_0_without_assessment_creates_none() -> None:
    classification = _classify(_answer(indicator_id="GEN_4", proposed_level=4))
    assert classification.accepted_level == 0
    gap_map, assessments = _apply(classification, assessments={})
    assert _gap(gap_map).kind is GapType.COMPETENCY
    assert assessments == {}


def test_rn304_accepted_level_equal_to_current_keeps_the_indicator() -> None:
    """Accepted 2 through IND-FIC-D-3 on a competency at 2 through IND-FIC-D-2: the level did not
    rise, so the indicator that justified it stays; the evidence is linked (Q-01-6 (A))."""
    classification = _classify(
        _answer(indicator_id="IND-FIC-D-3", proposed_level=2), gap=_gap(_MAP_D_AT_2)
    )
    assert (classification.accepted_level, classification.indicator_id) == (2, "IND-FIC-D-3")
    _, assessments = _apply(
        classification, gap_map=_MAP_D_AT_2, assessments={"COMP-FIC-D": _D_AT_2}
    )
    assessment = assessments["COMP-FIC-D"]
    assert (assessment.current_level, assessment.indicator_id) == (2, "IND-FIC-D-2")
    assert assessment.evidence_ids == ("ev-cv-1", "ev-msg-1")


def test_rn410_apply_refuses_a_matrix_with_another_id() -> None:
    other_id = dataclasses.replace(MATRIX, id=MATRIX.id + "-OTHER")
    with pytest.raises(ValueError, match="RN-410"):
        apply_classification(
            FULL_MAP, {}, "COMP-FIC-D", _classify(_no_example(KnowledgeClaim.NO)), other_id
        )


def test_rn303_short_excerpt_caps_the_classification_at_1() -> None:
    """An excerpt with fewer than MIN_EVIDENCE_WORDS_FOR_LEVEL words supports at most level 1,
    so an indicator at the expected level still gives COMPETENCY on gap D."""
    excerpt = "migrei o processamento para filas"
    assert excerpt in MESSAGE
    assert len(excerpt.split()) < MIN_WORDS
    classification = _classify(_answer(indicator_id="IND-FIC-D-3", excerpt=excerpt))
    assert classification.kind is ClassificationType.COMPETENCY
    assert classification.accepted_level == 1
    gap_map, _ = _apply(classification)
    assert (_gap(gap_map).kind, _gap(gap_map).current_level) == (GapType.COMPETENCY, 1)


@pytest.mark.parametrize(
    ("changes", "name"),
    [
        ({"skipped": 1}, "skipped"),
        ({"skipped": None}, "skipped"),
        ({"min_evidence_words_for_level": 0}, "min_evidence_words_for_level"),
        ({"max_follow_ups": -1}, "max_follow_ups"),
        ({"evidence": ("ev-msg-1",)}, "evidence"),
        ({"evidence": list(_LEVEL_2)}, "evidence"),
        ({"sources": {CURRENT_MESSAGE_SOURCE_ID: 1}}, "sources"),
        ({"answer": "não sei"}, "answer"),
        ({"matrix": None}, "matrix"),
        ({"gap": GAP_D.competency_id}, "gap"),
    ],
)
def test_classify_answer_refuses_invalid_input(changes: dict[str, object], name: str) -> None:
    arguments: dict[str, object] = {
        "gap": GAP_D,
        "matrix": MATRIX,
        "answer": _answer(),
        "evidence": (),
        "sources": SOURCES,
        "evidence_id": "ev-msg-1",
        "skipped": False,
        "min_evidence_words_for_level": MIN_WORDS,
        "max_follow_ups": MAX_FOLLOW_UPS,
    }
    with pytest.raises(ValueError, match=name):
        classify_answer(**(arguments | changes))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "classification", [ClassificationType.COMPETENCY, None, {"kind": "COMPETENCY"}]
)
def test_apply_classification_refuses_what_is_not_a_classification(
    classification: object,
) -> None:
    with pytest.raises(ValueError, match="Classification"):
        _apply(classification)  # type: ignore[arg-type]
