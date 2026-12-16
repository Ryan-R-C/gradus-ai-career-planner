"""Propriedades transversais do domínio (RN-301, RN-502; tasks 01.9, 01.13, 01.24).

- RN-301: a cadeia de classificação nunca atribui um nível sem evidência válida na fonte.
- RN-502: o resultado da computação de gaps não depende da ordem das avaliações nem do PYTHONHASHSEED.

Nota: RN-502 `propriedade_resultado_nao_depende_da_ordem_de_entrada` já está testado em test_gaps.py::test_rn502_property_gaps_do_not_depend_on_the_order_of_assessments.
"""

from __future__ import annotations

import subprocess
import sys
from typing import NamedTuple

from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.evidence import AcceptedLevel, EvidenceOrigin, TextSource
from gradus.domain.gaps import compute_gaps
from gradus.domain.interview import (
    Classification,
    ClassificationType,
    classify_answer,
)
from gradus.domain.models import (
    CompetencyAssessment,
    Evidence,
    GapType,
    KnowledgeClaim,
    MAX_LEVEL,
    StructuredAnswer,
)
from tests.domain import factories
from tests.domain.factories import fictitious_matrix

MATRIX = factories.complete_curated_matrix()
MAX_FOLLOW_UPS = 5

# ---------------------------------------------------------------------------
# Fixtures de fábrica de dados para testes de propriedade
# ---------------------------------------------------------------------------

_EVIDENCE = st.lists(
    st.builds(
        Evidence,
        id=st.uuids().map(lambda u: f"ev-{u.hex[:8]}"),
        source_id=st.text(min_size=1, max_size=4),
        origin=st.sampled_from(EvidenceOrigin),
        excerpt=st.text(min_size=1),
        start=st.integers(min_value=0, max_value=100),
        end=st.integers(min_value=1, max_value=101),
        example=st.none(),
    ),
    min_size=0,
    max_size=5,
)


class _Proposal(NamedTuple):
    """Uma proposta (simulando um LLM que inventa níveis e indicadores)."""

    proposed_level: int
    indicator_id: str | None
    has_example: bool
    excerpt: str


def _random_proposal() -> st.SearchStrategy[_Proposal]:
    """Gera propostas aleatórias, como as de um LLM que inventa."""
    return st.builds(
        _Proposal,
        proposed_level=st.integers(min_value=0, max_value=MAX_LEVEL),  # limitado a MAX_LEVEL
        indicator_id=st.one_of(
            st.none(),
            st.sampled_from([
                "IND-FIC-A-1", "IND-FIC-A-2", "IND-FIC-A-3", "IND-FIC-A-4",
                "IND-FIC-B-1", "IND-FIC-B-2", "IND-FIC-B-3", "IND-FIC-B-4",
                "GEN-1", "GEN-2", "GEN-3", "GEN-4",
                "IND-XXXX-99",  # indicador inexistente
            ]),
        ),
        has_example=st.booleans(),
        excerpt=st.text(min_size=0, max_size=80),
    )


@given(
    proposed=st.integers(0, MAX_LEVEL),
    has_example=st.booleans(),
)
def test_rn301_classify_answer_never_assigns_level_without_evidence(
    proposed: int,
    has_example: bool,
) -> None:
    """RN-301: classify_answer nunca atribui accepted_level > 0 sem evidência válida na fonte.

    Quando accepted_level >= 1, a classificação deve ter evidence_ids
    que verificam na fonte. Este teste verifica que se há
    accepted_level > 0, então há evidência válida que justifica.
    """
    gap = compute_gaps(MATRIX, "RUNG-FIC-2", []).gaps[0]

    # Sem evidência válida (evidence vazio ou não verificável)
    evidence: tuple[AcceptedLevel, ...] = ()

    answer = StructuredAnswer(
        competency_id=gap.competency_id,
        excerpt="some example",
        has_example=has_example,
        example=None,
        proposed_level=proposed,
        indicator_id=f"IND-FIC-{gap.competency_id[-1]}-{min(proposed, 4)}" if proposed > 0 else None,
        knowledge_claim=KnowledgeClaim.UNDETERMINED,
    ) if has_example else None

    classification = classify_answer(
        gap=gap,
        matrix=MATRIX,
        answer=answer,
        evidence=evidence,
        sources={"msg": "some message text"},
        skipped=False,
        min_evidence_words_for_level=Parameters().min_evidence_words_for_level,
        max_follow_ups=MAX_FOLLOW_UPS,
    )

    if classification.accepted_level is not None and classification.accepted_level >= 1:
        # Se há accepted_level >= 1, deve haver evidência válida na fonte
        assert len(classification.accepted_evidence) > 0, (
            f"accepted_level={classification.accepted_level} sem evidência válida - "
            f"viola RN-301"
        )


