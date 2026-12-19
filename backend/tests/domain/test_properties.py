"""Cross-cutting properties of the domain chain (RN-301, RN-502, RN-610; task 01.24).

The chain is the one the use cases will assemble: resume evidence accepted against the target
matrix (`accept_level_in_matrix`), gaps (`compute_gaps`), stage 3 answers classified
(`classify_answer`) and applied (`apply_classification`), and hours distributed over items derived
from the resulting gaps (`distribute_hours`, RN-610 steps 1, 2 and 5).

- RN-502: the result is the same in processes with different `PYTHONHASHSEED` values, and it does
  not depend on the order of the inputs.
- RN-301: whatever an inventing LLM proposes (levels, indicators, excerpts, source IDs,
  examples), every assessment with level 1 or above has evidence that checks against its source
  and an indicator of the competency, in the matrix, at that level or above. The checker is
  written from the text of RN-301 to RN-305, without the production functions it verifies.

All data is synthetic (RN-901): the resume sentences and the first message come from
`factories`; the second message and its example are made up here.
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
from hypothesis import event, example, given, target
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.allocation import AllocatableItem, distribute_hours
from gradus.domain.evidence import (
    TextSource,
    accept_level_in_matrix,
    locate_excerpt,
    normalize_text,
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
MATRIX = factories.complete_curated_matrix(12)
LETTERS = "ABCDEFGH"
"""Competencies the RN-301 property proposes levels and answers for; the scenario uses all 12."""
RUNG = "RUNG-FIC-2"
WEEKLY_HOURS = 10

RESUME_SOURCE_ID = "resume-session-1"
RESUME_TEXT = "\n".join(factories.SYNTHETIC_SENTENCES)
RESUME_SOURCE = TextSource(origin=EvidenceOrigin.RESUME, text=RESUME_TEXT)
RESUME_SOURCES = {RESUME_SOURCE_ID: RESUME_SOURCE}
MESSAGE = factories.SYNTHETIC_MESSAGE
MESSAGE_2 = (
    "Na unidade fictícia Delta os turnos ficavam descobertos, montei uma escala rotativa e "
    "nenhum plantão ficou vazio"
)
EXAMPLE_2 = factories.example(
    situation="Os turnos da unidade fictícia Delta ficavam descobertos",
    action="Montou uma escala rotativa",
    result="Nenhum plantão ficou vazio",
)
"""Example that summarizes `MESSAGE_2`, with no fact that is not in it."""

BACKEND_DIR = Path(__file__).resolve().parents[2]
"""The backend folder, found from this file: the subprocess runs there and imports `gradus` from
`src` and the fixtures from `tests`, like pytest's `pythonpath` setting."""


def _competency_id(letter: str) -> str:
    return f"COMP-FIC-{letter}"


def _sources_for(message: str | None) -> dict[str, TextSource]:
    """The fixed sources in force at a step of the chain, keyed by `source_id`: the resume and,
    while an answer is classified, that answer's message. The RN-301 checker looks every piece
    of evidence up here by its own `source_id`."""
    sources = dict(RESUME_SOURCES)
    if message is not None:
        sources[CURRENT_MESSAGE_SOURCE_ID] = TextSource(
            origin=EvidenceOrigin.CONVERSATION, text=message
        )
    return sources


