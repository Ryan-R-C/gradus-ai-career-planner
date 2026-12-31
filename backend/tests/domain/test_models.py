"""Domain scales, enums, mappings and entities (sections 2 and 4; tasks 01.1, 01.3 and 01.4)."""

import copy
import dataclasses
import pickle
from collections.abc import Callable
from datetime import UTC, date, datetime
from enum import StrEnum
from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.domain.models import (
    MAX_LEVEL,
    MIN_LEVEL,
    Area,
    BilingualText,
    CompetencyAssessment,
    ContentLanguage,
    Curation,
    CurrentRole,
    Evidence,
    EvidenceOrigin,
    ExampleContext,
    Experience,
    ExternalReference,
    FormalRequirement,
    Gap,
    GapType,
    Goal,
    Importance,
    Indicator,
    KnowledgeClaim,
    MatrixSource,
    ObservedCompetency,
    Plan,
    PlanItem,
    PlanItemStatus,
    PlanItemType,
    PlanRequirement,
    Priority,
    Profile,
    ProofType,
    PublicProof,
    PublicProofKind,
    ReferenceSystem,
    RequirementStatus,
    RequirementType,
    Resource,
    Rung,
    SelfPerception,
    SessionStage,
    StructuredAnswer,
    Topic,
    TransitionType,
    context_supports_level,
    generic_indicator_level,
    priority_for_importance,
    require_self_reported_level,
    self_perception_for,
)
from gradus.domain.self_perception import assess_self_perception
from tests.domain import factories
from tests.specification import glossary_pairs

# ---------------------------------------------------------------- section 2.1


def test_section2_1_scale_goes_from_0_to_4() -> None:
    assert (MIN_LEVEL, MAX_LEVEL) == (0, 4)


# ---------------------------------------------------------------- RN-504 (section 2.3)


PRIORITY_FROM_SECTION_2_3 = {
    Importance.ESSENTIAL: Priority.HIGH,
    Importance.IMPORTANT: Priority.MEDIUM,
    Importance.DESIRABLE: Priority.LOW,
}


@pytest.mark.parametrize(("importance", "priority"), PRIORITY_FROM_SECTION_2_3.items())
def test_rn504_priority_from_importance(importance: Importance, priority: Priority) -> None:
    assert priority_for_importance(importance) is priority


def test_rn504_every_importance_has_a_priority_in_the_test() -> None:
    assert set(PRIORITY_FROM_SECTION_2_3) == set(Importance)


# ---------------------------------------------------------------- RN-304 (GEN_n)


@pytest.mark.parametrize(
    ("indicator_id", "level"),
    [("GEN_1", 1), ("GEN_2", 2), ("GEN_3", 3), ("GEN_4", 4)],
)
def test_rn304_gen_n_is_worth_n(indicator_id: str, level: int) -> None:
    assert generic_indicator_level(indicator_id) == level


@pytest.mark.parametrize(
    "indicator_id",
    [
        "GEN_0",
        "GEN_5",
        "gen_1",
        "Gen_1",
        "GEN_01",
        "GEN1",
        " GEN_1",
        "GEN_1 ",
        "GEN_\N{ARABIC-INDIC DIGIT THREE}",  # int() would accept it, the rule does not
        "GEN_\N{FULLWIDTH DIGIT THREE}",
        "",
        "SYNT_COMP_A_2",
    ],
)
def test_rn304_other_ids_are_not_generic_indicators(indicator_id: str) -> None:
    assert generic_indicator_level(indicator_id) is None


GENERIC = {"GEN_1": 1, "GEN_2": 2, "GEN_3": 3, "GEN_4": 4}


@given(st.one_of(st.text(), st.text(max_size=3).map(lambda suffix: "GEN_" + suffix)))
def test_rn304_property_only_gen_1_to_gen_4_are_generic_indicators(text: str) -> None:
    assert generic_indicator_level(text) == GENERIC.get(text)


# ---------------------------------------------------------------- RN-305

SUPPORTS_LEVEL = {
    ExampleContext.WORK: True,
    ExampleContext.INTERNSHIP: True,
    ExampleContext.VOLUNTEERING: True,
    ExampleContext.PERSONAL_PROJECT: True,
    ExampleContext.COURSE: False,
    ExampleContext.OTHER: False,
}


@pytest.mark.parametrize(("context", "supports"), SUPPORTS_LEVEL.items())
def test_rn305_contexts_that_support_a_level(context: ExampleContext, supports: bool) -> None:
    assert context_supports_level(context) is supports


def test_rn305_every_context_has_a_decision_in_the_test() -> None:
    assert set(SUPPORTS_LEVEL) == set(ExampleContext)


# ---------------------------------------------------------------- RN-510 and section 4

_CODE_NAME = dict(glossary_pairs())
"""Name used in the rules → name in the code (docs/glossary.md)."""


def test_section22_gap_types_with_the_specification_names() -> None:
    rules_names = ("INFORMACAO", "EVIDENCIA", "COMPETENCIA", "PENDENTE", "NAO_CLASSIFICADA")
    assert [kind.value for kind in GapType] == [_CODE_NAME[name] for name in rules_names]


RULES_NAMES: dict[type[StrEnum], tuple[str, ...]] = {
    Area: ("TECNOLOGIA", "ENFERMAGEM", "OUTRA"),
    Importance: ("ESSENCIAL", "IMPORTANTE", "DESEJAVEL"),
    Priority: ("ALTA", "MEDIA", "BAIXA"),
    GapType: ("INFORMACAO", "EVIDENCIA", "COMPETENCIA", "PENDENTE", "NAO_CLASSIFICADA"),
    EvidenceOrigin: ("CURRICULO", "CONVERSA"),
    ExampleContext: (
        "TRABALHO",
        "ESTAGIO",
        "VOLUNTARIADO",
        "PROJETO_PROPRIO",
        "CURSO",
        "OUTRO",
    ),
    KnowledgeClaim: ("SIM", "NAO", "INDEFINIDO"),
    SelfPerception: ("ALINHADA", "SUBESTIMACAO", "SEM_EVIDENCIA_DO_NIVEL_DECLARADO"),
    TransitionType: ("SUBIR_NIVEL", "MUDANCA_FUNCAO", "MUDANCA_AREA"),
    SessionStage: ("CURRICULO", "OBJETIVO", "LACUNAS", "PLANO", "CHECKIN", "CONCLUIDA"),
    MatrixSource: ("CURADA", "RASCUNHO"),
    ReferenceSystem: ("ESCO", "CBO", "QBQ", "ESCADA_PUBLICADA"),
    RequirementType: ("FORMACAO", "REGISTRO_PROFISSIONAL", "CERTIFICACAO_OBRIGATORIA"),
    PlanItemType: ("AJUSTE_CURRICULO", "PROVA", "ESTUDO"),
    PublicProofKind: (
        "REPOSITORIO",
        "PUBLICACAO",
        "CURRICULO_ACADEMICO",
        "PORTFOLIO",
        "OUTRO",
    ),
}
"""Each enum's values as section 4 writes them, in the same order."""


@pytest.mark.parametrize(
    ("enum", "rules_names"),
    RULES_NAMES.items(),
    ids=[enum.__name__ for enum in RULES_NAMES],
)
def test_section4_enums_with_the_specification_names_through_the_glossary(
    enum: type[StrEnum], rules_names: tuple[str, ...]
) -> None:
    assert issubclass(enum, StrEnum)
    assert tuple(member.name for member in enum) == tuple(_CODE_NAME[n] for n in rules_names)
    assert all(member.value == member.name for member in enum)


