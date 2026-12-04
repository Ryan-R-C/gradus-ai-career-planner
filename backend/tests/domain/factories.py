"""Domain test data builders, all synthetic (RN-901).

Sentences, systems and organizations are made up and visibly fictitious ("Sistema Fictício
Alfa", "Empresa Exemplo Beta"). No person's name, document or contact. The default concrete
example only summarizes the default message, without adding facts (RN-305).

Resume sentences, messages and examples are in Portuguese on purpose: they stand in for what a
person writes, and the product reads Portuguese and English.
"""

import dataclasses
from datetime import date

from gradus.domain.models import (
    Area,
    BilingualText,
    Competency,
    ConcreteExample,
    Curation,
    Evidence,
    EvidenceOrigin,
    ExampleContext,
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
)

SYNTHETIC_SENTENCES = (
    "Conduzi a migração do Sistema Fictício Alfa para filas de mensagens em produção",
    "Revisei o código de duas pessoas do time na Empresa Exemplo Beta toda semana",
    "Python",
    "Escrevi testes automatizados para o módulo de cobrança do Sistema Fictício Gama",
    "Coordenei a escala de plantão da unidade fictícia Delta durante seis meses",
)
"""Made-up resume sentences. The third is a short item from a skills list."""

SYNTHETIC_MESSAGE = (
    "Quando o Sistema Fictício Alfa perdia pedidos no pico, migrei o processamento para filas "
    "de mensagens e os pedidos deixaram de se perder"
)
"""Made-up stage 3 answer, with situation, action and result in the text itself."""


def example(
    *,
    situation: str = "O Sistema Fictício Alfa perdia pedidos no pico",
    action: str = "Migrou o processamento para filas de mensagens",
    result: str = "Os pedidos deixaram de se perder",
    context: ExampleContext = ExampleContext.WORK,
) -> ConcreteExample:
    """Example that summarizes `SYNTHETIC_MESSAGE`, with no fact that is not in it."""
    return ConcreteExample(situation=situation, action=action, result=result, context=context)


def resume_evidence(
    source_text: str = SYNTHETIC_SENTENCES[0],
    excerpt: str | None = None,
    *,
    id: str = "ev-cv-1",
    source_id: str = "resume-session-1",
) -> Evidence:
    """Evidence whose excerpt is a literal piece of `source_text` (the whole text, by default)."""
    excerpt = source_text if excerpt is None else excerpt
    start = source_text.index(excerpt)
    return Evidence(
        id=id,
        origin=EvidenceOrigin.RESUME,
        excerpt=excerpt,
        source_id=source_id,
        start=start,
        end=start + len(excerpt),
        example=None,
    )


def conversation_evidence(
    source_text: str = SYNTHETIC_MESSAGE,
    excerpt: str | None = None,
    *,
    id: str = "ev-conv-1",
    source_id: str = "message-1",
    concrete_example: ConcreteExample | None = None,
) -> Evidence:
    """Conversation evidence with the default example, which summarizes `SYNTHETIC_MESSAGE`."""
    excerpt = source_text if excerpt is None else excerpt
    start = source_text.index(excerpt)
    return Evidence(
        id=id,
        origin=EvidenceOrigin.CONVERSATION,
        excerpt=excerpt,
        source_id=source_id,
        start=start,
        end=start + len(excerpt),
        example=example() if concrete_example is None else concrete_example,
    )


FICTITIOUS_URL = "https://example.invalid/fictitious-source"
"""Reserved domain (.invalid): never a real source (golden rule 4)."""


def text(base: str) -> BilingualText:
    """Fictitious bilingual text: "<base> (pt)" and "<base> (en)"."""
    return BilingualText(pt=f"{base} (pt)", en=f"{base} (en)")


def competency(
    letter: str = "A",
    *,
    importance: Importance = Importance.ESSENTIAL,
    levels: tuple[int, ...] = (1, 2, 3, 4),
) -> Competency:
    """Fictitious competency `COMP-FIC-<letter>`, one `IND-FIC-<letter>-<n>` indicator per level."""
    return Competency(
        id=f"COMP-FIC-{letter}",
        name=text(f"Fictitious competency {letter}"),
        description=text(f"Fictitious description {letter}"),
        importance=importance,
        indicators={
            n: (
                Indicator(
                    id=f"IND-FIC-{letter}-{n}", text=text(f"Fictitious indicator {letter}{n}")
                ),
            )
            for n in levels
        },
    )


