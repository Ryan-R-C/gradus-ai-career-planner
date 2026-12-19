"""Accepted level, in stage 1 and against the target matrix (RN-304, RN-301; tasks 01.9, 01.28).

The code accepts `min(proposed level, indicator level, RN-303 cap)`. A nonexistent indicator, or
one from another competency, gives level 0; invalid evidence is discarded and counted by reason;
without valid evidence the level is 0, and a proposal of 1 or above also counts one
NO_VALID_EVIDENCE (#45). Sources and excerpts are synthetic (RN-901).
"""

import copy
import dataclasses
import pickle
import re

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from gradus.domain.evidence import (
    AcceptedLevel,
    DiscardReason,
    TextSource,
    accept_generic_level,
    accept_level_in_matrix,
    example_supports_level,
    verify_excerpt,
)
from gradus.domain.models import MAX_LEVEL, Evidence, EvidenceOrigin, ExampleContext
from tests.domain import factories

MIN_WORDS = 6  # initial value of MIN_EVIDENCE_WORDS_FOR_LEVEL (section 13)
MATRIX = factories.fictitious_matrix()  # COMP-FIC-A and COMP-FIC-B, indicators IND-FIC-<x>-<n>

SOURCES = {
    "resume-session-1": TextSource(
        origin=EvidenceOrigin.RESUME, text=factories.SYNTHETIC_SENTENCES[0]
    ),
    "message-1": TextSource(origin=EvidenceOrigin.CONVERSATION, text=factories.SYNTHETIC_MESSAGE),
}
LONG = factories.resume_evidence()  # 13 words: no cap
SHORT = factories.resume_evidence(excerpt="Sistema Fictício Alfa", id="ev-cv-short")  # cap 1
CONVERSATION = factories.conversation_evidence()  # with a WORK example that supports a level
INVENTED = dataclasses.replace(LONG, id="ev-invented", excerpt="liderei a migração do sistema")
UNKNOWN_SOURCE = dataclasses.replace(LONG, id="ev-unknown", source_id="missing-source")
COURSE = factories.conversation_evidence(
    id="ev-course", concrete_example=factories.example(context=ExampleContext.COURSE)
)
NO_DISCARDS = dict.fromkeys(DiscardReason, 0)


def _generic(proposed: int, indicator: str | None, evidence: tuple[Evidence, ...]) -> AcceptedLevel:
    return accept_generic_level(
        proposed_level=proposed,
        indicator_id=indicator,
        evidence=evidence,
        sources=SOURCES,
        min_evidence_words_for_level=MIN_WORDS,
    )


def _in_matrix(
    competency_id: str, proposed: int, indicator: str | None, evidence: tuple[Evidence, ...]
) -> AcceptedLevel:
    return accept_level_in_matrix(
        MATRIX,
        competency_id,
        proposed_level=proposed,
        indicator_id=indicator,
        evidence=evidence,
        sources=SOURCES,
        min_evidence_words_for_level=MIN_WORDS,
    )


# ---------------------------------------------------------------- RN-304: the lowest of the three


@pytest.mark.parametrize(
    ("proposed", "indicator_level", "evidence", "expected"),
    [
        (2, 4, (LONG,), 2),  # the proposed level is the lowest
        (4, 3, (LONG,), 3),  # the indicator is the lowest
        (4, 4, (SHORT,), 1),  # the RN-303 cap is the lowest
        (3, 3, (LONG,), 3),  # all equal
        (1, 4, (SHORT,), 1),  # proposed and cap tie
        (4, 2, (SHORT, LONG), 2),  # the best evidence lifts the cap (Q-01-3, b1)
        (0, 4, (LONG,), 0),  # the LLM proposed 0
    ],
)
def test_rn304_accepted_level_is_the_lowest_of_the_three(
    proposed: int, indicator_level: int, evidence: tuple[Evidence, ...], expected: int
) -> None:
    assert _generic(proposed, f"GEN_{indicator_level}", evidence).level == expected
    matrix_level = _in_matrix("COMP-FIC-A", proposed, f"IND-FIC-A-{indicator_level}", evidence)
    assert matrix_level.level == expected


