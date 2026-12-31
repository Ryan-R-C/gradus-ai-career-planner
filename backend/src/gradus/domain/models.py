"""Domain scales, enums and entities (docs/business-rules.md, sections 2 and 4).

Enum names and values are the English names of the specification's terms; docs/glossary.md
maps each one to the name used in the rules. Each member's value is its own name, so what goes
to JSON, the database and LLM schemas is the same text. Standard library only.
"""

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, fields
from datetime import date, datetime
from enum import StrEnum
from fractions import Fraction
from types import MappingProxyType
from typing import Final, assert_never

# ---------------------------------------------------------------- level scale (section 2.1)

MIN_LEVEL: Final = 0
"""Section 2.1: level 0, "No evidence" (no valid evidence)."""

MAX_LEVEL: Final = 4
"""Section 2.1: level 4, "Sets the direction"."""


# ---------------------------------------------------------------- specification enums


class Area(StrEnum):
    """Section 4 (`CurrentRole.area`, `Matrix.area`)."""

    TECHNOLOGY = "TECHNOLOGY"
    NURSING = "NURSING"
    OTHER = "OTHER"


class ContentLanguage(StrEnum):
    """Section 4 (`Profile.resume_language`, `Plan.language`): the language of a text, Portuguese
    or English.

    Also the language of a domain's pages in `data/allowed_domains.yaml` (RN-607, step 2).
    """

    PT = "PT"
    EN = "EN"


class Importance(StrEnum):
    """Section 4 (`Competency.importance`); sets the priority under RN-504."""

    ESSENTIAL = "ESSENTIAL"
    IMPORTANT = "IMPORTANT"
    DESIRABLE = "DESIRABLE"


class Priority(StrEnum):
    """Section 2.3 and RN-504."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class GapType(StrEnum):
    """Section 2.2 (gap types) and section 4 (`Gap.kind`)."""

    INFORMATION = "INFORMATION"
    EVIDENCE = "EVIDENCE"
    COMPETENCY = "COMPETENCY"
    PENDING = "PENDING"
    UNCLASSIFIED = "UNCLASSIFIED"


class EvidenceOrigin(StrEnum):
    """Section 2.4 and section 4 (`Evidence.origin`).

    Public proof is not a value of `Evidence.origin` (section 4): it only reinforces and does
    not support a level (section 2.4).
    """

    RESUME = "RESUME"
    CONVERSATION = "CONVERSATION"


class ExampleContext(StrEnum):
    """Section 4 (`ConcreteExample.context`); which ones support a level is in RN-305."""

    WORK = "WORK"
    INTERNSHIP = "INTERNSHIP"
    VOLUNTEERING = "VOLUNTEERING"
    PERSONAL_PROJECT = "PERSONAL_PROJECT"
    COURSE = "COURSE"
    OTHER = "OTHER"


class KnowledgeClaim(StrEnum):
    """Section 4 (`StructuredAnswer.knowledge_claim`)."""

    YES = "YES"
    NO = "NO"
    UNDETERMINED = "UNDETERMINED"


class SelfPerception(StrEnum):
    """Section 4 (`Profile.self_perception`). There is no "overestimation" value."""

    ALIGNED = "ALIGNED"
    UNDERESTIMATION = "UNDERESTIMATION"
    NO_EVIDENCE_OF_STATED_LEVEL = "NO_EVIDENCE_OF_STATED_LEVEL"


class TransitionType(StrEnum):
    """Section 4 (`Goal.transition_type`); it changes only texts and metrics, no computation."""

    LEVEL_UP = "LEVEL_UP"
    ROLE_CHANGE = "ROLE_CHANGE"
    AREA_CHANGE = "AREA_CHANGE"


class SessionStage(StrEnum):
    """Section 4 (`Session.stage`): states of the session state machine."""

    RESUME = "RESUME"
    GOAL = "GOAL"
    GAPS = "GAPS"
    PLAN = "PLAN"
    CHECKIN = "CHECKIN"
    COMPLETED = "COMPLETED"


class MatrixSource(StrEnum):
    """Glossary and section 4 (`Matrix.source`)."""

    CURATED = "CURATED"
    DRAFT = "DRAFT"


class ReferenceSystem(StrEnum):
    """Section 4 (`Matrix.references`)."""

    ESCO = "ESCO"
    CBO = "CBO"
    QBQ = "QBQ"
    PUBLISHED_LADDER = "PUBLISHED_LADDER"


class RequirementType(StrEnum):
    """Section 4 (`FormalRequirement.kind`)."""

    EDUCATION = "EDUCATION"
    PROFESSIONAL_REGISTRATION = "PROFESSIONAL_REGISTRATION"
    MANDATORY_CERTIFICATION = "MANDATORY_CERTIFICATION"


class PlanItemType(StrEnum):
    """Section 4 (`PlanItem.kind`): resume adjustment, proof to build and study."""

    RESUME_ADJUSTMENT = "RESUME_ADJUSTMENT"
    PROOF = "PROOF"
    STUDY = "STUDY"


class PlanItemStatus(StrEnum):
    """Section 4 (`PlanItem.status`)."""

    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    DISCARDED = "DISCARDED"


class PublicProofKind(StrEnum):
    """Section 4 (`PublicProof.kind`); RN-206: the kind comes from the link's domain."""

    REPOSITORY = "REPOSITORY"
    PUBLICATION = "PUBLICATION"
    ACADEMIC_CV = "ACADEMIC_CV"
    PORTFOLIO = "PORTFOLIO"
    OTHER = "OTHER"


class RequirementStatus(StrEnum):
    """Section 4 (`PlanRequirement.status`), RN-608: without an answer, NOT_PROVIDED."""

    HAVE = "HAVE"
    DO_NOT_HAVE = "DO_NOT_HAVE"
    IN_PROGRESS = "IN_PROGRESS"
    NOT_PROVIDED = "NOT_PROVIDED"


# ---------------------------------------------------------------- rules on the enums


