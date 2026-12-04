"""Self-perception: evidenced level against the self-reported one (RN-308; task 01.10)."""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.domain import models
from gradus.domain import self_perception as module
from gradus.domain.models import ObservedCompetency, SelfPerception
from gradus.domain.self_perception import SelfPerceptionResult, assess_self_perception


def _observed(
    label: str, level: int, *, indicator: int | None = None, edited: bool = False
) -> ObservedCompetency:
    """Synthetic observed competency.

    `level` is the accepted level; `indicator` is the n of the cited `GEN_n` (by default, the level
    itself). They differ when acceptance lowers the level, as with the short excerpt (RN-303).
    """
    n = level if indicator is None else indicator
    return ObservedCompetency(
        label=label,
        level=level,
        evidence_ids=(f"ev-{label}",) if n else (),
        indicator_id=f"GEN_{n}" if n else None,
        edited_by_person=edited,
    )


def test_rn308_evidenced_higher_than_self_reported_is_underestimation() -> None:
    result = assess_self_perception(1, [_observed("Mensageria fictícia", 3)])
    assert result.evidenced_level == 3
    assert result.self_perception is SelfPerception.UNDERESTIMATION


def test_rn308_evidenced_equal_is_aligned() -> None:
    result = assess_self_perception(2, [_observed("A", 2), _observed("B", 1)])
    assert result.evidenced_level == 2
    assert result.self_perception is SelfPerception.ALIGNED


def test_rn308_evidenced_lower_is_no_evidence_of_stated_level() -> None:
    result = assess_self_perception(4, [_observed("A", 2)])
    assert result.evidenced_level == 2
    assert result.self_perception is SelfPerception.NO_EVIDENCE_OF_STATED_LEVEL


def test_rn308_without_observed_competencies_the_evidenced_level_is_0() -> None:
    """Level 0 in section 2.1 is "no valid evidence"."""
    result = assess_self_perception(1, [])
    assert result == SelfPerceptionResult(
        evidenced_level=0,
        self_perception=SelfPerception.NO_EVIDENCE_OF_STATED_LEVEL,
        highest_level_competencies=(),
    )


def test_rn308_only_level_0_competencies_have_nothing_to_cite() -> None:
    result = assess_self_perception(1, [_observed("A", 0), _observed("B", 0)])
    assert result.evidenced_level == 0
    assert result.highest_level_competencies == ()


@pytest.mark.parametrize("level", [0, 5, -1, True, 2.0])
def test_rn308_self_reported_outside_1_to_4_is_rejected(level: object) -> None:
    with pytest.raises(ValueError, match="self_reported_level"):
        assess_self_perception(level, [])  # type: ignore[arg-type]


def test_rn308_returns_the_highest_level_competencies_in_the_order_received() -> None:
    c, a, b = _observed("C", 3), _observed("A", 1), _observed("B", 3)
    result = assess_self_perception(2, [c, a, b])
    assert result.highest_level_competencies == (c, b)


def test_rn308_accepts_any_single_pass_iterable() -> None:
    result = assess_self_perception(2, (c for c in [_observed("A", 2)]))
    assert result.evidenced_level == 2
    assert len(result.highest_level_competencies) == 1


def test_rn308_uses_the_accepted_level_not_the_indicator_one() -> None:
    """A short excerpt citing GEN_3 is capped at 1 (RN-303): it counts 1, not 3 (golden rule 1)."""
    short = _observed("short", 1, indicator=3)
    result = assess_self_perception(2, [short, _observed("no-level", 0, indicator=4)])
    assert result.evidenced_level == 1
    assert result.self_perception is SelfPerception.NO_EVIDENCE_OF_STATED_LEVEL
    assert result.highest_level_competencies == (short,)
    long = _observed("long", 1, indicator=1)
    assert assess_self_perception(1, [short, long]).highest_level_competencies == (short, long)


