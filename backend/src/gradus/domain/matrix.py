"""Matrix content rules (RN-403 and RN-404), checked after the schema.

The `Matrix` entity (section 4) already refuses, when built, whatever is shape: repeated IDs,
texts without pt or en, invalid URLs, empty version, a rung with an unknown competency. What
stays here is content and has to be listed all at once, so whoever curates the matrix fixes
everything in one pass: indicators at all four levels, complete rungs, curation, references and
ESCO and CBO codes that exist in the local copies.

Draft-only rules (ESCO reference per competency, draft label and an empty list of formal
requirements) are left for stage 11; until then, a draft only goes through the common rules.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from gradus.domain.models import MAX_LEVEL, Matrix, MatrixSource, ReferenceSystem

ReferenceExists = Callable[[ReferenceSystem, str], bool]
"""Tells whether the ESCO (URI) or CBO (6 digits) occupation exists in the local copy; it is what
`Matrix.references` cites (ADR 0003). Comes from the caller (`References` port), so the domain
does not read files."""

EscoSkillExists = Callable[[str], bool]
"""Tells whether the ESCO skill (URI) exists in the local copy; it is what a competency's
`esco_reference` cites (ADR 0003). An occupation in place of a skill, or the reverse, is not
accepted."""

SYSTEMS_WITH_LOCAL_COPY: Final = (ReferenceSystem.ESCO, ReferenceSystem.CBO)
"""RN-404: only ESCO and CBO have a local copy; QBQ and published ladders are not checked."""

_LEVELS_WITH_INDICATOR: Final = range(1, MAX_LEVEL + 1)


class MatrixErrorCode(StrEnum):
    """What is wrong with the matrix content. The text for the curator lives outside the domain."""

    MISSING_INDICATOR = "MISSING_INDICATOR"
    MISSING_EXPECTED_LEVEL = "MISSING_EXPECTED_LEVEL"
    NONEXISTENT_CODE = "NONEXISTENT_CODE"
    COMPETENCY_COUNT = "COMPETENCY_COUNT"
    MISSING_RUNG = "MISSING_RUNG"
    MISSING_CURATION = "MISSING_CURATION"
    CURATION_WITHOUT_SOURCES = "CURATION_WITHOUT_SOURCES"
    MISSING_ESCO_REFERENCE = "MISSING_ESCO_REFERENCE"
    MISSING_CBO_REFERENCE = "MISSING_CBO_REFERENCE"
    MISSING_PROOF_TYPE = "MISSING_PROOF_TYPE"


@dataclass(frozen=True, kw_only=True)
class MatrixError:
    """A content error: the code and the field path, without free text.

    The path uses section 4 field names (as named in code) and the matrix's own IDs, for example
    `("competencies", "COMP-X", "indicators", "3")`.
    """

    code: MatrixErrorCode
    path: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "code", MatrixErrorCode(self.code))
        if isinstance(self.path, str) or not isinstance(self.path, Iterable):
            raise ValueError("path must be a sequence of parts")
        path = tuple(self.path)
        if not path or not all(isinstance(part, str) and part for part in path):
            raise ValueError("path must have at least one part, all non-empty text")
        object.__setattr__(self, "path", path)


def _require_limits(min_competencies: object, max_competencies: object) -> None:
    for name, value in (
        ("min_competencies", min_competencies),
        ("max_competencies", max_competencies),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be an integer greater than or equal to 1: {value!r}")
    if min_competencies > max_competencies:  # type: ignore[operator]
        raise ValueError(
            f"min_competencies ({min_competencies}) greater than max_competencies "
            f"({max_competencies})"
        )


def _common_rules(
    matrix: Matrix,
    reference_exists: ReferenceExists,
    esco_skill_exists: EscoSkillExists,
) -> list[MatrixError]:
    errors: list[MatrixError] = []
    for competency in matrix.competencies:
        path = ("competencies", competency.id)
        for level in _LEVELS_WITH_INDICATOR:
            if not competency.indicators.get(level):
                errors.append(
                    MatrixError(
                        code=MatrixErrorCode.MISSING_INDICATOR,
                        path=(*path, "indicators", str(level)),
                    )
                )
        if competency.esco_reference is not None and not esco_skill_exists(
            competency.esco_reference
        ):
            errors.append(
                MatrixError(
                    code=MatrixErrorCode.NONEXISTENT_CODE,
                    path=(*path, "esco_reference"),
                )
            )
    for rung in matrix.rungs:
        for competency in matrix.competencies:
            if competency.id not in rung.expected_level:
                errors.append(
                    MatrixError(
                        code=MatrixErrorCode.MISSING_EXPECTED_LEVEL,
                        path=("rungs", rung.id, "expected_level", competency.id),
                    )
                )
    for position, reference in enumerate(matrix.references):
        if reference.system in SYSTEMS_WITH_LOCAL_COPY and not reference_exists(
            reference.system, reference.code_or_url
        ):
            errors.append(
                MatrixError(
                    code=MatrixErrorCode.NONEXISTENT_CODE,
                    path=("references", str(position)),
                )
            )
    return errors


def _curated_rules(
    matrix: Matrix, *, min_competencies: int, max_competencies: int
) -> list[MatrixError]:
    errors: list[MatrixError] = []

    def error(code: MatrixErrorCode, *path: str) -> None:
        errors.append(MatrixError(code=code, path=path))

    if not min_competencies <= len(matrix.competencies) <= max_competencies:
        error(MatrixErrorCode.COMPETENCY_COUNT, "competencies")
    if not matrix.rungs:
        error(MatrixErrorCode.MISSING_RUNG, "rungs")
    if matrix.curation is None:
        error(MatrixErrorCode.MISSING_CURATION, "curation")
    elif not matrix.curation.sources:
        error(MatrixErrorCode.CURATION_WITHOUT_SOURCES, "curation", "sources")
    systems = {reference.system for reference in matrix.references}
    if ReferenceSystem.ESCO not in systems:
        error(MatrixErrorCode.MISSING_ESCO_REFERENCE, "references")
    if ReferenceSystem.CBO not in systems:
        error(MatrixErrorCode.MISSING_CBO_REFERENCE, "references")
    if not matrix.proof_types:
        error(MatrixErrorCode.MISSING_PROOF_TYPE, "proof_types")
    return errors


def validate_matrix(
    matrix: Matrix,
    *,
    min_competencies: int,
    max_competencies: int,
    reference_exists: ReferenceExists,
    esco_skill_exists: EscoSkillExists,
) -> tuple[MatrixError, ...]:
    """RN-403 and RN-404: all of the matrix's content errors, at once and in a fixed order.

    Common to curated and draft: an indicator at every level from 1 to 4, the expected level of
    every competency in every rung and ESCO and CBO codes that exist in the local copy: the
    matrix's references as occupations and each competency's `esco_reference` as an ESCO skill.

    Curated only: from `min_competencies` to `max_competencies` competencies, at least one rung
    (Q-02-6, #3), a curation block with sources, at least one ESCO and one CBO reference and at
    least one proof type. The list of formal requirements may be empty.

    Order: competencies in matrix order, then rungs, then references, then the curated rules.
    An empty list is a valid matrix.
    """
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")
    _require_limits(min_competencies, max_competencies)
    if not callable(reference_exists):
        raise ValueError("reference_exists must be a function (system, code) -> bool")
    if not callable(esco_skill_exists):
        raise ValueError("esco_skill_exists must be a function (uri) -> bool")
    errors = _common_rules(matrix, reference_exists, esco_skill_exists)
    if matrix.source is MatrixSource.CURATED:
        errors += _curated_rules(
            matrix, min_competencies=min_competencies, max_competencies=max_competencies
        )
    return tuple(errors)