@pytest.mark.parametrize("indicator", [None, "GEN_0", "GEN_5", "gen_2", "IND-NONEXISTENT", ""])
def test_rn304_nonexistent_or_none_indicator_gives_0(indicator: str | None) -> None:
    generic = _generic(3, indicator, (LONG,))
    in_matrix = _in_matrix("COMP-FIC-A", 3, indicator, (LONG,))
    for result in (generic, in_matrix):
        assert result.level == 0
        assert result.discards[DiscardReason.INVALID_INDICATOR] == 1
        assert result.valid_evidence == (LONG,)  # the evidence itself is still valid


def test_rn304_indicator_of_another_competency_gives_0() -> None:
    result = _in_matrix("COMP-FIC-A", 3, "IND-FIC-B-3", (LONG,))
    assert result.level == 0
    assert result.discards[DiscardReason.INVALID_INDICATOR] == 1
    assert _in_matrix("COMP-FIC-B", 3, "IND-FIC-B-3", (LONG,)).level == 3


@pytest.mark.parametrize("indicator", ["GEN_1", "GEN_2", "GEN_3", "GEN_4"])
def test_rn304_gen_n_cited_against_the_matrix_is_nonexistent(indicator: str) -> None:
    assert _in_matrix("COMP-FIC-A", 2, indicator, (LONG,)).level == 0


def test_rn304_matrix_indicator_cited_in_stage_1_is_nonexistent() -> None:
    assert _generic(2, "IND-FIC-A-2", (LONG,)).level == 0


def test_rn304_invalid_indicator_is_only_counted_when_a_level_was_proposed() -> None:
    """With a proposal of 0 nothing is discarded: there is no level to justify."""
    result = _generic(0, None, (LONG,))
    assert (result.level, result.discards) == (0, NO_DISCARDS)


# ---------------------------------------------------------------- RN-304: no valid evidence (#45)


@pytest.mark.parametrize(
    ("evidence", "evidence_discards"),
    [
        ((), {}),  # no evidence cited
        (
            (INVENTED, UNKNOWN_SOURCE, COURSE),  # every cited piece discarded
            {
                DiscardReason.INVALID_EXCERPT: 1,
                DiscardReason.UNKNOWN_SOURCE: 1,
                DiscardReason.INSUFFICIENT_EXAMPLE: 1,
            },
        ),
    ],
)
def test_rn304_proposal_without_valid_evidence_is_counted_once(
    evidence: tuple[Evidence, ...], evidence_discards: dict[DiscardReason, int]
) -> None:
    """#45, option (B): a proposal of level 1 or above with no valid evidence is one discard.

    Each discarded piece of evidence is still counted under its own reason.
    """
    for result in (
        _generic(3, "GEN_3", evidence),
        _in_matrix("COMP-FIC-A", 3, "IND-FIC-A-3", evidence),
    ):
        assert result.level == 0
        assert result.valid_evidence == ()
        assert result.discards == {
            **NO_DISCARDS,
            **evidence_discards,
            DiscardReason.NO_VALID_EVIDENCE: 1,
        }


@pytest.mark.parametrize("evidence", [(), (INVENTED,), (INVENTED, UNKNOWN_SOURCE)])
def test_rn304_proposal_0_without_evidence_counts_no_valid_evidence_0(
    evidence: tuple[Evidence, ...],
) -> None:
    """With a proposal of 0 there is no level to justify, as with INVALID_INDICATOR."""
    for result in (
        _generic(0, "GEN_3", evidence),
        _in_matrix("COMP-FIC-A", 0, "IND-FIC-A-3", evidence),
    ):
        assert result.level == 0
        assert result.discards[DiscardReason.NO_VALID_EVIDENCE] == 0