def priority_for_importance(importance: Importance) -> Priority:
    """RN-504: priority from the competency's importance in the matrix (table in section 2.3)."""
    match importance:
        case Importance.ESSENTIAL:
            return Priority.HIGH
        case Importance.IMPORTANT:
            return Priority.MEDIUM
        case Importance.DESIRABLE:
            return Priority.LOW
        case _:
            assert_never(importance)


_LEVEL_BY_GENERIC_INDICATOR: Final[Mapping[str, int]] = MappingProxyType(
    {f"GEN_{level}": level for level in range(MIN_LEVEL + 1, MAX_LEVEL + 1)}
)


def generic_indicator_level(indicator_id: str) -> int | None:
    """RN-304 and section 2.1: in stage 1, indicator `GEN_n` is worth n, from 1 to 4.

    The comparison is exact, with no normalization of case, spaces or digits: `gen_1`, `GEN_01`,
    `GEN_0` and `GEN_5` return None, and the caller treats them as a nonexistent indicator
    (level 0, RN-304).
    """
    return _LEVEL_BY_GENERIC_INDICATOR.get(indicator_id)


LEVEL_SUPPORTING_CONTEXTS: Final = frozenset(
    {
        ExampleContext.WORK,
        ExampleContext.INTERNSHIP,
        ExampleContext.VOLUNTEERING,
        ExampleContext.PERSONAL_PROJECT,
    }
)
"""RN-305: example contexts that can support a level. COURSE and OTHER do not."""


def context_supports_level(context: ExampleContext) -> bool:
    """RN-305: only WORK, INTERNSHIP, VOLUNTEERING or PERSONAL_PROJECT examples support a level.

    This is one of the RN-305 conditions; the others (valid excerpt and complete example) are in
    `evidence.py`.
    """
    return context in LEVEL_SUPPORTING_CONTEXTS


# ---------------------------------------------------------------- local checks


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _shown(value: object, reveal: bool) -> str:
    """The value for an error message, or only its type when it may hold the person's text
    (RN-804: messages may reach logs)."""
    return repr(value) if reveal else f"<{type(value).__name__}>"


def _require_level(name: str, value: object, *, reveal: bool = True) -> None:
    if not _is_int(value) or not MIN_LEVEL <= value <= MAX_LEVEL:  # type: ignore[operator]
        raise ValueError(
            f"{name} must be an integer from {MIN_LEVEL} to {MAX_LEVEL}: {_shown(value, reveal)}"
        )


def _require_text(name: str, value: object, *, reveal: bool = True) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty text: {_shown(value, reveal)}")


def _to_enum[E: StrEnum](name: str, kind: type[E], value: object) -> E:
    """`kind(value)` with an error that names only the field and the type (RN-804).

    The enum's own error quotes the value, so it is dropped: the new error is raised outside
    the `except` block, with no `__context__` that would carry the value along.
    """
    try:
        return kind(value)  # type: ignore[arg-type]
    except ValueError:
        pass
    raise ValueError(f"{name} is not a {kind.__name__}: <{type(value).__name__}>")


def _require_bool(name: str, value: object) -> None:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be true or false: {value!r}")


def _id_tuple(name: str, values: Iterable[str], *, reveal: bool = True) -> tuple[str, ...]:
    if isinstance(values, str):  # a text would become a tuple of letters
        raise ValueError(
            f"{name} must be a collection of IDs, not a text: {_shown(values, reveal)}"
        )
    ids = tuple(values)
    for value in ids:
        _require_text(name, value, reveal=reveal)
    if len(set(ids)) != len(ids):
        raise ValueError(f"{name} has repeated IDs: {_shown(ids, reveal)}")
    return ids


def _require_support(
    name: str, level: int, evidence_ids: tuple[str, ...], indicator_id: str | None
) -> None:
    """RN-301 and RN-304: level 1 or above only with evidence and the indicator that justifies it.

    The entity only checks presence. Whether the evidence is valid (excerpt in the source,
    example from the conversation) and whether the indicator exists in the matrix is checked by
    level acceptance, in `evidence.py`, which is the only path that produces a level.
    """
    if level >= 1 and not evidence_ids:
        raise ValueError(
            f"RN-301: {name} {level} without any evidence; without evidence, level is 0"
        )
    if level >= 1 and indicator_id is None:
        raise ValueError(
            f"RN-304: {name} {level} without an indicator; a nonexistent indicator gives level 0"
        )


# ---------------------------------------------------------------- evidence entities


@dataclass(frozen=True, kw_only=True)
class ConcreteExample:
    """Section 4. Whether the example supports a level is decided by RN-305 (`evidence.py`)."""

    situation: str = field(repr=False)
    action: str = field(repr=False)
    result: str = field(repr=False)
    context: ExampleContext

    def __post_init__(self) -> None:
        for name in ("situation", "action", "result"):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be text")
        object.__setattr__(self, "context", ExampleContext(self.context))


@dataclass(frozen=True, kw_only=True)
class Evidence:
    """Section 4. Literal excerpt of a source's anonymized text (resume or message).

    The entity checks the shape: positions form a non-empty `[start, end)` interval, and resume
    evidence has no example (RN-305). Whether the excerpt really is in the source is checked by
    excerpt verification, when the evidence is created.
    """

    id: str
    origin: EvidenceOrigin
    excerpt: str = field(repr=False)
    source_id: str
    start: int
    end: int
    example: ConcreteExample | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        _require_text("source_id", self.source_id)
        if not isinstance(self.excerpt, str):
            raise ValueError("excerpt must be text")
        if not (_is_int(self.start) and _is_int(self.end) and 0 <= self.start < self.end):
            raise ValueError(
                f"start and end must form a non-empty interval: {self.start!r}, {self.end!r}"
            )
        object.__setattr__(self, "origin", EvidenceOrigin(self.origin))
        if self.example is not None and not isinstance(self.example, ConcreteExample):
            raise ValueError("example must be a ConcreteExample")
        if self.origin is EvidenceOrigin.RESUME and self.example is not None:
            raise ValueError(
                "RN-305: only conversation evidence has an example; resume evidence does not"
            )


