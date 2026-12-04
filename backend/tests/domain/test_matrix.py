"""Matrix content rules (RN-403, RN-404; task 02.1).

Two layers, as the stage 2 plan says:
- what the `Matrix` entity already refuses when built (IDs, pt and en texts, URLs, version);
- what `validate_matrix` checks and returns as a list of errors, all at once.

Matrices and ESCO and CBO codes are fictitious (golden rule 4).
"""

import dataclasses
from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.matrix import MatrixError, MatrixErrorCode, validate_matrix
from gradus.domain.models import (
    BilingualText,
    Curation,
    ExternalReference,
    FormalRequirement,
    Indicator,
    Matrix,
    MatrixSource,
    ReferenceSystem,
    RequirementType,
    Rung,
)
from tests.domain import factories

PARAMETERS = Parameters()
E = MatrixErrorCode


def _validate(matrix: Matrix) -> tuple[MatrixError, ...]:
    return validate_matrix(
        matrix,
        min_competencies=PARAMETERS.min_matrix_competencies,
        max_competencies=PARAMETERS.max_matrix_competencies,
        reference_exists=factories.fictitious_reference_exists,
        esco_skill_exists=factories.fictitious_esco_skill_exists,
    )


def _error(code: MatrixErrorCode, *path: str) -> MatrixError:
    return MatrixError(code=code, path=path)


def _draft(matrix: Matrix) -> Matrix:
    return dataclasses.replace(matrix, source=MatrixSource.DRAFT)


# ---------------------------------------------------------------- complete matrix


def test_rn403_complete_curated_matrix_has_no_errors() -> None:
    assert _validate(factories.complete_curated_matrix()) == ()


# ---------------------------------------------------------------- curated only


@pytest.mark.parametrize(("count", "valid"), [(7, False), (8, True), (15, True), (16, False)])
def test_rn403_number_of_competencies_outside_min_max_is_an_error(count: int, valid: bool) -> None:
    matrix = factories.complete_curated_matrix(count)
    expected = () if valid else (_error(E.COMPETENCY_COUNT, "competencies"),)
    assert _validate(matrix) == expected


@pytest.mark.parametrize(("count", "valid"), [(9, False), (10, True), (12, True), (13, False)])
def test_rn403_number_of_competencies_follows_the_parameters_received(
    count: int, valid: bool
) -> None:
    """The limits come from section 13 (`config.py`), never hard-coded in the domain."""
    errors = validate_matrix(
        factories.complete_curated_matrix(count),
        min_competencies=10,
        max_competencies=12,
        reference_exists=factories.fictitious_reference_exists,
        esco_skill_exists=factories.fictitious_esco_skill_exists,
    )
    assert errors == (() if valid else (_error(E.COMPETENCY_COUNT, "competencies"),))


def test_rn403_number_of_competencies_only_applies_to_curated() -> None:
    """The stage 2 plan: whether MIN and MAX apply to drafts is decided by stage 11."""
    assert _validate(_draft(factories.complete_curated_matrix(3))) == ()


def test_rn403_curated_without_author_date_or_sources_in_curation_is_an_error() -> None:
    matrix = factories.complete_curated_matrix()
    assert _validate(dataclasses.replace(matrix, curation=None)) == (
        _error(E.MISSING_CURATION, "curation"),
    )
    without_sources = Curation(
        author="Fictitious curation", reviewed_on=date(2026, 1, 1), sources=()
    )
    assert _validate(dataclasses.replace(matrix, curation=without_sources)) == (
        _error(E.CURATION_WITHOUT_SOURCES, "curation", "sources"),
    )
    with pytest.raises(ValueError, match="author"):
        Curation(author=" ", reviewed_on=date(2026, 1, 1), sources=(factories.FICTITIOUS_URL,))
    with pytest.raises(ValueError, match="date"):
        Curation(
            author="Fictitious curation",
            reviewed_on=None,  # type: ignore[arg-type]
            sources=(factories.FICTITIOUS_URL,),
        )


def test_rn403_draft_without_curation_is_not_an_error_at_this_stage() -> None:
    draft = _draft(factories.complete_curated_matrix())
    assert _validate(dataclasses.replace(draft, curation=None)) == ()


ESCO = ExternalReference(system=ReferenceSystem.ESCO, code_or_url=factories.FICTITIOUS_ESCO)
CBO = ExternalReference(system=ReferenceSystem.CBO, code_or_url=factories.FICTITIOUS_CBO)
QBQ = ExternalReference(system=ReferenceSystem.QBQ, code_or_url="qbq-fictitious:1")


