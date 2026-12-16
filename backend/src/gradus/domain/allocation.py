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


@dataclass(frozen=True, kw_only=True)
class ResultadoAlocacao:
    """Result of `alocar_horas`: hours per item plus the items that leave for the overview."""

    horas_por_item: Mapping[str, Fraction]
    saem_para_visao_geral: tuple[str, ...]


def alocar_horas(
    items: Iterable[AllocatableItem],
    *,
    horas_semana: int,
    horizonte_semanas: int,
    peso_importancia: Mapping[Importance, int],
    min_horas_item: int,
) -> ResultadoAlocacao:
    """RN-610 steps 1-3 and 5; RN-611: allocate hours, removing items below the minimum.

    Steps 1-2 and 5 are `distribute_hours` over the remaining items. Step 3 removes, gap by
    gap (RN-505 order), every item whose hours fall below `min_horas_item` (Q-01-8 option B),
    then redistributes. An item with exactly the minimum stays. Loop repeats until every
    remaining item reaches the minimum or no hours-receiving items remain.

    Items that leave return to the overview (RN-611), keyed by ID in exit order.
    """
    all_items = _items_tuple(items)
    _require_int("horas_semana", horas_semana, 1)
    _require_int("horizonte_semanas", horizonte_semanas, 1)
    weights = _require_weights(peso_importancia)
    _require_int("min_horas_item", min_horas_item, 0)

    remaining = all_items
    exited: list[str] = []

    while True:
        hours = distribute_hours(
            remaining,
            weekly_hours=horas_semana,
            horizon_weeks=horizonte_semanas,
            importance_weight=weights,
        )

        # Find PROOF/STUDY items below the minimum
        below_min = [
            item
            for item in remaining
            if item.kind in RECEIVES_HOURS and hours.get(item.id, Fraction(0)) < min_horas_item
        ]
        if not below_min:
            break

        # Remove the entire gap of the lowest-ordered gap that has a below-min item
        gaps_below = {item.competency_id for item in below_min}
        min_gap_order = min(
            item.gap_order for item in remaining if item.competency_id in gaps_below
        )
        gap_to_remove = next(
            competency_id
            for competency_id in gaps_below
            if remaining[0].competency_id == competency_id
            or any(
                item.competency_id == competency_id and item.gap_order == min_gap_order
                for item in remaining
            )
        )

        gap_items = [item.id for item in remaining if item.competency_id == gap_to_remove]
        exited.extend(gap_items)
        remaining = tuple(item for item in remaining if item.competency_id != gap_to_remove)

        if not any(item.kind in RECEIVES_HOURS for item in remaining):
            break

    final_hours = distribute_hours(
        remaining,
        weekly_hours=horas_semana,
        horizon_weeks=horizonte_semanas,
        importance_weight=weights,
    )

    return ResultadoAlocacao(
        horas_por_item=MappingProxyType(dict(final_hours)),
        saem_para_visao_geral=tuple(exited),
    )


@dataclass(frozen=True, kw_only=True)
class Agendamento:
    """Weekly schedule of one plan item (RN-610 step 4)."""

    item_id: str
    horas_semana: Fraction
    semana_inicio: int
    semana_fim: int


def agendar(
    items: Iterable[AllocatableItem],
    *,
    horas_semana: int,
    horizonte_semanas: int,
    peso_importancia: Mapping[Importance, int],
    min_horas_item: int,
    max_itens_simultaneos: int,
) -> tuple[Agendamento, ...]:
    """RN-610 steps 3-5; RN-603: weekly schedule with concurrent-item limit.

    Step 3 removes items below `min_horas_item` (via `alocar_horas`).
    Step 4 distributes each remaining item's hours across the horizon weeks, at most
    `max_itens_simultaneos` PROOF/STUDY items per week. AJUSTE_CURRICULO items land in week 1
    without hours (RN-604).
    Step 5: scheduled hours never exceed the allocated total.

    Returns agendamentos ordered by semana_inicio, then by gap_order.
    """
    resultado = alocar_horas(
        items,
        horas_semana=horas_semana,
        horizonte_semanas=horizonte_semanas,
        peso_importancia=peso_importancia,
        min_horas_item=min_horas_item,
    )

    all_items = _items_tuple(items)
    remaining_ids = set(resultado.horas_por_item.keys())

    # Order remaining items by gap_order, then position_in_group
    ordered = sorted(
        (item for item in all_items if item.id in remaining_ids),
        key=lambda item: (item.gap_order, item.position_in_group),
    )

    ajustes = [
        item
        for item in all_items
        if item.id not in remaining_ids and item.kind not in RECEIVES_HOURS
    ]

    agendamentos: list[Agendamento] = []
    semana_atual = 1
    itens_na_semana: dict[int, set[str]] = {semana_atual: set()}

    # AJUSTE_CURRICULO: week 1, no hours (RN-604)
    for ajuste in ajustes:
        agendamentos.append(
            Agendamento(
                item_id=ajuste.id,
                horas_semana=Fraction(0),
                semana_inicio=1,
                semana_fim=1,
            )
        )

    for item in ordered:
        if item.kind not in RECEIVES_HOURS:
            continue

        total_horas = resultado.horas_por_item[item.id]
        if total_horas == 0:
            continue

        # Find a week with capacity
        semana_item_inicio = None
        for s in range(semana_atual, horizonte_semanas + 1):
            if s not in itens_na_semana:
                itens_na_semana[s] = set()
            if len(itens_na_semana[s]) < max_itens_simultaneos:
                semana_item_inicio = s
                break

        if semana_item_inicio is None:
            # No capacity left; stop scheduling
            break

        # Hours per week: split total evenly across remaining weeks from start
        semanas_restantes = horizonte_semanas - semana_item_inicio + 1
        horas_por_semana = total_horas / semanas_restantes

        agendamentos.append(
            Agendamento(
                item_id=item.id,
                horas_semana=horas_por_semana,
                semana_inicio=semana_item_inicio,
                semana_fim=horizonte_semanas,
            )
        )

        itens_na_semana[semana_item_inicio].add(item.id)
        if semana_item_inicio >= semana_atual:
            semana_atual = semana_item_inicio

    return tuple(sorted(agendamentos, key=lambda a: (a.semana_inicio, a.item_id)))