@dataclass(frozen=True, kw_only=True)
class ObservedCompetency:
    """Section 4. Stage 1 competency, with a free label and a `GEN_n` indicator.

    `level` is the level accepted by the code (RN-304). That is why it never exceeds the level of
    the cited generic indicator; the person may lower it freely when editing the profile.
    """

    label: str = field(repr=False)
    level: int
    evidence_ids: tuple[str, ...]
    indicator_id: str | None
    edited_by_person: bool = False

    def __post_init__(self) -> None:
        _require_text("label", self.label, reveal=False)
        _require_level("level", self.level, reveal=False)
        _require_bool("edited_by_person", self.edited_by_person)
        object.__setattr__(
            self, "evidence_ids", _id_tuple("evidence_ids", self.evidence_ids, reveal=False)
        )
        _require_support("level", self.level, self.evidence_ids, self.indicator_id)
        if self.indicator_id is not None:
            if not isinstance(self.indicator_id, str):
                raise ValueError(f"indicator_id must be text: <{type(self.indicator_id).__name__}>")
            indicator_level = generic_indicator_level(self.indicator_id)
            if indicator_level is None:
                raise ValueError("RN-304: in stage 1 the indicator is GEN_1 to GEN_4")
            if self.level > indicator_level:
                raise ValueError(f"RN-304: level {self.level} above indicator {self.indicator_id}")


@dataclass(frozen=True, kw_only=True)
class CompetencyAssessment:
    """Section 4. Current level of a competency in the target matrix.

    The indicator is a matrix ID; whether it exists and belongs to the competency is checked by
    level acceptance against the matrix.
    """

    competency_id: str
    current_level: int
    evidence_ids: tuple[str, ...]
    indicator_id: str | None
    has_public_proof: bool = False
    edited_by_person: bool = False

    def __post_init__(self) -> None:
        _require_text("competency_id", self.competency_id)
        _require_level("current_level", self.current_level)
        _require_bool("has_public_proof", self.has_public_proof)
        _require_bool("edited_by_person", self.edited_by_person)
        if self.indicator_id is not None:
            _require_text("indicator_id", self.indicator_id)
        object.__setattr__(self, "evidence_ids", _id_tuple("evidence_ids", self.evidence_ids))
        _require_support("current_level", self.current_level, self.evidence_ids, self.indicator_id)


@dataclass(frozen=True, kw_only=True)
class StructuredAnswer:
    """Section 4. LLM output for a stage 3 answer, already in the schema.

    The entity accepts `has_example` and `example` that disagree with each other: the LLM may
    only remove an example, never add one, and whether there is a valid example is decided by
    classification.
    """

    competency_id: str
    excerpt: str
    has_example: bool
    example: ConcreteExample | None
    proposed_level: int
    indicator_id: str | None
    knowledge_claim: KnowledgeClaim

    def __post_init__(self) -> None:
        _require_text("competency_id", self.competency_id)
        if not isinstance(self.excerpt, str):
            raise ValueError("excerpt must be text")
        _require_bool("has_example", self.has_example)
        if self.example is not None and not isinstance(self.example, ConcreteExample):
            raise ValueError("example must be a ConcreteExample")
        _require_level("proposed_level", self.proposed_level)
        if self.indicator_id is not None:
            _require_text("indicator_id", self.indicator_id)
        object.__setattr__(self, "knowledge_claim", KnowledgeClaim(self.knowledge_claim))


# ---------------------------------------------------------------- matrix, goal and gap

MIN_EXPECTED_LEVEL: Final = 1
"""Section 4 (`Rung.expected_level`: 1..4): every expected level is from 1 to 4."""


def _require_min_int(name: str, value: object, minimum: int) -> None:
    if not _is_int(value) or value < minimum:  # type: ignore[operator]
        raise ValueError(f"{name} must be an integer greater than or equal to {minimum}: {value!r}")


def _require_expected_level(name: str, value: object) -> None:
    if not _is_int(value) or not MIN_EXPECTED_LEVEL <= value <= MAX_LEVEL:  # type: ignore[operator]
        raise ValueError(
            f"{name} must be an integer from {MIN_EXPECTED_LEVEL} to {MAX_LEVEL}: {value!r}"
        )


def _require_optional_text(name: str, value: object) -> None:
    if value is not None:
        _require_text(name, value)


def _require_url(name: str, value: object) -> None:
    """Absolute http(s) URL, without spaces. Whether the page exists is checked elsewhere."""
    if (
        not isinstance(value, str)
        or not value.startswith(("http://", "https://"))
        or len(value.split("://", 1)[1]) == 0
        or any(character.isspace() for character in value)
    ):
        raise ValueError(f"{name} must be an http(s) URL without spaces: {value!r}")


def _tuple_of(
    name: str, values: Iterable[object], kind: type, *, reveal: bool = True
) -> tuple[object, ...]:
    if isinstance(values, (str, Mapping)):
        raise ValueError(
            f"{name} must be a collection of {kind.__name__}: {_shown(values, reveal)}"
        )
    try:
        items = tuple(values)
    except TypeError:
        raise ValueError(
            f"{name} must be a collection of {kind.__name__}: {_shown(values, reveal)}"
        ) from None
    for item in items:
        if not isinstance(item, kind):
            raise ValueError(f"{name} only accepts {kind.__name__}: {_shown(item, reveal)}")
    return items


def _rebuild[T](cls: Callable[..., T], values: Mapping[str, object]) -> T:
    """Rebuilds the entity through the constructor, which redoes the checks (copy and pickle)."""
    return cls(**values)


def _unique_ids(name: str, ids: Iterable[str]) -> None:
    seen: set[str] = set()
    for id_ in ids:
        if id_ in seen:
            raise ValueError(f"{name} repeats the ID {id_!r}")
        seen.add(id_)


@dataclass(frozen=True, kw_only=True)
class BilingualText:
    """Section 4 (`{pt, en}`): the same text in Portuguese and English (RN-105)."""

    pt: str
    en: str

    def __post_init__(self) -> None:
        _require_text("pt text", self.pt)
        _require_text("en text", self.en)


