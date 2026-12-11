"""YAML schema of a matrix: Pydantic models that mirror section 4 (RN-404, task 02.2).

Keys are the code names of the glossary (`competencies`, `rungs`, `expected_level`), so that
error paths match the file. Every model forbids unknown keys, and the field types are strict:
`version: 1.0` (a number) is refused, so that "1.10" never becomes 1.1; lists and mappings must
be YAML sequences and mappings (a `!!set` is refused, its order would change between runs); enum
values must be text. The version is `MAJOR.MINOR`, because it is also the file name (Q-02-3
(A): `dados/matrizes/<ID>/<version>.yaml`). What the domain entity refuses when built is caught
here first, as a schema error with a code and a path:

- field by field: blank text, URL that is not http(s), indicator level outside 1 to 4, expected
  level outside 1 to 4, rung order below 1, the reserved `GEN_n` indicator IDs and a text or
  a datetime where a date is expected;
- across fields (`cross_field_errors`, on the raw mapping, so that they come together with the
  field errors): repeated IDs, a rung that names an unknown competency, a repeated rung order
  and `added_by_person` in a curated matrix (section 4: only in DRAFT).
"""

import datetime
import re
from collections.abc import Iterator, Mapping
from typing import Annotated, Any

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    Strict,
    StrictBool,
    StrictInt,
    StrictStr,
)
from pydantic_core import PydanticCustomError

from gradus.domain.models import (
    MAX_LEVEL,
    MIN_EXPECTED_LEVEL,
    Area,
    BilingualText,
    Competency,
    Curation,
    ExternalReference,
    FormalRequirement,
    Importance,
    Indicator,
    Matrix,
    MatrixSource,
    ProofType,
    ReferenceSystem,
    RequirementType,
    Rung,
    generic_indicator_level,
)

Path = tuple[str, ...]


def _non_blank(value: str) -> str:
    if not value.strip():
        raise PydanticCustomError("blank_text", "text must not be blank")
    return value


def _http_url(value: str) -> str:
    """Same rule as the domain: absolute http(s) URL, without spaces."""
    if (
        not value.startswith(("http://", "https://"))
        or not value.split("://", 1)[1]
        or any(character.isspace() for character in value)
    ):
        raise PydanticCustomError("invalid_url", "must be an http(s) URL without spaces")
    return value


def _major_minor(value: str) -> str:
    if not VERSION_FORMAT.fullmatch(value):
        raise PydanticCustomError("invalid_version_format", "version must be MAJOR.MINOR")
    return value


def _text_only(value: object) -> object:
    """Enum values come as text; bytes (`!!binary`) or numbers are refused before the enum."""
    if not isinstance(value, str):
        raise PydanticCustomError("string_type", "enum value must be text")
    return value


def _not_generic(value: str) -> str:
    if generic_indicator_level(value) is not None:
        raise PydanticCustomError("reserved_indicator_id", "GEN_n is reserved (section 2.1)")
    return value


VERSION_FORMAT = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
"""`MAJOR.MINOR` in ASCII digits, without leading zeros: one spelling per number, so that
"1.0" and "1.00" (or "١.٠") never become two versions that compare equal."""

NonBlank = Annotated[StrictStr, AfterValidator(_non_blank)]
Version = Annotated[NonBlank, AfterValidator(_major_minor)]
Url = Annotated[StrictStr, AfterValidator(_http_url)]
IndicatorId = Annotated[NonBlank, AfterValidator(_not_generic)]
Level = Annotated[StrictInt, Field(ge=MIN_EXPECTED_LEVEL, le=MAX_LEVEL)]
Order = Annotated[StrictInt, Field(ge=1)]
Date = Annotated[datetime.date, Field(strict=True)]  # strict: refuses text and datetime

ReferenceSystemValue = Annotated[ReferenceSystem, BeforeValidator(_text_only)]
ImportanceValue = Annotated[Importance, BeforeValidator(_text_only)]
RequirementTypeValue = Annotated[RequirementType, BeforeValidator(_text_only)]
MatrixSourceValue = Annotated[MatrixSource, BeforeValidator(_text_only)]
AreaValue = Annotated[Area, BeforeValidator(_text_only)]


