"""Plan: the 90-day plan's deterministic structure (section 9 of the rules; stage 7).

Task 01.11 brings the horizon (RN-603) and task 07.3 the items: resume adjustments (RN-604,
RN-512), proofs (RN-605) and study (RN-606), each pointing to its competency and evidence
(RN-602). Which items exist and their order are decided here, from the gap map and the accepted
evidence, never by an LLM (RN-502, RN-601); the text fields are written later (07.12 to 07.14)
and the hours and weeks of PROOF and STUDY items come from 07.4. Section 13 parameters
(`HORIZON_WEEKS`, `MAX_RESUME_ADJUSTMENTS`, `MAX_TOPICS_PER_GAP`) reach the domain as keyword
arguments. Task 07.2 brings the "to confirm" list (RN-609, RN-513), the strengths that enter the
plan (RN-506) and the formal requirements block (RN-608, RN-408). Task 07.5 assembles the
whole `Plan` from those pieces and a scheduling function (`assemble_plan`) and lays it out in the
template's sections, as fixed text keys and IDs (`sections`, RN-601). Standard library only.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import Final, Protocol, cast

from gradus.domain.evidence import AcceptedLevel
from gradus.domain.gaps import GapMap, priority_rank, strengths
from gradus.domain.models import (
    CompetencyAssessment,
    ContentLanguage,
    EvidenceOrigin,
    Gap,
    GapType,
    Goal,
    Matrix,
    MatrixSource,
    Plan,
    PlanItem,
    PlanItemStatus,
    PlanItemType,
    PlanRequirement,
    RequirementStatus,
    Topic,
)

WEEKS_PER_MONTH: Final = 4
"""RN-603: the factor written in the rule (`deadline_months` × 4), not a section 13 parameter."""


def _require_positive_int(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be an integer of at least 1: {value!r}")
    return value


def compute_horizon_weeks(deadline_months: int, *, horizon_weeks: int) -> int:
    """RN-603: `horizon_weeks` = min(`HORIZON_WEEKS`, `deadline_months` × 4).

    The deadline only shortens the horizon; it is never judged (RN-401). Both values are
    integers of at least 1, otherwise `ValueError`.
    """
    deadline = _require_positive_int("deadline_months", deadline_months)
    horizon = _require_positive_int("horizon_weeks", horizon_weeks)
    return min(horizon, deadline * WEEKS_PER_MONTH)


# ---------------------------------------------------------------- plan items (task 07.3)

UNWRITTEN_TEXT: Final = "UNWRITTEN"
"""Placeholder for `PlanItem.text` before the writing (07.12 to 07.14) fills it in.

The plan asks for the text fields to stay empty in 07.3, but `PlanItem.text` must be a non-empty
text (07.1). This marker is not a translation key and holds nothing of the person; the writing
always replaces it, with the LLM's text or the item's neutral template (RN-808).
"""


def is_written(item: PlanItem) -> bool:
    """Whether the item's text was written (by the LLM or as the neutral template, RN-808).

    An item fresh from 07.3 carries `UNWRITTEN_TEXT`, and so does every item of a freshly
    assembled plan (07.5). `sections`, the template that reaches the person, refuses an
    unwritten item; the use case (07.27) writes them all first.
    """
    return item.text != UNWRITTEN_TEXT


_ID_SEPARATOR: Final = ":"
_KINDS_WITH_ACCEPTED_EVIDENCE: Final = frozenset({GapType.INFORMATION, GapType.COMPETENCY})


def _collection(name: str, values: object) -> tuple[object, ...]:
    if isinstance(values, str) or not isinstance(values, Iterable):
        raise ValueError(f"{name} must be a collection, not {type(values).__name__}")
    return tuple(values)


def _require_gap_map(gap_map: object) -> GapMap:
    if not isinstance(gap_map, GapMap):
        raise ValueError(f"gap_map must be a GapMap: {type(gap_map).__name__}")
    return gap_map


def _evidence_by_competency(assessments: object) -> dict[str, tuple[str, ...]]:
    """RN-602: each competency's assessment evidence; a repeated assessment is an error."""
    evidence: dict[str, tuple[str, ...]] = {}
    for assessment in _collection("assessments", assessments):
        if not isinstance(assessment, CompetencyAssessment):
            raise ValueError(
                f"assessments only accepts CompetencyAssessment: {type(assessment).__name__}"
            )
        if assessment.competency_id in evidence:
            raise ValueError(f"repeated assessment of {assessment.competency_id!r}")
        evidence[assessment.competency_id] = assessment.evidence_ids
    return evidence