@dataclass(frozen=True, kw_only=True)
class Indicator:
    """Section 4. Observable behavior associated with one level of a competency."""

    id: str
    text: BilingualText

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        if not isinstance(self.text, BilingualText):
            raise ValueError("indicator text must be a BilingualText")


@dataclass(frozen=True, kw_only=True)
class Competency:
    """Section 4. A matrix competency, with indicators per level (1 to 4).

    `indicators` is immutable and sorted by level. The entity only checks the shape: levels from
    1 to 4, indicator IDs without repetition and no `GEN_1` to `GEN_4` ID, which section 2.1
    reserves for the generic descriptions (otherwise a `GEN_n` cited against the matrix would have
    two levels). Requiring an indicator at every level is a content rule (RN-403), common to
    curated and draft matrices, checked by `validate_matrix` in `domain/matrix.py`.

    Copy and pickle work (`__reduce__`); `dataclasses.asdict` does not, because of the
    `MappingProxyType`: adapters convert field by field.
    """

    id: str
    name: BilingualText
    description: BilingualText
    importance: Importance
    indicators: Mapping[int, tuple[Indicator, ...]] = field(hash=False)
    esco_reference: str | None = None
    added_by_person: bool = False

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        for name in ("name", "description"):
            if not isinstance(getattr(self, name), BilingualText):
                raise ValueError(f"competency {name} must be a BilingualText")
        object.__setattr__(self, "importance", Importance(self.importance))
        _require_optional_text("esco_reference", self.esco_reference)
        _require_bool("added_by_person", self.added_by_person)
        if not isinstance(self.indicators, Mapping):
            raise ValueError("indicators must be a {level: indicators} mapping")
        by_level: dict[int, tuple[Indicator, ...]] = {}
        for level, indicators in self.indicators.items():
            if not _is_int(level) or not MIN_EXPECTED_LEVEL <= level <= MAX_LEVEL:
                msg = f"indicators only exist at levels {MIN_EXPECTED_LEVEL} to {MAX_LEVEL}"
                raise ValueError(f"{msg}: {level!r}")
            by_level[level] = _tuple_of("indicators", indicators, Indicator)  # type: ignore[assignment]
        ids = [indicator.id for level in sorted(by_level) for indicator in by_level[level]]
        _unique_ids(f"indicators of competency {self.id}", ids)
        for id_ in ids:
            if generic_indicator_level(id_) is not None:
                raise ValueError(f"section 2.1: {id_!r} is reserved for the generic descriptions")
        ordered = {level: by_level[level] for level in sorted(by_level)}
        object.__setattr__(self, "indicators", MappingProxyType(ordered))

    def __reduce__(self) -> tuple[object, ...]:
        values = {f.name: getattr(self, f.name) for f in fields(self)}
        values["indicators"] = dict(self.indicators)
        return (_rebuild, (type(self), values))


@dataclass(frozen=True, kw_only=True)
class Rung:
    """Section 4. A position within a role, with the expected level of each competency (1 to 4).

    `order` from 1 upward, without repetition in the matrix: a technical decision, with no RN
    (section 4 only says `int`); the order places the rung in the role, and a repeated one would
    make that position ambiguous. The `expected_level` mapping is copied and made immutable. Copy
    and pickle as in `Competency`.
    """

    id: str
    name: BilingualText
    order: int
    expected_level: Mapping[str, int] = field(hash=False)

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        if not isinstance(self.name, BilingualText):
            raise ValueError("rung name must be a BilingualText")
        _require_min_int("order", self.order, 1)
        if not isinstance(self.expected_level, Mapping):
            raise ValueError("expected_level must be a {competency_id: level} mapping")
        for competency_id, level in self.expected_level.items():
            _require_text("competency_id in expected_level", competency_id)
            _require_expected_level(f"expected_level of {competency_id}", level)
        object.__setattr__(
            self, "expected_level", MappingProxyType(dict(sorted(self.expected_level.items())))
        )

    def __reduce__(self) -> tuple[object, ...]:
        values = {f.name: getattr(self, f.name) for f in fields(self)}
        values["expected_level"] = dict(self.expected_level)
        return (_rebuild, (type(self), values))


@dataclass(frozen=True, kw_only=True)
class FormalRequirement:
    """Section 4. A requirement that is not a competency; only from a curated matrix, with an
    official source."""

    id: str
    kind: RequirementType
    description: BilingualText
    official_source: str

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        object.__setattr__(self, "kind", RequirementType(self.kind))
        if not isinstance(self.description, BilingualText):
            raise ValueError("requirement description must be a BilingualText")
        _require_url("official_source", self.official_source)


@dataclass(frozen=True, kw_only=True)
class ProofType:
    """Section 4. A type of proof accepted in the area (used by RN-605 in stage 7)."""

    id: str
    name: BilingualText
    description: BilingualText

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        for name in ("name", "description"):
            if not isinstance(getattr(self, name), BilingualText):
                raise ValueError(f"proof type {name} must be a BilingualText")


@dataclass(frozen=True, kw_only=True)
class ExternalReference:
    """Section 4 (`Matrix.references`): system and code or URL. The code is checked against the
    local copies by matrix validation (stage 2), never written from memory."""

    system: ReferenceSystem
    code_or_url: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "system", ReferenceSystem(self.system))
        _require_text("code_or_url", self.code_or_url)


@dataclass(frozen=True, kw_only=True)
class Curation:
    """Section 4 (`Matrix.curation`): author, date and sources of the human review."""

    author: str
    reviewed_on: date
    sources: tuple[str, ...]

    def __post_init__(self) -> None:
        _require_text("author", self.author)
        if not isinstance(self.reviewed_on, date) or isinstance(self.reviewed_on, datetime):
            raise ValueError(f"curation date must be a date: {self.reviewed_on!r}")
        sources = _tuple_of("sources", self.sources, str)
        for source in sources:
            _require_url("curation source", source)
        object.__setattr__(self, "sources", sources)


