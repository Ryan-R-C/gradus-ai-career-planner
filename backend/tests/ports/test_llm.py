"""The `LLM` port, its proposals and `LLMResult` (task 05.1; RN-204, RN-207, RN-209, RN-210,
RN-306, RN-501, RN-502, RN-804, RN-908).

Synthetic data only (RN-901).
"""

import dataclasses
import types
import typing
from datetime import date

import pytest

from gradus.domain.models import Area, ConcreteExample, Evidence, ExampleContext, Matrix
from gradus.ports.anonymizer import AnonymizedText
from gradus.ports.llm import (
    LLM,
    AssessmentProposal,
    ExampleProposal,
    ExtractionProposal,
    LLMFailure,
    LLMResult,
    ProposedCompetencyAssessment,
    ProposedCurrentRole,
    ProposedExperience,
    ProposedObservedCompetency,
)
from tests.specification import BUSINESS_RULES, section_4_model

METHODS = ("extract_profile", "assess_against_matrix", "structure_example")
"""The stage 5 methods (stage 6 adds `write_question` and `structure_answer`)."""

PROPOSALS = (
    ExtractionProposal,
    ProposedExperience,
    ProposedObservedCompetency,
    ProposedCurrentRole,
    AssessmentProposal,
    ProposedCompetencyAssessment,
    ExampleProposal,
)

SYNTHETIC_EXCERPT = "Migrei o processamento do Sistema Fictício Alfa para filas de mensagens"
SYNTHETIC_ROLE = "Desenvolvedora fictícia"
SYNTHETIC_ORGANIZATION = "Empresa Fictícia Alfa"
SYNTHETIC_LABEL = "Filas de mensagens fictícias"


def _types_in(annotation: object) -> set[object]:
    """Every type inside an annotation, through unions and generics."""
    found: set[object] = {annotation}
    for argument in typing.get_args(annotation):
        found |= _types_in(argument)
    origin = typing.get_origin(annotation)
    if origin is not None:
        found.add(origin)
    return found


def _parameter_hints(method: str) -> dict[str, object]:
    hints = typing.get_type_hints(getattr(LLM, method))
    hints.pop("return")
    return hints


# ---------------------------------------------------------------- RN-204 and RN-207


@pytest.mark.parametrize("method", METHODS)
def test_rn204_llm_port_only_receives_anonymized_text(method: str) -> None:
    """Every parameter that carries the person's text is `AnonymizedText`; no parameter takes a
    raw `str`. Account evidence (`Evidence`) holds excerpts that are already literal pieces of an
    anonymized text, checked by RN-302 when they were created."""
    hints = _parameter_hints(method)
    assert hints, f"{method} has no parameters"
    for name, annotation in hints.items():
        assert str not in _types_in(annotation), f"{method}({name}) accepts raw text"
    person_text = {name for name, kind in hints.items() if AnonymizedText in _types_in(kind)}
    assert person_text, f"{method} receives no AnonymizedText"


def test_rn204_person_text_parameters_of_each_method() -> None:
    assert _parameter_hints("extract_profile") == {"resume": AnonymizedText}
    assessment = _parameter_hints("assess_against_matrix")
    assert assessment["matrix"] is Matrix
    assert assessment["resume"] == AnonymizedText | None  # None once discarded (RN-208)
    assert assessment["account_evidence"] == tuple[Evidence, ...]
    assert _parameter_hints("structure_example") == {"message": AnonymizedText}  # RN-207


@pytest.mark.parametrize(
    ("method", "proposal"),
    [
        ("extract_profile", ExtractionProposal),
        ("assess_against_matrix", AssessmentProposal),
        ("structure_example", ExampleProposal),
    ],
)
def test_rn908_every_method_returns_an_llm_result(method: str, proposal: type) -> None:
    returned = typing.get_type_hints(getattr(LLM, method))["return"]
    assert typing.get_origin(returned) is LLMResult
    assert typing.get_args(returned) == (proposal,)


# ---------------------------------------------------------------- RN-209, RN-210 and RN-502

SECTION_4 = section_4_model(BUSINESS_RULES)