# ---------------------------------------------------------------- evidence entities (01.3)


def _observed(**values: object) -> ObservedCompetency:
    base: dict[str, object] = {
        "label": "Mensageria",
        "level": 2,
        "evidence_ids": ("ev-cv-1",),
        "indicator_id": "GEN_2",
        "edited_by_person": False,
    }
    return ObservedCompetency(**{**base, **values})  # type: ignore[arg-type]


def _assessment(**values: object) -> CompetencyAssessment:
    base: dict[str, object] = {
        "competency_id": "SYNT_COMP_A",
        "current_level": 2,
        "evidence_ids": ("ev-cv-1",),
        "indicator_id": "SYNT_COMP_A_2",
        "has_public_proof": False,
        "edited_by_person": False,
    }
    return CompetencyAssessment(**{**base, **values})  # type: ignore[arg-type]


def _answer(**values: object) -> StructuredAnswer:
    base: dict[str, object] = {
        "competency_id": "SYNT_COMP_A",
        "excerpt": factories.SYNTHETIC_MESSAGE,
        "has_example": True,
        "example": factories.example(),
        "proposed_level": 2,
        "indicator_id": "SYNT_COMP_A_2",
        "knowledge_claim": KnowledgeClaim.YES,
    }
    return StructuredAnswer(**{**base, **values})  # type: ignore[arg-type]


def test_rn301_observed_competency_with_level_and_no_evidence_is_rejected() -> None:
    with pytest.raises(ValueError, match="RN-301"):
        _observed(level=1, evidence_ids=())


def test_rn301_assessment_with_level_and_no_evidence_is_rejected() -> None:
    with pytest.raises(ValueError, match="RN-301"):
        _assessment(current_level=3, evidence_ids=())


def test_rn301_level_0_without_evidence_is_accepted() -> None:
    assert _observed(level=0, evidence_ids=(), indicator_id=None).level == 0
    assert _assessment(current_level=0, evidence_ids=(), indicator_id=None).current_level == 0


def test_rn304_level_with_evidence_but_no_indicator_is_rejected() -> None:
    """A nonexistent indicator gives level 0 (RN-304): level 1 or more needs a cited indicator."""
    with pytest.raises(ValueError, match="RN-304"):
        _observed(level=1, indicator_id=None)
    with pytest.raises(ValueError, match="RN-304"):
        _assessment(current_level=1, indicator_id=None)


def test_rn304_observed_competency_above_the_generic_indicator_is_rejected() -> None:
    """The accepted level is at most the indicator's (RN-304); in stage 1, GEN_n is worth n."""
    with pytest.raises(ValueError, match="RN-304"):
        _observed(level=3, indicator_id="GEN_2")
    assert _observed(level=1, indicator_id="GEN_2").level == 1  # lowering is free (RN-309)


@pytest.mark.parametrize("indicator_id", ["GEN_0", "GEN_5", "gen_2", "SYNT_COMP_A_2"])
def test_rn304_observed_competency_only_cites_a_generic_indicator(indicator_id: str) -> None:
    with pytest.raises(ValueError, match="RN-304"):
        _observed(indicator_id=indicator_id)


@pytest.mark.parametrize("level", [-1, 5, True])
def test_rn304_proposed_level_outside_0_to_4_is_rejected(level: object) -> None:
    with pytest.raises(ValueError, match="proposed_level"):
        _answer(proposed_level=level)
    with pytest.raises(ValueError, match="level"):
        _observed(level=level)
    with pytest.raises(ValueError, match="current_level"):
        _assessment(current_level=level)


def test_section4_structured_answer_accepts_has_example_and_example_that_disagree() -> None:
    """Whether there is a valid example is for classification (RN-509, RN-510), not the entity."""
    assert _answer(has_example=False).example is not None
    assert _answer(has_example=True, example=None).example is None


def test_rn305_resume_evidence_has_no_example() -> None:
    evidence = factories.resume_evidence()
    with pytest.raises(ValueError, match="RN-305"):
        dataclasses.replace(evidence, example=factories.example())


def test_rn305_conversation_evidence_may_have_an_example_or_not() -> None:
    with_example = factories.conversation_evidence()
    assert with_example.example is not None
    assert dataclasses.replace(with_example, example=None).example is None


@pytest.mark.parametrize(
    ("start", "end"),
    [(-1, 3), (3, 3), (5, 2), (True, 3)],
)
def test_section4_evidence_with_meaningless_positions_is_rejected(
    start: object, end: object
) -> None:
    """Positions form a non-empty [start, end) interval; checking against the source is 01.6's."""
    with pytest.raises(ValueError, match="start"):
        dataclasses.replace(factories.resume_evidence(), start=start, end=end)


@pytest.mark.parametrize("name", ["id", "source_id"])
def test_section4_evidence_without_an_identifier_is_rejected(name: str) -> None:
    with pytest.raises(ValueError, match=name):
        dataclasses.replace(factories.resume_evidence(), **{name: " "})


def test_section4_repeated_evidence_ids_are_rejected() -> None:
    with pytest.raises(ValueError, match="evidence_ids"):
        _observed(evidence_ids=("ev-1", "ev-1"))


def test_rn301_evidence_ids_as_a_loose_text_is_rejected() -> None:
    """A text would become a tuple of letters and support a level without real evidence."""
    with pytest.raises(ValueError, match="evidence_ids"):
        _observed(evidence_ids="ev-1")
    with pytest.raises(ValueError, match="evidence_ids"):
        _assessment(evidence_ids="ev-1")


@pytest.mark.parametrize("indicator_id", [7, "", " "])
def test_section4_structured_answer_with_an_indicator_that_is_not_text_is_rejected(
    indicator_id: object,
) -> None:
    with pytest.raises(ValueError, match="indicator_id"):
        _answer(indicator_id=indicator_id)


def test_section4_entities_are_immutable_and_store_tuples() -> None:
    observed = _observed(evidence_ids=["ev-cv-1"])
    assert observed.evidence_ids == ("ev-cv-1",)
    with pytest.raises(dataclasses.FrozenInstanceError):
        observed.level = 4  # type: ignore[misc]


def test_section4_factory_builds_evidence_at_the_source_positions() -> None:
    source = factories.SYNTHETIC_SENTENCES[1]
    evidence = factories.resume_evidence(source, "duas pessoas do time")
    assert isinstance(evidence, Evidence)
    assert source[evidence.start : evidence.end] == evidence.excerpt == "duas pessoas do time"


# ---------------------------------------------------------------- matrix, goal and gap (01.4)


def test_rn304_matrix_locates_the_indicator_competency_and_level() -> None:
    matrix = factories.fictitious_matrix()
    located = matrix.locate_indicator("IND-FIC-A-3")
    assert located is not None
    competency, level = located
    assert competency.id == "COMP-FIC-A"
    assert level == 3
    assert matrix.locate_indicator("IND-FIC-B-1") == (matrix.competency("COMP-FIC-B"), 1)


@pytest.mark.parametrize("indicator_id", ["IND-NONEXISTENT", "GEN_3", "", "ind-fic-a-3"])
def test_rn304_indicator_not_in_the_matrix_is_not_located(indicator_id: str) -> None:
    assert factories.fictitious_matrix().locate_indicator(indicator_id) is None