def _new_item(
    kind: PlanItemType, item_id: str, competency_id: str, evidence_ids: tuple[str, ...]
) -> PlanItem:
    """An item as it comes out of 07.3: not started, unwritten, without resources.

    A RESUME_ADJUSTMENT stays in week 1 without hours (RN-604); PROOF and STUDY items have no
    schedule until 07.4. `proof_type_id` is None until the writing chooses it (07.13).
    """
    week = 1 if kind is PlanItemType.RESUME_ADJUSTMENT else None
    return PlanItem(
        id=item_id,
        kind=kind,
        competency_id=competency_id,
        evidence_ids=evidence_ids,
        text=UNWRITTEN_TEXT,
        done_criterion=None,
        weekly_hours=None,
        start_week=week,
        end_week=week,
        resources=(),
        status=PlanItemStatus.NOT_STARTED,
        proof_type_id=None,
        neutral_text=False,
    )


def _item_id(kind: PlanItemType, *parts: str) -> str:
    """RN-502: the item ID depends only on what the item is, never on the input's order.

    The parts are joined with ":", so a part that holds ":" could make two items share an ID;
    such an ID is a `ValueError`.
    """
    for part in parts:
        if _ID_SEPARATOR in part:
            raise ValueError(f"an ID used in a plan item ID must not contain ':': {part!r}")
    return _ID_SEPARATOR.join((kind.value, *parts))


def adjustment_items(
    accepted_evidence: Iterable[tuple[str, AcceptedLevel]],
    gap_map: GapMap,
    *,
    max_resume_adjustments: int,
) -> tuple[PlanItem, ...]:
    """RN-604 and RN-512: one RESUME_ADJUSTMENT item per accepted conversation evidence.

    `accepted_evidence` holds, in the order the interview produced them, pairs of the classified
    gap's `competency_id` and the classification's `AcceptedLevel` (`Classification.
    accepted_evidence`, RN-510 steps 2 and 3). By Q-01-6 (A), only a level of 1 or above is
    accepted: an `AcceptedLevel` at level 0 gives no item. The item is generated even when the gap
    remains (RN-512, step 3 of RN-510).

    At most `max_resume_adjustments` items, the highest-priority ones (RN-604): by the gap's
    place in the map, which is RN-505's order (priority, then distance, then matrix order, as
    `sort_gaps` left it), then by the order the evidence came in. The items come out in that
    order, in week 1 and without hours (RN-604), each pointing to its competency and its
    conversation evidence (RN-602).

    Programming errors (`ValueError`):

    - a competency that is not a gap in the map. Only a classified gap produces accepted
      evidence; after a goal change (RN-514) the evidence kept for the old matrix must be filtered
      or translated to the new map's competencies by the use case before this call;
    - a gap whose type is not INFORMATION or COMPETENCY: only RN-510 steps 2 and 3 accept
      evidence;
    - resume evidence (RN-512 is about conversation evidence), a repeated evidence ID, an ID
      holding ":" (see the item IDs), or a limit that is not an integer of at least 1.
    """
    gap_map = _require_gap_map(gap_map)
    limit = _require_positive_int("max_resume_adjustments", max_resume_adjustments)
    place = {gap.competency_id: i for i, gap in enumerate(gap_map.gaps)}
    kinds = {gap.competency_id: gap.kind for gap in gap_map.gaps}
    candidates: list[tuple[int, int, str, str]] = []
    seen: set[str] = set()
    for pair in _collection("accepted_evidence", accepted_evidence):
        if not (isinstance(pair, tuple) and len(pair) == 2):
            raise ValueError("accepted_evidence must hold (competency_id, AcceptedLevel) pairs")
        competency_id, accepted = pair
        if not isinstance(accepted, AcceptedLevel):
            raise ValueError(
                f"accepted evidence must be an AcceptedLevel: {type(accepted).__name__}"
            )
        if competency_id not in place:
            raise ValueError(
                f"accepted evidence for {competency_id!r}, which is not a gap in the map; after "
                "a goal change (RN-514) the use case must filter or translate the pairs first"
            )
        if kinds[competency_id] not in _KINDS_WITH_ACCEPTED_EVIDENCE:
            raise ValueError(
                f"RN-510: accepted evidence for the {kinds[competency_id]} gap of "
                f"{competency_id!r}; only steps 2 (INFORMATION) and 3 (COMPETENCY) accept evidence"
            )
        if accepted.level < 1:  # Q-01-6 (A): with level 0 the evidence is not accepted.
            continue
        for evidence in accepted.valid_evidence:
            if evidence.origin is not EvidenceOrigin.CONVERSATION:
                raise ValueError("RN-512: only conversation evidence becomes a resume adjustment")
            if evidence.id in seen:
                raise ValueError(f"repeated accepted evidence id: {evidence.id!r}")
            seen.add(evidence.id)
            candidates.append((place[competency_id], len(candidates), competency_id, evidence.id))
    chosen = sorted(candidates)[:limit]
    return tuple(
        _new_item(
            PlanItemType.RESUME_ADJUSTMENT,
            _item_id(PlanItemType.RESUME_ADJUSTMENT, competency_id, evidence_id),
            competency_id,
            (evidence_id,),
        )
        for _, _, competency_id, evidence_id in chosen
    )


