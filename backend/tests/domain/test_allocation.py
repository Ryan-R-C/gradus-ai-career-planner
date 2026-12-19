"""Hour allocation (RN-610, steps 1, 2, 3 and 5; RN-611; tasks 01.19 and 01.20).

Weights and proportional hours (steps 1, 2 and 5, task 01.19) and the exit of the last gap while
some item is below the minimum, with the overview (step 3 and RN-611, task 01.20). Step 4 (weekly
schedule) comes in task 01.21. The parameters come from section 13 (`config.py`) and reach the
domain as arguments; the competency IDs are fictitious (RN-901).
"""

import dataclasses
from fractions import Fraction
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.allocation import (
    AllocatableItem,
    AllocationResult,
    allocate_hours,
    distribute_hours,
)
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


# ---------------------------------------------------------------- step 3 and RN-611

MIN_ITEM_HOURS = PARAMETERS.min_item_hours  # 4 in section 13


def _allocate(
    items: Any,
    *,
    weekly_hours: int = 1,
    horizon_weeks: int = 13,
    weights: Any = WEIGHTS,
    min_item_hours: Any = MIN_ITEM_HOURS,
) -> AllocationResult:
    return allocate_hours(
        items,
        weekly_hours=weekly_hours,
        horizon_weeks=horizon_weeks,
        importance_weight=weights,
        min_item_hours=min_item_hours,
    )


def _gap(
    number: int,
    *,
    kinds: tuple[PlanItemType, ...] = (PROOF,),
    importance: Importance = Importance.ESSENTIAL,
    distance: int = 1,
) -> list[AllocatableItem]:
    """The items of the gap at position `number` by RN-505 (`COMP-FIC-<number>`)."""
    return [
        _item(
            f"item-{number}-{index}",
            kind,
            competency_id=f"COMP-FIC-{number}",
            importance=importance,
            distance=distance,
            gap_order=number,
            position_in_group=index,
        )
        for index, kind in enumerate(kinds, start=1)
    ]


@pytest.mark.parametrize(
    ("items", "hours", "overview"),
    [
        (
            # Gap 1 weighs 3 × 1 = 3 (1 per item), gap 2 weighs 1 × 1 = 1: every item gets 13/4 h.
            [*_gap(1, kinds=(PROOF, STUDY, PROOF)), *_gap(2, importance=Importance.DESIRABLE)],
            {"item-1-1": Fraction(13, 3), "item-1-2": Fraction(13, 3), "item-1-3": Fraction(13, 3)},
            ("COMP-FIC-2",),
        ),
        (
            # Four equal gaps get 13/4 h each; the fourth by RN-505 leaves, not the first.
            [item for number in range(1, 5) for item in _gap(number)],
            {"item-1-1": Fraction(13, 3), "item-2-1": Fraction(13, 3), "item-3-1": Fraction(13, 3)},
            ("COMP-FIC-4",),
        ),
        (
            # Gap 1 weighs 3 × 1 (1 per item), gap 2 weighs 2 × 2 = 4: gap 1's items get 13/7 h
            # and gap 2's item 52/7 h; gap 2 leaves although only gap 1's items are below 4 h.
            [
                *_gap(1, kinds=(STUDY, STUDY, PROOF)),
                *_gap(2, importance=Importance.IMPORTANT, distance=2),
            ],
            {"item-1-1": Fraction(13, 3), "item-1-2": Fraction(13, 3), "item-1-3": Fraction(13, 3)},
            ("COMP-FIC-2",),
        ),
    ],
    ids=[
        "essential-gap-with-three-items-and-a-desirable-gap",
        "four-equal-gaps",
        "last-gap-above-the-minimum",
    ],
)
def test_rn610_3_item_below_the_minimum_removes_the_last_gap_by_rn505(
    items: list[AllocatableItem], hours: dict[str, Fraction], overview: tuple[str, ...]
) -> None:
    """Q-01-8 (B): the last gap by RN-505 (highest `gap_order`) leaves whole, even when items of
    earlier gaps are the ones below the minimum; 1 h per week, 13 weeks, minimum 4 h."""
    result = _allocate(items)
    assert dict(result.hours_by_item) == hours
    assert result.overview == overview