@pytest.mark.parametrize(
    ("references", "missing"),
    [
        ((CBO,), (E.MISSING_ESCO_REFERENCE,)),
        ((ESCO,), (E.MISSING_CBO_REFERENCE,)),
        ((), (E.MISSING_ESCO_REFERENCE, E.MISSING_CBO_REFERENCE)),
        ((QBQ,), (E.MISSING_ESCO_REFERENCE, E.MISSING_CBO_REFERENCE)),
    ],
    ids=["cbo-only", "esco-only", "none", "qbq-only"],
)
def test_rn403_curated_without_esco_or_cbo_reference_is_an_error(
    references: tuple[ExternalReference, ...], missing: tuple[MatrixErrorCode, ...]
) -> None:
    matrix = dataclasses.replace(factories.complete_curated_matrix(), references=references)
    assert _validate(matrix) == tuple(_error(code, "references") for code in missing)
    assert _validate(_draft(matrix)) == ()


def test_rn403_curated_without_a_rung_is_an_error() -> None:
    """Q-02-6 (#3), option (A): every curated role has at least one rung (RN-102, RN-401)."""
    matrix = dataclasses.replace(factories.complete_curated_matrix(), rungs=())
    assert _validate(matrix) == (_error(E.MISSING_RUNG, "rungs"),)
    assert _validate(_draft(matrix)) == ()


def test_rn403_curated_with_a_single_rung_is_valid() -> None:
    matrix = factories.complete_curated_matrix()
    assert _validate(dataclasses.replace(matrix, rungs=matrix.rungs[:1])) == ()


def test_rn403_curated_without_a_proof_type_is_an_error() -> None:
    matrix = dataclasses.replace(factories.complete_curated_matrix(), proof_types=())
    assert _validate(matrix) == (_error(E.MISSING_PROOF_TYPE, "proof_types"),)
    assert _validate(_draft(matrix)) == ()


def test_rn403_curated_may_have_an_empty_list_of_formal_requirements() -> None:
    """RN-403: "formal requirements, each with an official_source (the list may be empty)"."""
    matrix = dataclasses.replace(factories.complete_curated_matrix(), formal_requirements=())
    assert _validate(matrix) == ()


# ---------------------------------------------------------------- common to curated and draft


@pytest.mark.parametrize("source", [MatrixSource.CURATED, MatrixSource.DRAFT])
def test_rn403_competency_without_an_indicator_at_some_level_from_1_to_4_is_an_error(
    source: MatrixSource,
) -> None:
    matrix = factories.complete_curated_matrix()
    without_3 = dataclasses.replace(
        factories.competency("B", levels=(1, 2, 4)), esco_reference=None
    )
    indicator = Indicator(id="IND-FIC-D-1", text=factories.text("d1"))
    empty_level_2 = dataclasses.replace(
        matrix.competencies[3],
        indicators={**matrix.competencies[3].indicators, 2: ()} | {1: (indicator,)},
    )
    competencies = list(matrix.competencies)
    competencies[1], competencies[3] = without_3, empty_level_2
    matrix = dataclasses.replace(matrix, competencies=tuple(competencies), source=source)
    assert _validate(matrix) == (
        _error(E.MISSING_INDICATOR, "competencies", "COMP-FIC-B", "indicators", "3"),
        _error(E.MISSING_INDICATOR, "competencies", "COMP-FIC-D", "indicators", "2"),
    )


@pytest.mark.parametrize("source", [MatrixSource.CURATED, MatrixSource.DRAFT])
def test_rn403_rung_without_the_expected_level_of_some_competency_is_an_error(
    source: MatrixSource,
) -> None:
    matrix = factories.complete_curated_matrix()
    remove = {"RUNG-FIC-1": ("COMP-FIC-C", "COMP-FIC-F"), "RUNG-FIC-2": ("COMP-FIC-A",)}
    rungs = tuple(
        dataclasses.replace(
            rung,
            expected_level={
                c: n for c, n in rung.expected_level.items() if c not in remove[rung.id]
            },
        )
        for rung in matrix.rungs
    )
    matrix = dataclasses.replace(matrix, rungs=rungs, source=source)
    assert _validate(matrix) == (
        _error(E.MISSING_EXPECTED_LEVEL, "rungs", "RUNG-FIC-1", "expected_level", "COMP-FIC-C"),
        _error(E.MISSING_EXPECTED_LEVEL, "rungs", "RUNG-FIC-1", "expected_level", "COMP-FIC-F"),
        _error(E.MISSING_EXPECTED_LEVEL, "rungs", "RUNG-FIC-2", "expected_level", "COMP-FIC-A"),
    )