def _gaps_of_kind(gap_map: GapMap, kind: GapType) -> tuple[Gap, ...]:
    return tuple(gap for gap in gap_map.gaps if gap.kind is kind)


def proof_items(
    gap_map: GapMap, assessments: Iterable[CompetencyAssessment]
) -> tuple[PlanItem, ...]:
    """RN-605: one PROOF item per EVIDENCE gap, in the map's order (RN-505).

    Each item points to its competency and to the evidence of the competency's assessment, when
    there is any (RN-602). The proof type is chosen by the writing (07.13), so `proof_type_id`
    stays None; hours and weeks come from 07.4. A repeated assessment is a `ValueError`.
    """
    gap_map = _require_gap_map(gap_map)
    evidence = _evidence_by_competency(assessments)
    return tuple(
        _new_item(
            PlanItemType.PROOF,
            _item_id(PlanItemType.PROOF, gap.competency_id),
            gap.competency_id,
            evidence.get(gap.competency_id, ()),
        )
        for gap in _gaps_of_kind(gap_map, GapType.EVIDENCE)
    )


def _topics_by_competency(topics: object, gap_map: GapMap) -> dict[str, list[Topic]]:
    in_map = {gap.competency_id for gap in gap_map.gaps}
    grouped: dict[str, list[Topic]] = {}
    seen: set[tuple[str, object]] = set()
    for topic in _collection("topics", topics):
        if not isinstance(topic, Topic):
            raise ValueError(f"topics only accepts Topic: {type(topic).__name__}")
        if topic.competency_id not in in_map:
            raise ValueError(f"topic of {topic.competency_id!r}, which is not a gap in the map")
        for key in (
            (topic.competency_id, topic.position),
            (topic.competency_id, topic.indicator_id),
        ):
            if key in seen:
                raise ValueError(f"repeated topic of {topic.competency_id!r}: {key[1]!r}")
            seen.add(key)
        grouped.setdefault(topic.competency_id, []).append(topic)
    return grouped