@dataclass(frozen=True, kw_only=True)
class Matrix:
    """Section 4. A role's competencies, with rungs, formal requirements and proof types.

    Local invariants: unique IDs of competency, of indicator (across the whole matrix, so that
    RN-304 finds an indicator's competency without ambiguity), of rung, of requirement and of
    proof type; rung order without repetition; and each rung's `expected_level` only with matrix
    competencies. That every rung has every competency is a content rule, like the others: they
    are in `domain/matrix.py` (`validate_matrix`), and the draft-only ones in stage 11.
    """

    id: str
    version: str
    source: MatrixSource
    role: BilingualText
    area: Area
    references: tuple[ExternalReference, ...]
    rungs: tuple[Rung, ...]
    competencies: tuple[Competency, ...]
    formal_requirements: tuple[FormalRequirement, ...]
    proof_types: tuple[ProofType, ...]
    curation: Curation | None

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        _require_text("version", self.version)
        object.__setattr__(self, "source", MatrixSource(self.source))
        object.__setattr__(self, "area", Area(self.area))
        if not isinstance(self.role, BilingualText):
            raise ValueError("matrix role must be a BilingualText")
        if self.curation is not None and not isinstance(self.curation, Curation):
            raise ValueError("curation must be a Curation or None")
        for name, kind in (
            ("references", ExternalReference),
            ("rungs", Rung),
            ("competencies", Competency),
            ("formal_requirements", FormalRequirement),
            ("proof_types", ProofType),
        ):
            object.__setattr__(self, name, _tuple_of(name, getattr(self, name), kind))
        _unique_ids("competencies", (c.id for c in self.competencies))
        _unique_ids(
            "matrix indicators",
            (
                indicator.id
                for competency in self.competencies
                for indicators in competency.indicators.values()
                for indicator in indicators
            ),
        )
        _unique_ids("rungs", (r.id for r in self.rungs))
        competency_ids = {c.id for c in self.competencies}
        for rung in self.rungs:
            for competency_id in rung.expected_level:
                if competency_id not in competency_ids:
                    raise ValueError(
                        f"rung {rung.id} has an expected level for {competency_id!r}, "
                        "which is not a matrix competency"
                    )
        orders = [r.order for r in self.rungs]
        if len(set(orders)) != len(orders):
            raise ValueError(f"rungs repeat the order: {orders!r}")
        _unique_ids("formal_requirements", (r.id for r in self.formal_requirements))
        _unique_ids("proof_types", (p.id for p in self.proof_types))

    def competency(self, competency_id: str) -> Competency | None:
        """The matrix competency with this ID, or None."""
        return next((c for c in self.competencies if c.id == competency_id), None)

    def rung(self, rung_id: str) -> Rung | None:
        """The matrix rung with this ID, or None."""
        return next((r for r in self.rungs if r.id == rung_id), None)

    def locate_indicator(self, indicator_id: str) -> tuple[Competency, int] | None:
        """RN-304: competency and level at which the indicator appears in the matrix, or None.

        None means "nonexistent indicator", which gives level 0. Whether the indicator belongs to
        the assessed competency is checked by level acceptance (task 01.9).
        """
        for competency in self.competencies:
            for level, indicators in competency.indicators.items():
                if any(indicator.id == indicator_id for indicator in indicators):
                    return competency, level
        return None


@dataclass(frozen=True, kw_only=True)
class CurrentRole:
    """Section 4. Current role confirmed by the person (RN-310), curated or written by them."""

    matrix_id: str | None
    rung_id: str | None
    text: str = field(repr=False)
    area: Area

    def __post_init__(self) -> None:
        _require_optional_text("matrix_id", self.matrix_id)
        _require_optional_text("rung_id", self.rung_id)
        if self.rung_id is not None and self.matrix_id is None:
            raise ValueError("rung_id only exists together with matrix_id (curated role)")
        _require_text("text", self.text)
        object.__setattr__(self, "area", Area(self.area))


def _require_optional_date(name: str, value: object) -> None:
    if value is not None and (isinstance(value, datetime) or not isinstance(value, date)):
        raise ValueError(f"{name} must be a date or None: <{type(value).__name__}>")


def _require_link(name: str, value: object) -> None:
    """A non-blank link without whitespace, kept exactly as given (#121 item 4, pending: a
    session link may have no scheme). The message never shows the link (RN-804)."""
    if not isinstance(value, str) or not value or any(character.isspace() for character in value):
        raise ValueError(
            f"{name} must be a non-blank link without spaces: <{type(value).__name__}>"
        )


@dataclass(frozen=True, kw_only=True)
class Experience:
    """Section 4. One experience of the resume, supported by the excerpt that describes it.

    `role` must be non-blank; `organization` may be empty, since a resume may give none (#121
    item 2, pending). `role`, `organization` and the dates come from the resume, so neither
    `repr` nor an error message shows them (RN-804). The entity only checks the shape: the
    excerpt behind `evidence_id` is checked by RN-302 when the evidence is created, and which
    dates stay is the use case's (Q-05-3 (a), issue #6).
    """

    id: str
    role: str = field(repr=False)
    organization: str = field(repr=False)
    start: date | None = field(repr=False)
    end: date | None = field(repr=False)
    evidence_id: str

    def __post_init__(self) -> None:
        _require_text("id", self.id, reveal=False)
        _require_text("role", self.role, reveal=False)
        if not isinstance(self.organization, str):
            raise ValueError(f"organization must be text: <{type(self.organization).__name__}>")
        _require_optional_date("start", self.start)
        _require_optional_date("end", self.end)
        _require_text("evidence_id", self.evidence_id, reveal=False)


@dataclass(frozen=True, kw_only=True)
class PublicProof:
    """Section 4 and RN-206: a link the person confirmed as public proof (see RN-307).

    The URL is kept as given (#121 item 4, pending), and `competency_ids` may be empty (#121
    item 3, pending). Neither `repr` nor an error message shows the URL or an ID (RN-804).
    """

    id: str
    url: str = field(repr=False)
    kind: PublicProofKind
    competency_ids: tuple[str, ...] = field(repr=False)

    def __post_init__(self) -> None:
        _require_text("id", self.id, reveal=False)
        _require_link("url", self.url)
        object.__setattr__(self, "kind", _to_enum("kind", PublicProofKind, self.kind))
        object.__setattr__(
            self, "competency_ids", _id_tuple("competency_ids", self.competency_ids, reveal=False)
        )