@pytest.mark.parametrize("evidence", [(LONG,), (INVENTED, LONG), (COURSE, CONVERSATION)])
def test_rn304_one_valid_evidence_counts_no_valid_evidence_0(
    evidence: tuple[Evidence, ...],
) -> None:
    accepted = (
        _generic(3, "GEN_3", evidence),
        _in_matrix("COMP-FIC-A", 3, "IND-FIC-A-3", evidence),
    )
    for result in accepted:
        assert result.level >= 1
        assert result.discards[DiscardReason.NO_VALID_EVIDENCE] == 0
    # A nonexistent indicator gives level 0 with valid evidence: only INVALID_INDICATOR counts.
    nonexistent = (
        _generic(3, "IND-NONEXISTENT", evidence),
        _in_matrix("COMP-FIC-A", 3, "IND-NONEXISTENT", evidence),
    )
    for result in nonexistent:
        assert result.level == 0
        assert result.valid_evidence
        assert result.discards[DiscardReason.INVALID_INDICATOR] == 1
        assert result.discards[DiscardReason.NO_VALID_EVIDENCE] == 0


@pytest.mark.parametrize("indicator", [None, "IND-NONEXISTENT", "GEN_5", "IND-FIC-B-2"])
@pytest.mark.parametrize("evidence", [(), (INVENTED,)])
def test_rn304_invalid_indicator_and_no_valid_evidence_count_both(
    indicator: str | None, evidence: tuple[Evidence, ...]
) -> None:
    """#45: the count is per proposal and independent of the indicator.

    IND-FIC-B-2 is nonexistent in stage 1 and belongs to another competency in the matrix.
    """
    for result in (
        _generic(2, indicator, evidence),
        _in_matrix("COMP-FIC-A", 2, indicator, evidence),
    ):
        assert result.level == 0
        assert result.discards[DiscardReason.INVALID_INDICATOR] == 1
        assert result.discards[DiscardReason.NO_VALID_EVIDENCE] == 1


# ---------------------------------------------------------------- RN-304 and RN-301: evidence


def test_rn304_invalid_evidence_is_discarded_and_counted_by_reason() -> None:
    evidence = (INVENTED, LONG, UNKNOWN_SOURCE, COURSE, CONVERSATION)
    for result in (
        _generic(3, "GEN_3", evidence),
        _in_matrix("COMP-FIC-A", 3, "IND-FIC-A-3", evidence),
    ):
        assert result.level == 3
        assert result.valid_evidence == (LONG, CONVERSATION)  # in the order received
        assert result.discards == {
            **NO_DISCARDS,
            DiscardReason.INVALID_EXCERPT: 1,
            DiscardReason.UNKNOWN_SOURCE: 1,
            DiscardReason.INSUFFICIENT_EXAMPLE: 1,
        }


def test_rn304_discards_carry_no_text() -> None:
    """RN-304 and RN-804: the count goes to the metrics without the person's text."""
    result = _generic(3, "GEN_3", (INVENTED, COURSE))
    assert set(result.discards) == set(DiscardReason)
    assert all(type(count) is int for count in result.discards.values())
    with pytest.raises(TypeError):
        result.discards[DiscardReason.INVALID_EXCERPT] = 0  # type: ignore[index]


def test_rn304_short_invalid_evidence_does_not_cap_and_long_invalid_does_not_lift() -> None:
    """The RN-303 cap only looks at valid evidence."""
    long_but_invented = dataclasses.replace(INVENTED, excerpt=LONG.excerpt + " e mais")
    assert _generic(4, "GEN_4", (SHORT, long_but_invented)).level == 1
    short_but_unknown = dataclasses.replace(SHORT, source_id="missing-source")
    assert _generic(4, "GEN_4", (LONG, short_but_unknown)).level == 4


@pytest.mark.parametrize(
    "evidence",
    [(), (INVENTED,), (UNKNOWN_SOURCE,), (COURSE,), (INVENTED, UNKNOWN_SOURCE, COURSE)],
    ids=["none", "invented", "unknown-source", "course-example", "all-invalid"],
)
def test_rn301_without_valid_evidence_the_level_is_0(evidence: tuple[Evidence, ...]) -> None:
    for result in (
        _generic(4, "GEN_4", evidence),
        _in_matrix("COMP-FIC-A", 4, "IND-FIC-A-4", evidence),
    ):
        assert result.level == 0
        assert result.valid_evidence == ()