def _resume_evidence(
    evidence_id: str, excerpt: str, *, source_id: str = RESUME_SOURCE_ID
) -> Evidence:
    """Resume evidence at the excerpt's literal position in `RESUME_TEXT`."""
    start = RESUME_TEXT.index(excerpt)
    return Evidence(
        id=evidence_id,
        origin=EvidenceOrigin.RESUME,
        excerpt=excerpt,
        source_id=source_id,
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
    message: str = MESSAGE


# At RUNG-FIC-2 the priority follows the importance (A, D, G, J HIGH; B, E, H, K MEDIUM; C, F,
# I, L LOW) and the expected level is 2 for A, C, E, G, I, K and 3 for B, D, F, H, J, L. The
# scenario ends with four ties of priority and distance ({A, D, G, J}, {E, K}, {B, H} and
# {C, I, L}), and the gaps reach them after being reordered: D starts ahead of A (distance 3),
# B ahead of E and K, F ahead of C, I and L. Only the matrix order breaks those ties (RN-505).

SCENARIO_PROPOSALS = (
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
    # Level 1: the short excerpt caps it (RN-303).
    _ResumeProposal(letter="J", proposed_level=2, indicator_id="IND-FIC-J-2", excerpt="Python"),
    # Level 1: the indicator caps the proposed level.
    _ResumeProposal(
        letter="L",
        proposed_level=3,
        indicator_id="IND-FIC-L-1",
        excerpt=factories.SYNTHETIC_SENTENCES[0],
    ),
)

SCENARIO_ANSWERS = (
    # Step 2: INFORMATION at level 3.
    _ScenarioAnswer(
        letter="F",
        answer=_answer(
            "F", example=factories.example(), proposed_level=3, indicator_id="IND-FIC-F-3"
        ),
    ),
    # Step 3: COMPETENCY at level 2, above the resume's level 1.
    _ScenarioAnswer(
        letter="B",
        answer=_answer(
            "B", example=factories.example(), proposed_level=2, indicator_id="IND-FIC-B-2"
        ),
    ),
    # Step 3: COMPETENCY at level 1 (short excerpt, RN-303), from another message.
    _ScenarioAnswer(
        letter="D",
        answer=_answer(
            "D",
            excerpt="uma escala rotativa",
            example=EXAMPLE_2,
            proposed_level=3,
            indicator_id="IND-FIC-D-3",
        ),
        message=MESSAGE_2,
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
    _ScenarioAnswer(letter="K", answer=_answer("K", has_example=False, excerpt="depende")),
    # Step 6 twice: the follow-up (RN-511), then PENDING once the follow-ups are used up.
    _ScenarioAnswer(letter="J", answer=_answer("J", has_example=False, excerpt="depende")),
    _ScenarioAnswer(letter="J", answer=None),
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

SCENARIO_GAP_ORDER = ("A", "D", "G", "J", "E", "K", "B", "H", "C", "I", "L", "F")
"""RN-505 on the scenario's final map: priority, larger distance, then matrix order in each tie."""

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
    """The fixed synthetic scenario, with each list of inputs in the order given.

    The evidence ID of an answer is its position in `SCENARIO_ANSWERS`, so it does not change
    when the answers are permuted."""
    assessments = _resume_assessments(proposal_order)
    gap_map = compute_gaps(MATRIX, RUNG, _permuted(list(assessments.values()), assessment_order))
    for number, scenario_answer in _permuted(list(enumerate(SCENARIO_ANSWERS)), answer_order):
        competency_id = _competency_id(scenario_answer.letter)
        classification = _classify(
            gap_map,
            competency_id,
            scenario_answer.answer,
            evidence_id=f"ev-msg-{number}",
            skipped=scenario_answer.skipped,
            message=scenario_answer.message,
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

    Gaps keep the map's order, the assessments are sorted by ID and the items and their hours
    keep the order of the map. It also carries a hash of a fixed text, to show that the hash seed
    did change.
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


HASH_SEEDS = (0, 1, 2, 3)


def _outputs_with_hash_seeds(seeds: Sequence[int]) -> list[dict[str, object]]:
    """`scenario_output()` in one fresh process per seed, run side by side."""
    processes = []
    for seed in seeds:
        env = dict(os.environ)
        env["PYTHONHASHSEED"] = str(seed)
        env["PYTHONPATH"] = os.pathsep.join(
            [str(BACKEND_DIR / "src"), str(BACKEND_DIR), *filter(None, [env.get("PYTHONPATH")])]
        )
        processes.append(
            subprocess.Popen(
                [
                    sys.executable,
                    "-c",
                    "from tests.domain.test_properties import scenario_output; "
                    "print(scenario_output())",
                ],
                cwd=BACKEND_DIR,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        )
    outputs: list[dict[str, object]] = []
    for process in processes:
        stdout, stderr = process.communicate(timeout=120)
        assert process.returncode == 0, stderr
        outputs.append(json.loads(stdout))
    return outputs


def test_rn502_scenario_goes_through_every_step_of_the_chain() -> None:
    """The fixed scenario reaches every classification path, step 6 ending in PENDING once the
    follow-ups are used up included, so the RN-502 tests below compare a result where levels,
    types, order and hours all came from the chain."""
    result = _run_scenario()
    gaps = {gap.competency_id: gap for gap in result.gap_map.gaps}
    assert {key: gap.kind for key, gap in gaps.items()} == {
        "COMP-FIC-A": GapType.EVIDENCE,
        "COMP-FIC-B": GapType.COMPETENCY,
        "COMP-FIC-C": GapType.COMPETENCY,
        "COMP-FIC-D": GapType.COMPETENCY,
        "COMP-FIC-E": GapType.COMPETENCY,
        "COMP-FIC-F": GapType.INFORMATION,
        "COMP-FIC-G": GapType.PENDING,
        "COMP-FIC-H": GapType.COMPETENCY,
        "COMP-FIC-I": GapType.UNCLASSIFIED,
        "COMP-FIC-J": GapType.PENDING,
        "COMP-FIC-K": GapType.UNCLASSIFIED,
        "COMP-FIC-L": GapType.UNCLASSIFIED,
    }
    assert (gaps["COMP-FIC-J"].follow_ups, gaps["COMP-FIC-K"].follow_ups) == (MAX_FOLLOW_UPS, 1)
    levels = {key: value.current_level for key, value in result.assessments.items()}
    assert levels == {
        "COMP-FIC-B": 2,
        "COMP-FIC-D": 1,
        "COMP-FIC-F": 3,
        "COMP-FIC-H": 2,
        "COMP-FIC-J": 1,
        "COMP-FIC-L": 1,
    }
    assert result.assessments["COMP-FIC-B"].evidence_ids == ("ev-cv-B", "ev-msg-1")
    assert result.assessments["COMP-FIC-D"].evidence_ids == ("ev-msg-2",)
    # Four ties of priority and distance, each broken by the matrix order (RN-505).
    assert [gap.competency_id for gap in result.gap_map.gaps] == [
        _competency_id(letter) for letter in SCENARIO_GAP_ORDER
    ]
    ties: dict[tuple[str, int], list[str]] = {}
    for gap in result.gap_map.gaps:
        ties.setdefault((gap.priority.value, gap.distance), []).append(gap.competency_id)
    assert sorted(len(group) for group in ties.values() if len(group) > 1) == [2, 2, 3, 4]
    assert sum(result.hours.values()) == WEEKLY_HOURS * PARAMETERS.horizon_weeks
    assert all(hours > 0 for hours in result.hours.values())


def test_rn502_same_result_with_different_pythonhashseed() -> None:
    """The real check of hash-order independence: fresh processes, one per fixed seed."""
    outputs = _outputs_with_hash_seeds(HASH_SEEDS)
    text_hashes = {output.pop("text_hash") for output in outputs}
    assert len(text_hashes) == len(HASH_SEEDS), "the hash seed did not change"
    first, *others = outputs
    for seed, output in zip(HASH_SEEDS[1:], others, strict=True):
        assert output == first, f"PYTHONHASHSEED={seed} differs from {HASH_SEEDS[0]}"
    gaps = first["gaps"]
    assert isinstance(gaps, list)
    assert [gap["competency_id"] for gap in gaps] == [
        _competency_id(letter) for letter in SCENARIO_GAP_ORDER
    ]
    # Secondary: the subprocesses ran the same scenario as this process.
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
def _level_and_indicator(draw: st.DrawFn, letter: str) -> tuple[int, str | None]:
    """A proposed level and the indicator cited for it, often at that same level."""
    level = draw(st.integers(0, 4))
    n = draw(st.sampled_from([max(level, 1), max(level, 1), 1, 2, 3, 4]))
    return level, _indicator(letter, draw(_INDICATOR_KINDS), n)


@st.composite
def _excerpts(draw: st.DrawFn, source_text: str, absent: str, *, faithful: bool = False) -> str:
    """An excerpt like an LLM's: a piece of one line of the source (long or too short, case
    changed or not), the whole source, an altered piece, an absent text, blank, or anything.
    A faithful excerpt is only a piece, upper-cased or not, or the whole source."""
    words = draw(st.sampled_from(source_text.split("\n"))).split(" ")
    start = draw(st.integers(0, len(words) - 1))
    size = draw(st.one_of(st.integers(1, len(words) - start), st.just(len(words) - start)))
    piece = " ".join(words[start : start + size])
    kinds = ["piece", "piece", "piece", "whole", "upper"]
    if not faithful:
        kinds += ["altered", "absent", "blank", "any"]
    kind = draw(st.sampled_from(kinds))
    if kind == "whole":
        return source_text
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
    """Up to two pieces of resume evidence, with the positions, origin and source ID an LLM
    might report: right, shifted, random, or under another source. Half of them are faithful (a
    piece of the resume at a position where it is, labeled RESUME under the resume's source ID),
    so that resume levels 1 to 4 are reached regularly."""
    evidence: list[Evidence] = []
    for k in range(draw(st.sampled_from([0, 1, 1, 1, 2]))):
        faithful = draw(st.booleans())
        excerpt = draw(_excerpts(RESUME_TEXT, _ABSENT_RESUME, faithful=faithful))
        occurrences = locate_excerpt(RESUME_TEXT, excerpt)
        position_kind = (
            "found" if faithful else draw(st.sampled_from(["found", "shifted", "random"]))
        )
        if position_kind != "random" and occurrences:
            start, end = draw(st.sampled_from(occurrences))
            if position_kind == "shifted":
                shift = draw(st.sampled_from([-1, 1]))
                start, end = max(start + shift, 0), max(end + shift, 1)
        else:
            start = draw(st.integers(0, len(RESUME_TEXT)))
            end = start + draw(st.integers(1, 80))
        origin, source_id = EvidenceOrigin.RESUME, RESUME_SOURCE_ID
        if not faithful:
            origin = draw(st.sampled_from(EvidenceOrigin))
            source_id = draw(
                st.sampled_from([RESUME_SOURCE_ID, "resume-other", CURRENT_MESSAGE_SOURCE_ID])
            )
        evidence.append(
            Evidence(
                id=f"ev-cv-{letter}-{k}",
                origin=origin,
                excerpt=excerpt,
                source_id=source_id,
                start=start,
                end=max(end, start + 1),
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
    specs = []
    for letter in letters:
        level, indicator_id = draw(_level_and_indicator(letter))
        specs.append(
            _ResumeSpec(
                letter=letter,
                proposed_level=level,
                indicator_id=indicator_id,
                evidence=draw(_resume_evidence_lists(letter)),
            )
        )
    return tuple(specs)


_EXAMPLES = st.sampled_from(
    [
        factories.example(),
        EXAMPLE_2,
        factories.example(context=ExampleContext.PERSONAL_PROJECT),
        factories.example(context=ExampleContext.COURSE),
        factories.example(context=ExampleContext.OTHER),
        factories.example(result="   "),
        None,
    ]
)


@dataclass(frozen=True, kw_only=True)
class _AnswerSpec:
    letter: str
    answer: StructuredAnswer | None
    skipped: bool
    message: str | None
    """The anonymized message of this answer; None when the source is missing."""


@st.composite
def _answer_specs(draw: st.DrawFn) -> tuple[_AnswerSpec, ...]:
    """Answers about any competency, gap or not, in any order and possibly repeated (a follow-up
    or a check-in asks the same gap again), each with its own message, some for another
    competency than the gap's."""
    specs: list[_AnswerSpec] = []
    for _ in range(draw(st.integers(1, 10))):
        letter = draw(st.sampled_from(LETTERS))
        message = draw(st.sampled_from([MESSAGE] * 5 + [MESSAGE_2] * 4 + [None]))
        answer = None
        if draw(st.integers(0, 9)) > 0:
            answer_letter = letter
            if draw(st.integers(0, 14)) == 0:
                answer_letter = draw(st.sampled_from(LETTERS.replace(letter, "")))
            level, indicator_id = draw(_level_and_indicator(letter))
            answer = _answer(
                answer_letter,
                excerpt=draw(_excerpts(message or MESSAGE, _ABSENT_MESSAGE)),
                has_example=draw(st.sampled_from([True, True, True, False])),
                example=draw(_EXAMPLES),
                proposed_level=level,
                indicator_id=indicator_id,
                claim=draw(st.sampled_from(KnowledgeClaim)),
            )
        specs.append(
            _AnswerSpec(
                letter=letter,
                answer=answer,
                skipped=draw(st.integers(0, 9)) == 0,
                message=message,
            )
        )
    return tuple(specs)


@dataclass(kw_only=True)
class _ChainOutcome:
    gap_map: GapMap
    assessments: dict[str, CompetencyAssessment]
    registry: dict[str, tuple[Evidence, Mapping[str, TextSource]]] = field(default_factory=dict)
    """Every piece of evidence the chain accepted, with the fixed sources (`_sources_for`) in
    force at the step that produced it. The checker looks the evidence up there by its own
    `source_id`, never by the source the test thinks produced it."""
    resume_levels: list[int] = field(default_factory=list)
    """Accepted resume levels of 1 or above."""
    applied_levels: list[int] = field(default_factory=list)
    """Accepted levels of 1 or above that `apply_classification` received."""


def _register(
    outcome: _ChainOutcome, valid_evidence: Sequence[Evidence], sources: Mapping[str, TextSource]
) -> None:
    for item in valid_evidence:
        assert item.id not in outcome.registry, f"evidence ID {item.id} produced twice"
        outcome.registry[item.id] = (item, sources)


def _run_chain(
    resume_specs: Sequence[_ResumeSpec], rung_id: str, answer_specs: Sequence[_AnswerSpec]
) -> _ChainOutcome:
    """Resume proposals, then gaps, then each answer classified and applied, as the use cases
    will do it. Only the combinations the API documents as programming errors are not applied,
    and each of them must raise `ValueError`."""
    assessments: dict[str, CompetencyAssessment] = {}
    resume_evidence: list[Evidence] = []
    resume_levels: list[int] = []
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
        resume_evidence.extend(accepted.valid_evidence)
        if accepted.level >= 1:
            resume_levels.append(accepted.level)
            assessments[competency_id] = CompetencyAssessment(
                competency_id=competency_id,
                current_level=accepted.level,
                evidence_ids=tuple(item.id for item in accepted.valid_evidence),
                indicator_id=spec.indicator_id,
            )
    outcome = _ChainOutcome(
        gap_map=compute_gaps(MATRIX, rung_id, list(assessments.values())),
        assessments=assessments,
        resume_levels=resume_levels,
    )
    _register(outcome, resume_evidence, _sources_for(None))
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
            "message": spec.message,
        }
        if spec.answer is not None and spec.answer.competency_id != competency_id:
            # Documented programming error: an answer for another competency.
            with pytest.raises(ValueError, match="another competency"):
                _classify(**arguments)  # type: ignore[arg-type]
            continue
        classification = _classify(**arguments)  # type: ignore[arg-type]
        if gap.kind is GapType.INFORMATION:
            # Documented programming error: `apply_classification` refuses only INFORMATION
            # gaps. The property explores a superset of the states RN-705 reaches on purpose:
            # it also answers COMPETENCY and EVIDENCE gaps again, not only PENDING or
            # UNCLASSIFIED ones.
            with pytest.raises(ValueError, match="RN-705"):
                apply_classification(
                    outcome.gap_map, outcome.assessments, competency_id, classification, MATRIX
                )
            continue
        for accepted in classification.accepted_evidence:
            _register(outcome, accepted.valid_evidence, _sources_for(spec.message))
        if classification.accepted_level is not None and classification.accepted_level >= 1:
            outcome.applied_levels.append(classification.accepted_level)
        outcome.gap_map, outcome.assessments = apply_classification(
            outcome.gap_map, outcome.assessments, competency_id, classification, MATRIX
        )
    return outcome


# The checker below is written from the text of the rules, not with the production functions it
# verifies (`verify_excerpt`, `reason_not_to_support`, `example_supports_level`, `count_words`,
# `Matrix.locate_indicator`). Only `normalize_text`, RN-302's normalization, is reused.

_RN305_CONTEXTS = frozenset(
    {
        ExampleContext.WORK,
        ExampleContext.INTERNSHIP,
        ExampleContext.VOLUNTEERING,
        ExampleContext.PERSONAL_PROJECT,
    }
)
"""RN-305: the example contexts that support a level."""
_RN303_SHORT_CAP = 1
"""RN-303: the highest level that short evidence supports."""


def _evidence_problem(item: Evidence, sources: Mapping[str, TextSource]) -> str | None:
    """RN-302 and RN-305 for one piece of evidence: what is wrong with it, or None."""
    source = sources.get(item.source_id)
    if source is None:
        return f"source {item.source_id!r} is unknown"
    if source.origin is not item.origin:
        return (
            f"source {item.source_id!r} is {source.origin.value}, the evidence {item.origin.value}"
        )
    if not 0 <= item.start < item.end <= len(source.text):
        return "positions outside its source"
    piece = source.text[item.start : item.end]
    if not any(character.isalnum() for character in piece):
        return "excerpt without a letter or digit"
    if item.origin is EvidenceOrigin.CONVERSATION:
        # The stored excerpt is the literal piece of the message (RN-302).
        if item.excerpt != piece:
            return "excerpt is not the literal piece of its message"
        example = item.example
        if example is None:
            return "conversation evidence without an example"
        if not all(text.strip() for text in (example.situation, example.action, example.result)):
            return "example without situation, action or result"
        if example.context not in _RN305_CONTEXTS:
            return f"example context {example.context.value} does not support a level"
    elif normalize_text(piece).strip() != normalize_text(item.excerpt).strip():
        return "excerpt is not at its positions"
    return None


def _indicator_level(matrix: Matrix, competency_id: str, indicator_id: str | None) -> int | None:
    """RN-304: the level of the indicator among the competency's own, or None."""
    for competency in matrix.competencies:
        if competency.id != competency_id:
            continue
        for level, indicators in competency.indicators.items():
            if any(indicator.id == indicator_id for indicator in indicators):
                return level
    return None


def _rn301_violations(outcome: _ChainOutcome, matrix: Matrix) -> list[str]:
    """RN-301, RN-302, RN-303, RN-304 and RN-305 over the chain's result: what is wrong, or
    nothing."""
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
        for item, sources in linked:
            problem = _evidence_problem(item, sources)
            if problem is not None:
                violations.append(f"{competency_id}: {item.id}: {problem}")
        only_short = all(len(item.excerpt.split()) < MIN_WORDS for item, _ in linked)
        if linked and only_short and assessment.current_level > _RN303_SHORT_CAP:
            violations.append(
                f"{competency_id}: level {assessment.current_level} from short evidence only"
            )
        level = _indicator_level(matrix, competency_id, assessment.indicator_id)
        if level is None:
            violations.append(
                f"{competency_id}: indicator {assessment.indicator_id!r} is not of the competency"
            )
        elif level < assessment.current_level:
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


def _wrong_source_specs() -> tuple[_ResumeSpec, ...]:
    """Resume evidence whose excerpt is valid at its positions, under a source ID that is not
    the resume's: unknown, and the current message's."""
    return (
        _ResumeSpec(
            letter="A",
            proposed_level=2,
            indicator_id="IND-FIC-A-2",
            evidence=(
                _resume_evidence(
                    "ev-cv-A-0", factories.SYNTHETIC_SENTENCES[0], source_id="resume-other"
                ),
            ),
        ),
        _ResumeSpec(
            letter="B",
            proposed_level=3,
            indicator_id="IND-FIC-B-3",
            evidence=(
                _resume_evidence(
                    "ev-cv-B-0",
                    factories.SYNTHETIC_SENTENCES[1],
                    source_id=CURRENT_MESSAGE_SOURCE_ID,
                ),
            ),
        ),
    )


_COURSE_ANSWER = _AnswerSpec(
    letter="C",
    answer=_answer(
        "C",
        example=factories.example(context=ExampleContext.COURSE),
        proposed_level=2,
        indicator_id="IND-FIC-C-2",
    ),
    skipped=False,
    message=MESSAGE,
)
"""A complete example from a course, with a valid excerpt and the competency's indicator."""


@given(
    resume_specs=_resume_specs(),
    rung_id=st.sampled_from(["RUNG-FIC-1", "RUNG-FIC-2"]),
    answer_specs=_answer_specs(),
)
@example(resume_specs=_wrong_source_specs(), rung_id=RUNG, answer_specs=())
@example(resume_specs=(), rung_id=RUNG, answer_specs=(_COURSE_ANSWER,))
def test_rn301_property_chain_never_assigns_a_level_without_valid_evidence(
    resume_specs: tuple[_ResumeSpec, ...], rung_id: str, answer_specs: tuple[_AnswerSpec, ...]
) -> None:
    outcome = _run_chain(resume_specs, rung_id, answer_specs)
    for level in sorted(set(outcome.resume_levels)):
        event(f"resume level {level} accepted")
    for level in sorted(set(outcome.applied_levels)):
        event(f"conversation level {level} applied")
    # Steer the search towards proposals whose level reaches the assessments, so that the check
    # below is not vacuous.
    target(
        float(len(set(outcome.resume_levels)) + len(set(outcome.applied_levels))),
        label="distinct accepted levels",
    )
    assert _rn301_violations(outcome, MATRIX) == []


def test_rn301_chain_applies_resume_and_conversation_levels_and_checks_them() -> None:
    """Deterministic companion of the property: the chain does accept resume levels up to 4 and
    apply levels of 1 or above from the conversation (steps 2 and 3), and the checker accepts
    them."""
    whole = _resume_evidence("ev-cv-A-0", RESUME_TEXT)
    resume = (
        _ResumeSpec(
            letter="A",
            proposed_level=4,
            indicator_id="IND-FIC-A-4",
            evidence=(whole,),
        ),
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
            message=MESSAGE,
        ),
        _AnswerSpec(
            letter="B",
            answer=_answer(
                "B",
                excerpt=MESSAGE_2.split(",")[0].upper(),
                example=EXAMPLE_2,
                proposed_level=2,
                indicator_id="IND-FIC-B-2",
            ),
            skipped=False,
            message=MESSAGE_2,
        ),
    )
    outcome = _run_chain(resume, RUNG, answers)
    assert outcome.resume_levels == [4, 1]
    assert outcome.applied_levels == [3, 2]
    assert outcome.assessments["COMP-FIC-A"].current_level == 4
    assert outcome.assessments["COMP-FIC-D"].current_level == 3
    assert outcome.assessments["COMP-FIC-B"].current_level == 2
    assert outcome.assessments["COMP-FIC-B"].evidence_ids == ("ev-cv-B-0", "ev-msg-1")
    # The stored excerpt is the literal piece of its message, not the LLM's upper-cased text,
    # and the evidence is looked up in that answer's message.
    stored, sources = outcome.registry["ev-msg-1"]
    assert stored.excerpt == MESSAGE_2.split(",")[0]
    assert sources[CURRENT_MESSAGE_SOURCE_ID].text == MESSAGE_2
    assert _rn301_violations(outcome, MATRIX) == []


def test_rn301_checker_catches_a_level_the_chain_did_not_justify() -> None:
    """The checker is not vacuous: a level with invented evidence, evidence under an unknown
    source or one of another origin, off its positions, with an example that does not support a
    level or not literal, an indicator of another competency or one below the level, or a map
    that disagrees, is reported."""
    outcome = _run_chain((), RUNG, ())

    def assess(letter: str, level: int, evidence_id: str, indicator: str) -> None:
        competency_id = _competency_id(letter)
        outcome.assessments[competency_id] = CompetencyAssessment(
            competency_id=competency_id,
            current_level=level,
            evidence_ids=(evidence_id,),
            indicator_id=indicator,
        )

    resume_only = _sources_for(None)
    with_message = _sources_for(MESSAGE)
    assess("A", 2, "ev-invented", "IND-FIC-B-2")
    assess("B", 3, "ev-short", "IND-FIC-B-2")
    outcome.registry["ev-short"] = (_resume_evidence("ev-short", "Python"), resume_only)
    sentence = factories.SYNTHETIC_SENTENCES[0]
    assess("C", 1, "ev-other-id", "IND-FIC-C-1")
    outcome.registry["ev-other-id"] = (
        _resume_evidence("ev-other-id", sentence, source_id="resume-other"),
        resume_only,
    )
    assess("D", 1, "ev-other-origin", "IND-FIC-D-1")
    outcome.registry["ev-other-origin"] = (
        _resume_evidence("ev-other-origin", sentence, source_id=CURRENT_MESSAGE_SOURCE_ID),
        with_message,
    )
    assess("E", 1, "ev-shifted", "IND-FIC-E-1")
    shifted = _resume_evidence("ev-shifted", sentence)
    outcome.registry["ev-shifted"] = (
        Evidence(
            id="ev-shifted",
            origin=EvidenceOrigin.RESUME,
            excerpt=sentence,
            source_id=RESUME_SOURCE_ID,
            start=shifted.start + 1,
            end=shifted.end + 1,
        ),
        resume_only,
    )

    def conversation(evidence_id: str, excerpt: str, context: ExampleContext) -> Evidence:
        return Evidence(
            id=evidence_id,
            origin=EvidenceOrigin.CONVERSATION,
            excerpt=excerpt,
            source_id=CURRENT_MESSAGE_SOURCE_ID,
            start=0,
            end=len(MESSAGE),
            example=factories.example(context=context),
        )

    assess("F", 1, "ev-course", "IND-FIC-F-1")
    outcome.registry["ev-course"] = (
        conversation("ev-course", MESSAGE, ExampleContext.COURSE),
        with_message,
    )
    assess("G", 1, "ev-upper", "IND-FIC-G-1")
    outcome.registry["ev-upper"] = (
        conversation("ev-upper", MESSAGE.upper(), ExampleContext.WORK),
        with_message,
    )
    violations = _rn301_violations(outcome, MATRIX)
    expected = {
        "never produced": "COMP-FIC-A",
        "without evidence": "COMP-FIC-A",
        "not of the competency": "COMP-FIC-A",
        "below level": "COMP-FIC-B",
        "short evidence only": "COMP-FIC-B",
        "'resume-other' is unknown": "COMP-FIC-C",
        "is CONVERSATION, the evidence RESUME": "COMP-FIC-D",
        "not at its positions": "COMP-FIC-E",
        "COURSE does not support": "COMP-FIC-F",
        "not the literal piece": "COMP-FIC-G",
        "map level": "COMP-FIC-A",
    }
    for text, competency_id in expected.items():
        assert any(text in v and competency_id in v for v in violations), (text, violations)