SECTION_4_COUNTERPART: dict[type, tuple[str, set[str]]] = {
    ExtractionProposal: ("Profile", {"experiences", "observed_competencies", "current_role"}),
    ProposedExperience: ("Experience", {"role", "organization", "start", "end"}),
    ProposedObservedCompetency: ("ObservedCompetency", {"label", "indicator_id"}),
    ProposedCurrentRole: ("CurrentRole", {"matrix_id", "rung_id", "text", "area"}),
    ProposedCompetencyAssessment: (
        "CompetencyAssessment",
        {"competency_id", "evidence_ids", "indicator_id"},
    ),
    ExampleProposal: ("StructuredAnswer", {"excerpt", "example", "proposed_level", "indicator_id"}),
}
"""Each proposal and the section 4 entity whose fields it carries, before the code decides."""

FROM_OTHER_ENTITIES = {
    "excerpt": ("Evidence", "excerpt"),
    "excerpts": ("Evidence", "excerpt"),
    "proposed_level": ("StructuredAnswer", "proposed_level"),
}
"""What the LLM gives in place of a code-made field: the evidence's excerpt (Q-01-1 (A): the
code locates it and makes the `Evidence`) and the proposed level (RN-304: the code accepts)."""

EXPECTED_FIELDS: dict[type, set[str]] = {
    ExtractionProposal: {"experiences", "observed_competencies", "current_role"},
    ProposedExperience: {"role", "organization", "start", "end", "excerpt"},
    ProposedObservedCompetency: {"label", "proposed_level", "excerpts", "indicator_id"},
    ProposedCurrentRole: {"matrix_id", "rung_id", "text", "area"},
    AssessmentProposal: {"assessments"},
    ProposedCompetencyAssessment: {
        "competency_id",
        "proposed_level",
        "excerpts",
        "evidence_ids",
        "indicator_id",
    },
    ExampleProposal: {"excerpt", "example", "proposed_level", "indicator_id"},
}

SENSITIVE_WORDS = {
    "age",
    "birth",
    "born",
    "gender",
    "sex",
    "health",
    "religion",
    "religious",
    "race",
    "racial",
    "ethnic",
    "ethnicity",
    "political",
    "union",
    "pregnancy",
    "pregnant",
    "family",
    "marital",
    "children",
    "disability",
    "genetic",
    "biometric",
}
"""RN-209: no field for sensitive data, age, gender, pregnancy or family situation."""

LENGTH_WORDS = {"gap", "interval", "years", "duration", "tenure", "graduation", "since"}
"""RN-210: no field for employment intervals, length of experience or time since."""

DECISION_FIELDS = {
    "level",
    "accepted_level",
    "current_level",
    "expected_level",
    "distance",
    "gap",
    "gaps",
    "priority",
    "importance",
    "order",
    "kind",
    "type",
    "gap_type",
    "hours",
    "weekly_hours",
    "follow_ups",
    "has_public_proof",
    "edited_by_person",
    "self_perception",
    "evidenced_level",
}
"""RN-502 and RN-304: values the code decides (or the person, for `edited_by_person`)."""


def _all_dataclasses(root: type) -> set[type]:
    """`root` and every dataclass reachable through its fields' types."""
    found = {root}
    for f in dataclasses.fields(root):
        for kind in _types_in(typing.get_type_hints(root)[f.name]):
            if isinstance(kind, type) and dataclasses.is_dataclass(kind) and kind not in found:
                found |= _all_dataclasses(kind)
    return found


REACHABLE = set().union(
    *(_all_dataclasses(p) for p in (ExtractionProposal, AssessmentProposal, ExampleProposal))
)


def _words(name: str) -> set[str]:
    return set(name.lower().split("_"))


def test_rn209_proposals_have_closed_list_of_fields() -> None:
    """The fields of each proposal are exactly those of its section 4 counterpart (plus the
    excerpt and proposed level the code checks), with nothing sensitive (RN-209, RN-210)."""
    for proposal, expected in EXPECTED_FIELDS.items():
        assert {f.name for f in dataclasses.fields(proposal)} == expected, proposal.__name__
    for proposal, (entity, carried) in SECTION_4_COUNTERPART.items():
        names = {f.name for f in dataclasses.fields(proposal)}
        assert carried <= set(SECTION_4[entity]), proposal.__name__
        for name in names - carried:
            source_entity, source_field = FROM_OTHER_ENTITIES[name]
            assert source_field in SECTION_4[source_entity]
    assert {*PROPOSALS, ConcreteExample} == REACHABLE
    for kind in REACHABLE:
        for f in dataclasses.fields(kind):
            words = _words(f.name)
            assert not words & SENSITIVE_WORDS, f"{kind.__name__}.{f.name} (RN-209)"
            assert not words & LENGTH_WORDS, f"{kind.__name__}.{f.name} (RN-210)"


