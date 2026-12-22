"""Hour allocation (RN-610, RN-611), in exact arithmetic (`Fraction`).

Task 01.19 brings steps 1, 2 and 5: weights and proportional hours (`distribute_hours`). Task
01.20 brings step 3, the exit of the last gap while some item is below the minimum, and the
overview of RN-611 (`allocate_hours`). Task 01.21 brings step 4, the weekly schedule, with step 5
and the items that do not start in the horizon (`schedule`). The parameters
(`IMPORTANCE_WEIGHT`, `MIN_ITEM_HOURS`, `MAX_CONCURRENT_ITEMS`) and the goal's values
(`weekly_hours`, `horizon_weeks`) reach the domain as arguments. Rounding for display belongs to
stage 7. Standard library only.
"""

from collections.abc import Iterable, Mapping, Set
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType

from gradus.domain.models import MAX_LEVEL, Importance, PlanItemType

RECEIVES_HOURS = frozenset({PlanItemType.PROOF, PlanItemType.STUDY})
"""RN-610, step 1: only PROOF and STUDY items receive hours."""


def _require_text(name: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be non-blank text: {value!r}")
    return value


def _require_int(name: str, value: object, minimum: int, maximum: int | None = None) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < minimum
        or (maximum is not None and value > maximum)
    ):
        limits = f"from {minimum} to {maximum}" if maximum is not None else f"of at least {minimum}"
        raise ValueError(f"{name} must be an integer {limits}: {value!r}")
    return value


@dataclass(frozen=True, kw_only=True)
class AllocatableItem:
    """A plan item as the allocation sees it, with the data of its gap.

    `distance`, `importance` and `gap_order` (`Gap.order`, under RN-505) come from the gap;
    `position_in_group` orders the items of the same gap. The positions order steps 3 and 4
    (`allocate_hours` and `schedule`). An INFORMATION gap keeps distance 0 (answer (A) to
    Q-01-5) and yields only RESUME_ADJUSTMENT items, which receive no hours: distance 0 is
    accepted for them and refused for PROOF and STUDY, whose weight must be positive.
    """

    id: str
    kind: PlanItemType
    competency_id: str
    importance: Importance
    distance: int
    gap_order: int
    position_in_group: int

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        if not isinstance(self.kind, PlanItemType):
            raise ValueError(f"kind must be a PlanItemType: {self.kind!r}")
        _require_text("competency_id", self.competency_id)
        if not isinstance(self.importance, Importance):
            raise ValueError(f"importance must be an Importance: {self.importance!r}")
        minimum_distance = 1 if self.kind in RECEIVES_HOURS else 0
        _require_int("distance", self.distance, minimum_distance, MAX_LEVEL)
        _require_int("gap_order", self.gap_order, 1)
        _require_int("position_in_group", self.position_in_group, 1)


def _items_tuple(items: Iterable[AllocatableItem]) -> tuple[AllocatableItem, ...]:
    """The items as a tuple, refusing what is not an ordered collection of `AllocatableItem`,
    repeated IDs and gaps whose items disagree."""
    if isinstance(items, str | Mapping | Set | AllocatableItem) or not isinstance(items, Iterable):
        raise ValueError(f"items must be a collection of AllocatableItem: {type(items).__name__}")
    result = tuple(items)
    ids: set[str] = set()
    gaps: dict[str, AllocatableItem] = {}
    gap_by_position: dict[int, str] = {}
    positions: set[tuple[str, int]] = set()
    for item in result:
        if not isinstance(item, AllocatableItem):
            raise ValueError(f"items only accept AllocatableItem: {type(item).__name__}")
        if item.id in ids:
            raise ValueError(f"items repeat the ID {item.id!r}")
        ids.add(item.id)
        first = gaps.setdefault(item.competency_id, item)
        if (first.importance, first.distance, first.gap_order) != (
            item.importance,
            item.distance,
            item.gap_order,
        ):
            raise ValueError(f"the items of gap {item.competency_id} disagree on the gap's data")
        owner = gap_by_position.setdefault(item.gap_order, item.competency_id)
        if owner != item.competency_id:
            raise ValueError(
                f"gap_order {item.gap_order} is shared by {owner} and {item.competency_id}"
            )
        if (item.competency_id, item.position_in_group) in positions:
            raise ValueError(
                f"position_in_group {item.position_in_group} repeats in gap {item.competency_id}"
            )
        positions.add((item.competency_id, item.position_in_group))
    return result


def _require_weights(importance_weight: object) -> Mapping[Importance, int]:
    if not isinstance(importance_weight, Mapping) or set(importance_weight) != set(Importance):
        raise ValueError("importance_weight must have one weight for each importance")
    for weight in importance_weight.values():
        _require_int("importance_weight", weight, 1)
    return importance_weight