def test_rn403_rung_with_an_unknown_competency_is_an_error() -> None:
    """The entity refuses when built (01.4); the 02.2 schema returns the readable error first."""
    matrix = factories.complete_curated_matrix()
    orphan = Rung(
        id="RUNG-FIC-9",
        name=factories.text("Fictitious rung 9"),
        order=9,
        expected_level={"COMP-NONEXISTENT": 2},
    )
    with pytest.raises(ValueError, match="COMP-NONEXISTENT"):
        dataclasses.replace(matrix, rungs=(*matrix.rungs, orphan))


def test_rn403_source_that_is_not_an_http_url_is_an_error() -> None:
    """The entity refuses when built: `Curation.sources` and `FormalRequirement.official_source`."""
    for source in ("ftp://example.invalid/x", "example.invalid/x", "https://a b.invalid"):
        with pytest.raises(ValueError, match="URL"):
            Curation(author="Fictitious curation", reviewed_on=date(2026, 1, 1), sources=(source,))


def test_rn408_formal_requirement_without_an_official_source_is_an_error() -> None:
    for source in ("", "  ", "Conselho fictício"):
        with pytest.raises(ValueError, match="official_source"):
            FormalRequirement(
                id="REQ-FIC-X",
                kind=RequirementType.PROFESSIONAL_REGISTRATION,
                description=factories.text("Fictitious requirement"),
                official_source=source,
            )


@pytest.mark.parametrize(("pt", "en"), [("", "x"), ("x", ""), ("x", "  "), (None, "x")])
def test_rn105_text_without_pt_or_en_is_an_error(pt: object, en: object) -> None:
    with pytest.raises(ValueError, match="text"):
        BilingualText(pt=pt, en=en)  # type: ignore[arg-type]


def test_rn105_name_description_or_indicator_without_pt_or_en_is_an_error() -> None:
    """Name, description and indicator are `BilingualText`, which requires both languages."""
    competency = factories.competency("A")
    for name in ("name", "description"):
        with pytest.raises(ValueError, match=name):
            dataclasses.replace(competency, **{name: "só em português"})
    with pytest.raises(ValueError, match="text"):
        Indicator(id="IND-FIC-X", text="só em português")  # type: ignore[arg-type]


@pytest.mark.parametrize("version", ["", "  ", None])
def test_rn410_matrix_without_a_version_is_an_error(version: object) -> None:
    with pytest.raises(ValueError, match="version"):
        dataclasses.replace(factories.complete_curated_matrix(), version=version)


# ---------------------------------------------------------------- codes in the local copies


@pytest.mark.parametrize("source", [MatrixSource.CURATED, MatrixSource.DRAFT])
def test_rn404_esco_or_cbo_code_missing_from_the_local_copy_is_an_error(
    source: MatrixSource,
) -> None:
    nonexistent = (
        ExternalReference(system=ReferenceSystem.ESCO, code_or_url="esco-fictitious:missing"),
        ExternalReference(system=ReferenceSystem.CBO, code_or_url="cbo-fictitious:missing"),
    )
    matrix = dataclasses.replace(
        factories.complete_curated_matrix(), references=(ESCO, CBO, *nonexistent), source=source
    )
    assert _validate(matrix) == (
        _error(E.NONEXISTENT_CODE, "references", "2"),
        _error(E.NONEXISTENT_CODE, "references", "3"),
    )


def test_rn404_only_esco_and_cbo_are_checked_in_the_local_copy() -> None:
    """QBQ and published ladders have no local copy: RN-404 only talks about ESCO and CBO."""
    lookups: list[tuple[ReferenceSystem, str]] = []

    def spy(system: ReferenceSystem, code: str) -> bool:
        lookups.append((system, code))
        return factories.fictitious_reference_exists(system, code)

    ladder = ExternalReference(
        system=ReferenceSystem.PUBLISHED_LADDER, code_or_url=factories.FICTITIOUS_URL
    )
    matrix = dataclasses.replace(
        factories.complete_curated_matrix(), references=(ESCO, QBQ, CBO, ladder)
    )
    errors = validate_matrix(
        matrix,
        min_competencies=8,
        max_competencies=15,
        reference_exists=spy,
        esco_skill_exists=factories.fictitious_esco_skill_exists,
    )
    assert errors == ()
    assert {system for system, _ in lookups} == {ReferenceSystem.ESCO, ReferenceSystem.CBO}
    assert (ReferenceSystem.CBO, factories.FICTITIOUS_CBO) in lookups


