"""Plan horizon (RN-603, task 01.11) and plan items (RN-604 to RN-606, task 07.3).

`horizon_weeks` = min(`HORIZON_WEEKS`, `deadline_months` × 4). The parameters come from section
13 (`config.py`) and reach the domain as arguments.
"""

import dataclasses
from collections.abc import Iterable, Mapping

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.evidence import AcceptedLevel
from gradus.domain.gaps import GapMap, compute_gaps, sort_gaps
from gradus.domain.models import (
    CompetencyAssessment,
    GapType,
    Matrix,
    PlanItem,
    PlanItemStatus,
    PlanItemType,
    Topic,
)
from gradus.domain.plan import (
    UNWRITTEN_TEXT,
    WEEKS_PER_MONTH,
    adjustment_items,
    compute_horizon_weeks,
    is_written,
    proof_items,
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