def test_rn304_matrix_with_a_repeated_indicator_id_is_rejected() -> None:
    a = factories.competency("A")
    b = dataclasses.replace(
        factories.competency("B"),
        indicators={1: (Indicator(id="IND-FIC-A-1", text=factories.text("repeated")),)},
    )
    with pytest.raises(ValueError, match="IND-FIC-A-1"):
        factories.fictitious_matrix(competencies=(a, b), rungs=())


def test_rn304_competency_with_an_indicator_id_repeated_across_levels_is_rejected() -> None:
    indicator = Indicator(id="IND-FIC-X", text=factories.text("x"))
    with pytest.raises(ValueError, match="IND-FIC-X"):
        dataclasses.replace(
            factories.competency("A"), indicators={1: (indicator,), 2: (indicator,)}
        )


@pytest.mark.parametrize("level", [0, 5, -1, True, 2.0, "2"])
def test_section4_indicators_only_at_levels_1_to_4(level: object) -> None:
    indicator = Indicator(id="IND-FIC-X", text=factories.text("x"))
    with pytest.raises(ValueError, match="1 to 4"):
        dataclasses.replace(factories.competency("A"), indicators={level: (indicator,)})


def test_section4_competency_keeps_indicators_immutable_and_sorted_by_level() -> None:
    competency = factories.competency("A", levels=(3, 1))
    assert list(competency.indicators) == [1, 3]
    assert isinstance(competency.indicators[1], tuple)
    with pytest.raises(TypeError):
        competency.indicators[2] = ()  # type: ignore[index]


@pytest.mark.parametrize("level", [0, 5, -1, True, 2.5, "3"])
def test_rn503_expected_level_outside_1_to_4_is_rejected(level: object) -> None:
    with pytest.raises(ValueError, match="expected_level"):
        Rung(
            id="RUNG-FIC-X",
            name=factories.text("x"),
            order=1,
            expected_level={"COMP-FIC-A": level},  # type: ignore[dict-item]
        )


def test_section4_matrix_with_a_repeated_competency_id_is_rejected() -> None:
    a = factories.competency("A")
    b = dataclasses.replace(factories.competency("B"), id="COMP-FIC-A")
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        factories.fictitious_matrix(competencies=(a, b), rungs=())


def test_section4_matrix_with_a_repeated_rung_id_or_order_is_rejected() -> None:
    r1 = Rung(id="RUNG-FIC-1", name=factories.text("1"), order=1, expected_level={})
    with pytest.raises(ValueError, match="RUNG-FIC-1"):
        factories.fictitious_matrix(rungs=(r1, dataclasses.replace(r1, order=2)))
    with pytest.raises(ValueError, match="order"):
        factories.fictitious_matrix(rungs=(r1, dataclasses.replace(r1, id="RUNG-FIC-2")))


def test_section4_matrix_finds_competency_and_rung_by_id() -> None:
    matrix = factories.fictitious_matrix()
    competency = matrix.competency("COMP-FIC-B")
    assert competency is not None
    assert competency.importance is Importance.DESIRABLE
    rung = matrix.rung("RUNG-FIC-2")
    assert rung is not None
    assert rung.expected_level["COMP-FIC-A"] == 3
    assert matrix.competency("COMP-NONEXISTENT") is None
    assert matrix.rung("RUNG-NONEXISTENT") is None


def test_section4_matrix_stores_collections_in_tuples() -> None:
    matrix = factories.fictitious_matrix()
    names = ("references", "rungs", "competencies", "formal_requirements", "proof_types")
    with_lists = dataclasses.replace(matrix, **{n: list(getattr(matrix, n)) for n in names})
    for name in names:
        assert isinstance(getattr(with_lists, name), tuple)
    assert with_lists == matrix
    with pytest.raises(dataclasses.FrozenInstanceError):
        matrix.version = "other"  # type: ignore[misc]


@pytest.mark.parametrize(("pt", "en"), [("", "x"), ("x", ""), ("  ", "x"), ("x", None)])
def test_section4_bilingual_text_requires_pt_and_en(pt: object, en: object) -> None:
    with pytest.raises(ValueError, match="text"):
        BilingualText(pt=pt, en=en)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "url",
    ["", "example.invalid/source", "ftp://example.invalid/x", "https://", "https://a b.invalid"],
)
def test_section4_official_source_and_curation_sources_are_urls(url: str) -> None:
    with pytest.raises(ValueError, match="URL"):
        FormalRequirement(
            id="REQ-FIC-X",
            kind=RequirementType.EDUCATION,
            description=factories.text("x"),
            official_source=url,
        )
    with pytest.raises(ValueError, match="URL"):
        Curation(author="Fictitious curation", reviewed_on=date(2026, 1, 1), sources=(url,))


def test_section4_external_reference_has_system_and_code() -> None:
    reference = ExternalReference(system="PUBLISHED_LADDER", code_or_url=factories.FICTITIOUS_URL)  # type: ignore[arg-type]
    assert reference.system is ReferenceSystem.PUBLISHED_LADDER
    with pytest.raises(ValueError, match="OTHER"):
        ExternalReference(system="OTHER", code_or_url="x")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="code_or_url"):
        ExternalReference(system=ReferenceSystem.CBO, code_or_url=" ")


def test_section4_proof_type_has_id_name_and_description() -> None:
    proof = ProofType(id="PROOF-FIC-1", name=factories.text("p"), description=factories.text("d"))
    assert proof.name.pt == "p (pt)"
    with pytest.raises(ValueError, match="id"):
        ProofType(id="", name=factories.text("p"), description=factories.text("d"))


def test_section4_current_role_with_a_rung_requires_a_matrix() -> None:
    role = CurrentRole(
        matrix_id="FICTITIOUS_MATRIX",
        rung_id="RUNG-FIC-1",
        text="Cargo fictício",
        area=Area.TECHNOLOGY,
    )
    assert role.area is Area.TECHNOLOGY
    free = CurrentRole(matrix_id=None, rung_id=None, text="Cargo fictício livre", area="OTHER")  # type: ignore[arg-type]
    assert free.area is Area.OTHER
    with pytest.raises(ValueError, match="rung_id"):
        CurrentRole(matrix_id=None, rung_id="RUNG-FIC-1", text="x", area=Area.TECHNOLOGY)


def _goal(**changes: object) -> Goal:
    values: dict[str, object] = {
        "matrix_id": "FICTITIOUS_MATRIX",
        "matrix_version": "0.0.0-fictitious",
        "rung_id": "RUNG-FIC-2",
        "deadline_months": 3,
        "weekly_hours": 5,
        "company_type": None,
        "transition_type": TransitionType.LEVEL_UP,
    }
    values.update(changes)
    return Goal(**values)  # type: ignore[arg-type]


def test_rn410_goal_records_matrix_id_and_version() -> None:
    goal = _goal()
    assert (goal.matrix_id, goal.matrix_version) == ("FICTITIOUS_MATRIX", "0.0.0-fictitious")
    for name in ("matrix_id", "matrix_version", "rung_id"):
        with pytest.raises(ValueError, match=name):
            _goal(**{name: ""})


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("deadline_months", 0),
        ("weekly_hours", 0),
        ("deadline_months", True),
        ("weekly_hours", 1.5),
    ],
)
def test_section4_goal_deadline_and_hours_are_positive_integers(name: str, value: object) -> None:
    """The caps (MAX_DEADLINE_MONTHS, MAX_WEEKLY_HOURS) are parameters and belong to task 01.11."""
    with pytest.raises(ValueError, match=name):
        _goal(**{name: value})