@pytest.mark.parametrize("source", [MatrixSource.CURATED, MatrixSource.DRAFT])
def test_rn404_competency_esco_reference_missing_from_the_local_copy_is_an_error(
    source: MatrixSource,
) -> None:
    matrix = factories.complete_curated_matrix()
    competencies = list(matrix.competencies)
    competencies[2] = dataclasses.replace(competencies[2], esco_reference="esco-fictitious:missing")
    competencies[5] = dataclasses.replace(competencies[5], esco_reference=None)
    matrix = dataclasses.replace(matrix, competencies=tuple(competencies), source=source)
    assert _validate(matrix) == (
        _error(E.NONEXISTENT_CODE, "competencies", "COMP-FIC-C", "esco_reference"),
    )


def test_rn404_esco_occupation_and_skill_are_not_interchangeable() -> None:
    """ADR 0003: the matrix cites occupations; the competency cites a skill. A URI that exists in
    the copy, but of the other kind, is a nonexistent code for that field."""
    matrix = factories.complete_curated_matrix()
    skill_as_occupation = ExternalReference(
        system=ReferenceSystem.ESCO, code_or_url="esco-fictitious:skill-A"
    )
    competencies = list(matrix.competencies)
    competencies[1] = dataclasses.replace(competencies[1], esco_reference=factories.FICTITIOUS_ESCO)
    matrix = dataclasses.replace(
        matrix,
        competencies=tuple(competencies),
        references=(ESCO, CBO, skill_as_occupation),
    )
    assert _validate(matrix) == (
        _error(E.NONEXISTENT_CODE, "competencies", "COMP-FIC-B", "esco_reference"),
        _error(E.NONEXISTENT_CODE, "references", "2"),
    )


def test_rn404_every_error_is_listed_at_once() -> None:
    matrix = factories.complete_curated_matrix(7)
    without_4 = dataclasses.replace(
        factories.competency("A", levels=(1, 2, 3)), esco_reference="esco-fictitious:missing"
    )
    matrix = dataclasses.replace(
        matrix,
        competencies=(without_4, *matrix.competencies[1:]),
        rungs=(),
        references=(CBO,),
        proof_types=(),
        curation=None,
    )
    assert _validate(matrix) == (
        _error(E.MISSING_INDICATOR, "competencies", "COMP-FIC-A", "indicators", "4"),
        _error(E.NONEXISTENT_CODE, "competencies", "COMP-FIC-A", "esco_reference"),
        _error(E.COMPETENCY_COUNT, "competencies"),
        _error(E.MISSING_RUNG, "rungs"),
        _error(E.MISSING_CURATION, "curation"),
        _error(E.MISSING_ESCO_REFERENCE, "references"),
        _error(E.MISSING_PROOF_TYPE, "proof_types"),
    )


def test_rn404_errors_follow_the_matrix_order_not_the_alphabetical_one() -> None:
    """Competencies and rungs in the order they are in the matrix; within each competency,
    indicators before the ESCO code; within each rung, competencies in the matrix order."""
    matrix = factories.complete_curated_matrix()
    by_letter = {c.id[-1]: c for c in matrix.competencies}
    code_only = dataclasses.replace(by_letter["C"], esco_reference="esco-fictitious:missing")
    without_indicator_and_code = dataclasses.replace(
        factories.competency("A", levels=(2, 3, 4)), esco_reference="esco-fictitious:missing"
    )
    competencies = (code_only, by_letter["B"], without_indicator_and_code, *matrix.competencies[3:])
    rungs = tuple(
        dataclasses.replace(
            rung,
            expected_level={
                c: n
                for c, n in rung.expected_level.items()
                if c not in ("COMP-FIC-A", "COMP-FIC-C")
            },
        )
        for rung in reversed(matrix.rungs)
    )
    matrix = dataclasses.replace(matrix, competencies=competencies, rungs=rungs)
    assert _validate(matrix) == (
        _error(E.NONEXISTENT_CODE, "competencies", "COMP-FIC-C", "esco_reference"),
        _error(E.MISSING_INDICATOR, "competencies", "COMP-FIC-A", "indicators", "1"),
        _error(E.NONEXISTENT_CODE, "competencies", "COMP-FIC-A", "esco_reference"),
        _error(E.MISSING_EXPECTED_LEVEL, "rungs", "RUNG-FIC-2", "expected_level", "COMP-FIC-C"),
        _error(E.MISSING_EXPECTED_LEVEL, "rungs", "RUNG-FIC-2", "expected_level", "COMP-FIC-A"),
        _error(E.MISSING_EXPECTED_LEVEL, "rungs", "RUNG-FIC-1", "expected_level", "COMP-FIC-C"),
        _error(E.MISSING_EXPECTED_LEVEL, "rungs", "RUNG-FIC-1", "expected_level", "COMP-FIC-A"),
    )


