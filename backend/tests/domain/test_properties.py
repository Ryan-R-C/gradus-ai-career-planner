"""Cross-cutting properties of the domain chain (RN-301, RN-502, RN-610; task 01.24).

The chain is the one the use cases will assemble: resume evidence accepted against the target
matrix (`accept_level_in_matrix`), gaps (`compute_gaps`), stage 3 answers classified
(`classify_answer`) and applied (`apply_classification`), and hours distributed over items derived
from the resulting gaps (`distribute_hours`).

- RN-502: the result is the same in two processes with a different `PYTHONHASHSEED`, and it does
  not depend on the order of the inputs.
- RN-301: whatever an inventing LLM proposes (levels, indicators, excerpts, examples), every
  assessment with level 1 or above has evidence that checks against its source and an indicator
  of the competency, in the matrix, at that level or above.

All data is synthetic (RN-901): the resume sentences and the message come from `factories`.
"""

import functools
import json
import os
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import pytest
from hypothesis import event, given, target
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.allocation import AllocatableItem, distribute_hours
from gradus.domain.evidence import (
    SHORT_EXCERPT_CAP,
    AcceptedLevel,
    TextSource,
    accept_level_in_matrix,
    count_words,
    reason_not_to_support,
    verify_excerpt,
)
from gradus.domain.gaps import GapMap, compute_gaps
from gradus.domain.interview import (
    CURRENT_MESSAGE_SOURCE_ID,
    Classification,
    apply_classification,
    classify_answer,
)
from gradus.domain.models import (
    CompetencyAssessment,
    ConcreteExample,
    Evidence,
    EvidenceOrigin,
    ExampleContext,
    GapType,
    KnowledgeClaim,
    Matrix,
    PlanItemType,
    StructuredAnswer,
)
from tests.domain import factories

PARAMETERS = Parameters()
MIN_WORDS = PARAMETERS.min_evidence_words_for_level
MAX_FOLLOW_UPS = PARAMETERS.max_follow_ups
MATRIX = factories.complete_curated_matrix()
LETTERS = "ABCDEFGH"
RUNG = "RUNG-FIC-2"
WEEKLY_HOURS = 10

RESUME_SOURCE_ID = "resume-session-1"
RESUME_TEXT = "\n".join(factories.SYNTHETIC_SENTENCES)
MESSAGE = factories.SYNTHETIC_MESSAGE
RESUME_SOURCES = {RESUME_SOURCE_ID: TextSource(origin=EvidenceOrigin.RESUME, text=RESUME_TEXT)}

BACKEND_DIR = Path(__file__).resolve().parents[2]
"""The backend folder, found from this file: the subprocess runs there and imports `gradus` from
`src` and the fixtures from `tests`, like pytest's `pythonpath` setting."""


def _competency_id(letter: str) -> str:
    return f"COMP-FIC-{letter}"


def _resume_evidence(evidence_id: str, excerpt: str) -> Evidence:
    """Resume evidence at the excerpt's literal position in `RESUME_TEXT`."""
    start = RESUME_TEXT.index(excerpt)
    return Evidence(
        id=evidence_id,
        origin=EvidenceOrigin.RESUME,
        excerpt=excerpt,
        source_id=RESUME_SOURCE_ID,
        start=start,
        end=start + len(excerpt),
    )


def _answer(
    letter: str,
    *,
    excerpt: str = MESSAGE,
    has_example: bool = True,
    example: ConcreteExample | None = None,
    proposed_level: int = 0,
    indicator_id: str | None = None,
    claim: KnowledgeClaim = KnowledgeClaim.UNDETERMINED,
) -> StructuredAnswer:
    return StructuredAnswer(
        competency_id=_competency_id(letter),
        excerpt=excerpt,
        has_example=has_example,
        example=example,
        proposed_level=proposed_level,
        indicator_id=indicator_id,
        knowledge_claim=claim,
    )


