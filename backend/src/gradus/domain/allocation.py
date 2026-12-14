"""Hour allocation (RN-610 (partial)), in exact arithmetic (`Fraction`).

Task 01.19 brings steps 1, 2 and 5: weights and proportional hours. Steps 3 (items below the
minimum) and 4 (weekly schedule) come in tasks 01.20 and 01.21. The parameters
(`IMPORTANCE_WEIGHT`) and the goal's values (`weekly_hours`, `horizon_weeks`) reach the domain as
arguments. Standard library only.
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
    (tasks 01.20 and 01.21). An INFORMATION gap keeps distance 0 (answer (A) to Q-01-5) and
    yields only RESUME_ADJUSTMENT items, which receive no hours: distance 0 is accepted for them
    and refused for PROOF and STUDY, whose weight must be positive.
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
    """RN-610 (partial: steps 1, 2 and 5; steps 3 and 4 in tasks 01.20 and 01.21): hours per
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
