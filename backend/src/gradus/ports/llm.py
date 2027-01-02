"""Port for the LLM: the only way the use cases reach a language model (task 05.1).

One method per use, speaking in domain types (stage 5 decision 1): `extract_profile` (RN-306),
`assess_against_matrix` (RN-501) and `structure_example` (RN-309 through RN-305); stage 6 adds
`write_question` and `structure_answer`. Pydantic and the provider stay in the adapter.

- RN-204 and RN-207: the resume and the messages go as `AnonymizedText`, which only the
  anonymizer builds. Account evidence goes as `Evidence`: its excerpt is meant to be a literal
  piece of an anonymized text (RN-302), but its type is a plain `str`, so the type alone does not
  prove it. Tasks 05.7 and 06.2 have the helpers that create `Evidence` take `AnonymizedText`, so
  that the type chain holds; the matrix's texts are curated or validated content (RN-403, RN-404).
- RN-502 and RN-304: the LLM suggests and the code decides. The proposals carry what the LLM
  proposes (excerpts, proposed level, indicator, labels, a role suggestion); they have no field
  for accepted level, gap, priority, order, type or hours, nor for `edited_by_person` or
  `has_public_proof`.
  Each item still goes through `accept_generic_level` or `accept_level_in_matrix`.
- Q-01-1 (A), issue #2: the LLM gives only the excerpt; the code locates it in the source, stores
  the positions and makes the `Evidence`. So no proposal has `start`/`end` positions.
- RN-209 and RN-210: the fields are a closed list taken from section 4, with nothing sensitive and
  no age, employment interval or length of experience.
- The proposals accept what the domain will discard (an excerpt that is not in the source, an
  unknown indicator, no excerpt at all): those are counted discards (RN-304), not shape errors.
- RN-908: every call returns an `LLMResult`, a value or a failure, always with the prompt version
  (`name@vN`), its fingerprint (`name@vN#<sha256 prefix>`, task 05.4) and the model. The RN-501
  cache key (task 05.13) uses the fingerprint, so an in-place edit of a registered prompt cannot
  hide behind an unchanged version.
- RN-804: no type here shows the person's text, an excerpt, a label, a role, a date or a
  free-form ID (the LLM may write any text there) in `repr`, nor a value in an error message.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Protocol, Self

from gradus.domain.models import (
    MAX_LEVEL,
    MIN_LEVEL,
    Area,
    ConcreteExample,
    Evidence,
    Matrix,
)
from gradus.ports.anonymizer import AnonymizedText

# ---------------------------------------------------------------- local checks (shape only)


def _require_type(name: str, value: object, kind: type | tuple[type, ...]) -> None:
    if not isinstance(value, kind):
        raise ValueError(f"{name} has the wrong type: {type(value).__name__}")


def _require_id(name: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-blank ID")


FINGERPRINT_HASH_LENGTH = 12
"""Twin of `adapters/llm/prompts._SHORT_HASH` and `adapters/llm/client.FINGERPRINT_HASH_LENGTH`
(the port cannot import the adapter; `tests/adapters/llm/test_client.py` ties them)."""

_HASH_PREFIX = re.compile(rf"[0-9a-f]{{{FINGERPRINT_HASH_LENGTH}}}")


def _require_fingerprint(version: object, fingerprint: object) -> None:
    """RN-908 (task 05.4): `<prompt_version>#<first 12 hex digits of the sha256>`."""
    prefix = f"{version}#"
    if (
        not isinstance(fingerprint, str)
        or not fingerprint.startswith(prefix)
        or not _HASH_PREFIX.fullmatch(fingerprint[len(prefix) :])
    ):
        raise ValueError("prompt_fingerprint must be the prompt version, '#' and a sha256 prefix")


def _require_optional_id(name: str, value: object) -> None:
    if value is not None:
        _require_id(name, value)


def _require_proposed_level(value: object) -> None:
    """The LLM's level on the section 2.1 scale; the code accepts or lowers it (RN-304)."""
    if isinstance(value, bool) or not isinstance(value, int) or not MIN_LEVEL <= value <= MAX_LEVEL:
        raise ValueError(f"proposed_level must be an integer from {MIN_LEVEL} to {MAX_LEVEL}")


def _require_optional_date(name: str, value: object) -> None:
    if value is not None and (isinstance(value, datetime) or not isinstance(value, date)):
        raise ValueError(f"{name} must be a date or None: {type(value).__name__}")


def _to_area(value: object) -> Area | None:
    """`Area(value)` or None, with an error that names only the type (RN-804). The new error is
    raised outside the `except` block, so no `__context__` carries the value."""
    if value is None:
        return None
    try:
        return Area(value)  # type: ignore[arg-type]
    except ValueError:
        pass
    raise ValueError(f"suggested_area is not an Area: <{type(value).__name__}>")