def test_rn305_conversation_evidence_with_a_supporting_example_counts() -> None:
    assert _generic(2, "GEN_2", (CONVERSATION,)).level == 2


# ---------------------------------------------------------------- input


def test_rn304_competency_outside_the_matrix_is_a_programming_error() -> None:
    with pytest.raises(ValueError, match="COMP-NONEXISTENT"):
        _in_matrix("COMP-NONEXISTENT", 2, "IND-FIC-A-2", (LONG,))


@pytest.mark.parametrize("proposed", [-1, 5, True, 2.0, "2"])
def test_rn304_proposed_level_outside_0_to_4_is_refused(proposed: object) -> None:
    with pytest.raises(ValueError, match="proposed_level"):
        _generic(proposed, "GEN_2", (LONG,))  # type: ignore[arg-type]


def test_rn304_repeated_evidence_id_is_refused() -> None:
    """Two pieces of evidence with the same ID would count twice; the LLM adapter rejects it."""
    with pytest.raises(ValueError, match="ev-cv-1"):
        _generic(2, "GEN_2", (LONG, dataclasses.replace(SHORT, id=LONG.id)))


def test_rn304_input_of_another_type_is_refused() -> None:
    with pytest.raises(ValueError, match="Evidence"):
        _generic(2, "GEN_2", ("ev-cv-1",))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="evidence"):
        _generic(2, "GEN_2", LONG)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="evidence"):  # a set's order depends on the hash seed
        _generic(2, "GEN_2", frozenset({LONG}))
    with pytest.raises(ValueError, match="Matrix"):
        accept_level_in_matrix(
            "MATRIX",  # type: ignore[arg-type]
            "COMP-FIC-A",
            proposed_level=2,
            indicator_id="IND-FIC-A-2",
            evidence=(LONG,),
            sources=SOURCES,
            min_evidence_words_for_level=MIN_WORDS,
        )
    with pytest.raises(ValueError, match="indicator_id"):
        _generic(2, 2, (LONG,))  # type: ignore[arg-type]


@pytest.mark.parametrize("minimum", [0, -1, True, 6.0, "6"])
def test_rn303_minimum_words_below_1_is_refused_even_without_evidence(minimum: object) -> None:
    with pytest.raises(ValueError, match="RN-303"):
        accept_generic_level(
            proposed_level=2,
            indicator_id="GEN_2",
            evidence=(),
            sources=SOURCES,
            min_evidence_words_for_level=minimum,  # type: ignore[arg-type]
        )


def test_rn304_accepted_level_is_immutable_and_keeps_tuples() -> None:
    result = _generic(2, "GEN_2", [LONG])
    assert result.valid_evidence == (LONG,)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.level = 4  # type: ignore[misc]


def test_rn304_accepted_level_survives_copy_and_pickle() -> None:
    result = _generic(3, "GEN_3", (INVENTED, LONG))
    for clone in (copy.deepcopy(result), pickle.loads(pickle.dumps(result))):
        assert clone == result
        assert clone.discards[DiscardReason.INVALID_EXCERPT] == 1


def test_rn301_accepted_level_refuses_a_positive_level_without_valid_evidence() -> None:
    with pytest.raises(ValueError, match="RN-301"):
        AcceptedLevel(level=1, valid_evidence=(), discards={})


@pytest.mark.parametrize(
    "discards",
    [
        [],
        {"OTHER_REASON": 1},
        {DiscardReason.INVALID_EXCERPT: -1},
        {DiscardReason.INVALID_EXCERPT: True},
    ],
    ids=["not-a-mapping", "unknown-key", "negative", "bool"],
)
def test_rn304_accepted_level_refuses_malformed_discards(discards: object) -> None:
    with pytest.raises(ValueError, match="discards"):
        AcceptedLevel(level=0, valid_evidence=(), discards=discards)  # type: ignore[arg-type]


# ---------------------------------------------------------------- pending decisions of issue #2
# The accepted level inherits these gaps until tasks 01.26 and 01.27; strict xfail turns into a
# failure as soon as the task lands, so the test must then lose the mark.