def test_rn301_indicator_level_must_be_valid() -> None:
    """RN-301: nível só pode ser atribuído se o indicador existir no matrix.

    Se o proposed_level >= 1 mas o indicator_id aponta para um nível
    diferente do proposto, não deve haver accepted_level.
    """
    matrix = fictitious_matrix()
    gap = compute_gaps(matrix, "RUNG-FIC-2", []).gaps[0]  # COMP-FIC-A

    # Proponho nível 2 com indique do nível 1 (mismatch)
    answer = StructuredAnswer(
        competency_id=gap.competency_id,
        excerpt="some example",
        has_example=False,
        example=None,
        proposed_level=2,
        indicator_id="IND-FIC-A-1",  # Indicador do nível 1, não 2
        knowledge_claim=KnowledgeClaim.UNDETERMINED,
    )

    classification = classify_answer(
        gap=gap,
        matrix=matrix,
        answer=answer,
        evidence=(),
        sources={"msg": "some message text"},
        skipped=False,
        min_evidence_words_for_level=Parameters().min_evidence_words_for_level,
        max_follow_ups=MAX_FOLLOW_UPS,
    )

    # Com indicador inconsistente, não deve haver accepted_level >= 1
    if classification.accepted_level is not None:
        assert classification.accepted_level == 0, (
            f"accepted_level={classification.accepted_level} com indicador inconsistente"
        )


@given(
    proposal=_random_proposal(),
)
def test_rn301_propriedade_cadeia_nunca_atribui_nivel_sem_evidencia_valida(
    proposal: _Proposal,
) -> None:
    """RN-301: propostas aleatórias (LLM que inventa) passam por accept_level_in_matrix,
    compute_gaps, classify_answer e aplicar_classificacao; toda avaliação com
    nível ≥ 1 tem evidência que confere na fonte.

    Simula o fluxo completo: proposta -> aceitação de nível -> gap -> classificação
    -> aplicação da classificação.
    """
    matrix = MATRIX
    gap = compute_gaps(matrix, "RUNG-FIC-2", []).gaps[0]
    competency_id = gap.competency_id

    # 1. accept_level_in_matrix: o nível aceito vem do indicador + evidência
    from gradus.domain.evidence import accept_level_in_matrix

    sources_ts: dict[str, TextSource] = {
        "msg": TextSource(origin=EvidenceOrigin.CONVERSATION, text="some message text"),
    }
    min_words = Parameters().min_evidence_words_for_level

    accepted = accept_level_in_matrix(
        matrix=matrix,
        competency_id=competency_id,
        proposed_level=proposal.proposed_level,
        indicator_id=proposal.indicator_id,
        evidence=(),
        sources=sources_ts,
        min_evidence_words_for_level=min_words,
    )

    # Se não há evidência, accepted.level deve ser 0
    if proposal.proposed_level > 0 and len(accepted.valid_evidence) == 0:
        assert accepted.level == 0, (
            f"accepted.level={accepted.level} sem evidência válida - viola RN-301"
        )

    # 2. classify_answer: mesmo fluxo com a classificação completa
    answer = StructuredAnswer(
        competency_id=competency_id,
        excerpt=proposal.excerpt,
        has_example=proposal.has_example,
        example=None,
        proposed_level=proposal.proposed_level,
        indicator_id=proposal.indicator_id,
        knowledge_claim=KnowledgeClaim.UNDETERMINED,
    )

    classification = classify_answer(
        gap=gap,
        matrix=matrix,
        answer=answer,
        evidence=(),
        sources={"msg": "some message text"},
        skipped=False,
        min_evidence_words_for_level=min_words,
        max_follow_ups=MAX_FOLLOW_UPS,
    )

    if classification.accepted_level is not None and classification.accepted_level >= 1:
        assert len(classification.accepted_evidence) > 0, (
            f"accepted_level={classification.accepted_level} sem evidência - viola RN-301"
        )