def study_items(
    gap_map: GapMap,
    topics: Iterable[Topic],
    assessments: Iterable[CompetencyAssessment],
    *,
    max_topics_per_gap: int,
) -> tuple[PlanItem, ...]:
    """RN-606: for each COMPETENCY gap, one STUDY item per topic, up to `max_topics_per_gap`.

    The topics come in as ready data (their origin is 07.17, Q-07-1 (c)); a gap takes its topics
    by `position` and the first `max_topics_per_gap` of them. The items come out in the map's
    order (RN-505), then by position. Each item points to its competency and to the evidence of
    the competency's assessment, when there is any (RN-602); hours and weeks come from 07.4.

    Policy for topics of other gaps: only COMPETENCY gaps generate STUDY items. Topics of a gap
    of any other type (PENDING and UNCLASSIFIED, which go to "to confirm" by RN-609, EVIDENCE and
    INFORMATION) are ignored without error, so the caller may pass the topics of the whole map.

    Programming errors (`ValueError`): a COMPETENCY gap without any topic (07.17 derives at least
    one per COMPETENCY gap; none is a bug upstream), a topic of a competency that is not a gap in
    the map, two topics of the same competency with the same position or indicator, an ID
    holding ":", a repeated assessment, or a limit that is not an integer of at least 1.
    """
    gap_map = _require_gap_map(gap_map)
    limit = _require_positive_int("max_topics_per_gap", max_topics_per_gap)
    grouped = _topics_by_competency(topics, gap_map)
    evidence = _evidence_by_competency(assessments)
    items: list[PlanItem] = []
    for gap in _gaps_of_kind(gap_map, GapType.COMPETENCY):
        chosen = sorted(grouped.get(gap.competency_id, ()), key=lambda topic: topic.position)
        if not chosen:
            raise ValueError(
                f"RN-606: the COMPETENCY gap of {gap.competency_id!r} has no topic; 07.17 must "
                "derive at least one"
            )
        for topic in chosen[:limit]:
            items.append(
                _new_item(
                    PlanItemType.STUDY,
                    _item_id(PlanItemType.STUDY, gap.competency_id, topic.indicator_id),
                    gap.competency_id,
                    evidence.get(gap.competency_id, ()),
                )
            )
    return tuple(items)


# ------------------------------------- "to confirm", strengths and requirements (task 07.2)

_UNRESOLVED_KINDS: Final = frozenset({GapType.PENDING, GapType.UNCLASSIFIED})
_PERSON_STATUSES: Final = frozenset(
    {RequirementStatus.HAVE, RequirementStatus.DO_NOT_HAVE, RequirementStatus.IN_PROGRESS}
)


def competencies_to_confirm(gap_map: GapMap) -> tuple[str, ...]:
    """RN-609 and RN-513: the PENDING and UNCLASSIFIED gaps, by priority (HIGH, MEDIUM, LOW).

    Called with the map as the interview left it, these are the gaps not resolved at its end
    (RN-513). Only competency IDs come out: "to confirm" has no hours and no item, so it stays
    outside the track (RN-609); `proof_items` and `study_items` generate nothing for these gaps.

    Within a priority level the order is the map's; 07.6 sorts by the full RN-505 order
    (Q-01-10 (A)).
    """
    gaps = [gap for gap in _require_gap_map(gap_map).gaps if gap.kind in _UNRESOLVED_KINDS]
    ranked = sorted(enumerate(gaps), key=lambda pair: (priority_rank(pair[1].priority), pair[0]))
    return tuple(gap.competency_id for _, gap in ranked)


def plan_strengths(
    matrix: Matrix, gap_map: GapMap, assessments: Iterable[CompetencyAssessment]
) -> tuple[str, ...]:
    """RN-506: the strengths that enter the plan, exactly the stage 1 set (`gaps.strengths`).

    The set becomes a tuple in the matrix's competency order, so the same inputs always give the
    same plan (RN-502). That order is provisional: the display order of Q-01-10 (A) (priority,
    then position in the matrix) is applied by 07.6. Errors as in `gaps.strengths`.
    """
    chosen = strengths(matrix, gap_map, assessments)
    return tuple(competency.id for competency in matrix.competencies if competency.id in chosen)


def plan_requirements(matrix: Matrix) -> tuple[PlanRequirement, ...]:
    """RN-608 and RN-408: the target matrix's formal requirements, all NOT_PROVIDED.

    One entry per `Matrix.formal_requirements`, in the matrix's order; the official source stays
    in the matrix's `FormalRequirement` (which requires it), found by `requirement_id`. The
    status is never deduced (RN-608): this function receives only the matrix, never the resume
    or the profile; only the person changes it (`mark_requirement`). A DRAFT matrix has no
    requirements (RN-408), so it gives an empty block, and the plan shows the notice instead
    (`shows_draft_requirements_notice`); a DRAFT that lists any is a `ValueError`.
    """
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")
    if matrix.source is MatrixSource.DRAFT and matrix.formal_requirements:
        raise ValueError(
            f"RN-408: the draft matrix {matrix.id} lists formal requirements; they come only "
            "from a curated matrix"
        )
    return tuple(
        PlanRequirement(requirement_id=requirement.id, status=RequirementStatus.NOT_PROVIDED)
        for requirement in matrix.formal_requirements
    )