def _classify(
    gap_map: GapMap,
    competency_id: str,
    answer: StructuredAnswer | None,
    *,
    evidence_id: str,
    skipped: bool = False,
    message: str | None = MESSAGE,
) -> Classification:
    gap = next(gap for gap in gap_map.gaps if gap.competency_id == competency_id)
    return classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=answer,
        evidence=(),
        sources={} if message is None else {CURRENT_MESSAGE_SOURCE_ID: message},
        evidence_id=evidence_id,
        skipped=skipped,
        min_evidence_words_for_level=MIN_WORDS,
        max_follow_ups=MAX_FOLLOW_UPS,
    )


# ---------------------------------------------------------------- RN-502: a fixed scenario


@dataclass(frozen=True, kw_only=True)
class _ResumeProposal:
    letter: str
    proposed_level: int
    indicator_id: str | None
    excerpt: str


@dataclass(frozen=True, kw_only=True)
class _ScenarioAnswer:
    letter: str
    answer: StructuredAnswer | None
    skipped: bool = False


SCENARIO_PROPOSALS = (
    # Level 1: the indicator caps the proposed level.
    _ResumeProposal(
        letter="A",
        proposed_level=3,
        indicator_id="IND-FIC-A-1",
        excerpt=factories.SYNTHETIC_SENTENCES[0],
    ),
    # Level 1: the short excerpt caps it (RN-303).
    _ResumeProposal(letter="B", proposed_level=3, indicator_id="IND-FIC-B-3", excerpt="Python"),
    # Level 0: a stage 1 generic indicator is not in the target matrix (RN-304).
    _ResumeProposal(
        letter="C",
        proposed_level=2,
        indicator_id="GEN_2",
        excerpt=factories.SYNTHETIC_SENTENCES[3],
    ),
    # Level 2.
    _ResumeProposal(
        letter="H",
        proposed_level=2,
        indicator_id="IND-FIC-H-2",
        excerpt=factories.SYNTHETIC_SENTENCES[1],
    ),
)

SCENARIO_ANSWERS = (
    # Step 2: INFORMATION at level 3.
    _ScenarioAnswer(
        letter="D",
        answer=_answer(
            "D", example=factories.example(), proposed_level=3, indicator_id="IND-FIC-D-3"
        ),
    ),
    # Step 3: COMPETENCY at level 2, above the resume's level 1.
    _ScenarioAnswer(
        letter="B",
        answer=_answer(
            "B", example=factories.example(), proposed_level=2, indicator_id="IND-FIC-B-2"
        ),
    ),
    # Step 4: EVIDENCE.
    _ScenarioAnswer(
        letter="A",
        answer=_answer("A", has_example=False, excerpt="sei sim", claim=KnowledgeClaim.YES),
    ),
    # Step 5: COMPETENCY without a level.
    _ScenarioAnswer(
        letter="E",
        answer=_answer("E", has_example=False, excerpt="não sei", claim=KnowledgeClaim.NO),
    ),
    # Step 6: UNCLASSIFIED, with a follow-up.
    _ScenarioAnswer(letter="F", answer=_answer("F", has_example=False, excerpt="depende")),
    # Step 1: PENDING.
    _ScenarioAnswer(letter="G", answer=None, skipped=True),
    # Step 3 with level 0: an indicator of another competency.
    _ScenarioAnswer(
        letter="H",
        answer=_answer(
            "H", example=factories.example(), proposed_level=3, indicator_id="IND-FIC-A-3"
        ),
    ),
    # Step 3 with level 0: a generic indicator.
    _ScenarioAnswer(
        letter="C",
        answer=_answer("C", example=factories.example(), proposed_level=2, indicator_id="GEN_2"),
    ),
)

_ITEM_KINDS: Mapping[GapType, tuple[PlanItemType, ...]] = {
    GapType.INFORMATION: (PlanItemType.RESUME_ADJUSTMENT,),
    GapType.EVIDENCE: (PlanItemType.PROOF,),
    GapType.COMPETENCY: (PlanItemType.STUDY, PlanItemType.PROOF),
}
"""Test stand-in for stage 7: the item types each gap type yields. PENDING and UNCLASSIFIED
gaps yield none here."""