def fictitious_matrix(
    *,
    competencies: tuple[Competency, ...] | None = None,
    rungs: tuple[Rung, ...] | None = None,
) -> Matrix:
    """Small, visibly fictitious curated matrix: two competencies and two rungs."""
    if competencies is None:
        competencies = (
            competency("A", importance=Importance.ESSENTIAL),
            competency("B", importance=Importance.DESIRABLE),
        )
    if rungs is None:
        rungs = (
            Rung(
                id="RUNG-FIC-1",
                name=text("Fictitious rung 1"),
                order=1,
                expected_level={"COMP-FIC-A": 2, "COMP-FIC-B": 1},
            ),
            Rung(
                id="RUNG-FIC-2",
                name=text("Fictitious rung 2"),
                order=2,
                expected_level={"COMP-FIC-A": 3, "COMP-FIC-B": 2},
            ),
        )
    return Matrix(
        id="FICTITIOUS_MATRIX",
        version="0.0.0-fictitious",
        source=MatrixSource.CURATED,
        role=text("Fictitious role"),
        area=Area.TECHNOLOGY,
        references=(),
        rungs=rungs,
        competencies=competencies,
        formal_requirements=(
            FormalRequirement(
                id="REQ-FIC-1",
                kind=RequirementType.EDUCATION,
                description=text("Fictitious requirement"),
                official_source=FICTITIOUS_URL,
            ),
        ),
        proof_types=(
            ProofType(
                id="PROOF-FIC-1",
                name=text("Fictitious proof"),
                description=text("Fictitious description"),
            ),
        ),
        curation=Curation(
            author="Fictitious curation", reviewed_on=date(2026, 1, 1), sources=(FICTITIOUS_URL,)
        ),
    )


# Visibly fictitious codes, without ESCO's URI format or the CBO's 6 digits: no real ESCO or
# CBO code (golden rule 4).
FICTITIOUS_ESCO = "esco-fictitious:occupation-1"
FICTITIOUS_CBO = "cbo-fictitious:occupation-1"

FICTITIOUS_LOCAL_COPY_OCCUPATIONS = frozenset(
    {(ReferenceSystem.ESCO, FICTITIOUS_ESCO), (ReferenceSystem.CBO, FICTITIOUS_CBO)}
)
FICTITIOUS_LOCAL_COPY_ESCO_SKILLS = frozenset(
    f"esco-fictitious:skill-{letter}" for letter in "ABCDEFGHIJKLMNOP"
)
"""They play the role of the local copies in `dados/referencias/` in the domain tests."""


def fictitious_reference_exists(system: ReferenceSystem, code: str) -> bool:
    """ESCO or CBO occupation in the fictitious local copy (RN-404, ADR 0003)."""
    return (system, code) in FICTITIOUS_LOCAL_COPY_OCCUPATIONS


def fictitious_esco_skill_exists(uri: str) -> bool:
    """ESCO skill in the fictitious local copy (RN-404, ADR 0003)."""
    return uri in FICTITIOUS_LOCAL_COPY_ESCO_SKILLS


_IMPORTANCES = (Importance.ESSENTIAL, Importance.IMPORTANT, Importance.DESIRABLE)


def complete_curated_matrix(count: int = 8) -> Matrix:
    """Fictitious curated matrix that passes every content rule (RN-403, RN-404).

    `count` competencies `COMP-FIC-A`, `COMP-FIC-B`..., each with one indicator at every level
    from 1 to 4 and a fictitious ESCO reference; two rungs with the expected level of all of
    them; fictitious ESCO and CBO references, one proof type and the curation block.
    """
    letters = "ABCDEFGHIJKLMNOP"[:count]
    competencies = tuple(
        dataclasses.replace(
            competency(letter, importance=_IMPORTANCES[i % 3]),
            esco_reference=f"esco-fictitious:skill-{letter}",
        )
        for i, letter in enumerate(letters)
    )
    rungs = tuple(
        Rung(
            id=f"RUNG-FIC-{order}",
            name=text(f"Fictitious rung {order}"),
            order=order,
            expected_level={c.id: min(order + i % 2, 4) for i, c in enumerate(competencies)},
        )
        for order in (1, 2)
    )
    return dataclasses.replace(
        fictitious_matrix(competencies=competencies, rungs=rungs),
        references=(
            ExternalReference(system=ReferenceSystem.ESCO, code_or_url=FICTITIOUS_ESCO),
            ExternalReference(system=ReferenceSystem.CBO, code_or_url=FICTITIOUS_CBO),
        ),
    )