def distribute_hours(
    items: Iterable[AllocatableItem],
    *,
    weekly_hours: int,
    horizon_weeks: int,
    importance_weight: Mapping[Importance, int],
) -> Mapping[str, Fraction]:
    """RN-610, steps 1, 2 and 5 (step 3 in `allocate_hours`, step 4 in `schedule`): hours per
    item, proportional to its weight.

    Step 1: only PROOF and STUDY items receive hours; a gap weighs `IMPORTANCE_WEIGHT` ×
    distance, split equally among its PROOF and STUDY items. A RESUME_ADJUSTMENT neither
    receives hours nor counts in the split: by step 2 each item receives hours in proportion to
    its weight, so a share of the weight would mean hours.

    Step 2: the total is `weekly_hours` × `horizon_weeks`, and each item receives total × its
    weight / the sum of the weights. Step 5: in exact arithmetic the sum is exactly the total,
    never more. Without PROOF or STUDY items nothing is allocated.

    The result is immutable, keyed by item ID, in the order received.
    """
    all_items = _items_tuple(items)
    _require_int("weekly_hours", weekly_hours, 1)
    _require_int("horizon_weeks", horizon_weeks, 1)
    weights = _require_weights(importance_weight)

    receiving = [item for item in all_items if item.kind in RECEIVES_HOURS]
    group_size: dict[str, int] = {}
    for item in receiving:
        group_size[item.competency_id] = group_size.get(item.competency_id, 0) + 1
    item_weight = {
        item.id: Fraction(weights[item.importance] * item.distance, group_size[item.competency_id])
        for item in receiving
    }
    total_weight = sum(item_weight.values(), Fraction(0))
    total_hours = weekly_hours * horizon_weeks
    hours = {item.id: total_hours * item_weight[item.id] / total_weight for item in receiving}
    return MappingProxyType(hours)


@dataclass(frozen=True, kw_only=True)
class AllocationResult:
    """RN-610 and RN-611: the hours of the items that stay in the horizon and the overview.

    `hours_by_item` holds only PROOF and STUDY items, keyed by item ID, in RN-505 order
    (`gap_order`, then `position_in_group`). `overview` holds the IDs of the competencies whose
    gaps left the horizon, in RN-505 order (Q-01-10 (A)), without hours.
    """

    hours_by_item: Mapping[str, Fraction]
    overview: tuple[str, ...]


def allocate_hours(
    items: Iterable[AllocatableItem],
    *,
    weekly_hours: int,
    horizon_weeks: int,
    importance_weight: Mapping[Importance, int],
    min_item_hours: int,
) -> AllocationResult:
    """RN-610, steps 1, 2, 3 and 5 (step 4 in `schedule`), and RN-611: hours per item after the
    exit of the gaps that do not fit, and the overview.

    Step 3: while some item has fewer than `MIN_ITEM_HOURS` hours, the last gap by RN-505 (the
    highest `gap_order`) leaves whole, with all its items (Q-01-8 (B)), and the hours are
    distributed again (steps 1 and 2, `distribute_hours`) among the items that stay. The gap that
    leaves is the last one among all the gaps that still have PROOF or STUDY items, whether or not
    its own items are below the minimum; an item with exactly the minimum stays. The loop ends
    when every item that stays has the minimum or no item is left. Step 5 holds after every exit.

    Only PROOF and STUDY items (`RECEIVES_HOURS`) take part in step 3: a gap with only
    RESUME_ADJUSTMENT items (INFORMATION, distance 0) can be the last by RN-505, but removing it
    would not change the distribution, so it is never picked and never goes to the overview.

    Open rule question #73 (not decided here): when a gap leaves by step 3, do its RESUME_ADJUSTMENT
    items leave with it to the overview, or do they stay in the plan (in week 1, by RN-604)? This
    function does not decide it: RESUME_ADJUSTMENT items are validated with the others, but they
    are outside the choice and outside the result, and whoever assembles the plan decides what
    happens to them.

    RN-611: `overview` lists the competencies of the gaps that left, by priority (the full order
    of RN-505, Q-01-10 (A)), without hours. The choice compares `gap_order` values only, so the
    result does not depend on the order of `items` (RN-502).
    """
    all_items = _items_tuple(items)
    _require_int("weekly_hours", weekly_hours, 1)
    _require_int("horizon_weeks", horizon_weeks, 1)
    _require_weights(importance_weight)
    _require_int("min_item_hours", min_item_hours, 1)

    staying = sorted(
        (item for item in all_items if item.kind in RECEIVES_HOURS),
        key=lambda item: (item.gap_order, item.position_in_group),
    )
    leaving: list[str] = []
    while True:
        hours = distribute_hours(
            staying,
            weekly_hours=weekly_hours,
            horizon_weeks=horizon_weeks,
            importance_weight=importance_weight,
        )
        if all(value >= min_item_hours for value in hours.values()):
            break
        last = staying[-1]  # sorted by RN-505: the last item belongs to the last gap
        leaving.append(last.competency_id)
        staying = [item for item in staying if item.gap_order != last.gap_order]
    return AllocationResult(hours_by_item=hours, overview=tuple(reversed(leaving)))