def test_rn610_3_item_with_exactly_the_minimum_stays() -> None:
    """Two equal gaps, 1 h per week for 8 weeks: each item gets exactly 4 h and nothing leaves."""
    result = _allocate([*_gap(1), *_gap(2)], horizon_weeks=8)
    assert dict(result.hours_by_item) == {"item-1-1": 4, "item-2-1": 4}
    assert result.overview == ()


def test_rn610_3_redistributes_after_each_removal() -> None:
    """Gap 1 weighs 3 × 2 = 6 (3 per item), gap 2 weighs 2 × 1 = 2, gap 3 weighs 1 × 1 = 1.

    Round 1 (13 h, weight 9): 13/3, 13/3, 26/9 and 13/9 h; gap 3 leaves. Round 2 (weight 8):
    39/8, 39/8 and 13/4 h; gap 2 leaves. Round 3 (weight 6): 13/2 h for each item of gap 1.
    """
    items = [
        *_gap(1, kinds=(PROOF, STUDY), distance=2),
        *_gap(2, importance=Importance.IMPORTANT),
        *_gap(3, kinds=(STUDY,), importance=Importance.DESIRABLE),
    ]
    result = _allocate(items)
    assert dict(result.hours_by_item) == {"item-1-1": Fraction(13, 2), "item-1-2": Fraction(13, 2)}
    assert result.overview == ("COMP-FIC-2", "COMP-FIC-3")


def test_rn610_3_resume_adjustment_only_gap_is_never_picked() -> None:
    """An INFORMATION gap (distance 0, only RESUME_ADJUSTMENT) can be the last by RN-505, but
    removing it changes nothing; the last gap with PROOF or STUDY items leaves instead."""
    items = [
        *_gap(1, distance=2),
        *_gap(2, kinds=(STUDY,), distance=2),
        *_gap(3, kinds=(ADJUSTMENT, ADJUSTMENT), distance=0),
    ]
    result = _allocate(items, min_item_hours=7)  # 13/2 h each before the exit
    assert dict(result.hours_by_item) == {"item-1-1": 13}
    assert result.overview == ("COMP-FIC-2",)


def test_rn610_3_result_does_not_depend_on_item_order() -> None:
    """RN-502: the same items in any order give the same hours, in the same order, and the same
    overview; the choice never depends on the input order or on iterating a set."""
    items = [
        *_gap(1, kinds=(PROOF, STUDY), distance=2),
        *_gap(2, importance=Importance.IMPORTANT),
        *_gap(3, kinds=(STUDY, ADJUSTMENT), importance=Importance.DESIRABLE),
        *_gap(4, kinds=(ADJUSTMENT,), distance=0),
    ]
    expected = _allocate(items)
    for reordered in (items[::-1], items[2:] + items[:2], items[1::2] + items[::2]):
        result = _allocate(reordered)
        assert list(result.hours_by_item.items()) == list(expected.hours_by_item.items())
        assert result.overview == expected.overview


@given(items=_items(), data=st.data())
def test_rn610_3_property_result_does_not_depend_on_item_order(
    items: list[AllocatableItem], data: st.DataObject
) -> None:
    reordered = data.draw(st.permutations(items))
    expected = _allocate(items, weekly_hours=2)
    result = _allocate(reordered, weekly_hours=2)
    assert list(result.hours_by_item.items()) == list(expected.hours_by_item.items())
    assert result.overview == expected.overview