def mark_requirement(plan: Plan, requirement_id: str, status: RequirementStatus) -> Plan:
    """RN-608: the person marks a requirement HAVE, DO_NOT_HAVE or IN_PROGRESS; a new Plan.

    Only that requirement's status changes; the plan received stays as it was. A requirement
    that is not in the plan is a `ValueError`. So is NOT_PROVIDED: the rule's literal reading is
    that it means "without an answer" and is not one of the person's marks (whether the person
    may clear an answer back to NOT_PROVIDED is issue #108).
    """
    if not isinstance(plan, Plan):
        raise ValueError(f"plan must be a Plan: {type(plan).__name__}")
    status = RequirementStatus(status)
    if status not in _PERSON_STATUSES:
        raise ValueError(
            f"RN-608: the person marks HAVE, DO_NOT_HAVE or IN_PROGRESS, not {status.value}"
        )
    if requirement_id not in {r.requirement_id for r in plan.requirements}:
        raise ValueError(f"requirement {requirement_id!r} is not in plan {plan.id}")
    return replace(
        plan,
        requirements=tuple(
            replace(r, status=status) if r.requirement_id == requirement_id else r
            for r in plan.requirements
        ),
    )


def shows_draft_requirements_notice(matrix: Matrix) -> bool:
    """RN-408: whether the plan shows the notice on formal requirements in place of the block.

    True exactly for a DRAFT matrix, which never lists requirements. A curated matrix without
    requirements shows neither the block's entries nor the notice. The notice's text is the
    fixed text key of 07.7, never written here.
    """
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")
    return matrix.source is MatrixSource.DRAFT


# ---------------------------------------------------------- plan assembly by template (07.5)

DRAFT_MATRIX_LABEL_KEY: Final = "plan.draft_matrix_label"
"""RN-407: the fixed text key of the label "Draft matrix, generated by AI" (07.7 catalog)."""

DRAFT_REQUIREMENTS_NOTICE_KEY: Final = "plan.draft_formal_requirements_notice"
"""RN-408: the fixed text key of the notice a draft shows in place of the requirements."""

FIXED_NOTICE_KEY: Final = "plan.fixed_notice"
"""RN-807: the fixed text key of the notice that closes the plan."""

NO_VERIFIED_RESOURCE_KEY: Final = "plan.no_verified_resource"
"""RN-607, step 7: the fixed text key of the note on a topic without an accepted link."""

_SECTION_TITLE_PREFIX: Final = "plan.sections."


class PlanSection(StrEnum):
    """RN-601: the plan template's sections, in the rule's order."""

    DRAFT_NOTICE = "DRAFT_NOTICE"
    FORMAL_REQUIREMENTS = "FORMAL_REQUIREMENTS"
    GAP_MAP = "GAP_MAP"
    STRENGTHS = "STRENGTHS"
    RESUME_ADJUSTMENTS = "RESUME_ADJUSTMENTS"
    PROOFS_TO_BUILD = "PROOFS_TO_BUILD"
    STUDY_TRACK = "STUDY_TRACK"
    TO_CONFIRM = "TO_CONFIRM"
    OVERVIEW = "OVERVIEW"
    FIXED_NOTICE = "FIXED_NOTICE"


_NOTICE_SECTIONS: Final = frozenset({PlanSection.DRAFT_NOTICE, PlanSection.FIXED_NOTICE})
"""The sections that are a notice text themselves, with no title (07.7 catalog)."""


@dataclass(frozen=True, kw_only=True)
class SectionEntry:
    """One line of a template section: the ID it shows and, when there is one, a note's key.

    `ref` is a requirement ID (formal requirements), a competency ID (strengths, to confirm,
    overview) or a plan item ID (adjustments, proofs, track). `note_key` is a fixed text key,
    never a text: today only `NO_VERIFIED_RESOURCE_KEY` (RN-607, step 7).
    """

    ref: str
    note_key: str | None = None