def _tuple(name: str, values: Iterable[object], kind: type) -> tuple[object, ...]:
    """A tuple of `kind`; messages carry only type names, never content (RN-804)."""
    if isinstance(values, str | Mapping) or not isinstance(values, Iterable):
        raise ValueError(f"{name} must be a collection of {kind.__name__}")
    items = tuple(values)
    for item in items:
        if not isinstance(item, kind):
            raise ValueError(f"{name} only accepts {kind.__name__}: {type(item).__name__}")
    return items


def _id_tuple(name: str, values: Iterable[object]) -> tuple[object, ...]:
    items = _tuple(name, values, str)
    for item in items:
        _require_id(name, item)
    return items


# ---------------------------------------------------------------- stage 1 extraction (RN-306)


@dataclass(frozen=True, kw_only=True)
class ProposedExperience:
    """RN-306: an experience as the LLM read it (section 4 `Experience`, without the IDs the
    code makes). `excerpt` describes it; the code makes the `Evidence` and its `evidence_id`.

    RN-310 and Q-05-3 (a), issue #6: each experience may carry the LLM's suggestion of a curated
    role, rung and area (the fields of section 4 `CurrentRole`). The code picks the most recent
    experience, the suggestion is only shown, and the person confirms or corrects it (task
    05.11); a curated role or rung that does not exist becomes free text.
    """

    role: str = field(repr=False)
    organization: str = field(repr=False)
    start: date | None = field(repr=False)
    end: date | None = field(repr=False)
    excerpt: str = field(repr=False)
    suggested_matrix_id: str | None = field(repr=False)
    suggested_rung_id: str | None = field(repr=False)
    suggested_area: Area | None

    def __post_init__(self) -> None:
        _require_type("role", self.role, str)
        _require_type("organization", self.organization, str)
        _require_optional_date("start", self.start)
        _require_optional_date("end", self.end)
        _require_type("excerpt", self.excerpt, str)
        _require_type("suggested_matrix_id", self.suggested_matrix_id, (str, type(None)))
        _require_type("suggested_rung_id", self.suggested_rung_id, (str, type(None)))
        object.__setattr__(self, "suggested_area", _to_area(self.suggested_area))


@dataclass(frozen=True, kw_only=True)
class ProposedObservedCompetency:
    """RN-306: an observed competency (section 4 `ObservedCompetency`) with the level the LLM
    proposes, the excerpts that would support it and the `GEN_n` indicator. The accepted level
    is the code's (RN-304), and so is `edited_by_person` (the person's edits, RN-309)."""

    label: str = field(repr=False)
    proposed_level: int
    excerpts: tuple[str, ...] = field(repr=False)
    indicator_id: str | None = field(repr=False)

    def __post_init__(self) -> None:
        _require_type("label", self.label, str)
        _require_proposed_level(self.proposed_level)
        object.__setattr__(self, "excerpts", _tuple("excerpts", self.excerpts, str))
        _require_type("indicator_id", self.indicator_id, (str, type(None)))


@dataclass(frozen=True, kw_only=True)
class ExtractionProposal:
    """RN-306: what the stage 1 extraction proposes, before the code validates each item. The
    current role suggestion lives on the experiences (RN-310, Q-05-3 (a))."""

    experiences: tuple[ProposedExperience, ...]
    observed_competencies: tuple[ProposedObservedCompetency, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "experiences", _tuple("experiences", self.experiences, ProposedExperience)
        )
        object.__setattr__(
            self,
            "observed_competencies",
            _tuple("observed_competencies", self.observed_competencies, ProposedObservedCompetency),
        )


# ---------------------------------------------------------------- assessment against the matrix


@dataclass(frozen=True, kw_only=True)
class ProposedCompetencyAssessment:
    """RN-501: the LLM's proposal for one matrix competency (section 4 `CompetencyAssessment`).

    The evidence is resume excerpts (while the resume is in the session) or IDs of evidence in
    the account (RN-208). The current level, `has_public_proof` and `edited_by_person` are the
    code's or the person's; a competency the LLM leaves out stays at level 0 (task 05.13).
    """

    competency_id: str = field(repr=False)
    proposed_level: int
    excerpts: tuple[str, ...] = field(repr=False)
    evidence_ids: tuple[str, ...] = field(repr=False)
    indicator_id: str | None = field(repr=False)

    def __post_init__(self) -> None:
        _require_id("competency_id", self.competency_id)
        _require_proposed_level(self.proposed_level)
        object.__setattr__(self, "excerpts", _tuple("excerpts", self.excerpts, str))
        object.__setattr__(self, "evidence_ids", _id_tuple("evidence_ids", self.evidence_ids))
        _require_type("indicator_id", self.indicator_id, (str, type(None)))