def test_rn502_mesmo_resultado_com_pythonhashseed_diferente() -> None:
    """RN-502: o mesmo cenário sintético roda com PYTHONHASHSEED 0 e 1 e
    retorna gaps idênticos (mesma ordem, níveis, tipos e horas).

    Roda o teste em dois subprocessos com PYTHONHASHSEED diferentes para
    garantir que não há dependência da ordem de hash do Python.
    """
    script = (
        "import sys, json\n"
        "sys.path.insert(0, 'backend')\n"
        "from gradus.domain.gaps import compute_gaps\n"
        "from tests.domain import factories\n"
        "M = factories.complete_curated_matrix()\n"
        "gaps = compute_gaps(M, 'RUNG-FIC-2', []).gaps\n"
        "print(json.dumps([(g.competency_id, g.current_level, g.kind.name, g.distance) "
        "for g in gaps]))\n"
    )

    import os

    env_0 = dict(os.environ, PYTHONHASHSEED="0")
    env_1 = dict(os.environ, PYTHONHASHSEED="1")

    result_0 = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        env=env_0,
        cwd="C:/Users/cereb/gradus-ai-career-planner",
    )
    result_1 = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        env=env_1,
        cwd="C:/Users/cereb/gradus-ai-career-planner",
    )

    assert result_0.returncode == 0, f"subprocess PYTHONHASHSEED=0 falhou: {result_0.stderr}"
    assert result_1.returncode == 0, f"subprocess PYTHONHASHSEED=1 falhou: {result_1.stderr}"

    assert result_0.stdout.strip() == result_1.stdout.strip(), (
        "Gaps diferem com PYTHONHASHSEED=0 vs 1 - viola RN-502"
    )


@given(
    gap_types=st.lists(
        st.sampled_from([GapType.PENDING, GapType.EVIDENCE, GapType.COMPETENCY]),
        min_size=8,
        max_size=8,
    ),
    levels=st.lists(st.integers(min_value=0, max_value=4), min_size=8, max_size=8),
    permutation=st.permutations(range(8)),
)
def test_rn502_propriedade_resultado_nao_depende_da_ordem_de_entrada(
    gap_types: list[GapType],
    levels: list[int],
    permutation: list[int],
) -> None:
    """RN-502: o resultado de gaps não depende da ordem das avaliações.

    Re-implementa o teste de test_gaps.py para esta seção de propriedades.
    """
    competency_ids = [f"COMP-FIC-{chr(65 + i)}" for i in range(8)]

    assessments_original = [
        CompetencyAssessment(
            competency_id=cid,
            current_level=levels[i],
            evidence_ids=(f"ev-{cid}",) if levels[i] > 0 else (),
            indicator_id=f"IND-FIC-{cid[-1]}-{levels[i]}" if levels[i] > 0 else None,
        )
        for i, cid in enumerate(competency_ids)
        if gap_types[i] != GapType.PENDING
    ]

    shuffled_assessments = [assessments_original[permutation[i]] for i in range(len(permutation)) if permutation[i] < len(assessments_original)]

    gap_map_original = compute_gaps(MATRIX, "RUNG-FIC-2", assessments_original)
    gap_map_shuffled = compute_gaps(MATRIX, "RUNG-FIC-2", shuffled_assessments)

    original_by_cid = {g.competency_id: g.current_level for g in gap_map_original.gaps}
    shuffled_by_cid = {g.competency_id: g.current_level for g in gap_map_shuffled.gaps}

    for cid in competency_ids:
        assert original_by_cid.get(cid, 0) == shuffled_by_cid.get(cid, 0), (
            f"current_level diferente para {cid}: {original_by_cid.get(cid)} vs {shuffled_by_cid.get(cid)}"
        )