@dataclass(frozen=True, kw_only=True)
class Section:
    """RN-601: one section of the plan template, made only of IDs and fixed text keys.

    `title_key` is the section title's key (`plan.sections.<name>`), None for the two notice
    sections; `notice_key` is the key of a notice the section shows (RN-407 draft label, RN-408
    draft notice, RN-807 fixed notice). No literal text lives in the domain: the interface and
    the export read the keys from the catalog (RN-812, `TextCatalog`).
    """

    kind: PlanSection
    title_key: str | None
    notice_key: str | None
    entries: tuple[SectionEntry, ...]


@dataclass(frozen=True, kw_only=True)
class ItemSchedule:
    """What the scheduling returns to the assembly (RN-610, RN-611).

    `items` holds the scheduled PROOF and STUDY items, the ones received with only
    `weekly_hours`, `start_week` and `end_week` filled in; `overview` holds the IDs of the
    competencies whose gaps left the horizon whole, with all their items (#77, 01.29).
    """

    items: tuple[PlanItem, ...]
    overview: tuple[str, ...]


class ItemScheduler(Protocol):
    """RN-610: the scheduling of the PROOF and STUDY items, passed in to `assemble_plan`.

    In production it is 07.4's `schedule_items`, with the other section 13 parameters already
    bound (for example with `functools.partial`); in the tests, a fake. It is a pure function,
    not a port: assembly calls it once, with the items in RN-505 order.
    """

    def __call__(
        self,
        items: tuple[PlanItem, ...],
        gap_map: GapMap,
        *,
        weekly_hours: int,
        horizon_weeks: int,
    ) -> ItemSchedule: ...


def _checked_schedule(
    result: object, sent: tuple[PlanItem, ...], horizon_weeks: int
) -> tuple[dict[str, PlanItem], tuple[str, ...]]:
    """RN-610 and RN-611: the schedule may only fill in hours and weeks and move whole gaps out.

    Every item sent comes back scheduled (hours, and weeks with 1 <= start <= end <= the
    horizon), unchanged except for hours and weeks, or its
    competency is in the overview, and never both (#77). Anything else is a programming error
    of the scheduler (`ValueError`).
    """
    if not isinstance(result, ItemSchedule):
        raise ValueError(f"the scheduler must return an ItemSchedule: {type(result).__name__}")
    by_id = {item.id: item for item in sent}
    competencies = {item.competency_id for item in sent}
    overview = _collection("ItemSchedule.overview", result.overview)
    for competency_id in overview:
        if competency_id not in competencies:
            raise ValueError(
                f"the scheduler sent {competency_id!r} to the overview, but no item of it was sent"
            )
    leaving = set(overview)
    if len(leaving) != len(overview):
        raise ValueError("the scheduler repeated a competency in the overview")
    scheduled: dict[str, PlanItem] = {}
    for item in _collection("ItemSchedule.items", result.items):
        if not isinstance(item, PlanItem) or item.id not in by_id or item.id in scheduled:
            raise ValueError(f"the scheduler returned an item it did not receive: {item!r}")
        if item.weekly_hours is None:
            raise ValueError(f"the scheduler returned item {item.id} without hours")
        if not (
            item.start_week is not None
            and item.end_week is not None
            and 1 <= item.start_week <= item.end_week <= horizon_weeks
        ):
            raise ValueError(
                f"the scheduler returned item {item.id} with weeks {item.start_week} to "
                f"{item.end_week}, outside weeks 1 to {horizon_weeks} (RN-603)"
            )
        if replace(item, weekly_hours=None, start_week=None, end_week=None) != by_id[item.id]:
            raise ValueError(
                f"the scheduler changed item {item.id} beyond its hours and weeks (RN-601)"
            )
        if item.competency_id in leaving:
            raise ValueError(
                f"the scheduler kept item {item.id} of {item.competency_id!r}, which left to the "
                "overview; a gap leaves whole (#77)"
            )
        scheduled[item.id] = item
    for item in sent:
        if item.id not in scheduled and item.competency_id not in leaving:
            raise ValueError(
                f"the scheduler dropped item {item.id} without sending its gap to the overview"
            )
    return scheduled, cast(tuple[str, ...], overview)