@dataclass(frozen=True, kw_only=True)
class ScheduledItem:
    """RN-610, step 4: one PROOF or STUDY item in the weekly schedule.

    The plan shows "spend `weekly_hours` h per week, in weeks `start_week` to `end_week`"
    (glossary: `PlanItem.weekly_hours`, `start_week`, `end_week`). By Q-01-9 (B), `weekly_hours`
    is the average between the first and the last week: `total_hours` ÷ (`end_week` −
    `start_week` + 1). `weekly_breakdown` holds the hours of each week from `start_week` to
    `end_week`, all positive. `allocated_hours` are the item's hours after steps 1 to 3
    (`allocate_hours`); `total_hours` are the hours it actually receives in the horizon, never
    more than `allocated_hours` and less only when the horizon ends before the item finishes.
    Every value is an exact `Fraction`: rounding for display belongs to stage 7.
    """

    item_id: str
    weekly_hours: Fraction
    start_week: int
    end_week: int
    total_hours: Fraction
    allocated_hours: Fraction
    weekly_breakdown: tuple[Fraction, ...]


@dataclass(frozen=True, kw_only=True)
class ScheduleResult:
    """RN-610 (step 4), RN-611 and RN-604: the weekly schedule, what does not start and the
    adjustments.

    `entries` holds the scheduled PROOF and STUDY items, by `start_week`, then RN-505
    (`gap_order`, `position_in_group`). `unscheduled` holds the IDs of the PROOF and STUDY items
    that received hours in steps 1 to 3 but get no week in the horizon: they left the horizon by
    RN-610 step 4 (the reading of RN-611), in RN-505 order, without hours. `overview` holds the
    IDs of the competencies whose gaps left by step 3, exactly as `allocate_hours` returns them
    (RN-505 order, Q-01-10 (A)). How the `unscheduled` items appear in the plan is decided by
    whoever assembles it (stage 7), pending a rule question (see `schedule`).
    `resume_adjustments` holds the IDs of every RESUME_ADJUSTMENT item received, in RN-505
    order: by RN-604 they stay in week 1 without hours, so they are not entries and do not count
    in `MAX_CONCURRENT_ITEMS`.
    """

    entries: tuple[ScheduledItem, ...]
    unscheduled: tuple[str, ...]
    overview: tuple[str, ...]
    resume_adjustments: tuple[str, ...]


def _rn505_key(item: AllocatableItem) -> tuple[int, int]:
    return (item.gap_order, item.position_in_group)


def _weekly_hours_by_item(
    items: list[AllocatableItem],
    hours: Mapping[str, Fraction],
    *,
    weekly_hours: int,
    horizon_weeks: int,
    max_concurrent_items: int,
) -> dict[str, dict[int, Fraction]]:
    """RN-610, step 4, by Q-01-9 (B) and the answer to #72: the hours of each item in each week.

    `items` come in RN-505 order. In each week, the first unfinished items (up to
    `max_concurrent_items`) split `weekly_hours` in equal parts, and an item alone gets all of
    it. An item that needs less than its share to reach its hours takes only what it needs; the
    rest of its share is not used, neither by the other items of the week nor by the next item
    (#72). Only items that start appear in the result.
    """
    remaining = {item.id: hours[item.id] for item in items}
    by_item: dict[str, dict[int, Fraction]] = {}
    for week in range(1, horizon_weeks + 1):
        active = [item for item in items if remaining[item.id] > 0][:max_concurrent_items]
        if not active:
            break
        share = Fraction(weekly_hours, len(active))
        for item in active:
            used = min(share, remaining[item.id])
            remaining[item.id] -= used
            by_item.setdefault(item.id, {})[week] = used
    return by_item