def test_section4_goal_company_type_is_optional_but_not_empty() -> None:
    assert _goal(company_type="Startup fictícia").company_type == "Startup fictícia"
    with pytest.raises(ValueError, match="company_type"):
        _goal(company_type="  ")


def _gap(**changes: object) -> Gap:
    values: dict[str, object] = {
        "competency_id": "COMP-FIC-A",
        "current_level": 1,
        "expected_level": 3,
        "distance": 2,
        "importance": Importance.ESSENTIAL,
        "priority": Priority.HIGH,
        "order": 1,
        "kind": GapType.UNCLASSIFIED,
        "follow_ups": 0,
    }
    values.update(changes)
    return Gap(**values)  # type: ignore[arg-type]


def test_rn503_gap_distance_equals_expected_minus_current() -> None:
    assert _gap().distance == 2
    with pytest.raises(ValueError, match="expected level higher than the current one"):
        _gap(distance=1)


@pytest.mark.parametrize(
    "kind",
    [
        GapType.EVIDENCE,
        GapType.COMPETENCY,
        GapType.PENDING,
        GapType.UNCLASSIFIED,
    ],
)
def test_rn503_gap_without_a_positive_distance_is_rejected(kind: GapType) -> None:
    with pytest.raises(ValueError, match="expected level higher than the current one"):
        _gap(current_level=3, expected_level=3, distance=0, kind=kind)


def test_rn510_2_information_gap_has_distance_0_and_current_at_or_above_expected() -> None:
    """Q-01-5 (issue #2), option (A): after RN-510 step 2 the gap stays, with distance 0."""
    for current in (2, 4):
        gap = _gap(kind=GapType.INFORMATION, current_level=current, expected_level=2, distance=0)
        assert gap.kind is GapType.INFORMATION
    for current, distance in ((4, -2), (1, 1), (1, 0), (4, 2)):
        with pytest.raises(ValueError, match="Q-01-5"):
            _gap(
                kind=GapType.INFORMATION,
                current_level=current,
                expected_level=2,
                distance=distance,
            )


def test_rn504_gap_with_a_priority_different_from_the_importance_is_rejected() -> None:
    with pytest.raises(ValueError, match="RN-504"):
        _gap(importance=Importance.DESIRABLE, priority=Priority.HIGH)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("current_level", 5),
        ("expected_level", 0),
        ("expected_level", 5),
        ("order", 0),
        ("follow_ups", -1),
        ("competency_id", ""),
    ],
)
def test_section4_gap_with_a_value_out_of_range_is_rejected(name: str, value: object) -> None:
    with pytest.raises(ValueError, match=name):
        _gap(**{name: value})


def test_section4_draft_matrix_without_curation_is_accepted() -> None:
    """The draft content rules (RN-406 to RN-408) come in stages 2 and 11."""
    matrix = dataclasses.replace(
        factories.fictitious_matrix(),
        source=MatrixSource.DRAFT,
        curation=None,
        formal_requirements=(),
    )
    assert matrix.source is MatrixSource.DRAFT


@pytest.mark.parametrize(
    "changes",
    [
        {"current_level": 2, "expected_level": 3, "distance": True},
        {"kind": GapType.INFORMATION, "distance": 1.5},
        {"kind": GapType.INFORMATION, "distance": "2"},
    ],
)
def test_section4_gap_with_a_non_integer_distance_is_rejected(changes: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="distance must be an integer"):
        _gap(**changes)


# finding 2: expected level boundaries


@pytest.mark.parametrize("level", [1, 4])
def test_rn503_expected_level_at_the_boundaries_1_and_4_is_accepted(level: int) -> None:
    rung = Rung(
        id="RUNG-FIC-X", name=factories.text("x"), order=1, expected_level={"COMP-FIC-A": level}
    )
    assert rung.expected_level["COMP-FIC-A"] == level
    gap = _gap(current_level=0, expected_level=level, distance=level)
    assert gap.expected_level == level


def test_section4_gap_accepts_current_level_at_the_boundaries() -> None:
    assert _gap(current_level=0, expected_level=1, distance=1).current_level == 0
    information = _gap(kind=GapType.INFORMATION, current_level=4, expected_level=4, distance=0)
    assert information.current_level == 4


# finding 3: locate by the level key and at any position


def test_rn304_matrix_locates_by_the_level_key_even_with_skipped_levels() -> None:
    matrix = factories.fictitious_matrix(
        competencies=(factories.competency("A", levels=(2, 4)),), rungs=()
    )
    assert matrix.locate_indicator("IND-FIC-A-4") == (matrix.competencies[0], 4)
    assert matrix.locate_indicator("IND-FIC-A-2") == (matrix.competencies[0], 2)


def test_rn304_matrix_locates_the_second_indicator_of_the_same_level() -> None:
    first = Indicator(id="IND-FIC-A-3a", text=factories.text("a"))
    second = Indicator(id="IND-FIC-A-3b", text=factories.text("b"))
    competency = dataclasses.replace(factories.competency("A"), indicators={3: (first, second)})
    matrix = factories.fictitious_matrix(competencies=(competency,), rungs=())
    assert matrix.locate_indicator("IND-FIC-A-3b") == (competency, 3)


# finding 7: GEN_n is reserved for the generic descriptions


@pytest.mark.parametrize("indicator_id", ["GEN_1", "GEN_2", "GEN_3", "GEN_4"])
def test_section2_1_competency_with_a_gen_n_indicator_is_rejected(indicator_id: str) -> None:
    indicator = Indicator(id=indicator_id, text=factories.text("generic"))
    with pytest.raises(ValueError, match=indicator_id):
        dataclasses.replace(factories.competency("A"), indicators={3: (indicator,)})


def test_section2_1_ids_similar_to_gen_n_are_accepted_in_the_matrix() -> None:
    """Only the four exact IDs of section 2.1 are reserved (exact comparison, as in RN-304)."""
    indicators = {
        1: (Indicator(id="GEN_0", text=factories.text("a")),),
        2: (Indicator(id="gen_2", text=factories.text("b")),),
        3: (Indicator(id="GEN_03", text=factories.text("c")),),
    }
    competency = dataclasses.replace(factories.competency("A"), indicators=indicators)
    assert list(competency.indicators) == [1, 2, 3]


# finding 4: a rung only with matrix competencies


def test_section4_rung_with_a_competency_outside_the_matrix_is_rejected() -> None:
    orphan = Rung(
        id="RUNG-FIC-X",
        name=factories.text("x"),
        order=3,
        expected_level={"COMP-FIC-A": 2, "COMP-NONEXISTENT": 4},
    )
    with pytest.raises(ValueError, match="COMP-NONEXISTENT"):
        factories.fictitious_matrix(rungs=(orphan,))


def test_section4_rung_without_every_competency_is_left_to_rn403() -> None:
    """Rung completeness is RN-403 content, checked by matrix validation (stage 2)."""
    partial = Rung(
        id="RUNG-FIC-X", name=factories.text("x"), order=1, expected_level={"COMP-FIC-A": 2}
    )
    assert factories.fictitious_matrix(rungs=(partial,)).rung("RUNG-FIC-X") == partial


# finding 5: copy and pickle