def test_rn611_removed_gaps_go_to_the_overview_in_rn505_order() -> None:
    """RN-611 and Q-01-10 (A): the competencies that left, in RN-505 order, without hours. Five
    equal gaps get 13/5 h, then 13/4 h; gaps 5 and 4 leave and the others keep 13/3 h."""
    items = [item for number in (3, 5, 1, 4, 2) for item in _gap(number)]
    result = _allocate(items)
    assert result.overview == ("COMP-FIC-4", "COMP-FIC-5")
    assert dict(result.hours_by_item) == {
        "item-1-1": Fraction(13, 3),
        "item-2-1": Fraction(13, 3),
        "item-3-1": Fraction(13, 3),
    }


@pytest.mark.parametrize(
    "second_gap_kinds",
    [
        # 52/5 h for gap 1, 13/15 h for each item of gap 2
        pytest.param((STUDY, STUDY, PROOF), id="three-items"),
        # 13/2 h for gap 1, 13/4 h for each item of gap 2: removing only the last item (Q-01-8
        # options A or C) would keep 13/2 h for item-1-1 and item-2-1, so this case separates (B)
        pytest.param((PROOF, STUDY), id="separates-b-from-item-by-item"),
    ],
)
def test_rn611_gap_that_leaves_takes_all_its_items_and_shows_once(
    second_gap_kinds: tuple[PlanItemType, ...],
) -> None:
    """Q-01-8 (B): the whole gap leaves, so its competency is never both allocated and in the
    overview, and appears in the overview once, whatever its number of items."""
    distance = 4 if len(second_gap_kinds) == 3 else 1
    items = [*_gap(1, distance=distance), *_gap(2, kinds=second_gap_kinds)]
    result = _allocate(items)
    assert dict(result.hours_by_item) == {"item-1-1": 13}
    assert result.overview == ("COMP-FIC-2",)


def test_rn610_3_when_no_item_reaches_the_minimum_every_gap_leaves() -> None:
    """1 h per week for 3 weeks never reaches 4 h: every gap with hours leaves, in RN-505 order;
    the INFORMATION gap, with no item that receives hours, is not in the overview."""
    items = [*_gap(1), *_gap(2), *_gap(3, kinds=(ADJUSTMENT,), distance=0)]
    result = _allocate(items, horizon_weeks=3)
    assert dict(result.hours_by_item) == {}
    assert result.overview == ("COMP-FIC-1", "COMP-FIC-2")


@pytest.mark.parametrize(
    "items", [(), (_item("adjustment", ADJUSTMENT),)], ids=["no-items", "only-resume-adjustment"]
)
def test_rn610_3_without_items_nothing_is_allocated_and_nothing_leaves(
    items: tuple[AllocatableItem, ...],
) -> None:
    result = _allocate(items)
    assert dict(result.hours_by_item) == {}
    assert result.overview == ()


def test_allocate_hours_result_is_immutable_and_in_rn505_order() -> None:
    items = [*_gap(2, kinds=(STUDY, PROOF)), *_gap(1)]
    result = _allocate(items, weekly_hours=5)
    assert list(result.hours_by_item) == ["item-1-1", "item-2-1", "item-2-2"]
    assert isinstance(result.overview, tuple)
    with pytest.raises(TypeError):
        result.hours_by_item["item-1-1"] = Fraction(0)  # type: ignore[index]
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.overview = ()  # type: ignore[misc]


def _receiving(items: list[AllocatableItem]) -> list[AllocatableItem]:
    return [item for item in items if item.kind in (PROOF, STUDY)]


_ALLOCATION_ARGUMENTS = {
    "items": _items(),
    "weekly_hours": st.integers(1, PARAMETERS.max_weekly_hours),
    "horizon_weeks": st.integers(1, PARAMETERS.horizon_weeks),
    "min_item_hours": st.integers(1, 4 * MIN_ITEM_HOURS),
}


