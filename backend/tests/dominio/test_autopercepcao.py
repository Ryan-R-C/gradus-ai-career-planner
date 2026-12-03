"""Autopercepção: nível evidenciado contra o autodeclarado (RN-308; tarefa 01.10)."""

import ast
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.dominio import autopercepcao as modulo
from gradus.dominio.autopercepcao import ResultadoAutopercepcao, avaliar_autopercepcao
from gradus.dominio.modelos import Autopercepcao, CompetenciaObservada


def _observada(rotulo: str, nivel: int) -> CompetenciaObservada:
    """Competência observada sintética; nível ≥ 1 leva evidência e o GEN_n do próprio nível."""
    return CompetenciaObservada(
        rotulo=rotulo,
        nivel=nivel,
        evidencia_ids=(f"ev-{rotulo}",) if nivel else (),
        indicador_id=f"GEN_{nivel}" if nivel else None,
    )


def test_rn308_evidenciado_maior_que_autodeclarado_e_subestimacao() -> None:
    resultado = avaliar_autopercepcao(1, [_observada("Mensageria fictícia", 3)])
    assert resultado.nivel_evidenciado == 3
    assert resultado.autopercepcao is Autopercepcao.SUBESTIMACAO


def test_rn308_evidenciado_igual_e_alinhada() -> None:
    resultado = avaliar_autopercepcao(2, [_observada("A", 2), _observada("B", 1)])
    assert resultado.nivel_evidenciado == 2
    assert resultado.autopercepcao is Autopercepcao.ALINHADA


def test_rn308_evidenciado_menor_e_sem_evidencia_do_nivel_declarado() -> None:
    resultado = avaliar_autopercepcao(4, [_observada("A", 2)])
    assert resultado.nivel_evidenciado == 2
    assert resultado.autopercepcao is Autopercepcao.SEM_EVIDENCIA_DO_NIVEL_DECLARADO


def test_rn308_sem_competencias_observadas_o_evidenciado_e_0() -> None:
    """Nível 0 da seção 2.1 é "nenhuma evidência válida"."""
    resultado = avaliar_autopercepcao(1, [])
    assert resultado == ResultadoAutopercepcao(
        nivel_evidenciado=0,
        autopercepcao=Autopercepcao.SEM_EVIDENCIA_DO_NIVEL_DECLARADO,
        competencias_de_maior_nivel=(),
    )


def test_rn308_so_competencias_de_nivel_0_nao_tem_o_que_citar() -> None:
    resultado = avaliar_autopercepcao(1, [_observada("A", 0), _observada("B", 0)])
    assert resultado.nivel_evidenciado == 0
    assert resultado.competencias_de_maior_nivel == ()


@pytest.mark.parametrize("nivel", [0, 5, -1, True, 2.0])
def test_rn308_autodeclarado_fora_de_1_a_4_e_rejeitado(nivel: object) -> None:
    with pytest.raises(ValueError, match="nivel_autodeclarado"):
        avaliar_autopercepcao(nivel, [])  # type: ignore[arg-type]


def test_rn308_devolve_as_competencias_do_maior_nivel_na_ordem_recebida() -> None:
    c, a, b = _observada("C", 3), _observada("A", 1), _observada("B", 3)
    resultado = avaliar_autopercepcao(2, [c, a, b])
    assert resultado.competencias_de_maior_nivel == (c, b)


def test_rn308_aceita_qualquer_iteravel_uma_vez_so() -> None:
    resultado = avaliar_autopercepcao(2, (c for c in [_observada("A", 2)]))
    assert resultado.nivel_evidenciado == 2
    assert len(resultado.competencias_de_maior_nivel) == 1


def test_rn308_nenhum_identificador_fala_em_superestimacao() -> None:
    """A RN-308 proíbe chamar de superestimação; nem o código usa essa palavra como nome."""
    arvore = ast.parse(Path(modulo.__file__).read_text(encoding="utf-8"))
    nomes = {no.id for no in ast.walk(arvore) if isinstance(no, ast.Name)}
    nomes |= {no.attr for no in ast.walk(arvore) if isinstance(no, ast.Attribute)}
    nomes |= {
        no.name
        for no in ast.walk(arvore)
        if isinstance(no, ast.FunctionDef | ast.ClassDef | ast.AsyncFunctionDef)
    }
    nomes |= {no.arg for no in ast.walk(arvore) if isinstance(no, ast.arg)}
    nomes |= {no.arg for no in ast.walk(arvore) if isinstance(no, ast.keyword) and no.arg}
    nomes |= {membro.name for membro in Autopercepcao}
    proibidos = ("superestim", "overestim")
    assert not [nome for nome in nomes if any(p in nome.lower() for p in proibidos)]


@given(
    st.integers(min_value=1, max_value=4),
    st.lists(st.integers(min_value=0, max_value=4), max_size=8),
)
def test_rn308_propriedade_autopercepcao_segue_a_tabela(declarado: int, niveis: list[int]) -> None:
    competencias = [_observada(f"C{i}", nivel) for i, nivel in enumerate(niveis)]
    resultado = avaliar_autopercepcao(declarado, competencias)
    evidenciado = max(niveis, default=0)
    assert resultado.nivel_evidenciado == evidenciado
    esperado = (
        Autopercepcao.SUBESTIMACAO
        if evidenciado > declarado
        else Autopercepcao.ALINHADA
        if evidenciado == declarado
        else Autopercepcao.SEM_EVIDENCIA_DO_NIVEL_DECLARADO
    )
    assert resultado.autopercepcao is esperado
    de_maior_nivel = tuple(c for c in competencias if c.nivel == evidenciado) if evidenciado else ()
    assert resultado.competencias_de_maior_nivel == de_maior_nivel
