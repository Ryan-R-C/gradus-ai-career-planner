"""Plan horizon (RN-603, task 01.11), plan items (RN-604 to RN-606, task 07.3), "to confirm",
strengths and formal requirements (RN-609, RN-513, RN-506, RN-608, RN-408, task 07.2), and plan
assembly by template (RN-601, RN-602, RN-410, RN-407, RN-408, RN-502, RN-807, task 07.5).

`horizon_weeks` = min(`HORIZON_WEEKS`, `deadline_months` × 4). The parameters come from section
13 (`config.py`) and reach the domain as arguments.
"""

import copy
import dataclasses
import inspect
import json
import typing
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime
from fractions import Fraction
from pathlib import Path
from types import ModuleType

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain import plan as plan_module
from gradus.domain.evidence import AcceptedLevel
from gradus.domain.gaps import GapMap, compute_gaps, sort_gaps, strengths
from gradus.domain.interview import InterviewEndReason, interview_end_reason
from gradus.domain.models import (
    CompetencyAssessment,
    ContentLanguage,
    FormalRequirement,
    GapType,
    Goal,
    Matrix,
    MatrixSource,
    Plan,
    PlanItem,
    PlanItemStatus,
    PlanItemType,
    PlanRequirement,
    Priority,
    RequirementStatus,
    RequirementType,
    Resource,
    Topic,
    TransitionType,
)
from gradus.domain.plan import (
    DRAFT_MATRIX_LABEL_KEY,
    DRAFT_REQUIREMENTS_NOTICE_KEY,
    FIXED_NOTICE_KEY,
    NO_VERIFIED_RESOURCE_KEY,
    UNWRITTEN_TEXT,
    WEEKS_PER_MONTH,
    ItemSchedule,
    PlanSection,
    Section,
    adjustment_items,
    assemble_plan,
    competencies_to_confirm,
    compute_horizon_weeks,
    is_written,
    mark_requirement,
    plan_requirements,
    plan_strengths,
    proof_items,
    sections,
    shows_draft_requirements_notice,
    study_items,
)
from tests.domain import factories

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


# ---------------------------------------------------------------- plan items (task 07.3)

MAX_RESUME_ADJUSTMENTS = Parameters().max_resume_adjustments  # 8 in section 13
MAX_TOPICS_PER_GAP = Parameters().max_topics_per_gap  # 3 in section 13

MATRIX = factories.complete_curated_matrix(6)
"""A ESSENTIAL, B IMPORTANT, C DESIRABLE, D ESSENTIAL, E IMPORTANT, F DESIRABLE. At RUNG-FIC-2
the expected levels are A 2, B 3, C 2, D 3, E 2, F 3, so, from level 0, the RN-505 order is
D, A (HIGH), B, E (MEDIUM), F, C (LOW)."""
RUNG = "RUNG-FIC-2"


def _cid(letter: str) -> str:
    return f"COMP-FIC-{letter}"


def _assessment(letter: str, *evidence_ids: str, level: int = 0) -> CompetencyAssessment:
    return CompetencyAssessment(
        competency_id=_cid(letter),
        current_level=level,
        evidence_ids=evidence_ids,
        indicator_id=f"IND-FIC-{letter}-{level}" if level else None,
    )


def _gap_map(
    kinds: Mapping[str, GapType] | None = None,
    assessments: Iterable[CompetencyAssessment] = (),
    matrix: Matrix = MATRIX,
) -> GapMap:
    """RN-503 to RN-505 map, with the given types set as the interview would leave them.

    An INFORMATION gap (RN-510, step 2) takes the expected level and distance 0 (Q-01-5 (A)); the
    map is sorted again by RN-505 (`sort_gaps`), as `apply_classification` does.
    """
    base = compute_gaps(matrix, RUNG, assessments)
    kinds = kinds or {}
    gaps = []
    for gap in base.gaps:
        letter = gap.competency_id.removeprefix("COMP-FIC-")
        kind = kinds.get(letter, gap.kind)
        if kind is GapType.INFORMATION:
            gaps.append(
                dataclasses.replace(gap, kind=kind, current_level=gap.expected_level, distance=0)
            )
        else:
            gaps.append(dataclasses.replace(gap, kind=kind))
    return dataclasses.replace(base, gaps=sort_gaps(gaps, matrix))


def _answered_map() -> GapMap:
    """Every gap classified COMPETENCY (RN-510, step 3), so any of them may have accepted evidence;
    levels stay at 0, so the RN-505 order is still D, A, B, E, F, C."""
    return _gap_map(dict.fromkeys("ABCDEF", GapType.COMPETENCY))


def _accepted(letter: str, *evidence_ids: str, level: int = 1) -> tuple[str, AcceptedLevel]:
    """What the classification returns as accepted for the gap of `letter` (RN-510, steps 2-3)."""
    evidence = tuple(
        factories.conversation_evidence(id=evidence_id, source_id=f"message-{evidence_id}")
        for evidence_id in evidence_ids
    )
    return (_cid(letter), AcceptedLevel(level=level, valid_evidence=evidence, discards={}))


def _topic(letter: str, position: int) -> Topic:
    return Topic(
        competency_id=_cid(letter), indicator_id=f"IND-FIC-{letter}-{position}", position=position
    )


def _summary(items: Iterable[PlanItem]) -> list[tuple[PlanItemType, str, tuple[str, ...]]]:
    return [(item.kind, item.competency_id, item.evidence_ids) for item in items]


def test_section13_plan_item_limits_are_8_and_3() -> None:
    assert (MAX_RESUME_ADJUSTMENTS, MAX_TOPICS_PER_GAP) == (8, 3)


def test_rn604_one_adjustment_per_accepted_conversation_evidence() -> None:
    accepted = [_accepted("A", "ev-a-1"), _accepted("B", "ev-b-1"), _accepted("A", "ev-a-2")]
    items = adjustment_items(
        accepted, _answered_map(), max_resume_adjustments=MAX_RESUME_ADJUSTMENTS
    )
    assert _summary(items) == [
        (PlanItemType.RESUME_ADJUSTMENT, _cid("A"), ("ev-a-1",)),
        (PlanItemType.RESUME_ADJUSTMENT, _cid("A"), ("ev-a-2",)),
        (PlanItemType.RESUME_ADJUSTMENT, _cid("B"), ("ev-b-1",)),
    ]
    assert len({item.id for item in items}) == 3


def test_rn604_at_most_max_resume_adjustments_of_the_highest_priority() -> None:
    """RN-505 order of the gaps (D, A, B, E, F, C), then the order the evidence came in."""
    accepted = [
        _accepted("C", "ev-c-1"),
        _accepted("A", "ev-a-1"),
        _accepted("B", "ev-b-1"),
        _accepted("A", "ev-a-2"),
        _accepted("D", "ev-d-1"),
    ]
    gap_map = _answered_map()

    def chosen(limit: int) -> list[tuple[str, ...]]:
        items = adjustment_items(accepted, gap_map, max_resume_adjustments=limit)
        return [item.evidence_ids for item in items]

    assert chosen(1) == [("ev-d-1",)]
    assert chosen(3) == [("ev-d-1",), ("ev-a-1",), ("ev-a-2",)]
    assert chosen(4) == [("ev-d-1",), ("ev-a-1",), ("ev-a-2",), ("ev-b-1",)]
    assert chosen(MAX_RESUME_ADJUSTMENTS) == [
        ("ev-d-1",),
        ("ev-a-1",),
        ("ev-a-2",),
        ("ev-b-1",),
        ("ev-c-1",),
    ]


