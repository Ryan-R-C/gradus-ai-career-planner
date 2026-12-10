"""Hour allocation: weights and proportional hours (RN-610, steps 1, 2 and 5; task 01.19).

Steps 3 (items below the minimum) and 4 (weekly schedule) come in tasks 01.20 and 01.21. The
parameters come from section 13 (`config.py`) and reach the domain as arguments; the
competency IDs are fictitious (RN-901).
"""

import dataclasses
from fractions import Fraction
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.allocation import AllocatableItem, distribute_hours
from gradus.domain.models import MAX_LEVEL, Importance, PlanItemType

PARAMETERS = Parameters()
WEIGHTS = PARAMETERS.importance_weight  # ESSENTIAL=3, IMPORTANT=2, DESIRABLE=1 in section 13
PROOF, STUDY, ADJUSTMENT = PlanItemType.PROOF, PlanItemType.STUDY, PlanItemType.RESUME_ADJUSTMENT


def _item(
    id: str,
    kind: PlanItemType = PROOF,
    *,
    competency_id: str = "COMP-FIC-A",
    importance: Importance = Importance.ESSENTIAL,
    distance: int = 2,
    gap_order: int = 1,
    position_in_group: int = 1,
) -> AllocatableItem:
    return AllocatableItem(
        id=id,
        kind=kind,
        competency_id=competency_id,
        importance=importance,
        distance=distance,
        gap_order=gap_order,
        position_in_group=position_in_group,
    )


def _distribute(
    items: Any, *, weekly_hours: int = 5, horizon_weeks: int = 13, weights: Any = WEIGHTS
) -> dict[str, Fraction]:
    return dict(
        distribute_hours(
            items,
            weekly_hours=weekly_hours,
            horizon_weeks=horizon_weeks,
            importance_weight=weights,
        )
    )


# ---------------------------------------------------------------- step 1


def test_rn610_1_only_proof_and_study_receive_hours() -> None:
    items = (
        _item("proof"),
        _item("study", STUDY, position_in_group=2),
        _item("adjustment", ADJUSTMENT, position_in_group=3),
    )
    assert _distribute(items) == {"proof": Fraction(65, 2), "study": Fraction(65, 2)}


def test_rn610_1_resume_adjustment_does_not_dilute_its_gap() -> None:
    """Gaps A and B weigh the same (3 × 2); A's adjustment must not halve A's share."""
    items = (
        _item("a-proof"),
        _item("a-adjustment", ADJUSTMENT, position_in_group=2),
        _item("b-proof", competency_id="COMP-FIC-B", gap_order=2),
    )
    assert _distribute(items) == {"a-proof": Fraction(65, 2), "b-proof": Fraction(65, 2)}


def test_rn610_1_information_gap_with_distance_0_is_accepted_and_gets_nothing() -> None:
    """Answer (A) to Q-01-5: an INFORMATION gap stays a gap with distance 0 and yields a resume
    adjustment (RN-512), which the allocation receives without giving it hours."""
    items = (
        _item("a-proof"),
        _item("b-adjustment", ADJUSTMENT, competency_id="COMP-FIC-B", distance=0, gap_order=2),
    )
    assert _distribute(items) == {"a-proof": 65}


def test_rn610_1_gap_weight_is_importance_weight_times_distance() -> None:
    """ESSENTIAL at distance 2 weighs 3 × 2 = 6; DESIRABLE at distance 3 weighs 1 × 3 = 3."""
    assert (WEIGHTS[Importance.ESSENTIAL], WEIGHTS[Importance.DESIRABLE]) == (3, 1)
    items = (
        _item("a"),
        _item(
            "b",
            competency_id="COMP-FIC-B",
            importance=Importance.DESIRABLE,
            distance=3,
            gap_order=2,
        ),
    )
    assert _distribute(items) == {"a": Fraction(130, 3), "b": Fraction(65, 3)}


def test_rn610_1_items_of_the_same_gap_split_the_weight_equally() -> None:
    """Gap A (3 × 2 = 6) has three items worth 2 each; gap B (2 × 3 = 6) has one worth 6."""
    items = (
        _item("a1"),
        _item("a2", STUDY, position_in_group=2),
        _item("a3", position_in_group=3),
        _item(
            "b1",
            competency_id="COMP-FIC-B",
            importance=Importance.IMPORTANT,
            distance=3,
            gap_order=2,
        ),
    )
    hours = _distribute(items, weekly_hours=4, horizon_weeks=12)
    assert hours == {"a1": 8, "a2": 8, "a3": 8, "b1": 24}