def test_section4_matrix_survives_copy_and_pickle() -> None:
    matrix = factories.fictitious_matrix()
    for copied in (copy.deepcopy(matrix), pickle.loads(pickle.dumps(matrix))):
        assert copied == matrix
        assert hash(copied) == hash(matrix)
        assert copied.locate_indicator("IND-FIC-A-3") == (copied.competency("COMP-FIC-A"), 3)
        rung = copied.rung("RUNG-FIC-2")
        assert rung is not None
        with pytest.raises(TypeError):
            rung.expected_level["COMP-FIC-A"] = 1  # type: ignore[index]


# finding 6: technical decisions about rung, requirement and proof type


@pytest.mark.parametrize("order", [0, -1, True, 1.0])
def test_section4_rung_with_an_order_below_1_or_not_integer_is_rejected(order: object) -> None:
    with pytest.raises(ValueError, match="order"):
        Rung(id="RUNG-FIC-X", name=factories.text("x"), order=order, expected_level={})  # type: ignore[arg-type]


def test_section4_matrix_with_a_repeated_requirement_or_proof_type_id_is_rejected() -> None:
    matrix = factories.fictitious_matrix()
    requirement = matrix.formal_requirements[0]
    with pytest.raises(ValueError, match="REQ-FIC-1"):
        dataclasses.replace(matrix, formal_requirements=(requirement, requirement))
    proof = matrix.proof_types[0]
    with pytest.raises(ValueError, match="PROOF-FIC-1"):
        dataclasses.replace(matrix, proof_types=(proof, proof))


# finding 8: conversions, copies and types


def test_section4_gap_and_goal_convert_text_to_enum() -> None:
    gap = _gap(kind="INFORMATION", current_level=4, expected_level=2, distance=0)
    assert gap.kind is GapType.INFORMATION
    with pytest.raises(ValueError, match="expected level higher than the current one"):
        _gap(kind="EVIDENCE", current_level=4, expected_level=2, distance=0)
    assert _goal(transition_type="AREA_CHANGE").transition_type is TransitionType.AREA_CHANGE
    assert _gap(importance="IMPORTANT", priority="MEDIUM").priority is Priority.MEDIUM


def test_section4_rung_and_competency_copy_the_mapping_received() -> None:
    levels = {"COMP-FIC-A": 2}
    rung = Rung(id="RUNG-FIC-X", name=factories.text("x"), order=1, expected_level=levels)
    levels["COMP-FIC-A"] = 4
    assert rung.expected_level["COMP-FIC-A"] == 2
    indicators = {1: (Indicator(id="IND-FIC-X", text=factories.text("x")),)}
    competency = dataclasses.replace(factories.competency("A"), indicators=indicators)
    indicators[2] = ()
    assert list(competency.indicators) == [1]


def test_section4_entities_refuse_wrong_types() -> None:
    with pytest.raises(ValueError, match="date"):
        Curation(
            author="Fictitious curation",
            reviewed_on=datetime(2026, 1, 1, tzinfo=UTC),
            sources=(),
        )
    with pytest.raises(ValueError, match="text"):
        Indicator(id="IND-FIC-X", text="pt only")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="curation"):
        dataclasses.replace(factories.fictitious_matrix(), curation="Fictitious curation")
    with pytest.raises(ValueError, match="esco_reference"):
        dataclasses.replace(factories.competency("A"), esco_reference=" ")


@pytest.mark.parametrize(
    "build",
    [
        lambda: dataclasses.replace(factories.fictitious_matrix(), references=None),
        lambda: dataclasses.replace(
            factories.competency("A"),
            indicators={1: Indicator(id="IND-FIC-X", text=factories.text("x"))},
        ),
        lambda: Curation(author="Fictitious curation", reviewed_on=date(2026, 1, 1), sources=None),
        lambda: dataclasses.replace(factories.fictitious_matrix(), rungs="RUNG-FIC-1"),
    ],
)
def test_section4_collection_that_is_not_a_collection_gives_value_error(
    build: Callable[[], object],
) -> None:
    with pytest.raises(ValueError, match="collection"):
        build()


def test_section4_goal_accepts_deadline_and_hours_equal_to_1() -> None:
    goal = _goal(deadline_months=1, weekly_hours=1)
    assert (goal.deadline_months, goal.weekly_hours) == (1, 1)


# ---------------------------------------------------------------- plan entities (task 07.1)

ACCESSED_ON = date(2026, 12, 20)


def _resource(**changes: object) -> Resource:
    values: dict[str, object] = {
        "url": "https://docs.example.org/guide",
        "title": "Guide",
        "domain": "docs.example.org",
        "language": ContentLanguage.EN,
        "accessed_on": ACCESSED_ON,
    }
    values.update(changes)
    return Resource(**values)  # type: ignore[arg-type]


def _item(**changes: object) -> PlanItem:
    values: dict[str, object] = {
        "id": "item-1",
        "kind": PlanItemType.STUDY,
        "competency_id": "C1",
        "evidence_ids": (),
        "text": "Study topic.",
        "done_criterion": "Explains the topic with an example.",
        "weekly_hours": Fraction(5, 2),
        "start_week": 1,
        "end_week": 4,
        "resources": (),
        "status": PlanItemStatus.NOT_STARTED,
        "proof_type_id": None,
        "neutral_text": False,
    }
    values.update(changes)
    return PlanItem(**values)  # type: ignore[arg-type]


def _adjustment(**changes: object) -> PlanItem:
    values: dict[str, object] = {
        "id": "adj-1",
        "kind": PlanItemType.RESUME_ADJUSTMENT,
        "evidence_ids": ("ev-1",),
        "done_criterion": None,
        "weekly_hours": None,
        "start_week": 1,
        "end_week": 1,
    }
    values.update(changes)
    return _item(**values)


def _plan_goal() -> Goal:
    return Goal(
        matrix_id="TEC_DEV",
        matrix_version="1.0",
        rung_id="R2",
        deadline_months=3,
        weekly_hours=5,
        company_type=None,
        transition_type=TransitionType.LEVEL_UP,
    )


def _plan(**changes: object) -> Plan:
    values: dict[str, object] = {
        "id": "plan-1",
        "account_id": "account-1",
        "version": 1,
        "created_at": datetime(2026, 12, 20, tzinfo=UTC),
        "goal": _plan_goal(),
        "matrix_id": "TEC_DEV",
        "matrix_version": "1.0",
        "profile_version": 1,
        "horizon_weeks": 12,
        "requirements": (),
        "strengths": (),
        "items": (_adjustment(), _item()),
        "to_confirm": (),
        "overview": (),
        "draft_matrix": False,
        "language": ContentLanguage.PT,
        "prompt_versions": {},
    }
    values.update(changes)
    return Plan(**values)  # type: ignore[arg-type]


def test_rn602_item_without_competency_id_is_invalid() -> None:
    for missing in ("", "  ", None):
        with pytest.raises(ValueError, match="competency_id"):
            _item(competency_id=missing)


def test_rn602_item_points_to_its_evidence() -> None:
    assert _adjustment().evidence_ids == ("ev-1",)
    with pytest.raises(ValueError, match="evidence_ids"):
        _item(evidence_ids=("ev-1", "ev-1"))