def require_self_reported_level(value: object) -> None:
    """RN-308: the level the person chooses for themselves, an integer from 1 to 4.

    The single check, used by `Profile` and by `self_perception.assess_self_perception`. The
    message shows only the type (RN-804).
    """
    if not _is_int(value) or not MIN_LEVEL + 1 <= value <= MAX_LEVEL:  # type: ignore[operator]
        raise ValueError(
            f"self_reported_level must be an integer from {MIN_LEVEL + 1} to {MAX_LEVEL}: "
            f"<{type(value).__name__}>"
        )


def self_perception_for(evidenced_level: int, self_reported_level: int) -> SelfPerception:
    """RN-308: the comparison table. Evidenced above self-reported is UNDERESTIMATION; equal,
    ALIGNED; below, NO_EVIDENCE_OF_STATED_LEVEL (never "overestimation").

    The single source, used by `Profile` and by `self_perception.assess_self_perception`.
    """
    if evidenced_level > self_reported_level:
        return SelfPerception.UNDERESTIMATION
    if evidenced_level == self_reported_level:
        return SelfPerception.ALIGNED
    return SelfPerception.NO_EVIDENCE_OF_STATED_LEVEL


def _rebuilt_competency(competency: ObservedCompetency) -> ObservedCompetency:
    """The competency rebuilt through its constructor, which runs all its checks again."""
    return ObservedCompetency(**{f.name: getattr(competency, f.name) for f in fields(competency)})


@dataclass(frozen=True, kw_only=True)
class Profile:
    """Section 4. A version of the person's profile; a new one on each analysis or check-in.

    Invariants: every observed competency passes all its own checks again, rebuilt through its
    constructor (RN-301 evidence, RN-304 indicator and `GEN_n` cap), even if it was changed after
    it was built; `evidenced_level` is the highest observed level, 0 without any, and
    `self_perception` is `self_perception_for` of it and `self_reported_level` (RN-308);
    experience and public proof IDs are unique. `repr` shows only IDs, version, levels and
    counts, and error messages only field names and types, never the resume's text (RN-804).
    `current_role` is required, as section 4 writes it; whether a profile exists before the
    RN-310 confirmation is pending in #121 item 1.
    """

    account_id: str
    version: int
    resume_language: ContentLanguage
    current_role: CurrentRole
    experiences: tuple[Experience, ...]
    observed_competencies: tuple[ObservedCompetency, ...]
    public_proofs: tuple[PublicProof, ...]
    self_reported_level: int
    evidenced_level: int
    self_perception: SelfPerception

    def __post_init__(self) -> None:
        _require_text("account_id", self.account_id, reveal=False)
        if not _is_int(self.version) or self.version < 1:
            raise ValueError(f"version must be an integer from 1: <{type(self.version).__name__}>")
        object.__setattr__(
            self,
            "resume_language",
            _to_enum("resume_language", ContentLanguage, self.resume_language),
        )
        if not isinstance(self.current_role, CurrentRole):
            raise ValueError(
                f"current_role must be a CurrentRole: <{type(self.current_role).__name__}>"
            )
        for name, kind in (
            ("experiences", Experience),
            ("observed_competencies", ObservedCompetency),
            ("public_proofs", PublicProof),
        ):
            object.__setattr__(self, name, _tuple_of(name, getattr(self, name), kind, reveal=False))
        if len({e.id for e in self.experiences}) != len(self.experiences):
            raise ValueError("experiences repeat an ID")
        if len({p.id for p in self.public_proofs}) != len(self.public_proofs):
            raise ValueError("public_proofs repeat an ID")
        object.__setattr__(
            self,
            "observed_competencies",
            tuple(_rebuilt_competency(c) for c in self.observed_competencies),
        )
        require_self_reported_level(self.self_reported_level)
        _require_level("evidenced_level", self.evidenced_level, reveal=False)
        highest = max((c.level for c in self.observed_competencies), default=MIN_LEVEL)
        if self.evidenced_level != highest:
            raise ValueError(
                f"RN-308: evidenced_level {self.evidenced_level} is not the highest observed "
                f"level, {highest}"
            )
        object.__setattr__(
            self,
            "self_perception",
            _to_enum("self_perception", SelfPerception, self.self_perception),
        )
        expected = self_perception_for(self.evidenced_level, self.self_reported_level)
        if self.self_perception is not expected:
            raise ValueError(
                f"RN-308: evidenced {self.evidenced_level} against self-reported "
                f"{self.self_reported_level} is {expected}, not {self.self_perception}"
            )

    def __repr__(self) -> str:
        """RN-804: IDs, version, levels and counts; no role, label, excerpt, date or URL."""
        return (
            f"Profile(account_id={self.account_id!r}, version={self.version}, "
            f"resume_language={self.resume_language.value}, "
            f"experiences={len(self.experiences)}, "
            f"observed_competencies={len(self.observed_competencies)}, "
            f"public_proofs={len(self.public_proofs)}, "
            f"self_reported_level={self.self_reported_level}, "
            f"evidenced_level={self.evidenced_level}, "
            f"self_perception={self.self_perception.value})"
        )

    __str__ = __repr__


@dataclass(frozen=True, kw_only=True)
class Goal:
    """Section 4. Target role and rung, with the matrix ID and version recorded.

    The entity checks that deadline and hours are integers from 1 upward. The caps
    (`MAX_DEADLINE_MONTHS`, `MAX_WEEKLY_HOURS`) are parameters and live in goal validation.
    """

    matrix_id: str
    matrix_version: str
    rung_id: str
    deadline_months: int
    weekly_hours: int
    company_type: str | None
    transition_type: TransitionType

    def __post_init__(self) -> None:
        _require_text("matrix_id", self.matrix_id)
        _require_text("matrix_version", self.matrix_version)
        _require_text("rung_id", self.rung_id)
        _require_min_int("deadline_months", self.deadline_months, 1)
        _require_min_int("weekly_hours", self.weekly_hours, 1)
        _require_optional_text("company_type", self.company_type)
        object.__setattr__(self, "transition_type", TransitionType(self.transition_type))


