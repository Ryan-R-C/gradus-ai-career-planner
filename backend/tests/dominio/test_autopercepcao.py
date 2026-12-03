"""Autopercepção: nível evidenciado contra o autodeclarado (RN-308; tarefa 01.10)."""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.dominio import autopercepcao as modulo
from gradus.dominio import modelos
from gradus.dominio.autopercepcao import ResultadoAutopercepcao, avaliar_autopercepcao
from gradus.dominio.modelos import Autopercepcao, CompetenciaObservada


def _observada(
    rotulo: str, nivel: int, *, indicador: int | None = None, editada: bool = False
) -> CompetenciaObservada:
    """Competência observada sintética.

    `nivel` é o nível aceito; `indicador` é o n do `GEN_n` citado (por padrão, o próprio nível).
    Os dois diferem quando a aceitação baixa o nível, como no trecho curto (RN-303).
    """
    n = nivel if indicador is None else indicador
    return CompetenciaObservada(
        rotulo=rotulo,
        nivel=nivel,
        evidencia_ids=(f"ev-{rotulo}",) if n else (),
        indicador_id=f"GEN_{n}" if n else None,
        editada_pela_pessoa=editada,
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


def test_rn308_usa_o_nivel_aceito_e_nao_o_do_indicador() -> None:
    """Trecho curto citando GEN_3 tem teto 1 (RN-303): conta 1, não 3 (regra de ouro 1)."""
    curta = _observada("curta", 1, indicador=3)
    resultado = avaliar_autopercepcao(2, [curta, _observada("sem-nivel", 0, indicador=4)])
    assert resultado.nivel_evidenciado == 1
    assert resultado.autopercepcao is Autopercepcao.SEM_EVIDENCIA_DO_NIVEL_DECLARADO
    assert resultado.competencias_de_maior_nivel == (curta,)
    longa = _observada("longa", 1, indicador=1)
    assert avaliar_autopercepcao(1, [curta, longa]).competencias_de_maior_nivel == (curta, longa)


def test_rn308_competencia_editada_pela_pessoa_entra_no_calculo() -> None:
    """RN-309: a pessoa sobe nível com exemplo ou baixa livremente; vale o nível editado."""
    subiu = _observada("com-exemplo-novo", 3, editada=True)
    baixou = _observada("baixada", 1, indicador=4, editada=True)
    resultado = avaliar_autopercepcao(2, [baixou, subiu])
    assert resultado.nivel_evidenciado == 3
    assert resultado.autopercepcao is Autopercepcao.SUBESTIMACAO
    assert resultado.competencias_de_maior_nivel == (subiu,)
    so_baixada = avaliar_autopercepcao(1, [baixou])
    assert (so_baixada.nivel_evidenciado, so_baixada.autopercepcao) == (1, Autopercepcao.ALINHADA)


@pytest.mark.parametrize(
    "competencias",
    [
        [_observada("A", 2), 3],
        [SimpleNamespace(nivel=4, evidencia_ids=(), indicador_id=None)],
        _observada("A", 2),
        None,
        3,
        "GEN_3",
        {_observada("A", 2): "valor"},
    ],
    ids=["item-int", "item-com-nivel", "uma-so", "none", "int", "texto", "mapa"],
)
def test_secao4_recusa_o_que_nao_e_colecao_de_competencia_observada(competencias: object) -> None:
    """Seção 4 (`Perfil.competencias_observadas`). Um objeto qualquer com `nivel` 4 e sem
    evidência daria SUBESTIMACAO (regra de ouro 1). A mensagem leva o tipo, não o conteúdo."""
    with pytest.raises(ValueError, match="CompetenciaObservada") as erro:
        avaliar_autopercepcao(2, competencias)  # type: ignore[arg-type]
    assert "evidencia_ids" not in str(erro.value)
    assert "rotulo" not in str(erro.value)


def _textos_fora_de_docstring(arvore: ast.AST) -> set[str]:
    """Textos literais do módulo, sem docstrings (que podem citar o termo para negá-lo)."""
    docstrings = {
        id(no.body[0].value)
        for no in ast.walk(arvore)
        if isinstance(no, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
        and no.body
        and isinstance(no.body[0], ast.Expr)
        and isinstance(no.body[0].value, ast.Constant)
    }
    return {
        no.value
        for no in ast.walk(arvore)
        if isinstance(no, ast.Constant) and isinstance(no.value, str) and id(no) not in docstrings
    }


@pytest.mark.parametrize(
    "arquivo", [modulo.__file__, modelos.__file__], ids=["autopercepcao", "modelos"]
)
def test_rn308_nenhum_identificador_fala_em_superestimacao(arquivo: str) -> None:
    """A RN-308 proíbe chamar de superestimação: nem nomes nem textos do código usam o termo.

    Varre `autopercepcao.py` e `modelos.py` (onde fica o enum `Autopercepcao`).
    """
    arvore = ast.parse(Path(arquivo).read_text(encoding="utf-8"))
    nomes = _textos_fora_de_docstring(arvore)
    nomes |= {no.id for no in ast.walk(arvore) if isinstance(no, ast.Name)}
    nomes |= {no.attr for no in ast.walk(arvore) if isinstance(no, ast.Attribute)}
    nomes |= {
        no.name
        for no in ast.walk(arvore)
        if isinstance(no, ast.FunctionDef | ast.ClassDef | ast.AsyncFunctionDef)
    }
    nomes |= {no.arg for no in ast.walk(arvore) if isinstance(no, ast.arg)}
    nomes |= {no.arg for no in ast.walk(arvore) if isinstance(no, ast.keyword) and no.arg}
    nomes |= {membro.name for membro in Autopercepcao} | {m.value for m in Autopercepcao}
    proibidos = ("superestim", "overestim")
    assert not [nome for nome in nomes if any(p in nome.lower() for p in proibidos)]


@st.composite
def _competencias(draw: st.DrawFn) -> list[CompetenciaObservada]:
    """Indicador GEN_1 a GEN_4 (0: sem indicador nem evidência), nível de 0 até ele."""
    competencias = []
    for i in range(draw(st.integers(min_value=0, max_value=8))):
        indicador = draw(st.integers(min_value=0, max_value=4))
        nivel = draw(st.integers(min_value=0, max_value=indicador))
        editada = draw(st.booleans())
        competencias.append(_observada(f"C{i}", nivel, indicador=indicador, editada=editada))
    return competencias


@given(st.integers(min_value=1, max_value=4), _competencias())
def test_rn308_propriedade_autopercepcao_segue_a_tabela(
    declarado: int, competencias: list[CompetenciaObservada]
) -> None:
    niveis = [c.nivel for c in competencias]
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
