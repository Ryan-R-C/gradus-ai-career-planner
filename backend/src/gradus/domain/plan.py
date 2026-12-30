"""Plan: the 90-day plan's deterministic structure (section 9 of the rules; stage 7).

Task 01.11 brings the horizon (RN-603) and task 07.3 the items: resume adjustments (RN-604,
RN-512), proofs (RN-605) and study (RN-606), each pointing to its competency and evidence
(RN-602). Which items exist and their order are decided here, from the gap map and the accepted
evidence, never by an LLM (RN-502, RN-601); the text fields are written later (07.12 to 07.14)
and the hours and weeks of PROOF and STUDY items come from 07.4. Section 13 parameters
(`HORIZON_WEEKS`, `MAX_RESUME_ADJUSTMENTS`, `MAX_TOPICS_PER_GAP`) reach the domain as keyword
arguments. Task 07.2 brings the "to confirm" list (RN-609, RN-513), the strengths that enter the
plan (RN-506) and the formal requirements block (RN-608, RN-408). Standard library only.
"""

from collections.abc import Iterable
from dataclasses import replace
from typing import Final

from gradus.domain.evidence import AcceptedLevel
from gradus.domain.gaps import GapMap, strengths
from gradus.domain.models import (
    CompetencyAssessment,
    EvidenceOrigin,
    Gap,
    GapType,
    Matrix,
    MatrixSource,
    Plan,
    PlanItem,
    PlanItemStatus,
    PlanItemType,
    PlanRequirement,
    Priority,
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

    An item fresh from 07.3 carries `UNWRITTEN_TEXT`. Plan assembly and the use case (07.5,
    07.27) must refuse an unwritten item before the plan reaches the person; that check is
    theirs, not this function's.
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
_PRIORITY_RANK: Final = {Priority.HIGH: 0, Priority.MEDIUM: 1, Priority.LOW: 2}
_PERSON_STATUSES: Final = frozenset(
    {RequirementStatus.HAVE, RequirementStatus.DO_NOT_HAVE, RequirementStatus.IN_PROGRESS}
)


def competencies_to_confirm(gap_map: GapMap) -> tuple[str, ...]:
    """RN-609 and RN-513: the PENDING and UNCLASSIFIED gaps, by priority (HIGH, MEDIUM, LOW).

    Called with the map as the interview left it, these are the gaps not resolved at its end
    (RN-513). Only competency IDs come out: "to confirm" has no hours and no item, so it stays
    outside the track (RN-609); `proof_items` and `study_items` generate nothing for these gaps.

    Inside a priority level the gaps keep the map's order, which is RN-505's (`sort_gaps`); by
    Q-01-10 (A) that is also the final order, but the tie-break and its test belong to 07.6.
    """
    gaps = [gap for gap in _require_gap_map(gap_map).gaps if gap.kind in _UNRESOLVED_KINDS]
    ranked = sorted(enumerate(gaps), key=lambda pair: (_PRIORITY_RANK[pair[1].priority], pair[0]))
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
    that it means "without an answer" and is not one of the person's marks (author question:
    may the person clear an answer back to NOT_PROVIDED?).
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