def _require_same_matrix(matrix: object, goal: object, gap_map: GapMap) -> Matrix:
    """RN-410: the goal, the gap map and the matrix name the same matrix, version and rung."""
    if not isinstance(matrix, Matrix):
        raise ValueError(f"matrix must be a Matrix: {type(matrix).__name__}")
    if not isinstance(goal, Goal):
        raise ValueError(f"goal must be a Goal: {type(goal).__name__}")
    if (goal.matrix_id, goal.matrix_version) != (matrix.id, matrix.version):
        raise ValueError(
            f"RN-410: the goal names {goal.matrix_id} {goal.matrix_version}, but the matrix "
            f"received is {matrix.id} {matrix.version}"
        )
    if (gap_map.matrix_id, gap_map.matrix_version) != (matrix.id, matrix.version):
        raise ValueError(
            f"RN-410: the gap map was computed with {gap_map.matrix_id} "
            f"{gap_map.matrix_version}, but the matrix received is {matrix.id} {matrix.version}"
        )
    if goal.rung_id != gap_map.rung_id:
        raise ValueError(
            f"the goal's rung {goal.rung_id!r} is not the gap map's rung {gap_map.rung_id!r}"
        )
    return matrix


def assemble_plan(
    *,
    plan_id: str,
    account_id: str,
    version: int,
    created_at: datetime,
    goal: Goal,
    matrix: Matrix,
    gap_map: GapMap,
    profile_version: int,
    assessments: Iterable[CompetencyAssessment],
    accepted_evidence: Iterable[tuple[str, AcceptedLevel]],
    topics: Iterable[Topic],
    language: ContentLanguage,
    schedule_items: ItemScheduler,
    horizon_weeks: int,
    max_resume_adjustments: int,
    max_topics_per_gap: int,
) -> Plan:
    """RN-601, RN-602, RN-410, RN-407, RN-408 and RN-502: the plan's whole structure, by code.

    Which items exist and their order come from 07.3 (`adjustment_items`, `proof_items`,
    `study_items`), "to confirm", strengths and requirements from 07.2; the hours and weeks from
    `schedule_items` (RN-610), which receives only the PROOF and STUDY items (RN-610, step 1),
    the goal's `weekly_hours` and the RN-603 horizon (`compute_horizon_weeks` with the section 13
    `horizon_weeks`). No port and no LLM: the items come out unwritten (`UNWRITTEN_TEXT`, no
    `done_criterion`, no resources) and `prompt_versions` empty; the use case fills in the text
    fields and the resources later (07.27). The same inputs, in any order, give the same plan
    (RN-502). `created_at` comes from the caller (the `Clock` port lives in the use case).

    The plan records the matrix's `matrix_id` and `matrix_version` and the `profile_version`
    (RN-410), and `draft_matrix` for a DRAFT matrix (RN-407, RN-408). Items keep the order
    adjustments, proofs, study (RN-601), each in RN-505 order, and each points to its competency
    and evidence (RN-602). `overview` is the scheduler's (its order is 07.6's).

    Programming errors (`ValueError`), besides those of the 07.2 and 07.3 functions: a goal or
    gap map of another matrix, version or rung (RN-410); a schedule that changes anything but
    hours and weeks, keeps an item of a gap it sent to the overview, or drops an item without
    sending its gap there (#77). Open rule question #113 is not decided: when a competency that
    left to the overview also has a RESUME_ADJUSTMENT item, assembly refuses the case.
    """
    gap_map = _require_gap_map(gap_map)
    matrix = _require_same_matrix(matrix, goal, gap_map)
    assessments = cast(tuple[CompetencyAssessment, ...], _collection("assessments", assessments))
    horizon = compute_horizon_weeks(goal.deadline_months, horizon_weeks=horizon_weeks)
    adjustments = adjustment_items(
        accepted_evidence, gap_map, max_resume_adjustments=max_resume_adjustments
    )
    allocatable = (
        *proof_items(gap_map, assessments),
        *study_items(gap_map, topics, assessments, max_topics_per_gap=max_topics_per_gap),
    )
    scheduled, overview = _checked_schedule(
        schedule_items(allocatable, gap_map, weekly_hours=goal.weekly_hours, horizon_weeks=horizon),
        allocatable,
        horizon,
    )
    waiting = sorted({item.competency_id for item in adjustments} & set(overview))
    if waiting:
        raise ValueError(
            f"open rule question #113: {waiting} left to the overview but have RESUME_ADJUSTMENT "
            "items; whether those leave with the gap is not decided"
        )
    return Plan(
        id=plan_id,
        account_id=account_id,
        version=version,
        created_at=created_at,
        goal=goal,
        matrix_id=matrix.id,
        matrix_version=matrix.version,
        profile_version=profile_version,
        horizon_weeks=horizon,
        requirements=plan_requirements(matrix),
        strengths=plan_strengths(matrix, gap_map, assessments),
        items=(
            *adjustments,
            *(scheduled[item.id] for item in allocatable if item.id in scheduled),
        ),
        to_confirm=competencies_to_confirm(gap_map),
        overview=overview,
        draft_matrix=matrix.source is MatrixSource.DRAFT,
        language=language,
        prompt_versions={},
    )