_PENDING_SOURCES = {
    **SOURCES,
    "resume-markers": TextSource(
        origin=EvidenceOrigin.RESUME, text="Contato: [NOME] [EMAIL] [TELEFONE]"
    ),
    "resume-list": TextSource(
        origin=EvidenceOrigin.RESUME, text="Tecnologias: Python, Django, SQL, Docker, AWS, Linux"
    ),
}


def _pending_evidence(source_id: str, excerpt: str) -> Evidence:
    text = _PENDING_SOURCES[source_id].text
    start = text.index(excerpt)
    return dataclasses.replace(
        LONG,
        id=f"ev-{source_id}",
        source_id=source_id,
        excerpt=excerpt,
        start=start,
        end=start + len(excerpt),
    )


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="task 01.26 (Q-01-12 b): marker-only excerpt is invalid",
)
def test_pending_01_26_marker_only_excerpt_supports_no_level() -> None:
    """RN-302 with the answer to Q-01-12 (b): an excerpt with only anonymizer markers is invalid."""
    evidence = _pending_evidence("resume-markers", "[NOME] [EMAIL] [TELEFONE]")
    result = accept_generic_level(
        proposed_level=4,
        indicator_id="GEN_4",
        evidence=(evidence,),
        sources=_PENDING_SOURCES,
        min_evidence_words_for_level=MIN_WORDS,
    )
    assert result.level == 0


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason="task 01.27 (Q-01-3 c2): a list of short items has cap 1",
)
def test_pending_01_27_list_of_short_items_has_cap_1() -> None:
    """RN-303 with the answer to Q-01-3 (c2): six short items do not lift the cap."""
    evidence = _pending_evidence("resume-list", "Python, Django, SQL, Docker, AWS, Linux")
    result = accept_generic_level(
        proposed_level=4,
        indicator_id="GEN_4",
        evidence=(evidence,),
        sources=_PENDING_SOURCES,
        min_evidence_words_for_level=MIN_WORDS,
    )
    assert result.level == 1


# ---------------------------------------------------------------- properties

_GENERIC_VALID = tuple(f"GEN_{n}" for n in range(1, MAX_LEVEL + 1))
_MATRIX_VALID = tuple(f"IND-FIC-{x}-{n}" for x in "AB" for n in range(1, MAX_LEVEL + 1))
_SOURCE_TEXTS = tuple(source.text for source in SOURCES.values())


@st.composite
def _valid_evidence(draw: st.DrawFn) -> Evidence:
    """Evidence valid by construction: a literal run of whole words of a known source, with the
    source's origin and, in the conversation, a WORK example that supports a level."""
    source_id = draw(st.sampled_from(sorted(SOURCES)))
    source = SOURCES[source_id]
    words = [match.span() for match in re.finditer(r"\S*\w\S*", source.text)]
    first = draw(st.integers(0, len(words) - 1))
    last = draw(st.integers(first, len(words) - 1))
    start, end = words[first][0], words[last][1]
    conversation = source.origin is EvidenceOrigin.CONVERSATION
    return Evidence(
        id=f"ev-{draw(st.uuids())}",
        origin=source.origin,
        excerpt=source.text[start:end],
        source_id=source_id,
        start=start,
        end=end,
        example=factories.example() if conversation else None,
    )


@st.composite
def _noisy_evidence(draw: st.DrawFn) -> Evidence:
    """Evidence that may or may not hold: real or invented excerpts, right or wrong positions,
    known or unknown sources, labels that agree with the source or not, and examples that support
    a level or not."""
    origin = draw(st.sampled_from(EvidenceOrigin))
    source_id = draw(st.sampled_from(["resume-session-1", "message-1", "missing-source"]))
    text = draw(st.sampled_from(_SOURCE_TEXTS))
    start = draw(st.integers(0, len(text) - 1))
    end = draw(st.integers(start + 1, len(text)))
    excerpt = draw(st.one_of(st.just(text[start:end]), st.text(min_size=1, max_size=30)))
    concrete_example = None
    if origin is EvidenceOrigin.CONVERSATION and draw(st.booleans()):
        concrete_example = factories.example(
            context=draw(st.sampled_from(ExampleContext)),
            result=draw(st.sampled_from(["Os pedidos deixaram de se perder", " "])),
        )
    return Evidence(
        id=f"ev-{draw(st.uuids())}",
        origin=origin,
        excerpt=excerpt,
        source_id=source_id,
        start=start,
        end=end,
        example=concrete_example,
    )