@dataclass(frozen=True, kw_only=True)
class Gap:
    """Section 4. A competency whose expected level is higher than the current one.

    Invariants: level ranges, `order` from 1 upward, `follow_ups` from 0 upward and priority equal
    to the importance's (RN-504). Outside the INFORMATION type, the distance is expected minus
    current and is positive (definition of a gap; the computation belongs to task 01.13). An
    INFORMATION gap (RN-510, step 2) has distance 0 and a current level at or above the expected
    one, by the answer to Q-01-5 (issue #2), option (A).
    """

    competency_id: str
    current_level: int
    expected_level: int
    distance: int
    importance: Importance
    priority: Priority
    order: int
    kind: GapType
    follow_ups: int

    def __post_init__(self) -> None:
        _require_text("competency_id", self.competency_id)
        _require_level("current_level", self.current_level)
        _require_expected_level("expected_level", self.expected_level)
        if not _is_int(self.distance):
            raise ValueError(f"distance must be an integer: {self.distance!r}")
        _require_min_int("order", self.order, 1)
        _require_min_int("follow_ups", self.follow_ups, 0)
        object.__setattr__(self, "importance", Importance(self.importance))
        object.__setattr__(self, "priority", Priority(self.priority))
        object.__setattr__(self, "kind", GapType(self.kind))
        if self.priority is not priority_for_importance(self.importance):
            raise ValueError(
                f"RN-504: priority {self.priority} does not match importance {self.importance}"
            )
        if self.kind is GapType.INFORMATION:
            if self.distance != 0 or self.current_level < self.expected_level:
                raise ValueError(
                    "Q-01-5 (A), RN-510 step 2: an INFORMATION gap needs distance 0 and a current "
                    f"level at or above the expected one; got distance {self.distance}, current "
                    f"{self.current_level}, expected {self.expected_level}"
                )
        else:
            expected = self.expected_level - self.current_level
            if self.distance != expected or expected <= 0:
                raise ValueError(
                    f"{self.kind} gap needs an expected level higher than the current one and "
                    f"distance = expected - current ({expected}); got {self.distance}"
                )


# ---------------------------------------------------------------- plan (section 4; task 07.1)

_LABEL: Final = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_MAX_HOST_LENGTH: Final = 253


def is_valid_host(text: str) -> bool:
    """RN-607, step 2: a bare host name in lowercase, as an entry of the list must be written.

    At least two labels of letters, digits and hyphens (no leading or trailing hyphen, up to 63
    characters each), separated by single dots. No scheme, path, port, wildcard, trailing dot,
    space or uppercase letter.
    """
    if not text or len(text) > _MAX_HOST_LENGTH:
        return False
    labels = text.split(".")
    return len(labels) >= 2 and all(_LABEL.fullmatch(label) for label in labels)


def _url_host(url: str) -> str:
    """The host part of an http(s) URL already checked by `_require_url`, in lowercase."""
    rest = url.split("://", 1)[1]
    authority = re.split(r"[/?#]", rest, maxsplit=1)[0]
    return authority.rsplit("@", 1)[-1].split(":", 1)[0].lower()


@dataclass(frozen=True, kw_only=True)
class Resource:
    """Section 4, RN-607 step 4: a link accepted by the search, with title, domain and date.

    The entity checks the shape: an http(s) URL without spaces, a valid lowercase host as the
    domain, equal to the URL's host (so the domain shown is the link's), and a date (not a
    datetime). Whether the domain is allowed and the page checks out is RN-607 steps 2 and 3
    (`domain/resources.py` and the link checker).
    """

    url: str
    title: str
    domain: str
    language: ContentLanguage
    accessed_on: date

    def __post_init__(self) -> None:
        _require_url("url", self.url)
        _require_text("title", self.title)
        if not isinstance(self.domain, str) or not is_valid_host(self.domain):
            raise ValueError(f"domain must be a lowercase host: {self.domain!r}")
        if _url_host(self.url) != self.domain:
            raise ValueError(f"domain {self.domain!r} is not the host of url {self.url!r}")
        object.__setattr__(self, "language", ContentLanguage(self.language))
        if isinstance(self.accessed_on, datetime) or not isinstance(self.accessed_on, date):
            raise ValueError(f"accessed_on must be a date: {self.accessed_on!r}")


@dataclass(frozen=True, kw_only=True)
class Topic:
    """RN-606: one study topic of a COMPETENCY gap.

    By the answers to Q-07-1 (c) and Q-07-2 (c) (issue #8), the code derives each topic from a
    matrix indicator, in matrix order (`position` from 1), and the indicator's words make the
    search query and the key terms. The derivation is task 07.17.
    """

    competency_id: str
    indicator_id: str
    position: int

    def __post_init__(self) -> None:
        _require_text("competency_id", self.competency_id)
        _require_text("indicator_id", self.indicator_id)
        _require_min_int("position", self.position, 1)


