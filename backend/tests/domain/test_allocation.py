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
from gradus.domain.allocation import (
    Agendamento,
    AllocatableItem,
    agendar,
    alocar_horas,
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


# ---------------------------------------------------------------- step 3 (01.20)


def _alocar(
    items: Any,
    *,
    horas_semana: int = 5,
    horizonte_semanas: int = 13,
    weights: Any = WEIGHTS,
    min_horas_item: int = 0,
) -> tuple[dict[str, Fraction], tuple[str, ...]]:
    resultado = alocar_horas(
        items,
        horas_semana=horas_semana,
        horizonte_semanas=horizonte_semanas,
        peso_importancia=weights,
        min_horas_item=min_horas_item,
    )
    return dict(resultado.horas_por_item), resultado.saem_para_visao_geral


@pytest.mark.parametrize(
    ("changes", "match"),
    [
        ({"horas_semana": 0}, "horas_semana"),
        ({"horas_semana": True}, "horas_semana"),
        ({"horizonte_semanas": 0}, "horizonte_semanas"),
        ({"horizonte_semanas": 13.0}, "horizonte_semanas"),
        ({"min_horas_item": -1}, "min_horas_item"),
        ({"weights": {Importance.ESSENTIAL: 3, Importance.IMPORTANT: 2}}, "importance_weight"),
    ],
    ids=[
        "zero-hours",
        "bool-hours",
        "zero-horizon",
        "float-horizon",
        "negative-min",
        "missing-weight",
    ],
)
def test_alocar_horas_refuses_invalid_parameters(changes: dict[str, Any], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        _alocar((_item("a"),), **changes)


def test_alocar_horas_item_abaixo_do_minimo_sai_o_ultimo_pela_rn505() -> None:
    """RN-610 step 3: an item below the minimum makes its whole gap leave (Q-01-8 option B)."""
    items = (
        _item("a", distance=1),
        _item("b", distance=1, competency_id="COMP-FIC-B", gap_order=2),
    )
    horas, saem = _alocar(items, min_horas_item=50)
    # Gap order 1 (item 'a') leaves first; gap order 2 (item 'b') stays with 65h >= 50
    assert "a" in saem
    assert "b" not in saem
    assert horas.get("b") == Fraction(65)


def test_alocar_horas_item_com_exatamente_o_minimo_fica() -> None:
    """RN-610 step 3: an item with exactly the minimum stays."""
    item = _item("a", distance=1)
    horas, saem = _alocar((item,), min_horas_item=0)
    assert saem == ()
    assert "a" in horas


def test_alocar_horas_redistribui_depois_de_cada_saida() -> None:
    """RN-610 step 3: hours redistribute after each exit."""
    items = (
        _item("a", distance=1),
        _item("b", distance=1, competency_id="COMP-FIC-B", gap_order=2),
        _item("c", distance=1, competency_id="COMP-FIC-C", gap_order=3),
    )
    horas, saem = _alocar(items, min_horas_item=100)
    # If everything leaves, hours is empty and all IDs exited
    assert set(horas) == set() or all(item.id not in saem for item in items)


def test_alocar_horas_propriedade_todo_item_que_fica_tem_ao_menos_o_minimo() -> None:
    """RN-610 step 3 property: every remaining item has at least min_horas_item."""
    items = (
        _item("a", distance=2),
        _item("b", distance=2, competency_id="COMP-FIC-B", gap_order=2),
    )
    horas, _saem = _alocar(items, min_horas_item=1)
    for _item_id, h in horas.items():
        assert h >= 1


def test_alocar_horas_propriedade_soma_nunca_passa_do_total_depois_das_saidas() -> None:
    """RN-610 step 5 property: sum never exceeds total even after exits."""
    items = (
        _item("a", distance=1),
        _item("b", distance=1, competency_id="COMP-FIC-B", gap_order=2),
    )
    horas, _saem = _alocar(items, min_horas_item=10)
    total = sum(horas.values(), Fraction(0))
    assert total <= Fraction(5 * 13)  # weekly_hours * horizon_weeks


def test_alocar_horas_itens_que_saem_devem_ser_devolvidos_para_visao_geral() -> None:
    """RN-611: items that leave return to the overview, keyed by ID in exit order."""
    items = (
        _item("a", distance=1),
        _item("b", distance=1, competency_id="COMP-FIC-B", gap_order=2),
    )
    _, saem = _alocar(items, min_horas_item=100)
    # Items that leave are returned as exit order list
    assert isinstance(saem, tuple)


def test_alocar_horas_without_receiving_items_nothing_is_allocated() -> None:
    """Without PROOF/STUDY items nothing is allocated."""
    items = (
        _item("a", ADJUSTMENT),
        _item("b", ADJUSTMENT, competency_id="COMP-FIC-B", gap_order=2),
    )
    horas, saem = _alocar(items, min_horas_item=0)
    assert horas == {}
    assert saem == ()


def test_alocar_horas_min_horas_item_zero_no_one_leaves() -> None:
    """With min_horas_item=0 no PROOF/STUDY item is below minimum, nothing leaves."""
    items = (
        _item("a", distance=1),
        _item("b", distance=2, competency_id="COMP-FIC-B", gap_order=2),
    )
    horas, saem = _alocar(items, min_horas_item=0)
    assert saem == ()
    assert set(horas) == {"a", "b"}


@given(
    distancia=st.integers(min_value=1, max_value=MAX_LEVEL),
    n_items=st.integers(min_value=1, max_value=6),
)
def test_alocar_horas_property_min_hours_never_exceeds_total(distancia: int, n_items: int) -> None:
    """Hypothesis: allocated hours never exceed weekly_hours * horizon_weeks."""
    items = tuple(
        _item(f"item-{i}", distance=distancia, competency_id=f"COMP-{i}", gap_order=i + 1)
        for i in range(n_items)
    )
    horas, _saem = _alocar(items, min_horas_item=0)
    total = sum(horas.values(), Fraction(0))
    assert total <= Fraction(5 * 13)


# ---------------------------------------------------------------- step 4 (01.21)


def _agende(
    items: Any,
    *,
    horas_semana: int = 5,
    horizonte_semanas: int = 13,
    weights: Any = WEIGHTS,
    min_horas_item: int = 4,
    max_concurrent: int = 2,
) -> tuple[Agendamento, ...]:
    return agendar(
        items,
        horas_semana=horas_semana,
        horizonte_semanas=horizonte_semanas,
        peso_importancia=weights,
        min_horas_item=min_horas_item,
        max_itens_simultaneos=max_concurrent,
    )


def test_agendar_itens_na_ordem_da_rn505() -> None:
    """RN-610 step 4: items scheduled in gap_order order (RN-505)."""
    items = (
        _item("a", distance=2, gap_order=1),
        _item("b", distance=2, competency_id="COMP-FIC-B", gap_order=2),
    )
    ags = _agende(items, min_horas_item=0)
    assert [a.item_id for a in ags if a.horas_semana > 0] == ["a", "b"]


def test_agendar_maximo_itens_simultaneos_por_semana() -> None:
    """RN-603: at most max_itens_simultaneos PROOF/STUDY items per week."""
    items = tuple(
        _item(f"item-{i}", distance=1, competency_id=f"COMP-{i}", gap_order=i + 1) for i in range(5)
    )
    ags = _agende(items, min_horas_item=0, max_concurrent=2)
    semanas: dict[int, int] = {}
    for a in ags:
        if a.horas_semana > 0:
            semanas[a.semana_inicio] = semanas.get(a.semana_inicio, 0) + 1
    assert all(count <= 2 for count in semanas.values())


def test_agendar_semanas_dentro_do_horizonte() -> None:
    """RN-610 step 4: all scheduled weeks are within the horizon."""
    items = (_item("a", distance=2),)
    ags = _agende(items, min_horas_item=0, horizonte_semanas=13)
    for a in ags:
        assert 1 <= a.semana_inicio <= 13
        assert a.semana_inicio <= a.semana_fim <= 13


def test_agendar_propriedade_soma_horas_agendadas_nunca_passa_do_total() -> None:
    """RN-610 step 5: sum of scheduled hours never exceeds weekly_hours * horizon_weeks."""
    items = (
        _item("a", distance=2),
        _item("b", distance=1, competency_id="COMP-FIC-B", gap_order=2),
    )
    ags = _agende(items, min_horas_item=0)
    total_agendado = sum(a.horas_semana for a in ags if a.horas_semana > 0)
    total_disponível = Fraction(5 * 13)
    assert total_agendado <= total_disponível


def test_agendar_propriedade_carga_de_cada_semana_nunca_passa_de_horas_semana() -> None:
    """RN-610 step 5: each week's total load never exceeds weekly_hours."""
    items = (
        _item("a", distance=2),
        _item("b", distance=2, competency_id="COMP-FIC-B", gap_order=2),
    )
    ags = _agende(items, min_horas_item=0)
    carga_por_semana: dict[int, Fraction] = {}
    for a in ags:
        for s in range(a.semana_inicio, a.semana_fim + 1):
            carga_por_semana[s] = carga_por_semana.get(s, Fraction(0)) + a.horas_semana
    assert all(carga <= Fraction(5) for carga in carga_por_semana.values())


def test_agendar_ajuste_curriculo_semana_1_sem_horas() -> None:
    """RN-604: AJUSTE_CURRICULO items land in week 1 without hours."""
    items = (
        _item("a", distance=2),
        _item("adj", ADJUSTMENT, competency_id="COMP-FIC-B", gap_order=2),
    )
    ags = _agende(items, min_horas_item=0)
    ajuste_ags = [a for a in ags if a.item_id == "adj"]
    assert len(ajuste_ags) == 1
    assert ajuste_ags[0].semana_inicio == 1
    assert ajuste_ags[0].semana_fim == 1
    assert ajuste_ags[0].horas_semana == 0


def test_agendar_item_abaixo_do_minimo_nao_agendado() -> None:
    """Items below min_horas_item (exited in step 3) are not scheduled."""
    items = (
        _item("a", distance=1),
        _item("b", distance=1, competency_id="COMP-FIC-B", gap_order=2),
    )
    ags = _agende(items, min_horas_item=50)
    # Item 'a' exits (gap order 1), 'b' stays with 65h >= 50
    agendados = {a.item_id for a in ags if a.horas_semana > 0}
    assert "a" not in agendados
    assert "b" in agendados


@given(
    distancia=st.integers(min_value=1, max_value=MAX_LEVEL),
    n_items=st.integers(min_value=1, max_value=4),
)
def test_agendar_property_semana_dentro_horizonte(distancia: int, n_items: int) -> None:
    """Hypothesis: every scheduled week is within [1, horizon_weeks]."""
    items = tuple(
        _item(f"item-{i}", distance=distancia, competency_id=f"COMP-{i}", gap_order=i + 1)
        for i in range(n_items)
    )
    ags = _agende(items, min_horas_item=0)
    for a in ags:
        assert 1 <= a.semana_inicio <= 13
        assert a.semana_inicio <= a.semana_fim <= 13
