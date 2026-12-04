"""Self-perception: the level the person sees themselves at against the level the evidence supports.

What the assistant says in each case, citing which evidence, belongs to stage 5. Only the
computation is here, without text. Standard library only.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from gradus.domain.models import (
    MAX_LEVEL,
    MIN_LEVEL,
    ObservedCompetency,
    SelfPerception,
)


@dataclass(frozen=True, kw_only=True)
class SelfPerceptionResult:
    """Evidenced level, its comparison with the self-reported one and the top-level competencies.

    `highest_level_competencies` keeps the order received and is empty when the evidenced level
    is 0, because then there is no evidence to cite.
    """

    evidenced_level: int
    self_perception: SelfPerception
    highest_level_competencies: tuple[ObservedCompetency, ...]


def assess_self_perception(
    self_reported_level: int, competencies: Iterable[ObservedCompetency]
) -> SelfPerceptionResult:
    """RN-308: compares the self-reported level (1 to 4) with the highest observed accepted level.

    `evidenced_level` is the highest level among the observed competencies, or 0 without any:
    level 0 in section 2.1 is "no valid evidence". Above the self-reported level is
    UNDERESTIMATION; equal, ALIGNED; below, NO_EVIDENCE_OF_STATED_LEVEL, which RN-308 forbids
    calling overestimation: there is just no evidence of that level yet.

    It counts the accepted level (`ObservedCompetency.level`), never the level of the cited
    `GEN_n` indicator, which is only the cap (RN-304). A competency edited by the person counts
    like the others: editing only lowers the level or goes through a new example (RN-309).
    """
    if (
        not isinstance(self_reported_level, int)
        or isinstance(self_reported_level, bool)
        or not MIN_LEVEL + 1 <= self_reported_level <= MAX_LEVEL
    ):
        raise ValueError(
            f"self_reported_level must be an integer from {MIN_LEVEL + 1} to {MAX_LEVEL}: "
            f"{self_reported_level!r}"
        )
    # Like `models._tuple_of`: a text or a mapping is not a collection of competencies. The
    # message carries only the type, never the content, which may hold the person's labels and
    # excerpts (RN-804).
    if not isinstance(competencies, Iterable) or isinstance(competencies, str | Mapping):
        kind = type(competencies).__name__
        raise ValueError(f"competencies must be a collection of ObservedCompetency: {kind}")
    observed = tuple(competencies)
    for competency in observed:
        if not isinstance(competency, ObservedCompetency):
            kind = type(competency).__name__
            raise ValueError(f"competencies only accepts ObservedCompetency: {kind}")
    evidenced_level = max((c.level for c in observed), default=MIN_LEVEL)
    if evidenced_level > self_reported_level:
        self_perception = SelfPerception.UNDERESTIMATION
    elif evidenced_level == self_reported_level:
        self_perception = SelfPerception.ALIGNED
    else:
        self_perception = SelfPerception.NO_EVIDENCE_OF_STATED_LEVEL
    highest = (
        tuple(c for c in observed if c.level == evidenced_level)
        if evidenced_level > MIN_LEVEL
        else ()
    )
    return SelfPerceptionResult(
        evidenced_level=evidenced_level,
        self_perception=self_perception,
        highest_level_competencies=highest,
    )