def schedule(
    items: Iterable[AllocatableItem],
    *,
    weekly_hours: int,
    horizon_weeks: int,
    importance_weight: Mapping[Importance, int],
    min_item_hours: int,
    max_concurrent_items: int,
) -> ScheduleResult:
    """RN-610 (steps 4 and 5), RN-611 and RN-603: the weekly schedule of the allocated items.

    Steps 1 to 3 come from `allocate_hours`. Step 4, by Q-01-9 (B): week by week, from week 1 to
    `horizon_weeks` (RN-603), the first unfinished PROOF and STUDY items in RN-505 order, up to
    `MAX_CONCURRENT_ITEMS`, split `weekly_hours` in equal parts; an item alone gets all of it. An
    item runs until it reaches its allocated hours. Answer to #72 (2026-12-22): when an item
    reaches them in the middle of a week, it uses only what it still needed, and the rest of its
    share that week is not used. Since the active items are always the first unfinished ones,
    the items start in RN-505 order, and an item, once started, is active in every week until it
    finishes: its weeks are contiguous.

    One pass: the hours of steps 1 to 3 are scheduled once. Nothing that received a week is
    removed, no hours are redistributed after step 3, and nothing is scheduled again. The items
    that do not start inside the horizon are always the last ones in RN-505 order (the items
    start in that order), and while one of them is waiting every week of the horizon has
    `MAX_CONCURRENT_ITEMS` active items, so no week is left empty.

    What the rules say and what this function does with it:

    - an item that has started but does not reach its allocated hours by the end of the horizon
      stays scheduled with the hours it received (`total_hours` < `allocated_hours`), which is
      what one pass of step 4 gives; no item ever gets more than its allocated hours;
    - an item that does not start inside the horizon gets no entry and is returned in
      `unscheduled` (item IDs, RN-505 order): by RN-611, items that left the horizon by RN-610
      appear in the overview, and RN-610 step 4 says nothing more about them;
    - RESUME_ADJUSTMENT items stay in week 1 without hours (RN-604): they are not entries and do
      not count in `MAX_CONCURRENT_ITEMS`; `resume_adjustments` lists all of them, whatever
      their gap's fate. Open rule question #73 (whether the adjustments of a gap that leaves go
      with it) is not decided here, as in `allocate_hours`: whoever assembles the plan decides.

    Open rule questions, not decided here (whoever assembles the plan, stage 7, decides once the
    author answers):

    - how an `unscheduled` item appears in the plan. `Plan.overview` lists competencies (Q-01-8
      (B)); when some items of a gap are scheduled and others are not, the same competency
      would be in the track and in the overview at once, the conflict Q-01-8 raised for step 3;
    - whether an item cut by the end of the horizon with fewer than `MIN_ITEM_HOURS` hours is
      acceptable: step 3 guarantees the minimum for the allocated hours, not for the hours
      received in the horizon.

    Step 5: in each week the load is at most `weekly_hours`, so the scheduled hours never exceed
    `weekly_hours` × `horizon_weeks`. RN-611: `overview` holds the competencies that left by
    step 3 (`allocate_hours`), by priority (RN-505 order), without hours. The schedule compares
    `gap_order` and `position_in_group` only, so it does not depend on the order of `items`
    (RN-502). Exact `Fraction` arithmetic; rounding for display belongs to stage 7.
    """
    all_items = _items_tuple(items)
    _require_int("max_concurrent_items", max_concurrent_items, 1)
    allocation = allocate_hours(
        all_items,
        weekly_hours=weekly_hours,
        horizon_weeks=horizon_weeks,
        importance_weight=importance_weight,
        min_item_hours=min_item_hours,
    )
    ordered = sorted(all_items, key=_rn505_key)
    receiving = [item for item in ordered if item.id in allocation.hours_by_item]
    by_item = _weekly_hours_by_item(
        receiving,
        allocation.hours_by_item,
        weekly_hours=weekly_hours,
        horizon_weeks=horizon_weeks,
        max_concurrent_items=max_concurrent_items,
    )
    started = [item for item in receiving if item.id in by_item]

    entries = []
    for item in started:
        weeks = by_item[item.id]
        start_week, end_week = min(weeks), max(weeks)
        breakdown = tuple(weeks[week] for week in range(start_week, end_week + 1))
        total = sum(breakdown, Fraction(0))
        entries.append(
            ScheduledItem(
                item_id=item.id,
                weekly_hours=total / (end_week - start_week + 1),
                start_week=start_week,
                end_week=end_week,
                total_hours=total,
                allocated_hours=allocation.hours_by_item[item.id],
                weekly_breakdown=breakdown,
            )
        )
    order = {item.id: _rn505_key(item) for item in started}
    entries.sort(key=lambda entry: (entry.start_week, *order[entry.item_id]))
    return ScheduleResult(
        entries=tuple(entries),
        unscheduled=tuple(item.id for item in receiving if item.id not in by_item),
        overview=allocation.overview,
        resume_adjustments=tuple(
            item.id for item in ordered if item.kind is PlanItemType.RESUME_ADJUSTMENT
        ),
    )