@dataclass(frozen=True, kw_only=True)
class _ScenarioResult:
    gap_map: GapMap
    assessments: dict[str, CompetencyAssessment]
    items: tuple[AllocatableItem, ...]
    hours: Mapping[str, Fraction]


def _permuted[T](values: Sequence[T], order: Sequence[int] | None) -> list[T]:
    if order is None:
        return list(values)
    assert sorted(order) == list(range(len(values))), "the order must permute every input"
    return [values[i] for i in order]


def _resume_assessments(
    proposal_order: Sequence[int] | None = None,
) -> dict[str, CompetencyAssessment]:
    """The scenario's resume proposals accepted against the matrix: an assessment for each level
    of 1 or above, linked to the valid evidence (RN-301, RN-304)."""
    assessments: dict[str, CompetencyAssessment] = {}
    for proposal in _permuted(SCENARIO_PROPOSALS, proposal_order):
        competency_id = _competency_id(proposal.letter)
        accepted = accept_level_in_matrix(
            MATRIX,
            competency_id,
            proposed_level=proposal.proposed_level,
            indicator_id=proposal.indicator_id,
            evidence=(_resume_evidence(f"ev-cv-{proposal.letter}", proposal.excerpt),),
            sources=RESUME_SOURCES,
            min_evidence_words_for_level=MIN_WORDS,
        )
        if accepted.level >= 1:
            assessments[competency_id] = CompetencyAssessment(
                competency_id=competency_id,
                current_level=accepted.level,
                evidence_ids=tuple(item.id for item in accepted.valid_evidence),
                indicator_id=proposal.indicator_id,
            )
    return assessments


@functools.cache
def _baseline() -> _ScenarioResult:
    """The scenario with every input in its written order, computed once."""
    return _run_scenario()


def _run_scenario(
    *,
    proposal_order: Sequence[int] | None = None,
    assessment_order: Sequence[int] | None = None,
    answer_order: Sequence[int] | None = None,
    item_order: Sequence[int] | None = None,
) -> _ScenarioResult:
    """The fixed synthetic scenario, with each list of inputs in the order given."""
    assessments = _resume_assessments(proposal_order)
    gap_map = compute_gaps(MATRIX, RUNG, _permuted(list(assessments.values()), assessment_order))
    for scenario_answer in _permuted(SCENARIO_ANSWERS, answer_order):
        competency_id = _competency_id(scenario_answer.letter)
        classification = _classify(
            gap_map,
            competency_id,
            scenario_answer.answer,
            evidence_id=f"ev-msg-{scenario_answer.letter}",
            skipped=scenario_answer.skipped,
        )
        gap_map, assessments = apply_classification(
            gap_map, assessments, competency_id, classification, MATRIX
        )
    items = tuple(
        AllocatableItem(
            id=f"item-{gap.competency_id}-{position}",
            kind=kind,
            competency_id=gap.competency_id,
            importance=gap.importance,
            distance=gap.distance,
            gap_order=gap.order,
            position_in_group=position,
        )
        for gap in gap_map.gaps
        for position, kind in enumerate(_ITEM_KINDS.get(gap.kind, ()), start=1)
    )
    ordered_items = tuple(_permuted(items, item_order))
    hours = distribute_hours(
        ordered_items,
        weekly_hours=WEEKLY_HOURS,
        horizon_weeks=PARAMETERS.horizon_weeks,
        importance_weight=PARAMETERS.importance_weight,
    )
    return _ScenarioResult(
        gap_map=gap_map, assessments=assessments, items=ordered_items, hours=hours
    )