def test_rn410_plan_requires_matrix_id_matrix_version_and_profile_version() -> None:
    assert (_plan().matrix_id, _plan().matrix_version, _plan().profile_version) == (
        "TEC_DEV",
        "1.0",
        1,
    )
    for field_name, value in (("matrix_id", ""), ("matrix_version", " "), ("profile_version", 0)):
        with pytest.raises(ValueError, match=field_name):
            _plan(**{field_name: value})
    with pytest.raises(ValueError, match="profile_version"):
        _plan(profile_version=True)


def test_rn604_adjustment_item_stays_in_week_1_without_hours() -> None:
    adjustment = _adjustment()
    assert (adjustment.weekly_hours, adjustment.start_week, adjustment.end_week) == (None, 1, 1)
    for changes in (
        {"weekly_hours": Fraction(1)},
        {"start_week": 2, "end_week": 2},
        {"end_week": 2},
        {"start_week": None, "end_week": None},
        {"start_week": True},
        {"end_week": 1.0},
    ):
        with pytest.raises(ValueError, match="RESUME_ADJUSTMENT"):
            _adjustment(**changes)


def test_section4_scheduled_item_has_hours_and_ordered_weeks() -> None:
    assert _item().weekly_hours == Fraction(5, 2)
    for changes in (
        {"weekly_hours": Fraction(0)},
        {"weekly_hours": 2.5},
        {"start_week": 0},
        {"start_week": 5, "end_week": 4},
        {"weekly_hours": None},
    ):
        with pytest.raises(ValueError, match=r"weekly_hours|start_week|end_week"):
            _item(**changes)


def test_section4_item_without_schedule_has_no_hours_and_no_weeks() -> None:
    """An item before scheduling (07.3); by #77 (01.29), one that does not fit leaves the plan."""
    item = _item(weekly_hours=None, start_week=None, end_week=None)
    assert (item.weekly_hours, item.start_week, item.end_week) == (None, None, None)


def test_rn607_resource_has_url_title_domain_language_and_date() -> None:
    resource = _resource()
    assert (resource.url, resource.title, resource.domain) == (
        "https://docs.example.org/guide",
        "Guide",
        "docs.example.org",
    )
    assert resource.language is ContentLanguage.EN
    assert resource.accessed_on == ACCESSED_ON
    assert _resource(url="https://DOCS.example.org:443/x?q=1").domain == "docs.example.org"
    for changes in (
        {"url": ""},
        {"url": "docs.example.org/guide"},
        {"url": "ftp://docs.example.org/guide"},
        {"title": " "},
        {"domain": ""},
        {"domain": "Docs.Example.org"},
        {"domain": "a b/c"},
        {"url": "https://"},
        {"url": "https://docs.example.org/a guide"},
        {"url": "https://other.example.org/guide"},
        {"language": "FR"},
        {"accessed_on": datetime(2026, 12, 20, tzinfo=UTC)},
    ):
        with pytest.raises(ValueError, match=r"url|title|domain|ContentLanguage|accessed_on"):
            _resource(**changes)


def test_section4_item_keeps_its_resources() -> None:
    assert _item(resources=(_resource(),)).resources == (_resource(),)
    with pytest.raises(ValueError, match="resources"):
        _item(resources=("https://docs.example.org",))


def test_section4_plan_enums_have_the_rules_values() -> None:
    assert [status.value for status in PlanItemStatus] == [
        "NOT_STARTED",
        "IN_PROGRESS",
        "DONE",
        "DISCARDED",
    ]
    assert [status.value for status in RequirementStatus] == [
        "HAVE",
        "DO_NOT_HAVE",
        "IN_PROGRESS",
        "NOT_PROVIDED",
    ]


def test_rn608_requirement_status_defaults_to_not_provided() -> None:
    assert PlanRequirement(requirement_id="REQ_1").status is RequirementStatus.NOT_PROVIDED
    with pytest.raises(ValueError, match="requirement_id"):
        PlanRequirement(requirement_id="", status=RequirementStatus.HAVE)


def test_section4_plan_keeps_its_fields() -> None:
    plan = _plan(requirements=(PlanRequirement(requirement_id="REQ_1"),), strengths=("C2",))
    assert plan.items[0].kind is PlanItemType.RESUME_ADJUSTMENT
    assert plan.requirements[0].status is RequirementStatus.NOT_PROVIDED
    assert plan.strengths == ("C2",)
    assert plan.goal.matrix_id == "TEC_DEV"


def test_section4_plan_item_ids_are_unique_and_weeks_fit_the_horizon() -> None:
    with pytest.raises(ValueError, match="item"):
        _plan(items=(_item(), _item()))
    with pytest.raises(ValueError, match="horizon"):
        _plan(horizon_weeks=3)


def test_section4_plan_ids_lists_refuse_repetition() -> None:
    for field_name in ("strengths", "to_confirm", "overview"):
        with pytest.raises(ValueError, match=field_name):
            _plan(**{field_name: ("C1", "C1")})


def test_section4_plan_version_and_horizon_start_at_1() -> None:
    for changes in ({"version": 0}, {"horizon_weeks": 0}, {"draft_matrix": "no"}):
        with pytest.raises(ValueError, match=r"version|horizon_weeks|draft_matrix"):
            _plan(**changes)


def test_section4_topic_points_to_competency_indicator_and_position() -> None:
    """Q-07-1 (c) and Q-07-2 (c), issue #8: a topic comes from a matrix indicator."""
    topic = Topic(competency_id="C1", indicator_id="C1_3", position=1)
    assert (topic.competency_id, topic.indicator_id, topic.position) == ("C1", "C1_3", 1)
    for changes in ({"competency_id": ""}, {"indicator_id": " "}, {"position": 0}):
        values = {"competency_id": "C1", "indicator_id": "C1_3", "position": 1, **changes}
        with pytest.raises(ValueError, match=r"competency_id|indicator_id|position"):
            Topic(**values)  # type: ignore[arg-type]


def test_section4_plan_entities_survive_copy_and_pickle() -> None:
    plan = _plan(prompt_versions={"write_proof": "v1"})
    assert copy.deepcopy(plan) == plan
    assert pickle.loads(pickle.dumps(plan)) == plan
    assert hash(copy.copy(plan)) == hash(plan)


# ---------------------------------------------------------------- extensions named by #93


def test_section4_plan_language_is_the_language_it_was_generated_in() -> None:
    """RN-105 and Q-07-8 (a): the plan records its language, Portuguese or English."""
    assert _plan().language is ContentLanguage.PT
    assert _plan(language="EN").language is ContentLanguage.EN
    for language in ("PT_BR", "FR", "", None):
        with pytest.raises(ValueError, match="ContentLanguage"):
            _plan(language=language)


def test_section4_plan_prompt_versions_map_each_prompt_to_its_version() -> None:
    """RN-908: the versions of the prompts that wrote the plan, recorded in the result."""
    received = {"write_resume_adjustment": "v1", "write_proof": "v2"}
    plan = _plan(prompt_versions=received)
    received["write_proof"] = "v3"
    assert dict(plan.prompt_versions) == {"write_proof": "v2", "write_resume_adjustment": "v1"}
    assert list(plan.prompt_versions) == ["write_proof", "write_resume_adjustment"]
    with pytest.raises(TypeError):
        plan.prompt_versions["write_proof"] = "v3"  # type: ignore[index]
    assert dict(_plan().prompt_versions) == {}  # a plan assembled before any writing
    for prompt_versions in (
        (("write_proof", "v1"),),
        {"": "v1"},
        {"write_proof": " "},
        {"write_proof": 1},
        {1: "v1"},
    ):
        with pytest.raises(ValueError, match="prompt_versions"):
            _plan(prompt_versions=prompt_versions)