def test_rn308_competency_edited_by_the_person_enters_the_computation() -> None:
    """RN-309: the person raises a level with an example or lowers it freely; the edit counts."""
    raised = _observed("with-new-example", 3, edited=True)
    lowered = _observed("lowered", 1, indicator=4, edited=True)
    result = assess_self_perception(2, [lowered, raised])
    assert result.evidenced_level == 3
    assert result.self_perception is SelfPerception.UNDERESTIMATION
    assert result.highest_level_competencies == (raised,)
    only_lowered = assess_self_perception(1, [lowered])
    assert (only_lowered.evidenced_level, only_lowered.self_perception) == (
        1,
        SelfPerception.ALIGNED,
    )


@pytest.mark.parametrize(
    "competencies",
    [
        [_observed("A", 2), 3],
        [SimpleNamespace(level=4, evidence_ids=(), indicator_id=None)],
        _observed("A", 2),
        None,
        3,
        "GEN_3",
        {_observed("A", 2): "value"},
    ],
    ids=["int-item", "item-with-level", "a-single-one", "none", "int", "text", "mapping"],
)
def test_section4_refuses_what_is_not_a_collection_of_observed_competencies(
    competencies: object,
) -> None:
    """Section 4 (`Profile.observed_competencies`). Any object with `level` 4 and no evidence
    would give UNDERESTIMATION (golden rule 1). The message carries the type, not the content."""
    with pytest.raises(ValueError, match="ObservedCompetency") as error:
        assess_self_perception(2, competencies)  # type: ignore[arg-type]
    assert "evidence_ids" not in str(error.value)
    assert "label" not in str(error.value)


def _texts_outside_docstrings(tree: ast.AST) -> set[str]:
    """The module's literal texts, without docstrings (which may cite the term to deny it)."""
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    }


@pytest.mark.parametrize(
    "file", [module.__file__, models.__file__], ids=["self_perception", "models"]
)
def test_rn308_no_identifier_talks_about_overestimation(file: str) -> None:
    """RN-308 forbids calling it overestimation: neither names nor texts in the code use the term.

    Scans `self_perception.py` and `models.py` (where the `SelfPerception` enum lives).
    """
    tree = ast.parse(Path(file).read_text(encoding="utf-8"))
    names = _texts_outside_docstrings(tree)
    names |= {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    names |= {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.ClassDef | ast.AsyncFunctionDef)
    }
    names |= {node.arg for node in ast.walk(tree) if isinstance(node, ast.arg)}
    names |= {node.arg for node in ast.walk(tree) if isinstance(node, ast.keyword) and node.arg}
    names |= {member.name for member in SelfPerception} | {m.value for m in SelfPerception}
    forbidden = ("superestim", "overestim")
    assert not [name for name in names if any(f in name.lower() for f in forbidden)]


@st.composite
def _competencies(draw: st.DrawFn) -> list[ObservedCompetency]:
    """Indicator GEN_1 to GEN_4 (0: no indicator and no evidence), level from 0 up to it."""
    competencies = []
    for i in range(draw(st.integers(min_value=0, max_value=8))):
        indicator = draw(st.integers(min_value=0, max_value=4))
        level = draw(st.integers(min_value=0, max_value=indicator))
        edited = draw(st.booleans())
        competencies.append(_observed(f"C{i}", level, indicator=indicator, edited=edited))
    return competencies


@given(st.integers(min_value=1, max_value=4), _competencies())
def test_rn308_property_self_perception_follows_the_table(
    stated: int, competencies: list[ObservedCompetency]
) -> None:
    levels = [c.level for c in competencies]
    result = assess_self_perception(stated, competencies)
    evidenced = max(levels, default=0)
    assert result.evidenced_level == evidenced
    expected = (
        SelfPerception.UNDERESTIMATION
        if evidenced > stated
        else SelfPerception.ALIGNED
        if evidenced == stated
        else SelfPerception.NO_EVIDENCE_OF_STATED_LEVEL
    )
    assert result.self_perception is expected
    highest = tuple(c for c in competencies if c.level == evidenced) if evidenced else ()
    assert result.highest_level_competencies == highest