class _Document(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class TextDocument(_Document):
    pt: NonBlank
    en: NonBlank

    def to_domain(self) -> BilingualText:
        return BilingualText(pt=self.pt, en=self.en)


class ReferenceDocument(_Document):
    system: ReferenceSystemValue
    code_or_url: NonBlank


class IndicatorDocument(_Document):
    id: IndicatorId
    text: TextDocument


class CompetencyDocument(_Document):
    id: NonBlank
    name: TextDocument
    description: TextDocument
    importance: ImportanceValue
    indicators: Annotated[dict[Level, Annotated[list[IndicatorDocument], Strict()]], Strict()]
    esco_reference: NonBlank | None = None
    added_by_person: StrictBool = False


class RungDocument(_Document):
    id: NonBlank
    name: TextDocument
    order: Order
    expected_level: Annotated[dict[NonBlank, Level], Strict()]


class FormalRequirementDocument(_Document):
    id: NonBlank
    kind: RequirementTypeValue
    description: TextDocument
    official_source: Url


class ProofTypeDocument(_Document):
    id: NonBlank
    name: TextDocument
    description: TextDocument


class CurationDocument(_Document):
    author: NonBlank
    reviewed_on: Date
    sources: Annotated[list[Url], Strict()]


class MatrixDocument(_Document):
    """Section 4 `Matrix`. Every key is required except a competency's `esco_reference` (None)
    and `added_by_person` (false); `curation` is required and may be null."""

    id: NonBlank
    version: Version
    source: MatrixSourceValue
    role: TextDocument
    area: AreaValue
    references: Annotated[list[ReferenceDocument], Strict()]
    rungs: Annotated[list[RungDocument], Strict()]
    competencies: Annotated[list[CompetencyDocument], Strict()]
    formal_requirements: Annotated[list[FormalRequirementDocument], Strict()]
    proof_types: Annotated[list[ProofTypeDocument], Strict()]
    curation: CurationDocument | None

    def to_domain(self) -> Matrix:
        """The domain entity; raises ValueError only if the schema missed what the entity
        refuses (a bug, reported by the reader as `entity_refused`)."""
        curation = self.curation
        return Matrix(
            id=self.id,
            version=self.version,
            source=self.source,
            role=self.role.to_domain(),
            area=self.area,
            references=tuple(
                ExternalReference(system=r.system, code_or_url=r.code_or_url)
                for r in self.references
            ),
            rungs=tuple(
                Rung(
                    id=r.id,
                    name=r.name.to_domain(),
                    order=r.order,
                    expected_level=dict(r.expected_level),
                )
                for r in self.rungs
            ),
            competencies=tuple(
                Competency(
                    id=c.id,
                    name=c.name.to_domain(),
                    description=c.description.to_domain(),
                    importance=c.importance,
                    indicators={
                        level: tuple(
                            Indicator(id=i.id, text=i.text.to_domain()) for i in indicators
                        )
                        for level, indicators in c.indicators.items()
                    },
                    esco_reference=c.esco_reference,
                    added_by_person=c.added_by_person,
                )
                for c in self.competencies
            ),
            formal_requirements=tuple(
                FormalRequirement(
                    id=r.id,
                    kind=r.kind,
                    description=r.description.to_domain(),
                    official_source=r.official_source,
                )
                for r in self.formal_requirements
            ),
            proof_types=tuple(
                ProofType(id=p.id, name=p.name.to_domain(), description=p.description.to_domain())
                for p in self.proof_types
            ),
            curation=None
            if curation is None
            else Curation(
                author=curation.author,
                reviewed_on=curation.reviewed_on,
                sources=tuple(curation.sources),
            ),
        )


# ---------------------------------------------------------------- checks across fields


def _items(raw: Mapping[str, Any], key: str) -> Iterator[Mapping[str, Any]]:
    """The mappings of a list in the raw document, skipping what is malformed (the field
    validation reports it)."""
    value = raw.get(key)
    if isinstance(value, list):
        for item in value:
            if isinstance(item, Mapping):
                yield item


def _id(item: Mapping[str, Any]) -> str | None:
    value = item.get("id")
    return value if isinstance(value, str) else None


def cross_field_errors(raw: Mapping[str, Any]) -> list[tuple[Path, str]]:
    """Errors that need more than one field, computed on the raw mapping so that they come in
    the same pass as the field errors. Malformed parts are skipped, never raise."""
    errors: list[tuple[Path, str]] = []
    for section in ("competencies", "rungs", "formal_requirements", "proof_types"):
        seen: set[str] = set()
        for item in _items(raw, section):
            item_id = _id(item)
            if item_id is None:
                continue
            if item_id in seen:
                errors.append(((section, item_id), "duplicate_id"))
            seen.add(item_id)

    indicator_ids: set[str] = set()
    competency_ids: set[str] = set()
    curated = raw.get("source") == MatrixSource.CURATED.value
    for competency in _items(raw, "competencies"):
        competency_id = _id(competency)
        if competency_id is None:
            continue
        competency_ids.add(competency_id)
        if curated and competency.get("added_by_person") is True:
            errors.append(
                (("competencies", competency_id, "added_by_person"), "added_by_person_in_curated")
            )
        indicators = competency.get("indicators")
        if not isinstance(indicators, Mapping):
            continue
        for level, items in indicators.items():
            if not isinstance(items, list):
                continue
            for indicator in items:
                indicator_id = _id(indicator) if isinstance(indicator, Mapping) else None
                if indicator_id is None:
                    continue
                if indicator_id in indicator_ids:
                    errors.append(
                        (
                            ("competencies", competency_id, "indicators", str(level), indicator_id),
                            "duplicate_id",
                        )
                    )
                indicator_ids.add(indicator_id)

    orders: set[int] = set()
    for rung in _items(raw, "rungs"):
        rung_id = _id(rung)
        if rung_id is None:
            continue
        expected = rung.get("expected_level")
        if isinstance(expected, Mapping):
            for competency_id in expected:
                if isinstance(competency_id, str) and competency_id not in competency_ids:
                    errors.append(
                        (("rungs", rung_id, "expected_level", competency_id), "unknown_competency")
                    )
        order = rung.get("order")
        if type(order) is int:
            if order in orders:
                errors.append((("rungs", rung_id, "order"), "repeated_order"))
            orders.add(order)
    return errors