def test_section4_plan_item_proof_type_id_only_in_proof_items() -> None:
    """RN-605: the proof type the code checked against the matrix; None before writing."""
    proof = _item(id="proof-1", kind=PlanItemType.PROOF, proof_type_id="PT_REPOSITORY")
    assert proof.proof_type_id == "PT_REPOSITORY"
    assert _item(kind=PlanItemType.PROOF).proof_type_id is None
    assert _item().proof_type_id is None
    for item in (
        lambda: _item(proof_type_id="PT_REPOSITORY"),
        lambda: _adjustment(proof_type_id="PT_REPOSITORY"),
        lambda: _item(kind=PlanItemType.PROOF, proof_type_id=" "),
        lambda: _item(kind=PlanItemType.PROOF, proof_type_id=1),
    ):
        with pytest.raises(ValueError, match="proof_type_id"):
            item()


def test_section4_plan_item_neutral_text_marks_the_neutral_template() -> None:
    """RN-808: true when the item's text fell to its neutral template (a metric, no text)."""
    assert _item().neutral_text is False
    assert _item(neutral_text=True).neutral_text is True
    for value in (None, 1, "no"):
        with pytest.raises(ValueError, match="neutral_text"):
            _item(neutral_text=value)


# ---------------------------------------------------------------- profile (section 4; task 05.1)

SYNTHETIC_ROLE = "Desenvolvedora fictícia"
SYNTHETIC_ORGANIZATION = "Empresa Fictícia Alfa"
SYNTHETIC_LABEL = "Filas de mensagens fictícias"
SYNTHETIC_PROOF_URL = "https://repo.example.org/projeto-ficticio"
"""Made-up values (RN-901); the URL uses a reserved name (RFC 2606)."""


def _experience(**values: object) -> Experience:
    base: dict[str, object] = {
        "id": "exp-1",
        "role": SYNTHETIC_ROLE,
        "organization": SYNTHETIC_ORGANIZATION,
        "start": date(2021, 3, 1),
        "end": None,
        "evidence_id": "ev-cv-1",
    }
    return Experience(**{**base, **values})  # type: ignore[arg-type]


def _proof(**values: object) -> PublicProof:
    base: dict[str, object] = {
        "id": "proof-1",
        "url": SYNTHETIC_PROOF_URL,
        "kind": PublicProofKind.REPOSITORY,
        "competency_ids": ("obs-1",),
    }
    return PublicProof(**{**base, **values})  # type: ignore[arg-type]


def _role() -> CurrentRole:
    return CurrentRole(matrix_id=None, rung_id=None, text=SYNTHETIC_ROLE, area=Area.TECHNOLOGY)


def _profile(**values: object) -> Profile:
    base: dict[str, object] = {
        "account_id": "account-1",
        "version": 1,
        "resume_language": ContentLanguage.PT,
        "current_role": _role(),
        "experiences": (_experience(),),
        "observed_competencies": (
            _observed(
                label=SYNTHETIC_LABEL, level=2, evidence_ids=("ev-cv-1",), indicator_id="GEN_2"
            ),
        ),
        "public_proofs": (_proof(),),
        "self_reported_level": 2,
        "evidenced_level": 2,
        "self_perception": SelfPerception.ALIGNED,
    }
    return Profile(**{**base, **values})  # type: ignore[arg-type]


def test_section4_profile_experience_and_public_proof_have_exactly_the_rules_fields() -> None:
    """Section 4: no field beyond the contract (RN-209, RN-210: nothing sensitive, no age,
    employment gap or length of experience)."""
    assert [f.name for f in dataclasses.fields(Profile)] == [
        "account_id",
        "version",
        "resume_language",
        "current_role",
        "experiences",
        "observed_competencies",
        "public_proofs",
        "self_reported_level",
        "evidenced_level",
        "self_perception",
    ]
    assert [f.name for f in dataclasses.fields(Experience)] == [
        "id",
        "role",
        "organization",
        "start",
        "end",
        "evidence_id",
    ]
    assert [f.name for f in dataclasses.fields(PublicProof)] == [
        "id",
        "url",
        "kind",
        "competency_ids",
    ]


def test_section4_profile_keeps_its_fields_as_tuples_and_enums() -> None:
    profile = _profile(
        resume_language="EN",
        self_perception="ALIGNED",
        experiences=[_experience()],
        public_proofs=[_proof(kind="PORTFOLIO")],
    )
    assert profile.resume_language is ContentLanguage.EN
    assert profile.self_perception is SelfPerception.ALIGNED
    assert isinstance(profile.experiences, tuple)
    assert isinstance(profile.observed_competencies, tuple)
    assert profile.public_proofs[0].kind is PublicProofKind.PORTFOLIO


def test_rn304_profile_reruns_every_observed_competency_check() -> None:
    """The profile rebuilds each competency through its constructor, so a competency changed
    after it was built cannot slip in above its `GEN_n` cap."""
    forged = _observed(level=2, evidence_ids=("ev-cv-1",), indicator_id="GEN_2")
    object.__setattr__(forged, "indicator_id", "GEN_1")
    with pytest.raises(ValueError, match="RN-304"):
        _profile(observed_competencies=(forged,))


def test_rn301_profile_rejects_competency_with_level_without_evidence() -> None:
    with pytest.raises(ValueError, match="RN-301"):
        _observed(level=1, evidence_ids=(), indicator_id="GEN_1")
    forged = _observed(level=2, evidence_ids=("ev-cv-1",), indicator_id="GEN_2")
    object.__setattr__(forged, "evidence_ids", ())  # bypasses the entity's own check
    with pytest.raises(ValueError, match="RN-301"):
        _profile(observed_competencies=(forged,))


def test_rn301_profile_accepts_competency_at_level_0_without_evidence() -> None:
    profile = _profile(
        observed_competencies=(_observed(level=0, evidence_ids=(), indicator_id=None),),
        evidenced_level=0,
        self_perception=SelfPerception.NO_EVIDENCE_OF_STATED_LEVEL,
    )
    assert profile.evidenced_level == 0


def test_rn308_profile_evidenced_level_is_the_highest_observed_level() -> None:
    with pytest.raises(ValueError, match="RN-308"):
        _profile(evidenced_level=1, self_perception=SelfPerception.UNDERESTIMATION)
    empty = _profile(
        observed_competencies=(),
        evidenced_level=0,
        self_perception=SelfPerception.NO_EVIDENCE_OF_STATED_LEVEL,
    )
    assert empty.evidenced_level == 0


@pytest.mark.parametrize(
    ("self_reported_level", "self_perception"),
    [
        (1, SelfPerception.UNDERESTIMATION),
        (2, SelfPerception.ALIGNED),
        (3, SelfPerception.NO_EVIDENCE_OF_STATED_LEVEL),
    ],
)
def test_rn308_profile_self_perception_matches_the_two_levels(
    self_reported_level: int, self_perception: SelfPerception
) -> None:
    profile = _profile(self_reported_level=self_reported_level, self_perception=self_perception)
    assert profile.self_perception is self_perception
    wrong = next(value for value in SelfPerception if value is not self_perception)
    with pytest.raises(ValueError, match="RN-308"):
        _profile(self_reported_level=self_reported_level, self_perception=wrong)