def scenario_output() -> str:
    """The scenario's result in a canonical form: JSON with Fractions as strings.

    Gaps keep the map's order, the assessments are sorted by ID and the hours keep the items'
    order. It also carries a hash of a fixed text, to show that the hash seed did change.
    """
    result = _run_scenario()
    return json.dumps(
        {
            "gaps": [
                {
                    "competency_id": gap.competency_id,
                    "order": gap.order,
                    "kind": gap.kind.value,
                    "current_level": gap.current_level,
                    "expected_level": gap.expected_level,
                    "distance": gap.distance,
                    "priority": gap.priority.value,
                    "follow_ups": gap.follow_ups,
                }
                for gap in result.gap_map.gaps
            ],
            "assessments": [
                {
                    "competency_id": assessment.competency_id,
                    "current_level": assessment.current_level,
                    "evidence_ids": list(assessment.evidence_ids),
                    "indicator_id": assessment.indicator_id,
                }
                for _, assessment in sorted(result.assessments.items())
            ],
            "items": [[item.id, item.kind.value] for item in result.items],
            "hours": [[item_id, str(hours)] for item_id, hours in result.hours.items()],
            "text_hash": hash("gradus"),
        },
        sort_keys=True,
    )


def _output_with_hash_seed(seed: int) -> dict[str, object]:
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = str(seed)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(BACKEND_DIR / "src"), str(BACKEND_DIR), *filter(None, [env.get("PYTHONPATH")])]
    )
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            "from tests.domain.test_properties import scenario_output; print(scenario_output())",
        ],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    output: dict[str, object] = json.loads(completed.stdout)
    return output


def test_rn502_scenario_goes_through_every_step_of_the_chain() -> None:
    """The fixed scenario reaches every classification path, so the RN-502 tests below compare a
    result where levels, types and hours all came from the chain."""
    result = _run_scenario()
    kinds = {gap.competency_id: gap.kind for gap in result.gap_map.gaps}
    assert kinds == {
        "COMP-FIC-A": GapType.EVIDENCE,
        "COMP-FIC-B": GapType.COMPETENCY,
        "COMP-FIC-C": GapType.COMPETENCY,
        "COMP-FIC-D": GapType.INFORMATION,
        "COMP-FIC-E": GapType.COMPETENCY,
        "COMP-FIC-F": GapType.UNCLASSIFIED,
        "COMP-FIC-G": GapType.PENDING,
        "COMP-FIC-H": GapType.COMPETENCY,
    }
    levels = {key: value.current_level for key, value in result.assessments.items()}
    assert levels == {"COMP-FIC-A": 1, "COMP-FIC-B": 2, "COMP-FIC-D": 3, "COMP-FIC-H": 2}
    assert result.assessments["COMP-FIC-B"].evidence_ids == ("ev-cv-B", "ev-msg-B")
    assert sum(result.hours.values()) == WEEKLY_HOURS * PARAMETERS.horizon_weeks
    assert all(hours > 0 for hours in result.hours.values())


def test_rn502_same_result_with_different_pythonhashseed() -> None:
    first = _output_with_hash_seed(0)
    second = _output_with_hash_seed(1)
    assert first.pop("text_hash") != second.pop("text_hash"), "the hash seed did not change"
    assert first == second
    assert first == {
        key: value for key, value in json.loads(scenario_output()).items() if key != "text_hash"
    }


@given(data=st.data())
def test_rn502_property_result_does_not_depend_on_input_order(data: st.DataObject) -> None:
    baseline = _baseline()
    item_order = data.draw(st.permutations(range(len(baseline.items))), label="item_order")
    permuted = _run_scenario(
        proposal_order=data.draw(st.permutations(range(len(SCENARIO_PROPOSALS)))),
        assessment_order=data.draw(st.permutations(range(len(_resume_assessments())))),
        answer_order=data.draw(st.permutations(range(len(SCENARIO_ANSWERS)))),
        item_order=item_order,
    )
    assert permuted.gap_map == baseline.gap_map
    assert permuted.assessments == baseline.assessments
    assert dict(permuted.hours) == dict(baseline.hours)
    # The hours come back in the order the items were given (RN-610).
    assert list(permuted.hours) == [
        baseline.items[i].id for i in item_order if baseline.items[i].id in baseline.hours
    ]


