"""Escalas, enums e mapeamentos do domínio (seções 2 e 4; tarefa 01.1)."""

from enum import StrEnum

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.dominio.modelos import (
    NIVEL_MAX,
    NIVEL_MIN,
    Area,
    Autopercepcao,
    ContextoExemplo,
    DeclaraSaber,
    EtapaSessao,
    FonteMatriz,
    Importancia,
    OrigemEvidencia,
    Prioridade,
    SistemaReferencia,
    TipoItemPlano,
    TipoLacuna,
    TipoRequisito,
    TipoTransicao,
    contexto_sustenta_nivel,
    nivel_do_indicador_generico,
    prioridade_da_importancia,
)

# ---------------------------------------------------------------- seção 2.1


def test_secao2_1_escala_vai_de_0_a_4() -> None:
    assert (NIVEL_MIN, NIVEL_MAX) == (0, 4)


# ---------------------------------------------------------------- RN-504 (seção 2.3)


PRIORIDADE_DA_SECAO_2_3 = {
    Importancia.ESSENCIAL: Prioridade.ALTA,
    Importancia.IMPORTANTE: Prioridade.MEDIA,
    Importancia.DESEJAVEL: Prioridade.BAIXA,
}


@pytest.mark.parametrize(("importancia", "prioridade"), PRIORIDADE_DA_SECAO_2_3.items())
def test_rn504_prioridade_pela_importancia(
    importancia: Importancia, prioridade: Prioridade
) -> None:
    assert prioridade_da_importancia(importancia) is prioridade


def test_rn504_toda_importancia_tem_prioridade_no_teste() -> None:
    assert set(PRIORIDADE_DA_SECAO_2_3) == set(Importancia)


# ---------------------------------------------------------------- RN-304 (GEN_n)


@pytest.mark.parametrize(
    ("indicador_id", "nivel"),
    [("GEN_1", 1), ("GEN_2", 2), ("GEN_3", 3), ("GEN_4", 4)],
)
def test_rn304_gen_n_vale_n(indicador_id: str, nivel: int) -> None:
    assert nivel_do_indicador_generico(indicador_id) == nivel


@pytest.mark.parametrize(
    "indicador_id",
    [
        "GEN_0",
        "GEN_5",
        "gen_1",
        "Gen_1",
        "GEN_01",
        "GEN1",
        " GEN_1",
        "GEN_1 ",
        "GEN_٣",  # dígito árabe-índico 3: int() aceitaria, a regra não
        "GEN_３",  # dígito 3 de largura total
        "",
        "SINT_COMP_A_2",
    ],
)
def test_rn304_outros_ids_nao_sao_indicadores_genericos(indicador_id: str) -> None:
    assert nivel_do_indicador_generico(indicador_id) is None


GENERICOS = {"GEN_1": 1, "GEN_2": 2, "GEN_3": 3, "GEN_4": 4}


@given(st.one_of(st.text(), st.text(max_size=3).map(lambda sufixo: "GEN_" + sufixo)))
def test_rn304_propriedade_so_gen_1_a_gen_4_sao_indicadores_genericos(texto: str) -> None:
    assert nivel_do_indicador_generico(texto) == GENERICOS.get(texto)


# ---------------------------------------------------------------- RN-305

SUSTENTA_NIVEL = {
    ContextoExemplo.TRABALHO: True,
    ContextoExemplo.ESTAGIO: True,
    ContextoExemplo.VOLUNTARIADO: True,
    ContextoExemplo.PROJETO_PROPRIO: True,
    ContextoExemplo.CURSO: False,
    ContextoExemplo.OUTRO: False,
}


@pytest.mark.parametrize(("contexto", "sustenta"), SUSTENTA_NIVEL.items())
def test_rn305_contextos_que_sustentam_nivel(contexto: ContextoExemplo, sustenta: bool) -> None:
    assert contexto_sustenta_nivel(contexto) is sustenta


def test_rn305_todo_contexto_tem_decisao_no_teste() -> None:
    assert set(SUSTENTA_NIVEL) == set(ContextoExemplo)


# ---------------------------------------------------------------- RN-510 e seção 4


def test_rn510_tipos_de_lacuna_com_os_nomes_da_especificacao() -> None:
    assert [tipo.value for tipo in TipoLacuna] == [
        "INFORMACAO",
        "EVIDENCIA",
        "COMPETENCIA",
        "PENDENTE",
        "NAO_CLASSIFICADA",
    ]


NOMES_DA_ESPECIFICACAO: dict[type[StrEnum], tuple[str, ...]] = {
    Area: ("TECNOLOGIA", "ENFERMAGEM", "OUTRA"),
    Importancia: ("ESSENCIAL", "IMPORTANTE", "DESEJAVEL"),
    Prioridade: ("ALTA", "MEDIA", "BAIXA"),
    TipoLacuna: ("INFORMACAO", "EVIDENCIA", "COMPETENCIA", "PENDENTE", "NAO_CLASSIFICADA"),
    OrigemEvidencia: ("CURRICULO", "CONVERSA"),
    ContextoExemplo: (
        "TRABALHO",
        "ESTAGIO",
        "VOLUNTARIADO",
        "PROJETO_PROPRIO",
        "CURSO",
        "OUTRO",
    ),
    DeclaraSaber: ("SIM", "NAO", "INDEFINIDO"),
    Autopercepcao: ("ALINHADA", "SUBESTIMACAO", "SEM_EVIDENCIA_DO_NIVEL_DECLARADO"),
    TipoTransicao: ("SUBIR_NIVEL", "MUDANCA_FUNCAO", "MUDANCA_AREA"),
    EtapaSessao: ("CURRICULO", "OBJETIVO", "LACUNAS", "PLANO", "CHECKIN", "CONCLUIDA"),
    FonteMatriz: ("CURADA", "RASCUNHO"),
    SistemaReferencia: ("ESCO", "CBO", "QBQ", "ESCADA_PUBLICADA"),
    TipoRequisito: ("FORMACAO", "REGISTRO_PROFISSIONAL", "CERTIFICACAO_OBRIGATORIA"),
    TipoItemPlano: ("AJUSTE_CURRICULO", "PROVA", "ESTUDO"),
}


@pytest.mark.parametrize(
    ("enum", "nomes"),
    NOMES_DA_ESPECIFICACAO.items(),
    ids=[enum.__name__ for enum in NOMES_DA_ESPECIFICACAO],
)
def test_secao4_enums_com_os_nomes_e_valores_da_especificacao(
    enum: type[StrEnum], nomes: tuple[str, ...]
) -> None:
    assert issubclass(enum, StrEnum)
    assert tuple(membro.name for membro in enum) == nomes
    assert all(membro.value == membro.name for membro in enum)