@dataclass(frozen=True, kw_only=True)
class PlanItem:
    """Section 4. One plan item, always tied to a competency (RN-602).

    A RESUME_ADJUSTMENT gets no hours and stays in week 1 (RN-604). Any other item is either
    scheduled, with positive hours in `Fraction` (like the allocation) and weeks from 1 with
    start <= end, or has all three empty, as it comes out before scheduling (07.3); by the answer
    to #77 (01.29), a gap whose items do not fit leaves whole to `Plan.overview`.

    `proof_type_id` is the chosen `ProofType.id` the text was written for (RN-605: one of the
    matrix's types or, in a draft matrix, one of the defaults): only a PROOF item has one. It is
    None until the writing sets it, and it may stay None when the proof type was refused and the
    text fell to the neutral template (07.13). `neutral_text` says whether the text is the item's
    neutral template (RN-808), for the metrics. Neither keeps the person's text (issue #93).
    """

    id: str
    kind: PlanItemType
    competency_id: str
    evidence_ids: tuple[str, ...]
    text: str
    done_criterion: str | None
    weekly_hours: Fraction | None
    start_week: int | None
    end_week: int | None
    resources: tuple[Resource, ...]
    status: PlanItemStatus
    proof_type_id: str | None
    neutral_text: bool

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        object.__setattr__(self, "kind", PlanItemType(self.kind))
        _require_text("competency_id (RN-602)", self.competency_id)
        object.__setattr__(self, "evidence_ids", _id_tuple("evidence_ids", self.evidence_ids))
        _require_text("text", self.text)
        _require_optional_text("done_criterion", self.done_criterion)
        resources = tuple(self.resources)
        if not all(isinstance(resource, Resource) for resource in resources):
            raise ValueError("resources must be Resource entities")
        object.__setattr__(self, "resources", resources)
        object.__setattr__(self, "status", PlanItemStatus(self.status))
        _require_optional_text("proof_type_id", self.proof_type_id)
        if self.proof_type_id is not None and self.kind is not PlanItemType.PROOF:
            raise ValueError(
                f"RN-605: only a PROOF item has a proof_type_id, not a {self.kind} item"
            )
        _require_bool("neutral_text", self.neutral_text)
        if self.kind is PlanItemType.RESUME_ADJUSTMENT:
            if not (
                self.weekly_hours is None
                and _is_int(self.start_week)
                and _is_int(self.end_week)
                and self.start_week == self.end_week == 1
            ):
                raise ValueError(
                    "RN-604: a RESUME_ADJUSTMENT item has no hours and stays in week 1"
                )
            return
        if self.weekly_hours is None and self.start_week is None and self.end_week is None:
            return
        if not isinstance(self.weekly_hours, Fraction) or self.weekly_hours <= 0:
            raise ValueError(f"weekly_hours must be a positive Fraction: {self.weekly_hours!r}")
        _require_min_int("start_week", self.start_week, 1)
        _require_min_int("end_week", self.end_week, 1)
        if self.end_week < self.start_week:  # type: ignore[operator]
            raise ValueError(f"end_week {self.end_week} is before start_week {self.start_week}")


@dataclass(frozen=True, kw_only=True)
class PlanRequirement:
    """Section 4 (`Plan.requirements`), RN-608: a formal requirement and the person's answer."""

    requirement_id: str
    status: RequirementStatus = RequirementStatus.NOT_PROVIDED

    def __post_init__(self) -> None:
        _require_text("requirement_id", self.requirement_id)
        object.__setattr__(self, "status", RequirementStatus(self.status))


@dataclass(frozen=True, kw_only=True)
class Plan:
    """Section 4. A version of the 90-day plan.

    Records the matrix and profile it came from (RN-410), the language it was generated in
    (RN-105; Q-07-8 (a): it keeps that language) and the version of each prompt that wrote its
    texts (RN-908), as a read-only `{prompt: version}` mapping sorted by prompt name, empty before
    any writing. Invariants: item IDs unique, no repeated ID in the competency lists and every
    scheduled item inside the horizon (RN-603). The gaps that do not fit the horizon leave whole
    to `overview` (#77, 01.29), so there is no separate list of items outside the horizon (#93).
    Copy and pickle as in `Rung`.
    """

    id: str
    account_id: str
    version: int
    created_at: datetime
    goal: Goal
    matrix_id: str
    matrix_version: str
    profile_version: int
    horizon_weeks: int
    requirements: tuple[PlanRequirement, ...]
    strengths: tuple[str, ...]
    items: tuple[PlanItem, ...]
    to_confirm: tuple[str, ...]
    overview: tuple[str, ...]
    draft_matrix: bool
    language: ContentLanguage
    prompt_versions: Mapping[str, str] = field(hash=False)

    def __post_init__(self) -> None:
        _require_text("id", self.id)
        _require_text("account_id", self.account_id)
        _require_min_int("version", self.version, 1)
        if not isinstance(self.created_at, datetime):
            raise ValueError(f"created_at must be a datetime: {self.created_at!r}")
        if not isinstance(self.goal, Goal):
            raise ValueError("goal must be a Goal")
        _require_text("matrix_id (RN-410)", self.matrix_id)
        _require_text("matrix_version (RN-410)", self.matrix_version)
        _require_min_int("profile_version (RN-410)", self.profile_version, 1)
        _require_min_int("horizon_weeks", self.horizon_weeks, 1)
        requirements = tuple(self.requirements)
        if not all(isinstance(item, PlanRequirement) for item in requirements):
            raise ValueError("requirements must be PlanRequirement entities")
        object.__setattr__(self, "requirements", requirements)
        for name in ("strengths", "to_confirm", "overview"):
            object.__setattr__(self, name, _id_tuple(name, getattr(self, name)))
        items = tuple(self.items)
        if not all(isinstance(item, PlanItem) for item in items):
            raise ValueError("items must be PlanItem entities")
        if len({item.id for item in items}) != len(items):
            raise ValueError("plan item IDs must be unique")
        for item in items:
            if item.end_week is not None and item.end_week > self.horizon_weeks:
                raise ValueError(
                    f"RN-603: item {item.id} ends in week {item.end_week}, after the horizon "
                    f"of {self.horizon_weeks} weeks"
                )
        object.__setattr__(self, "items", items)
        _require_bool("draft_matrix", self.draft_matrix)
        object.__setattr__(self, "language", ContentLanguage(self.language))
        if not isinstance(self.prompt_versions, Mapping):
            raise ValueError("prompt_versions must be a {prompt: version} mapping")
        for prompt, version in self.prompt_versions.items():
            _require_text("prompt name in prompt_versions", prompt)
            _require_text(f"version of {prompt} in prompt_versions", version)
        object.__setattr__(
            self, "prompt_versions", MappingProxyType(dict(sorted(self.prompt_versions.items())))
        )

    def __reduce__(self) -> tuple[object, ...]:
        values = {f.name: getattr(self, f.name) for f in fields(self)}
        values["prompt_versions"] = dict(self.prompt_versions)
        return (_rebuild, (type(self), values))