def test_section4_profile_levels_and_version_respect_their_ranges() -> None:
    for changes in (
        {"self_reported_level": 0},
        {"self_reported_level": 5},
        {"self_reported_level": True},
    ):
        with pytest.raises(ValueError, match="self_reported_level"):
            _profile(**changes)
    with pytest.raises(ValueError, match="evidenced_level"):
        _profile(evidenced_level=5)
    for version in (0, "1", True):
        with pytest.raises(ValueError, match="version"):
            _profile(version=version)
    with pytest.raises(ValueError, match="account_id"):
        _profile(account_id=" ")


def test_section4_profile_collections_only_accept_their_entities() -> None:
    for name, wrong in (
        ("experiences", ("exp-1",)),
        ("observed_competencies", (_experience(),)),
        ("public_proofs", ({"url": SYNTHETIC_PROOF_URL},)),
        ("experiences", "exp-1"),
    ):
        with pytest.raises(ValueError, match=name):
            _profile(**{name: wrong})
    with pytest.raises(ValueError, match="current_role"):
        _profile(current_role=SYNTHETIC_ROLE)


def test_section4_profile_ids_of_experiences_and_proofs_are_unique() -> None:
    with pytest.raises(ValueError, match="experiences"):
        _profile(experiences=(_experience(), _experience()))
    with pytest.raises(ValueError, match="public_proofs"):
        _profile(public_proofs=(_proof(), _proof()))


def test_section4_experience_checks_its_shape() -> None:
    experience = _experience(start=None, end=date(2023, 1, 31))
    assert (experience.start, experience.end) == (None, date(2023, 1, 31))
    for name in ("id", "role", "evidence_id"):
        with pytest.raises(ValueError, match=name):
            _experience(**{name: " "})
    with pytest.raises(ValueError, match="organization"):
        _experience(organization=None)
    for name in ("start", "end"):
        with pytest.raises(ValueError, match=name):
            _experience(**{name: datetime(2021, 3, 1, tzinfo=UTC)})
        with pytest.raises(ValueError, match=name):
            _experience(**{name: "2021-03"})


def test_section4_public_proof_checks_its_shape() -> None:
    proof = _proof(kind="OTHER", competency_ids=["obs-1", "obs-2"])
    assert proof.kind is PublicProofKind.OTHER
    assert proof.competency_ids == ("obs-1", "obs-2")
    with pytest.raises(ValueError, match="competency_ids"):
        _proof(competency_ids=("obs-1", "obs-1"))
    with pytest.raises(ValueError, match="id"):
        _proof(id="")
    with pytest.raises(ValueError, match="kind"):
        _proof(kind="BLOG")


def test_section4_experience_organization_may_be_empty_issue_121() -> None:
    """#121 item 2 (pending): a resume may describe an experience without an organization."""
    assert _experience(organization="").organization == ""


def test_section4_public_proof_keeps_the_url_as_given_issue_121() -> None:
    """#121 items 3 and 4 (pending): a session link may lack a scheme, and a proof may be tied
    to no competency yet."""
    proof = _proof(url="repo.example.org/projeto-ficticio", competency_ids=())
    assert proof.url == "repo.example.org/projeto-ficticio"
    assert proof.competency_ids == ()
    for url in ("", " ", "repo.example.org/projeto ficticio", None):
        with pytest.raises(ValueError, match="url"):
            _proof(url=url)


PLANTED = "Planted Fictitious Text"
PLANTED_URL = "https://planted.example.org/Planted-Fictitious"


def _message_of(build: Callable[[], object]) -> BaseException:
    with pytest.raises(ValueError) as caught:  # noqa: PT011 (the test reads the message)
        build()
    return caught.value


@pytest.mark.parametrize(
    "build",
    [
        lambda: _proof(url=PLANTED_URL + " x"),
        lambda: _proof(kind=PLANTED),
        lambda: _proof(competency_ids=(PLANTED, PLANTED)),
        lambda: _proof(competency_ids=PLANTED),
        lambda: _proof(id=1),
        lambda: _experience(role=1),
        lambda: _experience(start=PLANTED),
        lambda: _experience(id=PLANTED.encode()),
        lambda: _profile(account_id=PLANTED.encode()),
        lambda: _profile(experiences=(PLANTED,)),
        lambda: _profile(experiences=PLANTED),
        lambda: _profile(current_role=PLANTED),
        lambda: _profile(resume_language=PLANTED),
        lambda: _profile(self_perception=PLANTED),
        lambda: _profile(self_reported_level=PLANTED),
        lambda: _profile(experiences=(_experience(id=PLANTED), _experience(id=PLANTED))),
        lambda: _observed(indicator_id=PLANTED),
        lambda: _observed(label=PLANTED.encode()),
    ],
)
def test_rn804_person_entity_errors_do_not_echo_the_value(build: Callable[[], object]) -> None:
    error = _message_of(build)
    for planted in (PLANTED, "Planted", "planted"):
        assert planted not in str(error)
    assert error.__context__ is None
    assert error.__cause__ is None


def test_rn804_profile_entities_repr_do_not_show_text() -> None:
    profile = _profile()
    observed = _observed(label=SYNTHETIC_LABEL)
    evidence = factories.conversation_evidence()
    shown = [
        repr(profile),
        str(profile),
        repr(_experience()),
        repr(_proof()),
        repr(_role()),
        repr(observed),
        repr(evidence),
        repr(factories.resume_evidence()),
        repr(factories.example()),
    ]
    texts = (
        SYNTHETIC_ROLE,
        SYNTHETIC_ORGANIZATION,
        SYNTHETIC_LABEL,
        SYNTHETIC_PROOF_URL,
        evidence.excerpt,
        factories.SYNTHETIC_SENTENCES[0],
        factories.example().situation,
        factories.example().action,
        factories.example().result,
    )
    for text in shown:
        for value in texts:
            assert value not in text
        assert "2021" not in text


def test_section4_profile_entities_survive_copy_and_pickle() -> None:
    profile = _profile()
    assert copy.deepcopy(profile) == profile
    assert pickle.loads(pickle.dumps(profile)) == profile
    assert dataclasses.replace(profile, version=2).version == 2


@given(
    self_reported_level=st.integers(min_value=1, max_value=4),
    levels=st.lists(st.integers(min_value=0, max_value=4), max_size=4),
)
def test_rn308_profile_and_self_perception_use_the_same_comparison(
    self_reported_level: int, levels: list[int]
) -> None:
    competencies = [
        _observed(level=level, evidence_ids=("ev-cv-1",) if level else (), indicator_id="GEN_4")
        for level in levels
    ]
    result = assess_self_perception(self_reported_level, competencies)
    expected = self_perception_for(result.evidenced_level, self_reported_level)
    assert result.self_perception is expected
    profile = _profile(
        observed_competencies=tuple(competencies),
        self_reported_level=self_reported_level,
        evidenced_level=result.evidenced_level,
        self_perception=expected,
    )
    assert profile.self_perception is expected


def test_rn308_self_reported_level_is_checked_in_one_place() -> None:
    for level in (1, 4):
        require_self_reported_level(level)
    for level in (0, 5, True, "2", 2.0):
        with pytest.raises(ValueError, match="self_reported_level"):
            require_self_reported_level(level)
        with pytest.raises(ValueError, match="self_reported_level"):
            assess_self_perception(level, [])  # type: ignore[arg-type]