# ---------------------------------------------------------------- RN-301: an inventing LLM

_MESSAGE_WORDS = MESSAGE.split(" ")
_RESUME_WORDS = RESUME_TEXT.split()
_ABSENT_MESSAGE = (
    "Implantei um cluster fictício de alta disponibilidade sem nenhuma falha registrada"
)
_ABSENT_RESUME = "Liderei a área fictícia Ômega com orçamento próprio por cinco anos seguidos"


def _indicator(letter: str, kind: str | None, n: int) -> str | None:
    """A proposed indicator: of the competency, of another one, nonexistent, generic or None."""
    other = LETTERS[(LETTERS.index(letter) + 1) % len(LETTERS)]
    return {
        "own": f"IND-FIC-{letter}-{n}",
        "other": f"IND-FIC-{other}-{n}",
        "missing": f"IND-FIC-Z-{n}",
        "generic": f"GEN_{n}",
        None: None,
    }[kind]


_INDICATOR_KINDS = st.sampled_from(["own", "own", "own", "other", "missing", "generic", None])


@st.composite
def _excerpts(draw: st.DrawFn, words: list[str], absent: str) -> str:
    """An excerpt like an LLM's: a piece of the source (long or too short, case changed or not),
    an altered piece, an absent text, blank, or anything."""
    start = draw(st.integers(0, len(words) - 1))
    size = draw(st.integers(1, len(words) - start))
    piece = " ".join(words[start : start + size])
    kind = draw(
        st.sampled_from(
            ["piece", "piece", "whole", "whole", "upper", "altered", "absent", "blank", "any"]
        )
    )
    if kind == "whole":
        return " ".join(words)
    if kind == "upper":
        return piece.upper()
    if kind == "altered":
        return piece[:-1] + ("x" if piece[-1] != "x" else "y")
    if kind == "absent":
        return absent
    if kind == "blank":
        return draw(st.sampled_from(["", "   ", "—"]))
    if kind == "any":
        return draw(st.text(max_size=30))
    return piece


@st.composite
def _resume_evidence_lists(draw: st.DrawFn, letter: str) -> tuple[Evidence, ...]:
    """Up to two pieces of resume evidence, with the positions an LLM might report."""
    evidence: list[Evidence] = []
    for k in range(draw(st.integers(0, 2))):
        excerpt = draw(_excerpts(_RESUME_WORDS, _ABSENT_RESUME))
        found = RESUME_TEXT.find(excerpt) if excerpt else -1
        position_kind = draw(st.sampled_from(["found", "found", "shifted", "random"]))
        if position_kind != "random" and found >= 0:
            start = found + (draw(st.sampled_from([-1, 1])) if position_kind == "shifted" else 0)
            start = max(start, 0)
            end = start + max(len(excerpt), 1)
        else:
            start = draw(st.integers(0, len(RESUME_TEXT)))
            end = start + draw(st.integers(1, 80))
        origin = draw(st.sampled_from([EvidenceOrigin.RESUME] * 3 + [EvidenceOrigin.CONVERSATION]))
        evidence.append(
            Evidence(
                id=f"ev-cv-{letter}-{k}",
                origin=origin,
                excerpt=excerpt,
                source_id=draw(st.sampled_from([RESUME_SOURCE_ID] * 3 + ["resume-other"])),
                start=start,
                end=end,
            )
        )
    return tuple(evidence)


@dataclass(frozen=True, kw_only=True)
class _ResumeSpec:
    letter: str
    proposed_level: int
    indicator_id: str | None
    evidence: tuple[Evidence, ...]