def test_rn610_1_weights_come_from_the_parameter() -> None:
    """Section 13: `IMPORTANCE_WEIGHT` is an argument, never fixed in the domain."""
    items = (
        _item("a"),
        _item("b", competency_id="COMP-FIC-B", importance=Importance.DESIRABLE, gap_order=2),
    )
    weights = {Importance.ESSENTIAL: 1, Importance.IMPORTANT: 1, Importance.DESIRABLE: 1}
    assert _distribute(items, weights=weights) == {"a": Fraction(65, 2), "b": Fraction(65, 2)}


# ---------------------------------------------------------------- step 2


@pytest.mark.parametrize(("weekly_hours", "horizon_weeks"), [(1, 1), (7, 10), (40, 13)])
def test_rn610_2_total_is_weekly_hours_times_horizon(weekly_hours: int, horizon_weeks: int) -> None:
    hours = _distribute((_item("only"),), weekly_hours=weekly_hours, horizon_weeks=horizon_weeks)
    assert hours == {"only": weekly_hours * horizon_weeks}


def test_rn610_2_proportional_hours_add_up_to_the_total() -> None:
    items = (
        _item("a1"),
        _item("a2", STUDY, position_in_group=2),
        _item("b1", competency_id="COMP-FIC-B", importance=Importance.IMPORTANT, gap_order=2),
        _item(
            "c1",
            STUDY,
            competency_id="COMP-FIC-C",
            importance=Importance.DESIRABLE,
            distance=1,
            gap_order=3,
        ),
    )
    hours = _distribute(items, weekly_hours=3, horizon_weeks=13)
    assert sum(hours.values()) == 39
    assert all(type(value) is Fraction for value in hours.values())
    assert hours["a1"] / hours["c1"] == 3  # (6 / 2) / (1 / 1)


@pytest.mark.parametrize(
    "items",
    [(), (_item("adjustment", ADJUSTMENT),)],
    ids=["no-items", "only-resume-adjustment"],
)
def test_rn610_without_items_nothing_is_allocated(items: tuple[AllocatableItem, ...]) -> None:
    assert _distribute(items) == {}


def test_distribute_hours_keeps_the_order_received_and_is_immutable() -> None:
    items = (
        _item("b", competency_id="COMP-FIC-B", gap_order=2),
        _item("a"),
    )
    result = distribute_hours(items, weekly_hours=5, horizon_weeks=13, importance_weight=WEIGHTS)
    assert list(result) == ["b", "a"]
    with pytest.raises(TypeError):
        result["a"] = Fraction(0)  # type: ignore[index]


# ---------------------------------------------------------------- step 5 (property)


@st.composite
def _items(draw: st.DrawFn) -> list[AllocatableItem]:
    """Up to 30 items in several gaps, each gap with one or more items of any kind."""
    gap_count = draw(st.integers(0, 10))
    items: list[AllocatableItem] = []
    for position in range(1, gap_count + 1):
        importance = draw(st.sampled_from(Importance))
        kinds = draw(st.lists(st.sampled_from(PlanItemType), min_size=1, max_size=4))
        only_adjustments = all(kind is ADJUSTMENT for kind in kinds)  # INFORMATION gap: 0 allowed
        distance = draw(st.integers(0 if only_adjustments else 1, MAX_LEVEL))
        for index, kind in enumerate(kinds, start=1):
            if len(items) == 30:
                return items
            items.append(
                _item(
                    f"item-{position}-{index}",
                    kind,
                    competency_id=f"COMP-FIC-{position}",
                    importance=importance,
                    distance=distance,
                    gap_order=position,
                    position_in_group=index,
                )
            )
    return items