@dataclass(frozen=True, kw_only=True)
class AssessmentProposal:
    """RN-501: the proposals for the target matrix's competencies, in the order received."""

    assessments: tuple[ProposedCompetencyAssessment, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "assessments",
            _tuple("assessments", self.assessments, ProposedCompetencyAssessment),
        )


# ---------------------------------------------------------------- example in the conversation


@dataclass(frozen=True, kw_only=True)
class ExampleProposal:
    """RN-309 and RN-305: a message structured as a concrete example (the stage 1 counterpart of
    section 4 `StructuredAnswer`, without the matrix competency and the stage 3 fields).

    `excerpt` is literal from the anonymized message; `example` is None when the message has
    none. Whether it supports a level is RN-305, in the domain.
    """

    excerpt: str = field(repr=False)
    example: ConcreteExample | None = field(repr=False)
    proposed_level: int
    indicator_id: str | None = field(repr=False)

    def __post_init__(self) -> None:
        _require_type("excerpt", self.excerpt, str)
        _require_type("example", self.example, (ConcreteExample, type(None)))
        _require_proposed_level(self.proposed_level)
        _require_type("indicator_id", self.indicator_id, (str, type(None)))


# ---------------------------------------------------------------- result (RN-908)


class LLMFailure(StrEnum):
    """Why a call gave no value, after the one retry (stage 5 decision 3).

    SCHEMA_INVALID: the output failed the schema twice. PROVIDER_ERROR: the provider failed
    twice. Either way nothing is assigned; the safe path is the use case's (Q-05-5).
    """

    SCHEMA_INVALID = "SCHEMA_INVALID"
    PROVIDER_ERROR = "PROVIDER_ERROR"


@dataclass(frozen=True, slots=True, kw_only=True)
class LLMResult[T]:
    """RN-908: the value or the failure of one LLM call, always with prompt version, prompt
    fingerprint and model.

    Exactly one of `value` and `failure` is set. `prompt_fingerprint` is
    `<prompt_version>#<sha256 prefix>` of the prompt file (task 05.4): the key of the RN-501
    cache and of the RN-908 report. `repr` shows only the value's type, the failure, the
    fingerprint and the model (RN-804).
    """

    value: T | None
    failure: LLMFailure | None
    prompt_version: str
    prompt_fingerprint: str
    model: str

    def __post_init__(self) -> None:
        if (self.value is None) == (self.failure is None):
            raise ValueError("an LLM result has either a value or a failure, never both or none")
        if self.failure is not None and not isinstance(self.failure, LLMFailure):
            raise ValueError(f"failure must be an LLMFailure: {type(self.failure).__name__}")
        _require_id("prompt_version", self.prompt_version)
        _require_fingerprint(self.prompt_version, self.prompt_fingerprint)
        _require_id("model", self.model)

    @classmethod
    def success(cls, value: T, *, prompt_version: str, prompt_fingerprint: str, model: str) -> Self:
        """A call whose output passed the schema."""
        return cls(
            value=value,
            failure=None,
            prompt_version=prompt_version,
            prompt_fingerprint=prompt_fingerprint,
            model=model,
        )

    @classmethod
    def failed(
        cls, failure: LLMFailure, *, prompt_version: str, prompt_fingerprint: str, model: str
    ) -> Self:
        """A call that gave no value: nothing is assigned from it."""
        return cls(
            value=None,
            failure=failure,
            prompt_version=prompt_version,
            prompt_fingerprint=prompt_fingerprint,
            model=model,
        )

    @property
    def ok(self) -> bool:
        return self.failure is None

    def __repr__(self) -> str:
        """RN-804: the value's type, never its content."""
        outcome = (
            f"value=<{type(self.value).__name__}>"
            if self.failure is None
            else f"failure={self.failure.value}"
        )
        return (
            f"LLMResult({outcome}, prompt_fingerprint={self.prompt_fingerprint!r}, "
            f"model={self.model!r})"
        )

    __str__ = __repr__


# ---------------------------------------------------------------- the port


class LLM(Protocol):
    """The calls of stage 5. Each one validates the output by a schema, with one retry, and
    returns a failure instead of raising (stage 5 decisions 3 and 4)."""

    def extract_profile(self, resume: AnonymizedText) -> LLMResult[ExtractionProposal]:
        """RN-306: experiences, observed competencies and the current role suggestion, from the
        anonymized resume only."""
        ...

    def assess_against_matrix(
        self,
        matrix: Matrix,
        *,
        resume: AnonymizedText | None,
        account_evidence: tuple[Evidence, ...],
    ) -> LLMResult[AssessmentProposal]:
        """RN-501: one proposal per competency of the target matrix, at temperature 0.

        `resume` is None once the resume text was discarded (RN-208): then only
        `account_evidence` can be cited.
        """
        ...

    def structure_example(self, message: AnonymizedText) -> LLMResult[ExampleProposal]:
        """RN-309, RN-305 and RN-207: the person's anonymized message as a concrete example."""
        ...