@st.composite
def _resume_specs(draw: st.DrawFn) -> tuple[_ResumeSpec, ...]:
    letters = draw(st.lists(st.sampled_from(LETTERS), unique=True, max_size=len(LETTERS)))
    return tuple(
        _ResumeSpec(
            letter=letter,
            proposed_level=draw(st.integers(0, 4)),
            indicator_id=_indicator(letter, draw(_INDICATOR_KINDS), draw(st.integers(1, 4))),
            evidence=draw(_resume_evidence_lists(letter)),
        )
        for letter in letters
    )


_EXAMPLES = st.sampled_from(
    [
        factories.example(),
        factories.example(),
        factories.example(context=ExampleContext.PERSONAL_PROJECT),
        factories.example(context=ExampleContext.COURSE),
        factories.example(result="   "),
        None,
    ]
)


@dataclass(frozen=True, kw_only=True)
class _AnswerSpec:
    letter: str
    answer: StructuredAnswer | None
    skipped: bool
    message_present: bool


@st.composite
def _answer_specs(draw: st.DrawFn) -> tuple[_AnswerSpec, ...]:
    """Answers about any competency, gap or not, in any order and possibly repeated (a follow-up
    or a check-in asks the same gap again), some for another competency than the gap's."""
    specs: list[_AnswerSpec] = []
    for _ in range(draw(st.integers(1, 10))):
        letter = draw(st.sampled_from(LETTERS))
        answer = None
        if draw(st.integers(0, 9)) > 0:
            answer_letter = letter
            if draw(st.integers(0, 14)) == 0:
                answer_letter = draw(st.sampled_from(LETTERS.replace(letter, "")))
            answer = _answer(
                answer_letter,
                excerpt=draw(_excerpts(_MESSAGE_WORDS, _ABSENT_MESSAGE)),
                has_example=draw(st.sampled_from([True, True, True, False])),
                example=draw(_EXAMPLES),
                proposed_level=draw(st.integers(0, 4)),
                indicator_id=_indicator(letter, draw(_INDICATOR_KINDS), draw(st.integers(1, 4))),
                claim=draw(st.sampled_from(KnowledgeClaim)),
            )
        specs.append(
            _AnswerSpec(
                letter=letter,
                answer=answer,
                skipped=draw(st.integers(0, 9)) == 0,
                message_present=draw(st.integers(0, 9)) > 0,
            )
        )
    return tuple(specs)


@dataclass(kw_only=True)
class _ChainOutcome:
    gap_map: GapMap
    assessments: dict[str, CompetencyAssessment]
    registry: dict[str, tuple[Evidence, TextSource]] = field(default_factory=dict)
    """Every piece of evidence the chain produced, with the source it was checked against."""
    applied_levels: list[int] = field(default_factory=list)
    """Accepted levels of 1 or above that `apply_classification` received."""


def _register(outcome: _ChainOutcome, accepted: AcceptedLevel, source: TextSource) -> None:
    for item in accepted.valid_evidence:
        assert item.id not in outcome.registry, f"evidence ID {item.id} produced twice"
        outcome.registry[item.id] = (item, source)