# Weighted towards valid evidence and valid indicators, so that a good share of the cases reach
# level 1 or above; the noise and the empty list still come up.
_ONE_EVIDENCE = st.one_of(_valid_evidence(), _valid_evidence(), _noisy_evidence())
_EVIDENCE = st.one_of(
    st.lists(_ONE_EVIDENCE, min_size=1, max_size=4, unique_by=lambda item: item.id),
    st.lists(_ONE_EVIDENCE, max_size=4, unique_by=lambda item: item.id),
)
_ANY_INDICATOR = st.one_of(
    st.none(),
    st.sampled_from(("GEN_0", "GEN_5", "gen_2", "IND-FIC-C-1", "")),
    st.sampled_from(_GENERIC_VALID + _MATRIX_VALID),
    st.text(max_size=8),
)
_GENERIC_INDICATOR = st.one_of(
    st.sampled_from(_GENERIC_VALID), st.sampled_from(_GENERIC_VALID), _ANY_INDICATOR
)
_MATRIX_INDICATOR = st.one_of(
    st.sampled_from(_MATRIX_VALID), st.sampled_from(_MATRIX_VALID), _ANY_INDICATOR
)
_COMPETENCY = st.sampled_from(["COMP-FIC-A", "COMP-FIC-B"])


def _generic_oracle(indicator: str | None) -> int:
    """Section 2.1: `GEN_n` is worth n, from 1 to 4; anything else is worth nothing."""
    match = re.fullmatch(r"GEN_([1-4])", indicator or "")
    return int(match[1]) if match else 0


def _matrix_oracle(indicator: str | None, competency_id: str) -> int:
    """From the fixture: `IND-FIC-<x>-<n>` is worth n only for `COMP-FIC-<x>`."""
    match = re.fullmatch(r"IND-FIC-([AB])-([1-4])", indicator or "")
    return int(match[2]) if match and competency_id == f"COMP-FIC-{match[1]}" else 0


# Reasons that discard the level proposal itself, not a piece of evidence.
_PROPOSAL_REASONS = {DiscardReason.INVALID_INDICATOR, DiscardReason.NO_VALID_EVIDENCE}

_POSITIVE = {"proposed": 3, "evidence": [LONG, CONVERSATION], "competency": "COMP-FIC-A"}


@example(generic_indicator="GEN_3", matrix_indicator="IND-FIC-A-3", minimum=6, **_POSITIVE)
@example(generic_indicator="GEN_2", matrix_indicator="IND-FIC-A-4", minimum=40, **_POSITIVE)
@example(generic_indicator="IND-FIC-A-3", matrix_indicator="GEN_3", minimum=6, **_POSITIVE)
@given(
    proposed=st.integers(0, MAX_LEVEL),
    generic_indicator=_GENERIC_INDICATOR,
    matrix_indicator=_MATRIX_INDICATOR,
    evidence=_EVIDENCE,
    competency=_COMPETENCY,
    minimum=st.integers(1, 12),
)
def test_rn301_property_positive_accepted_level_has_evidence_that_verifies_in_the_source(
    proposed: int,
    generic_indicator: str | None,
    matrix_indicator: str | None,
    evidence: list[Evidence],
    competency: str,
    minimum: int,
) -> None:
    for result in (
        accept_generic_level(
            proposed_level=proposed,
            indicator_id=generic_indicator,
            evidence=tuple(evidence),
            sources=SOURCES,
            min_evidence_words_for_level=minimum,
        ),
        accept_level_in_matrix(
            MATRIX,
            competency,
            proposed_level=proposed,
            indicator_id=matrix_indicator,
            evidence=tuple(evidence),
            sources=SOURCES,
            min_evidence_words_for_level=minimum,
        ),
    ):
        discarded = sum(
            count for reason, count in result.discards.items() if reason not in _PROPOSAL_REASONS
        )
        assert len(result.valid_evidence) + discarded == len(evidence)
        for item in result.valid_evidence:
            source = SOURCES[item.source_id]
            assert source.origin is item.origin
            assert verify_excerpt(source.text, item.excerpt, item.start, item.end)
            if item.origin is EvidenceOrigin.CONVERSATION:
                assert example_supports_level(item.example)
        if result.level >= 1:
            assert result.valid_evidence