# ---------------------------------------------------------------- shape of the result


def test_rn404_error_has_code_and_path_without_free_text() -> None:
    assert [f.name for f in dataclasses.fields(MatrixError)] == ["code", "path"]
    error = _error(E.MISSING_PROOF_TYPE, "proof_types")
    assert error.code is E.MISSING_PROOF_TYPE
    for path in ((), ("",), ("proof_types", ""), ("proof_types", 1)):
        with pytest.raises(ValueError, match="path"):
            MatrixError(code=E.MISSING_PROOF_TYPE, path=path)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="path"):
        MatrixError(code=E.MISSING_PROOF_TYPE, path="proof_types")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="OTHER"):
        MatrixError(code="OTHER", path=("x",))  # type: ignore[arg-type]
    assert MatrixError(code="MISSING_PROOF_TYPE", path=["proof_types"]) == error  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("minimum", "maximum"), [(0, 15), (16, 15), (True, 15), (8, 15.0), ("8", 15)]
)
def test_section13_validate_matrix_refuses_invalid_limits(minimum: object, maximum: object) -> None:
    with pytest.raises(ValueError, match="competencies"):
        validate_matrix(
            factories.complete_curated_matrix(),
            min_competencies=minimum,  # type: ignore[arg-type]
            max_competencies=maximum,  # type: ignore[arg-type]
            reference_exists=factories.fictitious_reference_exists,
            esco_skill_exists=factories.fictitious_esco_skill_exists,
        )


def test_rn404_validate_matrix_refuses_what_is_not_a_matrix_or_a_checker() -> None:
    with pytest.raises(ValueError, match="Matrix"):
        validate_matrix(
            "FICTITIOUS_MATRIX",  # type: ignore[arg-type]
            min_competencies=8,
            max_competencies=15,
            reference_exists=factories.fictitious_reference_exists,
            esco_skill_exists=factories.fictitious_esco_skill_exists,
        )
    with pytest.raises(ValueError, match="reference_exists"):
        validate_matrix(
            factories.complete_curated_matrix(),
            min_competencies=8,
            max_competencies=15,
            reference_exists=None,  # type: ignore[arg-type]
            esco_skill_exists=factories.fictitious_esco_skill_exists,
        )
    with pytest.raises(ValueError, match="esco_skill_exists"):
        validate_matrix(
            factories.complete_curated_matrix(),
            min_competencies=8,
            max_competencies=15,
            reference_exists=factories.fictitious_reference_exists,
            esco_skill_exists="yes",  # type: ignore[arg-type]
        )


@given(
    missing=st.sets(
        st.tuples(st.sampled_from("ABCDEFGH"), st.integers(min_value=1, max_value=4)), max_size=10
    )
)
def test_rn403_property_each_level_without_an_indicator_becomes_exactly_one_error(
    missing: set[tuple[str, int]],
) -> None:
    matrix = factories.complete_curated_matrix()
    competencies = tuple(
        dataclasses.replace(
            competency,
            indicators={
                level: indicators
                for level, indicators in competency.indicators.items()
                if (competency.id[-1], level) not in missing
            },
        )
        for competency in matrix.competencies
    )
    errors = _validate(dataclasses.replace(matrix, competencies=competencies))
    expected = tuple(
        _error(E.MISSING_INDICATOR, "competencies", f"COMP-FIC-{letter}", "indicators", str(level))
        for letter, level in sorted(missing)
    )
    assert errors == expected
    assert _validate(dataclasses.replace(matrix, competencies=competencies)) == errors