def _run_chain(
    resume_specs: Sequence[_ResumeSpec], rung_id: str, answer_specs: Sequence[_AnswerSpec]
) -> _ChainOutcome:
    """Resume proposals, then gaps, then each answer classified and applied, as the use cases
    will do it. Only the combinations the API documents as programming errors are not applied,
    and each of them must raise `ValueError`."""
    assessments: dict[str, CompetencyAssessment] = {}
    resume_source = RESUME_SOURCES[RESUME_SOURCE_ID]
    resume_accepted: list[AcceptedLevel] = []
    for spec in resume_specs:
        competency_id = _competency_id(spec.letter)
        accepted = accept_level_in_matrix(
            MATRIX,
            competency_id,
            proposed_level=spec.proposed_level,
            indicator_id=spec.indicator_id,
            evidence=spec.evidence,
            sources=RESUME_SOURCES,
            min_evidence_words_for_level=MIN_WORDS,
        )
        resume_accepted.append(accepted)
        if accepted.level >= 1:
            assessments[competency_id] = CompetencyAssessment(
                competency_id=competency_id,
                current_level=accepted.level,
                evidence_ids=tuple(item.id for item in accepted.valid_evidence),
                indicator_id=spec.indicator_id,
            )
    outcome = _ChainOutcome(
        gap_map=compute_gaps(MATRIX, rung_id, list(assessments.values())),
        assessments=assessments,
    )
    for accepted in resume_accepted:
        _register(outcome, accepted, resume_source)
    message_source = TextSource(origin=EvidenceOrigin.CONVERSATION, text=MESSAGE)
    for number, spec in enumerate(answer_specs):
        competency_id = _competency_id(spec.letter)
        gap = next((g for g in outcome.gap_map.gaps if g.competency_id == competency_id), None)
        if gap is None:
            continue  # not a gap: nothing is asked
        arguments = {
            "gap_map": outcome.gap_map,
            "competency_id": competency_id,
            "answer": spec.answer,
            "evidence_id": f"ev-msg-{number}",
            "skipped": spec.skipped,
            "message": MESSAGE if spec.message_present else None,
        }
        if spec.answer is not None and spec.answer.competency_id != competency_id:
            # Documented programming error: an answer for another competency.
            with pytest.raises(ValueError, match="another competency"):
                _classify(**arguments)  # type: ignore[arg-type]
            continue
        classification = _classify(**arguments)  # type: ignore[arg-type]
        if gap.kind is GapType.INFORMATION:
            # Documented programming error: RN-705 only asks PENDING or UNCLASSIFIED again.
            with pytest.raises(ValueError, match="RN-705"):
                apply_classification(
                    outcome.gap_map, outcome.assessments, competency_id, classification, MATRIX
                )
            continue
        for accepted in classification.accepted_evidence:
            _register(outcome, accepted, message_source)
        if classification.accepted_level is not None and classification.accepted_level >= 1:
            outcome.applied_levels.append(classification.accepted_level)
        outcome.gap_map, outcome.assessments = apply_classification(
            outcome.gap_map, outcome.assessments, competency_id, classification, MATRIX
        )
    return outcome


def _rn301_violations(outcome: _ChainOutcome, matrix: Matrix) -> list[str]:
    """RN-301, RN-302, RN-303 and RN-304 over the chain's result: what is wrong, or nothing."""
    violations: list[str] = []
    for competency_id, assessment in outcome.assessments.items():
        unknown = [i for i in assessment.evidence_ids if i not in outcome.registry]
        if unknown:
            violations.append(f"{competency_id}: evidence the chain never produced: {unknown}")
        if assessment.current_level < 1:
            continue
        linked = [outcome.registry[i] for i in assessment.evidence_ids if i in outcome.registry]
        if not linked:
            violations.append(f"{competency_id}: level {assessment.current_level} without evidence")
        for item, source in linked:
            if not verify_excerpt(source.text, item.excerpt, item.start, item.end):
                violations.append(f"{competency_id}: {item.id} is not in its source")
            if reason_not_to_support(item, {item.source_id: source}) is not None:
                violations.append(f"{competency_id}: {item.id} does not support a level")
        only_short = all(count_words(item.excerpt) < MIN_WORDS for item, _ in linked)
        if linked and only_short and assessment.current_level > SHORT_EXCERPT_CAP:
            violations.append(
                f"{competency_id}: level {assessment.current_level} from short evidence only"
            )
        located = (
            None
            if assessment.indicator_id is None
            else matrix.locate_indicator(assessment.indicator_id)
        )
        if located is None or located[0].id != competency_id:
            violations.append(
                f"{competency_id}: indicator {assessment.indicator_id!r} is not of the competency"
            )
        elif located[1] < assessment.current_level:
            violations.append(
                f"{competency_id}: indicator {assessment.indicator_id} is below level "
                f"{assessment.current_level}"
            )
    for gap in outcome.gap_map.gaps:
        assessment = outcome.assessments.get(gap.competency_id)
        assessed = 0 if assessment is None else assessment.current_level
        if gap.current_level != assessed:
            violations.append(
                f"{gap.competency_id}: map level {gap.current_level}, assessed {assessed}"
            )
    return violations