def test_rn604_highest_priority_follows_the_full_rn505_order() -> None:
    """Same priority, different distance: the larger distance first, even against the matrix
    order; priority still beats distance (RN-505)."""
    accepted = [_accepted(letter, f"ev-{letter}") for letter in "ABCDEF"]

    def order(gap_map: GapMap) -> list[str]:
        items = adjustment_items(accepted, gap_map, max_resume_adjustments=MAX_RESUME_ADJUSTMENTS)
        return [item.competency_id.removeprefix("COMP-FIC-") for item in items]

    # A (HIGH) answered with step 2: INFORMATION, distance 0, after D (HIGH, distance 3) although
    # A comes first in the matrix, and before every MEDIUM and LOW gap.
    kinds = dict.fromkeys("BCDEF", GapType.COMPETENCY) | {"A": GapType.INFORMATION}
    assert order(_gap_map(kinds)) == ["D", "A", "B", "E", "F", "C"]
    # D at level 2 (distance 1) now goes after A (COMPETENCY, distance 2).
    at_level_2 = _gap_map(
        dict.fromkeys("ABCDEF", GapType.COMPETENCY),
        assessments=[_assessment("D", "ev-cv-d", level=2)],
    )
    assert order(at_level_2) == ["A", "D", "B", "E", "F", "C"]
    # With a limit of 3, the cut follows that same order.
    items = adjustment_items(accepted, _gap_map(kinds), max_resume_adjustments=3)
    assert [item.competency_id for item in items] == [_cid("D"), _cid("A"), _cid("B")]


@pytest.mark.parametrize("kind", [GapType.EVIDENCE, GapType.PENDING, GapType.UNCLASSIFIED])
def test_rn510_accepted_evidence_only_for_information_or_competency_gaps(kind: GapType) -> None:
    """RN-510: only steps 2 (INFORMATION) and 3 (COMPETENCY) accept conversation evidence."""
    gap_map = _gap_map({"A": kind})
    with pytest.raises(ValueError, match="RN-510"):
        adjustment_items(
            [_accepted("A", "ev-a-1")], gap_map, max_resume_adjustments=MAX_RESUME_ADJUSTMENTS
        )


def test_rn514_evidence_of_a_competency_outside_the_map_says_to_filter_it() -> None:
    with pytest.raises(ValueError, match="RN-514"):
        adjustment_items(
            [_accepted("Z", "ev-z-1")],
            _answered_map(),
            max_resume_adjustments=MAX_RESUME_ADJUSTMENTS,
        )


def test_rn502_ids_with_the_separator_are_refused() -> None:
    """The item ID joins kind, competency and evidence or indicator with ":"; an ID that holds
    ":" could make two items share an ID."""
    with pytest.raises(ValueError, match="':'"):
        adjustment_items(
            [_accepted("A", "ev:a")], _answered_map(), max_resume_adjustments=MAX_RESUME_ADJUSTMENTS
        )
    competency = factories.competency("A")
    odd = dataclasses.replace(competency, id="COMP:A")
    matrix = factories.fictitious_matrix(
        competencies=(odd, factories.competency("B")),
        rungs=tuple(
            dataclasses.replace(
                rung,
                expected_level={"COMP:A": rung.expected_level["COMP-FIC-A"], "COMP-FIC-B": 1},
            )
            for rung in factories.fictitious_matrix().rungs
        ),
    )
    base = compute_gaps(matrix, RUNG, [])
    evidence_map = dataclasses.replace(
        base, gaps=tuple(dataclasses.replace(gap, kind=GapType.EVIDENCE) for gap in base.gaps)
    )
    with pytest.raises(ValueError, match="':'"):
        proof_items(evidence_map, [])
    gap_map = _gap_map({"A": GapType.COMPETENCY})
    topic = dataclasses.replace(_topic("A", 1), indicator_id="IND:A")
    with pytest.raises(ValueError, match="':'"):
        study_items(gap_map, [topic], [], max_topics_per_gap=MAX_TOPICS_PER_GAP)


def test_section4_is_written_tells_the_placeholder_from_a_written_text() -> None:
    (item,) = proof_items(_gap_map({"A": GapType.EVIDENCE}), [])
    assert UNWRITTEN_TEXT == "UNWRITTEN"
    assert is_written(item) is False
    assert is_written(dataclasses.replace(item, text="Fictitious written proof.")) is True


def test_rn604_adjustment_in_week_1_without_hours() -> None:
    (item,) = adjustment_items(
        [_accepted("A", "ev-a-1")], _answered_map(), max_resume_adjustments=MAX_RESUME_ADJUSTMENTS
    )
    assert item.kind is PlanItemType.RESUME_ADJUSTMENT
    assert (item.weekly_hours, item.start_week, item.end_week) == (None, 1, 1)
    assert item.status is PlanItemStatus.NOT_STARTED
    # The text fields stay for the writing (07.12): nothing written, no resource, no type.
    assert (item.text, item.done_criterion) == (UNWRITTEN_TEXT, None)
    assert not is_written(item)
    assert (item.resources, item.proof_type_id, item.neutral_text) == ((), None, False)


def test_rn512_adjustment_generated_even_when_the_gap_remains() -> None:
    """RN-510, step 3: the gap stays COMPETENCY, and the accepted evidence still gives an item;
    step 2 (INFORMATION) too."""
    gap_map = _gap_map(
        {"A": GapType.COMPETENCY, "B": GapType.INFORMATION},
        assessments=[_assessment("A", "ev-a-1", level=1)],
    )
    assert next(gap for gap in gap_map.gaps if gap.competency_id == _cid("A")).distance == 1
    items = adjustment_items(
        [_accepted("A", "ev-a-1", level=1), _accepted("B", "ev-b-1", level=3)],
        gap_map,
        max_resume_adjustments=MAX_RESUME_ADJUSTMENTS,
    )
    assert _summary(items) == [
        (PlanItemType.RESUME_ADJUSTMENT, _cid("A"), ("ev-a-1",)),
        (PlanItemType.RESUME_ADJUSTMENT, _cid("B"), ("ev-b-1",)),
    ]


def test_rn512_evidence_with_accepted_level_0_generates_no_adjustment() -> None:
    """Q-01-6 (A): "accepted" means level 1 or above."""
    items = adjustment_items(
        [_accepted("A", "ev-a-1", level=0)],
        _answered_map(),
        max_resume_adjustments=MAX_RESUME_ADJUSTMENTS,
    )
    assert items == ()