@example(generic_indicator="GEN_3", matrix_indicator="IND-FIC-A-3", **_POSITIVE)
@example(generic_indicator="GEN_4", matrix_indicator="IND-FIC-B-4", **_POSITIVE)
@example(generic_indicator="IND-FIC-A-4", matrix_indicator="GEN_4", **_POSITIVE)
@given(
    proposed=st.integers(0, MAX_LEVEL),
    generic_indicator=_GENERIC_INDICATOR,
    matrix_indicator=_MATRIX_INDICATOR,
    evidence=_EVIDENCE,
    competency=_COMPETENCY,
)
def test_rn304_property_accepted_level_never_exceeds_proposed_or_indicator(
    proposed: int,
    generic_indicator: str | None,
    matrix_indicator: str | None,
    evidence: list[Evidence],
    competency: str,
) -> None:
    generic = _generic(proposed, generic_indicator, tuple(evidence))
    assert 0 <= generic.level <= min(proposed, _generic_oracle(generic_indicator))
    in_matrix = _in_matrix(competency, proposed, matrix_indicator, tuple(evidence))
    assert 0 <= in_matrix.level <= min(proposed, _matrix_oracle(matrix_indicator, competency))


@example(generic_indicator="GEN_3", matrix_indicator="IND-FIC-A-3", **_POSITIVE)
@example(
    proposed=3,
    generic_indicator="GEN_3",
    matrix_indicator="IND-FIC-A-3",
    evidence=[],
    competency="COMP-FIC-A",
)
@example(
    proposed=2,
    generic_indicator=None,
    matrix_indicator="IND-FIC-B-2",
    evidence=[INVENTED],
    competency="COMP-FIC-A",
)
@given(
    proposed=st.integers(0, MAX_LEVEL),
    generic_indicator=_GENERIC_INDICATOR,
    matrix_indicator=_MATRIX_INDICATOR,
    evidence=_EVIDENCE,
    competency=_COMPETENCY,
)
def test_rn304_property_no_valid_evidence_never_changes_the_accepted_level(
    proposed: int,
    generic_indicator: str | None,
    matrix_indicator: str | None,
    evidence: list[Evidence],
    competency: str,
) -> None:
    """#45: NO_VALID_EVIDENCE is counted once exactly when a level of 1 or above was proposed and
    no evidence verifies in its source. The oracle checks each piece directly (source, origin,
    RN-302 excerpt, RN-305 example), not through the code's own `valid_evidence`. The count never
    moves the level: it stays within the proposal and the indicator, and is 0 without evidence."""
    any_valid = any(_verifies_in_source(item) for item in evidence)
    expected = 1 if proposed >= 1 and not any_valid else 0
    generic = _generic(proposed, generic_indicator, tuple(evidence))
    in_matrix = _in_matrix(competency, proposed, matrix_indicator, tuple(evidence))
    for result in (generic, in_matrix):
        assert result.discards[DiscardReason.NO_VALID_EVIDENCE] == expected
        assert bool(result.valid_evidence) is any_valid
        if not any_valid:
            assert result.level == 0
    assert generic.level <= min(proposed, _generic_oracle(generic_indicator))
    assert in_matrix.level <= min(proposed, _matrix_oracle(matrix_indicator, competency))


def _verifies_in_source(item: Evidence) -> bool:
    source = SOURCES.get(item.source_id)
    if source is None or source.origin is not item.origin:
        return False
    if not verify_excerpt(source.text, item.excerpt, item.start, item.end):
        return False
    return item.origin is not EvidenceOrigin.CONVERSATION or example_supports_level(item.example)