@given(
    resume_specs=_resume_specs(),
    rung_id=st.sampled_from(["RUNG-FIC-1", "RUNG-FIC-2"]),
    answer_specs=_answer_specs(),
)
def test_rn301_property_chain_never_assigns_a_level_without_valid_evidence(
    resume_specs: tuple[_ResumeSpec, ...], rung_id: str, answer_specs: tuple[_AnswerSpec, ...]
) -> None:
    outcome = _run_chain(resume_specs, rung_id, answer_specs)
    for level in sorted(set(outcome.applied_levels)):
        event(f"conversation level {level} applied")
    # Steer the search towards answers whose level reaches the assessments, so that the check
    # below is not vacuous.
    target(float(max(outcome.applied_levels, default=0)), label="highest applied level")
    assert _rn301_violations(outcome, MATRIX) == []


def test_rn301_chain_applies_conversation_levels_and_checks_them() -> None:
    """Deterministic companion of the property: the chain does apply levels of 1 or above from
    the conversation (steps 2 and 3), on top of resume levels, and the checker accepts them."""
    resume = (
        _ResumeSpec(
            letter="B",
            proposed_level=3,
            indicator_id="IND-FIC-B-3",
            evidence=(_resume_evidence("ev-cv-B-0", "Python"),),
        ),
    )
    answers = (
        _AnswerSpec(
            letter="D",
            answer=_answer(
                "D", example=factories.example(), proposed_level=3, indicator_id="IND-FIC-D-3"
            ),
            skipped=False,
            message_present=True,
        ),
        _AnswerSpec(
            letter="B",
            answer=_answer(
                "B",
                excerpt=" ".join(_MESSAGE_WORDS[3:12]).upper(),
                example=factories.example(),
                proposed_level=2,
                indicator_id="IND-FIC-B-2",
            ),
            skipped=False,
            message_present=True,
        ),
    )
    outcome = _run_chain(resume, RUNG, answers)
    assert outcome.applied_levels == [3, 2]
    assert outcome.assessments["COMP-FIC-D"].current_level == 3
    assert outcome.assessments["COMP-FIC-B"].current_level == 2
    assert outcome.assessments["COMP-FIC-B"].evidence_ids == ("ev-cv-B-0", "ev-msg-1")
    # The stored excerpt is the literal piece of the message, not the LLM's upper-cased text.
    stored, _ = outcome.registry["ev-msg-1"]
    assert stored.excerpt == " ".join(_MESSAGE_WORDS[3:12])
    assert _rn301_violations(outcome, MATRIX) == []


def test_rn301_checker_catches_a_level_the_chain_did_not_justify() -> None:
    """The checker is not vacuous: a level with invented evidence, an indicator of another
    competency or one below the level, or a map that disagrees, is reported."""
    outcome = _run_chain((), RUNG, ())
    outcome.assessments = {
        "COMP-FIC-A": CompetencyAssessment(
            competency_id="COMP-FIC-A",
            current_level=2,
            evidence_ids=("ev-invented",),
            indicator_id="IND-FIC-B-2",
        ),
        "COMP-FIC-B": CompetencyAssessment(
            competency_id="COMP-FIC-B",
            current_level=3,
            evidence_ids=("ev-cv-B",),
            indicator_id="IND-FIC-B-2",
        ),
    }
    short = _resume_evidence("ev-cv-B", "Python")
    outcome.registry["ev-cv-B"] = (short, RESUME_SOURCES[RESUME_SOURCE_ID])
    violations = _rn301_violations(outcome, MATRIX)
    assert any("never produced" in v for v in violations)
    assert any("without evidence" in v for v in violations)
    assert any("not of the competency" in v for v in violations)
    assert any("below level" in v for v in violations)
    assert any("short evidence only" in v for v in violations)
    assert any("map level" in v for v in violations)