def _section(
    kind: PlanSection, entries: Iterable[SectionEntry] = (), notice_key: str | None = None
) -> Section:
    title = None if kind in _NOTICE_SECTIONS else _SECTION_TITLE_PREFIX + kind.value.lower()
    return Section(kind=kind, title_key=title, notice_key=notice_key, entries=tuple(entries))


def _refs(ids: Iterable[str]) -> tuple[SectionEntry, ...]:
    return tuple(SectionEntry(ref=ref) for ref in ids)


def _item_entries(plan: Plan, kind: PlanItemType) -> tuple[SectionEntry, ...]:
    """The plan's items of one type, in the plan's order. A STUDY item without a resource is a
    topic without an accepted link: it carries the "no verified resource" key (RN-607, step 7)."""
    return tuple(
        SectionEntry(
            ref=item.id,
            note_key=(
                NO_VERIFIED_RESOURCE_KEY
                if kind is PlanItemType.STUDY and not item.resources
                else None
            ),
        )
        for item in plan.items
        if item.kind is kind
    )


def sections(plan: Plan) -> tuple[Section, ...]:
    """RN-601: the plan template, in the rule's order, with fixed text keys and IDs only.

    Draft matrix notice (only with a draft matrix, RN-407 label), formal requirements (a draft
    lists none and shows the RN-408 notice in their place), gap map, strengths, resume
    adjustments, proofs to build, study track, to confirm, overview and, always last, the RN-807
    fixed notice. Every section but the draft notice is always present, even when empty.

    The gap map is not part of `Plan` (section 4), so its section carries no entries: whoever
    shows it reads the gap map recorded with the same `matrix_id` and `matrix_version` (RN-410).
    The template is what reaches the person, so an item still without text (`is_written`) is a
    `ValueError`.
    """
    if not isinstance(plan, Plan):
        raise ValueError(f"plan must be a Plan: {type(plan).__name__}")
    unwritten = [item.id for item in plan.items if not is_written(item)]
    if unwritten:
        raise ValueError(f"plan items not yet written cannot reach the template: {unwritten}")
    template: list[Section] = []
    if plan.draft_matrix:
        template.append(_section(PlanSection.DRAFT_NOTICE, notice_key=DRAFT_MATRIX_LABEL_KEY))
    template += [
        _section(
            PlanSection.FORMAL_REQUIREMENTS,
            _refs(r.requirement_id for r in plan.requirements),
            DRAFT_REQUIREMENTS_NOTICE_KEY if plan.draft_matrix else None,
        ),
        _section(PlanSection.GAP_MAP),
        _section(PlanSection.STRENGTHS, _refs(plan.strengths)),
        _section(
            PlanSection.RESUME_ADJUSTMENTS, _item_entries(plan, PlanItemType.RESUME_ADJUSTMENT)
        ),
        _section(PlanSection.PROOFS_TO_BUILD, _item_entries(plan, PlanItemType.PROOF)),
        _section(PlanSection.STUDY_TRACK, _item_entries(plan, PlanItemType.STUDY)),
        _section(PlanSection.TO_CONFIRM, _refs(plan.to_confirm)),
        _section(PlanSection.OVERVIEW, _refs(plan.overview)),
        _section(PlanSection.FIXED_NOTICE, notice_key=FIXED_NOTICE_KEY),
    ]
    return tuple(template)