def test_rn502_proposals_without_decision_field() -> None:
    for kind in REACHABLE - {ConcreteExample}:
        for f in dataclasses.fields(kind):
            assert f.name not in DECISION_FIELDS, f"{kind.__name__}.{f.name} is a decision"
            assert not _words(f.name) & {"gap", "priority", "order", "hours", "accepted"}


# ---------------------------------------------------------------- shape of the proposals


def _experience(**values: object) -> ProposedExperience:
    base: dict[str, object] = {
        "role": SYNTHETIC_ROLE,
        "organization": SYNTHETIC_ORGANIZATION,
        "start": date(2021, 3, 1),
        "end": None,
        "excerpt": SYNTHETIC_EXCERPT,
    }
    return ProposedExperience(**{**base, **values})  # type: ignore[arg-type]


def _competency(**values: object) -> ProposedObservedCompetency:
    base: dict[str, object] = {
        "label": SYNTHETIC_LABEL,
        "proposed_level": 3,
        "excerpts": (SYNTHETIC_EXCERPT,),
        "indicator_id": "GEN_3",
    }
    return ProposedObservedCompetency(**{**base, **values})  # type: ignore[arg-type]


def _role(**values: object) -> ProposedCurrentRole:
    base: dict[str, object] = {
        "matrix_id": None,
        "rung_id": None,
        "text": SYNTHETIC_ROLE,
        "area": Area.TECHNOLOGY,
    }
    return ProposedCurrentRole(**{**base, **values})  # type: ignore[arg-type]


def _assessment(**values: object) -> ProposedCompetencyAssessment:
    base: dict[str, object] = {
        "competency_id": "SYNT_COMP_A",
        "proposed_level": 2,
        "excerpts": (SYNTHETIC_EXCERPT,),
        "evidence_ids": ("ev-account-1",),
        "indicator_id": "SYNT_COMP_A_2",
    }
    return ProposedCompetencyAssessment(**{**base, **values})  # type: ignore[arg-type]


def _example(**values: object) -> ExampleProposal:
    concrete = ConcreteExample(
        situation="O Sistema Fictício Alfa perdia pedidos",
        action="Migrou o processamento para filas",
        result="Os pedidos deixaram de se perder",
        context=ExampleContext.WORK,
    )
    base: dict[str, object] = {
        "excerpt": SYNTHETIC_EXCERPT,
        "example": concrete,
        "proposed_level": 2,
        "indicator_id": "GEN_2",
    }
    return ExampleProposal(**{**base, **values})  # type: ignore[arg-type]


def _extraction() -> ExtractionProposal:
    return ExtractionProposal(
        experiences=[_experience()],
        observed_competencies=[_competency()],
        current_role=_role(),
    )


def test_rn306_extraction_proposal_keeps_items_as_tuples() -> None:
    proposal = _extraction()
    assert isinstance(proposal.experiences, tuple)
    assert isinstance(proposal.observed_competencies, tuple)
    assert proposal.observed_competencies[0].excerpts == (SYNTHETIC_EXCERPT,)
    assert ExtractionProposal(experiences=(), observed_competencies=(), current_role=None)
    assert _role(area="NURSING").area is Area.NURSING


def test_rn306_proposals_accept_what_the_domain_will_discard() -> None:
    """An excerpt that is not in the source, a missing indicator or an empty excerpt list are
    not shape errors: the code discards them by RN-302 to RN-304 and counts the discard."""
    assert _competency(excerpts=(), indicator_id=None).excerpts == ()
    assert _competency(indicator_id="NOT_AN_INDICATOR").indicator_id == "NOT_AN_INDICATOR"
    assert _experience(excerpt="").excerpt == ""
    assert _example(example=None).example is None


@pytest.mark.parametrize("build", [_competency, _assessment, _example])
def test_rn304_proposed_level_is_an_integer_of_the_scale(
    build: typing.Callable[..., object],
) -> None:
    for level in (-1, 5, True, "2", 2.0):
        with pytest.raises(ValueError, match="proposed_level"):
            build(proposed_level=level)