@given(
    items=_items(),
    weekly_hours=st.integers(1, PARAMETERS.max_weekly_hours),
    horizon_weeks=st.integers(1, PARAMETERS.horizon_weeks),
)
def test_rn610_5_property_sum_of_hours_never_exceeds_the_total(
    items: list[AllocatableItem], weekly_hours: int, horizon_weeks: int
) -> None:
    hours = _distribute(items, weekly_hours=weekly_hours, horizon_weeks=horizon_weeks)
    total = weekly_hours * horizon_weeks
    receiving = [item for item in items if item.kind in (PROOF, STUDY)]
    assert sum(hours.values()) <= total
    assert list(hours) == [item.id for item in receiving]
    if receiving:
        assert sum(hours.values()) == total
    assert all(value > 0 for value in hours.values())
    group_size = {
        item.competency_id: sum(other.competency_id == item.competency_id for other in receiving)
        for item in receiving
    }
    for first in receiving:
        for second in receiving:
            first_weight = Fraction(
                WEIGHTS[first.importance] * first.distance, group_size[first.competency_id]
            )
            second_weight = Fraction(
                WEIGHTS[second.importance] * second.distance, group_size[second.competency_id]
            )
            assert hours[first.id] * second_weight == hours[second.id] * first_weight


# ---------------------------------------------------------------- input


@pytest.mark.parametrize(
    ("changes", "name"),
    [
        ({"id": ""}, "id"),
        ({"kind": "PROOF"}, "kind"),
        ({"competency_id": " "}, "competency_id"),
        ({"importance": "ESSENTIAL"}, "importance"),
        ({"distance": 0}, "distance"),
        ({"kind": STUDY, "distance": 0}, "distance"),
        ({"kind": ADJUSTMENT, "distance": -1}, "distance"),
        ({"distance": MAX_LEVEL + 1}, "distance"),
        ({"distance": True}, "distance"),
        ({"gap_order": 0}, "gap_order"),
        ({"position_in_group": 1.0}, "position_in_group"),
    ],
)
def test_allocatable_item_refuses_invalid_fields(changes: dict[str, object], name: str) -> None:
    with pytest.raises(ValueError, match=name):
        dataclasses.replace(_item("x"), **changes)


@pytest.mark.parametrize(
    ("items", "match"),
    [
        ((_item("x"), _item("x", position_in_group=2)), "'x'"),
        ((_item("a"), _item("b", distance=3, position_in_group=2)), "COMP-FIC-A"),
        (
            (_item("a"), _item("b", STUDY, importance=Importance.IMPORTANT, position_in_group=2)),
            "COMP-FIC-A",
        ),
        ((_item("a"), _item("b", gap_order=2, position_in_group=2)), "COMP-FIC-A"),
        ((_item("a"), _item("b", competency_id="COMP-FIC-B")), "gap_order"),
        ((_item("a"), _item("b")), "position_in_group"),
    ],
    ids=[
        "repeated-id",
        "distance-differs",
        "importance-differs",
        "gap-position-differs",
        "two-gaps-same-position",
        "same-position-in-group",
    ],
)
def test_distribute_hours_refuses_inconsistent_items(
    items: tuple[AllocatableItem, ...], match: str
) -> None:
    """Items of one gap carry the same gap data; positions are unique (they order steps 3 and 4)."""
    with pytest.raises(ValueError, match=match):
        _distribute(items)


@pytest.mark.parametrize(
    ("changes", "name"),
    [
        ({"weekly_hours": 0}, "weekly_hours"),
        ({"weekly_hours": True}, "weekly_hours"),
        ({"horizon_weeks": 0}, "horizon_weeks"),
        ({"horizon_weeks": 13.0}, "horizon_weeks"),
        ({"weights": {Importance.ESSENTIAL: 3, Importance.IMPORTANT: 2}}, "importance_weight"),
        ({"weights": {**WEIGHTS, Importance.DESIRABLE: 0}}, "importance_weight"),
        ({"weights": {**WEIGHTS, Importance.DESIRABLE: True}}, "importance_weight"),
        ({"weights": [3, 2, 1]}, "importance_weight"),
    ],
)
def test_distribute_hours_refuses_invalid_parameters(changes: dict[str, Any], name: str) -> None:
    with pytest.raises(ValueError, match=name):
        _distribute((_item("a"),), **changes)


@pytest.mark.parametrize(
    "items", [frozenset({_item("a")}), _item("a"), ("a",)], ids=["set", "single-item", "text"]
)
def test_distribute_hours_refuses_items_of_another_type(items: object) -> None:
    with pytest.raises(ValueError, match="items"):
        _distribute(items)