@pytest.mark.parametrize(
    ("accepted", "message"),
    [
        (
            [
                (
                    _cid("A"),
                    AcceptedLevel(
                        level=1, valid_evidence=(factories.resume_evidence(),), discards={}
                    ),
                )
            ],
            "RN-512",
        ),
        ([_accepted("Z", "ev-z-1")], "not a gap"),
        ([_accepted("A", "ev-1"), _accepted("B", "ev-1")], "repeated"),
        ([("COMP-FIC-A",)], "pair"),
        ("COMP-FIC-A", "collection"),
    ],
)
def test_rn604_invalid_accepted_evidence_is_a_programming_error(
    accepted: object, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        adjustment_items(accepted, _answered_map(), max_resume_adjustments=MAX_RESUME_ADJUSTMENTS)  # type: ignore[arg-type]


@pytest.mark.parametrize("limit", [0, -1, True, 2.0])
def test_rn604_invalid_limit_is_a_programming_error(limit: object) -> None:
    with pytest.raises(ValueError, match="max_resume_adjustments"):
        adjustment_items([], _answered_map(), max_resume_adjustments=limit)  # type: ignore[arg-type]


def test_rn605_one_proof_item_per_evidence_gap() -> None:
    gap_map = _gap_map(
        {
            "A": GapType.EVIDENCE,
            "B": GapType.EVIDENCE,
            "C": GapType.COMPETENCY,
            "D": GapType.INFORMATION,
            "E": GapType.PENDING,
            "F": GapType.UNCLASSIFIED,
        }
    )
    items = proof_items(gap_map, [])
    assert _summary(items) == [
        (PlanItemType.PROOF, _cid("A"), ()),
        (PlanItemType.PROOF, _cid("B"), ()),
    ]
    for item in items:
        # The type is chosen by the writing (07.13); the schedule by 07.4.
        assert item.proof_type_id is None
        assert (item.weekly_hours, item.start_week, item.end_week) == (None, None, None)
        assert item.status is PlanItemStatus.NOT_STARTED
        assert (item.text, item.done_criterion, item.resources) == (UNWRITTEN_TEXT, None, ())
    assert len({item.id for item in items}) == 2


def test_rn606_at_most_max_topics_per_gap_per_competency_gap() -> None:
    gap_map = _gap_map({"A": GapType.COMPETENCY, "B": GapType.COMPETENCY})
    topics = [_topic("A", 4), _topic("B", 1), _topic("A", 2), _topic("A", 1), _topic("A", 3)]
    items = study_items(gap_map, topics, [], max_topics_per_gap=MAX_TOPICS_PER_GAP)
    # The first MAX_TOPICS_PER_GAP topics of A by position (1, 2 and 3, never 4), then B's one,
    # in the map's RN-505 order (A is HIGH, B is MEDIUM).
    first_three = [_topic("A", 1), _topic("A", 2), _topic("A", 3), _topic("B", 1)]
    assert items == study_items(gap_map, first_three, [], max_topics_per_gap=MAX_TOPICS_PER_GAP)
    assert [item.competency_id for item in items] == [_cid("A")] * 3 + [_cid("B")]
    assert all(item.kind is PlanItemType.STUDY for item in items)
    assert len({item.id for item in items}) == 4
    limited = study_items(gap_map, topics, [], max_topics_per_gap=2)
    assert limited == (items[0], items[1], items[3])
    assert all(
        (item.weekly_hours, item.start_week, item.end_week) == (None, None, None)
        and (item.text, item.done_criterion, item.proof_type_id) == (UNWRITTEN_TEXT, None, None)
        and item.status is PlanItemStatus.NOT_STARTED
        for item in items
    )


def test_rn606_study_item_ids_follow_the_topic_and_not_its_place_in_the_input() -> None:
    gap_map = _gap_map({"A": GapType.COMPETENCY})
    one = study_items(gap_map, [_topic("A", 1), _topic("A", 2)], [], max_topics_per_gap=3)
    other = study_items(gap_map, [_topic("A", 2), _topic("A", 1)], [], max_topics_per_gap=3)
    assert one == other
    assert one[0].id != one[1].id


def test_rn606_competency_gap_without_topic_is_a_programming_error() -> None:
    """07.17 derives at least one topic per COMPETENCY gap; none means a bug upstream."""
    gap_map = _gap_map({"A": GapType.COMPETENCY, "B": GapType.COMPETENCY})
    with pytest.raises(ValueError, match="COMP-FIC-B"):
        study_items(gap_map, [_topic("A", 1)], [], max_topics_per_gap=MAX_TOPICS_PER_GAP)


def test_rn606_topics_of_gaps_that_are_not_competency_are_ignored() -> None:
    gap_map = _gap_map({"A": GapType.COMPETENCY, "B": GapType.EVIDENCE, "C": GapType.INFORMATION})
    topics = [_topic("A", 1), _topic("B", 1), _topic("C", 1)]
    items = study_items(gap_map, topics, [], max_topics_per_gap=MAX_TOPICS_PER_GAP)
    assert [item.competency_id for item in items] == [_cid("A")]


def test_rn606_pending_or_unclassified_gap_generates_no_item() -> None:
    gap_map = _gap_map(
        {
            "A": GapType.PENDING,
            "B": GapType.UNCLASSIFIED,
            "C": GapType.PENDING,
            "D": GapType.UNCLASSIFIED,
            "E": GapType.PENDING,
            "F": GapType.UNCLASSIFIED,
        }
    )
    topics = [_topic(letter, 1) for letter in "ABCDEF"]
    assessments = [_assessment(letter, f"ev-{letter}") for letter in "ABCDEF"]
    assert study_items(gap_map, topics, assessments, max_topics_per_gap=MAX_TOPICS_PER_GAP) == ()
    assert proof_items(gap_map, assessments) == ()


@pytest.mark.parametrize(
    ("topics", "message"),
    [
        ([_topic("A", 1), _topic("A", 1)], "repeated"),
        (
            [_topic("A", 1), dataclasses.replace(_topic("A", 2), indicator_id="IND-FIC-A-1")],
            "repeated",
        ),
        ([Topic(competency_id="COMP-FIC-Z", indicator_id="IND-FIC-Z-1", position=1)], "not a gap"),
        (["IND-FIC-A-1"], "Topic"),
    ],
)
def test_rn606_invalid_topics_are_a_programming_error(topics: object, message: str) -> None:
    gap_map = _gap_map({"A": GapType.COMPETENCY})
    with pytest.raises(ValueError, match=message):
        study_items(gap_map, topics, [], max_topics_per_gap=MAX_TOPICS_PER_GAP)  # type: ignore[arg-type]


@pytest.mark.parametrize("limit", [0, True, "3"])
def test_rn606_invalid_limit_is_a_programming_error(limit: object) -> None:
    with pytest.raises(ValueError, match="max_topics_per_gap"):
        study_items(_gap_map(), [], [], max_topics_per_gap=limit)  # type: ignore[arg-type]


def test_plan_items_repeated_assessment_is_a_programming_error() -> None:
    gap_map = _gap_map({"A": GapType.EVIDENCE})
    with pytest.raises(ValueError, match="repeated"):
        proof_items(gap_map, [_assessment("A"), _assessment("A")])


def test_rn602_every_item_points_to_competency_and_evidence() -> None:
    """Adjustment: the conversation evidence. Proof and study: the assessment's evidence, when
    there is any."""
    assessments = [
        _assessment("A", "ev-cv-a"),
        _assessment("C", "ev-cv-c-1", "ev-cv-c-2", level=1),
    ]
    gap_map = _gap_map(
        {
            "A": GapType.EVIDENCE,
            "B": GapType.EVIDENCE,
            "C": GapType.COMPETENCY,
            "D": GapType.COMPETENCY,
        },
        assessments=assessments,
    )
    adjustments = adjustment_items(
        [_accepted("C", "ev-conv-c", level=1)],
        gap_map,
        max_resume_adjustments=MAX_RESUME_ADJUSTMENTS,
    )
    proofs = proof_items(gap_map, list(reversed(assessments)))
    study = study_items(
        gap_map,
        [_topic("C", 2), _topic("D", 1)],
        assessments,
        max_topics_per_gap=MAX_TOPICS_PER_GAP,
    )
    assert _summary(adjustments) == [(PlanItemType.RESUME_ADJUSTMENT, _cid("C"), ("ev-conv-c",))]
    assert _summary(proofs) == [
        (PlanItemType.PROOF, _cid("A"), ("ev-cv-a",)),
        (PlanItemType.PROOF, _cid("B"), ()),
    ]
    assert _summary(study) == [
        (PlanItemType.STUDY, _cid("D"), ()),
        (PlanItemType.STUDY, _cid("C"), ("ev-cv-c-1", "ev-cv-c-2")),
    ]
    assert all(item.competency_id for item in (*adjustments, *proofs, *study))


_KINDS = (
    GapType.INFORMATION,
    GapType.EVIDENCE,
    GapType.COMPETENCY,
    GapType.PENDING,
    GapType.UNCLASSIFIED,
)
_LETTERS = "ABCDEF"


@st.composite
def _plan_inputs(draw: st.DrawFn) -> dict[str, object]:
    """Same inputs twice: in a canonical order and shuffled.

    The assessments and topics are shuffled freely. The accepted evidence is interleaved across
    gaps but keeps its order inside each gap, since that order is RN-604's last tie-break.
    """
    kinds = {letter: draw(st.sampled_from(_KINDS)) for letter in _LETTERS}
    assessments = [
        _assessment(letter, *[f"ev-cv-{letter}-{k}" for k in range(count)])
        for letter in _LETTERS
        if (count := draw(st.integers(-1, 2))) >= 0
    ]
    accepted = [
        _accepted(letter, f"ev-conv-{letter}-{k}")
        for letter in _LETTERS
        if kinds[letter] in (GapType.INFORMATION, GapType.COMPETENCY)  # RN-510, steps 2 and 3
        for k in range(draw(st.integers(0, 3)))
    ]
    topics = [
        _topic(letter, position)
        for letter in _LETTERS
        for position in range(
            1, draw(st.integers(1 if kinds[letter] is GapType.COMPETENCY else 0, 4)) + 1
        )
    ]
    labels = [competency_id for competency_id, _ in accepted]
    order = draw(st.permutations(range(len(accepted))))
    queues = {label: iter([pair for pair in accepted if pair[0] == label]) for label in labels}
    interleaved = [next(queues[labels[i]]) for i in order]
    return {
        "gap_map": _gap_map(kinds),
        "assessments": assessments,
        "shuffled_assessments": draw(st.permutations(assessments)),
        "accepted": accepted,
        "shuffled_accepted": interleaved,
        "topics": topics,
        "shuffled_topics": draw(st.permutations(topics)),
        "max_resume_adjustments": draw(st.integers(1, 10)),
        "max_topics_per_gap": draw(st.integers(1, 5)),
    }


@given(inputs=_plan_inputs())
def test_rn502_property_same_inputs_same_items(inputs: dict[str, object]) -> None:
    gap_map = inputs["gap_map"]
    max_adjustments = inputs["max_resume_adjustments"]
    max_topics = inputs["max_topics_per_gap"]
    assert isinstance(gap_map, GapMap)
    assert isinstance(max_adjustments, int)
    assert isinstance(max_topics, int)

    def items(accepted: object, assessments: object, topics: object) -> tuple[PlanItem, ...]:
        return (
            *adjustment_items(accepted, gap_map, max_resume_adjustments=max_adjustments),  # type: ignore[arg-type]
            *proof_items(gap_map, assessments),  # type: ignore[arg-type]
            *study_items(gap_map, topics, assessments, max_topics_per_gap=max_topics),  # type: ignore[arg-type]
        )

    first = items(inputs["accepted"], inputs["assessments"], inputs["topics"])
    assert items(inputs["accepted"], inputs["assessments"], inputs["topics"]) == first
    shuffled = items(
        inputs["shuffled_accepted"], inputs["shuffled_assessments"], inputs["shuffled_topics"]
    )
    assert shuffled == first
    assert len({item.id for item in first}) == len(first)
    kinds = {gap.competency_id: gap.kind for gap in gap_map.gaps}
    adjustments = [item for item in first if item.kind is PlanItemType.RESUME_ADJUSTMENT]
    assert len(adjustments) <= max_adjustments
    for item in first:
        if item.kind is PlanItemType.PROOF:
            assert kinds[item.competency_id] is GapType.EVIDENCE
        if item.kind is PlanItemType.STUDY:
            assert kinds[item.competency_id] is GapType.COMPETENCY
    for competency_id in kinds:
        study = [
            i for i in first if i.kind is PlanItemType.STUDY and i.competency_id == competency_id
        ]
        assert len(study) <= max_topics


# ------------------------------------- "to confirm", strengths and requirements (task 07.2)


def _to_confirm_map() -> GapMap:
    """D and E PENDING, B and C UNCLASSIFIED, A EVIDENCE and F COMPETENCY."""
    return _gap_map(
        {
            "A": GapType.EVIDENCE,
            "B": GapType.UNCLASSIFIED,
            "C": GapType.UNCLASSIFIED,
            "D": GapType.PENDING,
            "E": GapType.PENDING,
            "F": GapType.COMPETENCY,
        }
    )


def test_rn609_pending_and_unclassified_go_to_to_confirm() -> None:
    to_confirm = competencies_to_confirm(_to_confirm_map())
    assert set(to_confirm) == {_cid("B"), _cid("C"), _cid("D"), _cid("E")}
    assert len(to_confirm) == 4
    every_kind = _gap_map(
        {"A": GapType.INFORMATION, "B": GapType.EVIDENCE, "C": GapType.COMPETENCY}
    )
    assert set(competencies_to_confirm(every_kind)) == {_cid("D"), _cid("E"), _cid("F")}
    assert competencies_to_confirm(_answered_map()) == ()


def test_rn609_to_confirm_by_priority_high_before_medium_before_low() -> None:
    """Only the priority level: the map is built out of priority order on purpose, so the result
    cannot come from the map's order alone. The tie-break inside a level is 07.6's."""
    by_id = {gap.competency_id: gap for gap in _gap_map().gaps}
    scrambled = [by_id[_cid(letter)] for letter in "CBAFED"]
    gap_map = GapMap(
        matrix_id=MATRIX.id,
        matrix_version=MATRIX.version,
        rung_id=RUNG,
        gaps=tuple(dataclasses.replace(gap, order=i) for i, gap in enumerate(scrambled, 1)),
    )
    priorities = [
        by_id[competency_id].priority for competency_id in competencies_to_confirm(gap_map)
    ]
    assert priorities == [Priority.HIGH] * 2 + [Priority.MEDIUM] * 2 + [Priority.LOW] * 2


def test_rn609_to_confirm_without_hours_and_outside_the_track() -> None:
    gap_map = _to_confirm_map()
    to_confirm = competencies_to_confirm(gap_map)
    assert all(isinstance(competency_id, str) for competency_id in to_confirm)
    items = (
        *proof_items(gap_map, []),
        *study_items(
            gap_map,
            [_topic(letter, 1) for letter in "BCDEF"],
            [],
            max_topics_per_gap=MAX_TOPICS_PER_GAP,
        ),
    )
    assert {item.competency_id for item in items} == {_cid("A"), _cid("F")}
    assert not set(to_confirm) & {item.competency_id for item in items}


def test_rn513_gap_not_resolved_at_the_end_of_the_interview_goes_to_to_confirm() -> None:
    """The interview ends by the question limit (RN-508 (b)) with gaps still UNCLASSIFIED and one
    skipped (PENDING): all of them go to "to confirm"."""
    gap_map = _gap_map({"D": GapType.COMPETENCY, "A": GapType.PENDING})
    reason = interview_end_reason(gap_map, questions_asked=2, wants_to_stop=False, max_questions=2)
    assert reason is InterviewEndReason.QUESTION_LIMIT
    assert competencies_to_confirm(gap_map) == tuple(_cid(letter) for letter in "ABEFC")


def test_rn506_strengths_from_the_stage_1_set_enter_the_plan() -> None:
    """A (ESSENTIAL) and B (IMPORTANT) reach the expected level; C (DESIRABLE) too, but it is not
    a strength. The plan takes exactly the stage 1 set (`gaps.strengths`)."""
    assessments = [
        _assessment("A", "ev-a", level=2),
        _assessment("B", "ev-b", level=4),
        _assessment("C", "ev-c", level=3),
    ]
    gap_map = _gap_map(assessments=assessments)
    plan_set = plan_strengths(MATRIX, gap_map, assessments)
    assert isinstance(plan_set, tuple)
    assert len(plan_set) == len(set(plan_set))
    assert set(plan_set) == strengths(MATRIX, gap_map, assessments) == {_cid("A"), _cid("B")}
    assert plan_strengths(MATRIX, gap_map, list(reversed(assessments))) == plan_set
    assert plan_strengths(MATRIX, _gap_map(), []) == ()


def _requirements_matrix() -> Matrix:
    """Two fictitious requirements, with reserved .invalid and example.org sources."""
    return dataclasses.replace(
        MATRIX,
        formal_requirements=(
            FormalRequirement(
                id="REQ-FIC-1",
                kind=RequirementType.EDUCATION,
                description=factories.text("Fictitious education requirement"),
                official_source=factories.FICTITIOUS_URL,
            ),
            FormalRequirement(
                id="REQ-FIC-2",
                kind=RequirementType.PROFESSIONAL_REGISTRATION,
                description=factories.text("Fictitious registration requirement"),
                official_source="https://example.org/fictitious-council",
            ),
        ),
    )


def _draft_matrix() -> Matrix:
    return dataclasses.replace(
        MATRIX, source=MatrixSource.DRAFT, formal_requirements=(), curation=None
    )


def _plan_with(matrix: Matrix) -> Plan:
    return Plan(
        id="plan-fic-1",
        account_id="account-fic-1",
        version=1,
        created_at=datetime(2026, 12, 30, tzinfo=UTC),
        goal=Goal(
            matrix_id=matrix.id,
            matrix_version=matrix.version,
            rung_id=RUNG,
            deadline_months=3,
            weekly_hours=5,
            company_type=None,
            transition_type=TransitionType.LEVEL_UP,
        ),
        matrix_id=matrix.id,
        matrix_version=matrix.version,
        profile_version=1,
        horizon_weeks=12,
        requirements=plan_requirements(matrix),
        strengths=(),
        items=(),
        to_confirm=(),
        overview=(),
        draft_matrix=matrix.source is MatrixSource.DRAFT,
        language=ContentLanguage.PT,
        prompt_versions={},
    )


def test_rn608_matrix_requirements_enter_with_official_source_and_not_provided() -> None:
    matrix = _requirements_matrix()
    requirements = plan_requirements(matrix)
    assert requirements == (
        PlanRequirement(requirement_id="REQ-FIC-1", status=RequirementStatus.NOT_PROVIDED),
        PlanRequirement(requirement_id="REQ-FIC-2", status=RequirementStatus.NOT_PROVIDED),
    )
    sources = {
        requirement.id: requirement.official_source for requirement in matrix.formal_requirements
    }
    assert [sources[requirement.requirement_id] for requirement in requirements] == [
        factories.FICTITIOUS_URL,
        "https://example.org/fictitious-council",
    ]
    assert not shows_draft_requirements_notice(matrix)


@pytest.mark.parametrize(
    "status",
    [RequirementStatus.HAVE, RequirementStatus.DO_NOT_HAVE, RequirementStatus.IN_PROGRESS],
)
def test_rn608_person_marks_have_do_not_have_or_in_progress(status: RequirementStatus) -> None:
    plan = _plan_with(_requirements_matrix())
    marked = mark_requirement(plan, "REQ-FIC-2", status)
    assert marked is not plan
    assert [(r.requirement_id, r.status) for r in marked.requirements] == [
        ("REQ-FIC-1", RequirementStatus.NOT_PROVIDED),
        ("REQ-FIC-2", status),
    ]
    assert plan.requirements[1].status is RequirementStatus.NOT_PROVIDED
    assert dataclasses.replace(marked, requirements=plan.requirements) == plan
    again = mark_requirement(marked, "REQ-FIC-2", RequirementStatus.HAVE)
    assert again.requirements[1].status is RequirementStatus.HAVE


def test_rn608_marking_an_unknown_requirement_or_not_provided_is_an_error() -> None:
    plan = _plan_with(_requirements_matrix())
    with pytest.raises(ValueError, match="REQ-FIC-9"):
        mark_requirement(plan, "REQ-FIC-9", RequirementStatus.HAVE)
    with pytest.raises(ValueError, match="NOT_PROVIDED"):
        mark_requirement(plan, "REQ-FIC-1", RequirementStatus.NOT_PROVIDED)
    with pytest.raises(ValueError, match="MAYBE"):
        mark_requirement(plan, "REQ-FIC-1", "MAYBE")  # type: ignore[arg-type]


def test_rn608_status_is_not_deduced_from_the_resume() -> None:
    """The guard is the signature: `plan_requirements` takes only the matrix, so no resume or
    profile can reach it, and every requirement comes out NOT_PROVIDED until the person marks it."""
    matrix = _requirements_matrix()
    assert list(inspect.signature(plan_requirements).parameters) == ["matrix"]
    assert all(
        requirement.status is RequirementStatus.NOT_PROVIDED
        for requirement in plan_requirements(matrix)
    )


def test_rn408_formal_requirement_never_becomes_a_gap_or_an_item() -> None:
    """The same matrix with and without formal requirements gives the same gaps, items and "to
    confirm": the requirements change nothing outside their own block."""
    with_requirements = _requirements_matrix()
    without_requirements = dataclasses.replace(with_requirements, formal_requirements=())
    kinds = {
        "A": GapType.EVIDENCE,
        "B": GapType.COMPETENCY,
        "C": GapType.PENDING,
        "D": GapType.COMPETENCY,
        "E": GapType.UNCLASSIFIED,
        "F": GapType.EVIDENCE,
    }
    topics = [_topic(letter, 1) for letter in "ABCDEF"]

    def outputs(matrix: Matrix) -> tuple[object, ...]:
        classified = _gap_map(kinds, matrix=matrix)
        return (
            compute_gaps(matrix, RUNG, []),
            proof_items(classified, []),
            study_items(classified, topics, [], max_topics_per_gap=MAX_TOPICS_PER_GAP),
            competencies_to_confirm(classified),
        )

    first = outputs(with_requirements)
    assert all(first[1:])
    assert first == outputs(without_requirements)
    assert [r.requirement_id for r in plan_requirements(with_requirements)] == [
        "REQ-FIC-1",
        "REQ-FIC-2",
    ]


def test_rn408_draft_matrix_without_requirements_and_with_notice() -> None:
    draft = _draft_matrix()
    assert plan_requirements(draft) == ()
    assert shows_draft_requirements_notice(draft)
    assert _plan_with(draft).requirements == ()
    with_requirements = dataclasses.replace(
        draft, formal_requirements=_requirements_matrix().formal_requirements
    )
    with pytest.raises(ValueError, match="RN-408"):
        plan_requirements(with_requirements)
    assert not shows_draft_requirements_notice(MATRIX)
    assert not shows_draft_requirements_notice(dataclasses.replace(MATRIX, formal_requirements=()))


# ---------------------------------------------------------- plan assembly by template (07.5)

TRANSLATION_FILES = tuple(
    Path(__file__).resolve().parents[3] / "frontend" / "src" / "i18n" / name
    for name in ("pt-BR.json", "en.json")
)
CREATED_AT = datetime(2026, 12, 30, 12, tzinfo=UTC)
TEMPLATE_ORDER = (
    PlanSection.DRAFT_NOTICE,
    PlanSection.FORMAL_REQUIREMENTS,
    PlanSection.GAP_MAP,
    PlanSection.STRENGTHS,
    PlanSection.RESUME_ADJUSTMENTS,
    PlanSection.PROOFS_TO_BUILD,
    PlanSection.STUDY_TRACK,
    PlanSection.TO_CONFIRM,
    PlanSection.OVERVIEW,
    PlanSection.FIXED_NOTICE,
)
"""RN-601, word for word: draft matrix notice (if any), formal requirements, gap map, strengths,
resume adjustments, proofs to build, study track, to confirm, overview and fixed notice."""


def _goal(matrix: Matrix, *, deadline_months: int = 2, weekly_hours: int = 6) -> Goal:
    return Goal(
        matrix_id=matrix.id,
        matrix_version=matrix.version,
        rung_id=RUNG,
        deadline_months=deadline_months,
        weekly_hours=weekly_hours,
        company_type=None,
        transition_type=TransitionType.LEVEL_UP,
    )


class _FakeScheduler:
    """Stands in for 07.4's `schedule_items`: the gaps in `leaving` leave whole to the overview;
    every other item gets half the weekly hours, from week 1 to the end of the horizon. Records
    each call."""

    def __init__(self, leaving: Iterable[str] = ()) -> None:
        self.leaving = frozenset(leaving)
        self.calls: list[tuple[tuple[PlanItem, ...], GapMap, int, int]] = []

    def __call__(
        self,
        items: tuple[PlanItem, ...],
        gap_map: GapMap,
        *,
        weekly_hours: int,
        horizon_weeks: int,
    ) -> ItemSchedule:
        self.calls.append((items, gap_map, weekly_hours, horizon_weeks))
        kept = tuple(
            dataclasses.replace(
                item,
                weekly_hours=Fraction(weekly_hours, 2),
                start_week=1,
                end_week=horizon_weeks,
            )
            for item in items
            if item.competency_id not in self.leaving
        )
        overview = tuple(
            dict.fromkeys(
                item.competency_id for item in items if item.competency_id in self.leaving
            )
        )
        return ItemSchedule(items=kept, overview=overview)


_TEMPLATE_KINDS = {
    "B": GapType.EVIDENCE,
    "C": GapType.PENDING,
    "D": GapType.COMPETENCY,
    "E": GapType.UNCLASSIFIED,
    "F": GapType.COMPETENCY,
}
"""A reaches its expected level (a strength, outside the map); RN-505 order D, B, E, F, C."""


def _assemble(
    matrix: Matrix | None = None,
    *,
    scheduler: object = None,
    accepted: Iterable[tuple[str, AcceptedLevel]] | None = None,
    **overrides: object,
) -> Plan:
    matrix = matrix or _requirements_matrix()
    assessments = [_assessment("A", "ev-cv-a", level=2), _assessment("D", "ev-cv-d")]
    arguments: dict[str, object] = {
        "plan_id": "plan-fic-1",
        "account_id": "account-fic-1",
        "version": 1,
        "created_at": CREATED_AT,
        "goal": _goal(matrix),
        "matrix": matrix,
        "gap_map": _gap_map(_TEMPLATE_KINDS, assessments, matrix=matrix),
        "profile_version": 3,
        "assessments": assessments,
        "accepted_evidence": (
            [_accepted("D", "ev-conv-d-1")] if accepted is None else list(accepted)
        ),
        "topics": [_topic("D", 1), _topic("D", 2), _topic("F", 1)],
        "language": ContentLanguage.PT,
        "schedule_items": scheduler or _FakeScheduler(leaving=[_cid("F")]),
        "horizon_weeks": HORIZON_WEEKS,
        "max_resume_adjustments": MAX_RESUME_ADJUSTMENTS,
        "max_topics_per_gap": MAX_TOPICS_PER_GAP,
    }
    arguments.update(overrides)
    return assemble_plan(**arguments)  # type: ignore[arg-type]


def _written(plan: Plan) -> Plan:
    """The plan after the writing (07.12 to 07.14): every item with a fictitious text."""
    return dataclasses.replace(
        plan,
        items=tuple(
            dataclasses.replace(item, text=f"Fictitious text of {item.id}.") for item in plan.items
        ),
    )


def _entries(section: Section) -> list[tuple[str, str | None]]:
    return [(entry.ref, entry.note_key) for entry in section.entries]


def _resource() -> Resource:
    return Resource(
        url="https://example.org/fictitious-topic",
        title="Fictitious resource",
        domain="example.org",
        language=ContentLanguage.PT,
        accessed_on=date(2026, 12, 30),
    )


def test_rn601_sections_in_the_template_order() -> None:
    plan = _written(_assemble())
    study_d1 = "STUDY:COMP-FIC-D:IND-FIC-D-1"
    plan = dataclasses.replace(
        plan,
        items=tuple(
            dataclasses.replace(item, resources=(_resource(),)) if item.id == study_d1 else item
            for item in plan.items
        ),
    )
    template = sections(plan)
    assert tuple(section.kind for section in template) == TEMPLATE_ORDER[1:]
    by_kind = {section.kind: section for section in template}
    assert _entries(by_kind[PlanSection.FORMAL_REQUIREMENTS]) == [
        ("REQ-FIC-1", None),
        ("REQ-FIC-2", None),
    ]
    assert by_kind[PlanSection.FORMAL_REQUIREMENTS].notice_key is None
    assert _entries(by_kind[PlanSection.GAP_MAP]) == []
    assert _entries(by_kind[PlanSection.STRENGTHS]) == [(_cid("A"), None)]
    assert _entries(by_kind[PlanSection.RESUME_ADJUSTMENTS]) == [
        ("RESUME_ADJUSTMENT:COMP-FIC-D:ev-conv-d-1", None)
    ]
    assert _entries(by_kind[PlanSection.PROOFS_TO_BUILD]) == [("PROOF:COMP-FIC-B", None)]
    # RN-607 step 7: the topic without an accepted link carries the "no verified resource" key.
    assert _entries(by_kind[PlanSection.STUDY_TRACK]) == [
        (study_d1, None),
        ("STUDY:COMP-FIC-D:IND-FIC-D-2", NO_VERIFIED_RESOURCE_KEY),
    ]
    assert _entries(by_kind[PlanSection.TO_CONFIRM]) == [(_cid("E"), None), (_cid("C"), None)]
    assert _entries(by_kind[PlanSection.OVERVIEW]) == [(_cid("F"), None)]
    for kind, section in by_kind.items():
        if kind is PlanSection.FIXED_NOTICE:
            assert section.title_key is None
        else:
            assert section.title_key == f"plan.sections.{kind.value.lower()}"

    draft = _written(_assemble(_draft_matrix()))
    assert tuple(section.kind for section in sections(draft)) == TEMPLATE_ORDER


def test_rn812_every_text_of_the_template_is_a_key_of_the_translation_files() -> None:
    """RN-812: the domain writes no literal text; every key it uses exists in pt-BR and en."""
    keys: set[str] = set()
    for plan in (_written(_assemble()), _written(_assemble(_draft_matrix()))):
        for section in sections(plan):
            keys.update(k for k in (section.title_key, section.notice_key) if k is not None)
            keys.update(e.note_key for e in section.entries if e.note_key is not None)
    assert NO_VERIFIED_RESOURCE_KEY in keys
    for path in TRANSLATION_FILES:
        catalog = json.loads(path.read_text(encoding="utf-8"))
        for key in keys:
            value: object = catalog
            for part in key.split("."):
                assert isinstance(value, dict), f"{key} missing in {path.name}"
                assert part in value, f"{key} missing in {path.name}"
                value = value[part]
            assert isinstance(value, str)
            assert value


def test_rn601_draft_notice_only_with_draft_matrix() -> None:
    curated = sections(_written(_assemble()))
    assert PlanSection.DRAFT_NOTICE not in {section.kind for section in curated}
    draft_plan = _written(_assemble(_draft_matrix()))
    assert draft_plan.draft_matrix
    draft = sections(draft_plan)
    assert draft[0].kind is PlanSection.DRAFT_NOTICE
    assert draft[0].notice_key == DRAFT_MATRIX_LABEL_KEY  # RN-407 label
    assert draft[0].title_key is None
    assert draft[0].entries == ()
    # RN-408: a draft lists no requirements; the block shows the notice in their place.
    requirements = draft[1]
    assert requirements.kind is PlanSection.FORMAL_REQUIREMENTS
    assert requirements.entries == ()
    assert requirements.notice_key == DRAFT_REQUIREMENTS_NOTICE_KEY
    assert not _assemble().draft_matrix
    curated_without = _written(_assemble(dataclasses.replace(MATRIX, formal_requirements=())))
    block = sections(curated_without)[0]
    assert block.kind is PlanSection.FORMAL_REQUIREMENTS
    assert (block.entries, block.notice_key) == ((), None)


def test_rn601_structure_assembled_without_llm() -> None:
    """The function receives no port at all: every parameter is a domain value or the
    scheduling function, and the module imports nothing outside the domain."""
    hints = typing.get_type_hints(assemble_plan)
    for name, hint in hints.items():
        for part in (hint, *typing.get_args(hint)):
            module = getattr(part, "__module__", "builtins")
            assert not module.startswith(("gradus.ports", "gradus.adapters", "gradus.use_cases")), (
                f"{name}: {module}"
            )
    imported = {getattr(value, "__module__", "") for value in vars(plan_module).values()} | {
        value.__name__ for value in vars(plan_module).values() if isinstance(value, ModuleType)
    }
    assert not {
        m for m in imported if m.startswith("gradus.") and not m.startswith("gradus.domain")
    }
    plan = _assemble()
    assert plan.prompt_versions == {}
    assert all(not is_written(item) for item in plan.items)


def test_rn601_items_in_the_rule_order_and_pointing_to_competency_and_evidence() -> None:
    """RN-601 and RN-602: adjustments, proofs and study, each in RN-505 order, from 07.3; every
    item keeps its competency and evidence."""
    plan = _assemble()
    assert [(item.kind, item.competency_id, item.evidence_ids) for item in plan.items] == [
        (PlanItemType.RESUME_ADJUSTMENT, _cid("D"), ("ev-conv-d-1",)),
        (PlanItemType.PROOF, _cid("B"), ()),
        (PlanItemType.STUDY, _cid("D"), ("ev-cv-d",)),
        (PlanItemType.STUDY, _cid("D"), ("ev-cv-d",)),
    ]
    assert plan.to_confirm == (_cid("E"), _cid("C"))
    assert plan.strengths == (_cid("A"),)
    assert plan.overview == (_cid("F"),)


def test_rn410_plan_records_matrix_id_matrix_version_and_profile_version() -> None:
    matrix = dataclasses.replace(_requirements_matrix(), version="2.1.0")
    plan = _assemble(matrix)
    assert (plan.matrix_id, plan.matrix_version, plan.profile_version) == (
        matrix.id,
        "2.1.0",
        3,
    )
    assert plan.goal == _goal(matrix)
    assert (plan.id, plan.account_id, plan.version, plan.created_at) == (
        "plan-fic-1",
        "account-fic-1",
        1,
        CREATED_AT,
    )
    assert plan.language is ContentLanguage.PT
    assert plan.requirements == plan_requirements(matrix)


def _other_versions() -> list[tuple[str, object, str]]:
    matrix = _requirements_matrix()
    goal = _goal(matrix)
    gap_map = _gap_map(_TEMPLATE_KINDS, [_assessment("A", "ev-cv-a", level=2)], matrix=matrix)
    return [
        ("goal", dataclasses.replace(goal, matrix_id="OTHER_MATRIX"), "goal"),
        ("goal", dataclasses.replace(goal, matrix_version="9.9.9"), "goal"),
        ("gap_map", dataclasses.replace(gap_map, matrix_version="9.9.9"), "map"),
    ]


@pytest.mark.parametrize(("field", "value", "message"), _other_versions())
def test_rn410_matrix_goal_and_map_of_other_versions_are_a_programming_error(
    field: str, value: object, message: str
) -> None:
    with pytest.raises(ValueError, match=f"RN-410.*{message}"):
        _assemble(_requirements_matrix(), **{field: value})  # type: ignore[arg-type]


def test_rn410_goal_of_another_rung_is_a_programming_error() -> None:
    matrix = _requirements_matrix()
    with pytest.raises(ValueError, match="rung"):
        _assemble(matrix, goal=dataclasses.replace(_goal(matrix), rung_id="RUNG-FIC-1"))


def test_rn610_1_scheduler_receives_only_proof_and_study_items_and_the_rn603_horizon() -> None:
    scheduler = _FakeScheduler()
    matrix = _requirements_matrix()
    plan = _assemble(matrix, scheduler=scheduler, goal=_goal(matrix, deadline_months=2))
    ((items, gap_map, weekly_hours, horizon_weeks),) = scheduler.calls
    assert {item.kind for item in items} == {PlanItemType.PROOF, PlanItemType.STUDY}
    assert (
        gap_map.gaps
        == _gap_map(_TEMPLATE_KINDS, [_assessment("A", "ev-cv-a", level=2)], matrix=matrix).gaps
    )
    assert (weekly_hours, horizon_weeks) == (6, 8)  # RN-603: min(13, 2 × 4)
    assert plan.horizon_weeks == 8
    scheduled = [item for item in plan.items if item.kind is not PlanItemType.RESUME_ADJUSTMENT]
    assert all(item.weekly_hours == 3 and item.end_week == 8 for item in scheduled)
    adjustment = plan.items[0]
    assert (adjustment.weekly_hours, adjustment.start_week, adjustment.end_week) == (None, 1, 1)


def test_rn611_gap_that_leaves_takes_its_items_to_the_overview() -> None:
    """By #77 (01.29) a gap that does not fit leaves whole: none of its PROOF or STUDY items
    stays in the plan, and the overview keeps the scheduler's competencies (sorting is 07.6's)."""
    plan = _assemble(scheduler=_FakeScheduler(leaving=[_cid("B"), _cid("F")]))
    assert plan.overview == (_cid("B"), _cid("F"))
    assert [item.id for item in plan.items] == [
        "RESUME_ADJUSTMENT:COMP-FIC-D:ev-conv-d-1",
        "STUDY:COMP-FIC-D:IND-FIC-D-1",
        "STUDY:COMP-FIC-D:IND-FIC-D-2",
    ]


def test_adjustment_of_a_gap_in_the_overview_waits_for_issue_113() -> None:
    """Open rule question #113 (#73 was closed without an answer): whether a leaving gap's
    RESUME_ADJUSTMENT items leave with it.
    Assembly does not decide: it refuses the case instead of picking a reading."""
    with pytest.raises(ValueError, match="#113"):
        _assemble(scheduler=_FakeScheduler(leaving=[_cid("D")]))


def _bad_scheduler(change: str) -> object:
    def schedule(
        items: tuple[PlanItem, ...], gap_map: GapMap, *, weekly_hours: int, horizon_weeks: int
    ) -> ItemSchedule:
        good = _FakeScheduler()(
            items, gap_map, weekly_hours=weekly_hours, horizon_weeks=horizon_weeks
        )
        kept = list(good.items)
        overview = list(good.overview)
        if change == "text":
            kept[0] = dataclasses.replace(kept[0], text="Changed by the scheduler.")
        elif change == "unscheduled":
            kept[0] = items[0]
        elif change == "vanished":
            kept.pop()
        elif change == "both":
            overview.append(kept[0].competency_id)
        elif change == "unknown_item":
            kept.append(dataclasses.replace(kept[0], id="PROOF:COMP-FIC-Z"))
        elif change == "unknown_overview":
            overview.append(_cid("Z"))
        elif change == "adjustment":
            kept.append(
                dataclasses.replace(
                    items[0],
                    id="RESUME_ADJUSTMENT:x",
                    kind=PlanItemType.RESUME_ADJUSTMENT,
                    start_week=1,
                    end_week=1,
                )
            )
        elif change in ("no_start_week", "start_after_end"):
            # `PlanItem` refuses these shapes, so the item is forged past its invariant: the
            # assembly must not rely on the entity alone.
            forged = copy.copy(kept[0])
            weeks = {"start_week": None} if change == "no_start_week" else {"start_week": 2}
            for name, week in {**weeks, "end_week": 1}.items():
                object.__setattr__(forged, name, week)
            kept[0] = forged
        elif change == "after_horizon":
            kept[0] = dataclasses.replace(kept[0], end_week=horizon_weeks + 1)
        elif change == "not_a_schedule":
            return kept  # type: ignore[return-value]
        return ItemSchedule(items=tuple(kept), overview=tuple(overview))

    return schedule


@pytest.mark.parametrize(
    "change",
    [
        "text",
        "unscheduled",
        "vanished",
        "both",
        "unknown_item",
        "unknown_overview",
        "adjustment",
        "no_start_week",
        "start_after_end",
        "after_horizon",
        "not_a_schedule",
    ],
)
def test_schedule_that_changes_more_than_hours_and_weeks_is_a_programming_error(
    change: str,
) -> None:
    with pytest.raises(ValueError, match="schedul"):
        _assemble(scheduler=_bad_scheduler(change))


def test_rn807_last_section_is_always_the_fixed_notice() -> None:
    plans = (
        _written(_assemble()),
        _written(_assemble(_draft_matrix())),
        _written(_assemble(accepted=[], topics=[_topic("D", 1), _topic("F", 1)])),
    )
    for plan in plans:
        last = sections(plan)[-1]
        assert last.kind is PlanSection.FIXED_NOTICE
        assert last.notice_key == FIXED_NOTICE_KEY
        assert (last.title_key, last.entries) == (None, ())
        assert [s.kind for s in sections(plan)].count(PlanSection.FIXED_NOTICE) == 1


def test_rn601_template_of_an_unwritten_plan_is_refused() -> None:
    """The template is what reaches the person; an item still without text (07.3's placeholder)
    must not reach it (`is_written`)."""
    with pytest.raises(ValueError, match="written"):
        sections(_assemble())
    with pytest.raises(ValueError, match="Plan"):
        sections("plan")  # type: ignore[arg-type]


def _property_scheduler(gap_map: GapMap) -> _FakeScheduler:
    """The last EVIDENCE gap by RN-505 leaves: an EVIDENCE gap has no accepted evidence, so no
    adjustment, and the case stays away from #113."""
    evidence = [gap.competency_id for gap in gap_map.gaps if gap.kind is GapType.EVIDENCE]
    return _FakeScheduler(leaving=evidence[-1:])


@given(inputs=_plan_inputs(), draft=st.booleans())
def test_rn502_property_same_input_same_plan_without_texts(
    inputs: dict[str, object], draft: bool
) -> None:
    gap_map = inputs["gap_map"]
    assert isinstance(gap_map, GapMap)
    matrix = _draft_matrix() if draft else _requirements_matrix()
    gap_map = dataclasses.replace(gap_map, matrix_id=matrix.id, matrix_version=matrix.version)

    def plan(accepted: object, assessments: object, topics: object) -> Plan:
        return assemble_plan(
            plan_id="plan-fic-1",
            account_id="account-fic-1",
            version=1,
            created_at=CREATED_AT,
            goal=_goal(matrix),
            matrix=matrix,
            gap_map=gap_map,
            profile_version=1,
            assessments=assessments,  # type: ignore[arg-type]
            accepted_evidence=accepted,  # type: ignore[arg-type]
            topics=topics,  # type: ignore[arg-type]
            language=ContentLanguage.EN,
            schedule_items=_property_scheduler(gap_map),
            horizon_weeks=HORIZON_WEEKS,
            max_resume_adjustments=inputs["max_resume_adjustments"],  # type: ignore[arg-type]
            max_topics_per_gap=inputs["max_topics_per_gap"],  # type: ignore[arg-type]
        )

    first = plan(inputs["accepted"], inputs["assessments"], inputs["topics"])
    assert plan(inputs["accepted"], inputs["assessments"], inputs["topics"]) == first
    shuffled = plan(
        inputs["shuffled_accepted"], inputs["shuffled_assessments"], inputs["shuffled_topics"]
    )
    assert shuffled == first
    assert all(
        not is_written(item) and item.done_criterion is None and item.resources == ()
        for item in first.items
    )
    assert first.prompt_versions == {}
    assert first.draft_matrix is draft
    assert sections(_written(first)) == sections(_written(shuffled))