def test_section4_proposals_refuse_wrong_types() -> None:
    for build, changes in (
        (_experience, {"start": "2021-03"}),
        (_experience, {"role": None}),
        (_competency, {"excerpts": SYNTHETIC_EXCERPT}),
        (_competency, {"excerpts": (1,)}),
        (_competency, {"indicator_id": 1}),
        (_assessment, {"evidence_ids": ("",)}),
        (_assessment, {"competency_id": " "}),
        (_role, {"text": None}),
        (_example, {"example": "situação"}),
    ):
        with pytest.raises(ValueError, match=next(iter(changes))):
            build(**changes)  # type: ignore[operator]
    wrong: tuple[object, ...] = (_competency(),)
    with pytest.raises(ValueError, match="experiences"):
        ExtractionProposal(experiences=wrong, observed_competencies=(), current_role=None)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="assessments"):
        AssessmentProposal(assessments=(_competency(),))  # type: ignore[arg-type]


def test_rn501_assessment_proposal_carries_resume_excerpts_or_account_evidence() -> None:
    proposal = AssessmentProposal(assessments=[_assessment(), _assessment(competency_id="B")])
    assert isinstance(proposal.assessments, tuple)
    only_account = _assessment(excerpts=())
    assert only_account.evidence_ids == ("ev-account-1",)


# ---------------------------------------------------------------- LLMResult (RN-908)


def test_rn908_success_carries_value_prompt_version_and_model() -> None:
    proposal = _extraction()
    result = LLMResult.success(proposal, prompt_version="profile_extraction@v1", model="model-x")
    assert result.ok
    assert result.value is proposal
    assert result.failure is None
    assert (result.prompt_version, result.model) == ("profile_extraction@v1", "model-x")


@pytest.mark.parametrize("failure", list(LLMFailure))
def test_rn908_failure_carries_no_value_but_prompt_version_and_model(failure: LLMFailure) -> None:
    result: LLMResult[ExtractionProposal] = LLMResult.failed(
        failure, prompt_version="profile_extraction@v1", model="model-x"
    )
    assert not result.ok
    assert result.value is None
    assert result.failure is failure


def test_section4_llm_failure_values() -> None:
    assert [failure.value for failure in LLMFailure] == ["SCHEMA_INVALID", "PROVIDER_ERROR"]
    assert all(failure.name == failure.value for failure in LLMFailure)


def test_rn908_result_is_either_value_or_failure_always_with_version_and_model() -> None:
    proposal = _extraction()
    with pytest.raises(ValueError, match="value or a failure"):
        LLMResult(
            value=proposal, failure=LLMFailure.PROVIDER_ERROR, prompt_version="p@v1", model="m"
        )
    with pytest.raises(ValueError, match="value or a failure"):
        LLMResult(value=None, failure=None, prompt_version="p@v1", model="m")
    with pytest.raises(ValueError, match="failure"):
        LLMResult(value=None, failure="TIMEOUT", prompt_version="p@v1", model="m")  # type: ignore[arg-type]
    for changes in ({"prompt_version": ""}, {"model": " "}, {"model": None}):
        values: dict[str, object] = {"prompt_version": "p@v1", "model": "m", **changes}
        with pytest.raises(ValueError, match=r"prompt_version|model"):
            LLMResult.success(proposal, **values)  # type: ignore[arg-type]


# ---------------------------------------------------------------- RN-804


def test_rn804_proposals_and_result_repr_do_not_show_text() -> None:
    shown = [
        repr(_extraction()),
        str(_extraction()),
        repr(AssessmentProposal(assessments=(_assessment(),))),
        repr(_example()),
        repr(LLMResult.success(_extraction(), prompt_version="p@v1", model="m")),
    ]
    texts = (SYNTHETIC_EXCERPT, SYNTHETIC_ROLE, SYNTHETIC_ORGANIZATION, SYNTHETIC_LABEL, "Fictício")
    for text in shown:
        for value in texts:
            assert value not in text
        assert "2021" not in text
    assert "p@v1" in shown[-1]


def test_rn804_result_repr_shows_the_failure_type() -> None:
    result: LLMResult[ExampleProposal] = LLMResult.failed(
        LLMFailure.SCHEMA_INVALID, prompt_version="p@v1", model="m"
    )
    assert "SCHEMA_INVALID" in repr(result)


# ---------------------------------------------------------------- the port is a Protocol


def test_rn501_port_is_a_protocol_with_the_stage_5_methods() -> None:
    assert getattr(LLM, "_is_protocol", False)
    assert all(callable(getattr(LLM, method)) for method in METHODS)
    assert isinstance(LLMResult.success, types.MethodType)