@given(**_ALLOCATION_ARGUMENTS)
def test_rn610_3_property_every_remaining_item_has_at_least_the_minimum(
    items: list[AllocatableItem], weekly_hours: int, horizon_weeks: int, min_item_hours: int
) -> None:
    result = _allocate(
        items, weekly_hours=weekly_hours, horizon_weeks=horizon_weeks, min_item_hours=min_item_hours
    )
    assert all(value >= min_item_hours for value in result.hours_by_item.values())
    # The exit stops as soon as every item has the minimum: what stays is the longest prefix of
    # the gaps (by RN-505) whose distribution meets it.
    remaining = [item for item in items if item.id in result.hours_by_item]
    if result.overview:
        first_out = min(
            item.gap_order for item in items if item.competency_id == result.overview[0]
        )
        with_one_more = [item for item in _receiving(items) if item.gap_order <= first_out]
        hours = _distribute(with_one_more, weekly_hours=weekly_hours, horizon_weeks=horizon_weeks)
        assert min(hours.values()) < min_item_hours
        assert all(item.gap_order < first_out for item in remaining)


@given(**_ALLOCATION_ARGUMENTS)
def test_rn610_5_property_sum_never_exceeds_the_total_after_removals(
    items: list[AllocatableItem], weekly_hours: int, horizon_weeks: int, min_item_hours: int
) -> None:
    result = _allocate(
        items, weekly_hours=weekly_hours, horizon_weeks=horizon_weeks, min_item_hours=min_item_hours
    )
    total = weekly_hours * horizon_weeks
    assert sum(result.hours_by_item.values(), Fraction(0)) <= total
    if result.hours_by_item:
        assert sum(result.hours_by_item.values()) == total
    assert all(type(value) is Fraction and value > 0 for value in result.hours_by_item.values())


@given(**_ALLOCATION_ARGUMENTS)
def test_rn611_property_every_proof_or_study_item_is_allocated_or_in_the_overview(
    items: list[AllocatableItem], weekly_hours: int, horizon_weeks: int, min_item_hours: int
) -> None:
    """Every PROOF or STUDY item is either allocated or its competency is in the overview, never
    both; the overview holds only competencies with such items, once each, in RN-505 order, and
    every one of them comes after every gap that stays (Q-01-8 (B))."""
    result = _allocate(
        items, weekly_hours=weekly_hours, horizon_weeks=horizon_weeks, min_item_hours=min_item_hours
    )
    receiving = _receiving(items)
    for item in receiving:
        allocated = item.id in result.hours_by_item
        assert allocated != (item.competency_id in result.overview)
    assert set(result.hours_by_item) <= {item.id for item in receiving}
    gap_order = {item.competency_id: item.gap_order for item in receiving}
    assert set(result.overview) <= set(gap_order)
    orders = [gap_order[competency_id] for competency_id in result.overview]
    assert orders == sorted(set(orders))
    staying = {gap_order[item.competency_id] for item in receiving} - set(orders)
    assert all(stay < leave for stay in staying for leave in orders)


@pytest.mark.parametrize(
    ("changes", "name"),
    [
        ({"min_item_hours": 0}, "min_item_hours"),
        ({"min_item_hours": True}, "min_item_hours"),
        ({"min_item_hours": 4.0}, "min_item_hours"),
        ({"weekly_hours": 0}, "weekly_hours"),
        ({"horizon_weeks": 13.0}, "horizon_weeks"),
        ({"weights": {**WEIGHTS, Importance.DESIRABLE: 0}}, "importance_weight"),
    ],
)
def test_allocate_hours_refuses_invalid_parameters(changes: dict[str, Any], name: str) -> None:
    with pytest.raises(ValueError, match=name):
        _allocate((_item("a"),), **changes)


@pytest.mark.parametrize(
    ("items", "match"),
    [
        (frozenset({_item("a")}), "items"),
        ((_item("a"), _item("a", STUDY, position_in_group=2)), "'a'"),
        (
            # A RESUME_ADJUSTMENT receives no hours but must still agree with its gap's data.
            (_item("a"), _item("b", ADJUSTMENT, distance=0, position_in_group=2)),
            "COMP-FIC-A",
        ),
    ],
    ids=["set", "repeated-id", "adjustment-disagrees-with-its-gap"],
)
def test_allocate_hours_refuses_invalid_items(items: object, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        _allocate(items)
