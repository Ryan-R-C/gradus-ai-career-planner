"""Escalas, enums, mapeamentos e entidades do domínio (seções 2 e 4; tarefas 01.1 e 01.3)."""

import dataclasses
from enum import StrEnum

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.dominio.modelos import (
    NIVEL_MAX,
    NIVEL_MIN,
    Area,
    Autopercepcao,
    AvaliacaoCompetencia,
    CompetenciaObservada,
    ContextoExemplo,
    DeclaraSaber,
    EtapaSessao,
    Evidencia,
    FonteMatriz,
    Importancia,
    OrigemEvidencia,
    Prioridade,
    RespostaEstruturada,
    SistemaReferencia,
    TipoItemPlano,
    TipoLacuna,
    TipoRequisito,
    TipoTransicao,
    contexto_sustenta_nivel,
    nivel_do_indicador_generico,
    prioridade_da_importancia,
)
from tests.dominio import fabricas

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
        "GEN_\N{ARABIC-INDIC DIGIT THREE}",  # int() aceitaria, a regra não
        "GEN_\N{FULLWIDTH DIGIT THREE}",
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


def test_secao22_tipos_de_lacuna_com_os_nomes_da_especificacao() -> None:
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


# ---------------------------------------------------------------- entidades de evidência (01.3)


def _observada(**campos: object) -> CompetenciaObservada:
    base: dict[str, object] = {
        "rotulo": "Mensageria",
        "nivel": 2,
        "evidencia_ids": ("ev-cv-1",),
        "indicador_id": "GEN_2",
        "editada_pela_pessoa": False,
    }
    return CompetenciaObservada(**{**base, **campos})  # type: ignore[arg-type]


def _avaliacao(**campos: object) -> AvaliacaoCompetencia:
    base: dict[str, object] = {
        "competencia_id": "SINT_COMP_A",
        "nivel_atual": 2,
        "evidencia_ids": ("ev-cv-1",),
        "indicador_id": "SINT_COMP_A_2",
        "com_prova_publica": False,
        "editada_pela_pessoa": False,
    }
    return AvaliacaoCompetencia(**{**base, **campos})  # type: ignore[arg-type]


def _resposta(**campos: object) -> RespostaEstruturada:
    base: dict[str, object] = {
        "competencia_id": "SINT_COMP_A",
        "trecho": fabricas.MENSAGEM_SINTETICA,
        "tem_exemplo": True,
        "exemplo": fabricas.exemplo(),
        "nivel_proposto": 2,
        "indicador_id": "SINT_COMP_A_2",
        "declara_saber": DeclaraSaber.SIM,
    }
    return RespostaEstruturada(**{**base, **campos})  # type: ignore[arg-type]


def test_rn301_competencia_observada_com_nivel_e_sem_evidencia_e_rejeitada() -> None:
    with pytest.raises(ValueError, match="RN-301"):
        _observada(nivel=1, evidencia_ids=())


def test_rn301_avaliacao_com_nivel_e_sem_evidencia_e_rejeitada() -> None:
    with pytest.raises(ValueError, match="RN-301"):
        _avaliacao(nivel_atual=3, evidencia_ids=())


def test_rn301_nivel_0_sem_evidencia_e_aceito() -> None:
    assert _observada(nivel=0, evidencia_ids=(), indicador_id=None).nivel == 0
    assert _avaliacao(nivel_atual=0, evidencia_ids=(), indicador_id=None).nivel_atual == 0


def test_rn304_nivel_com_evidencia_mas_sem_indicador_e_rejeitado() -> None:
    """Indicador inexistente dá nível 0 (RN-304): nível 1 ou mais exige indicador citado."""
    with pytest.raises(ValueError, match="RN-304"):
        _observada(nivel=1, indicador_id=None)
    with pytest.raises(ValueError, match="RN-304"):
        _avaliacao(nivel_atual=1, indicador_id=None)


def test_rn304_competencia_observada_acima_do_indicador_generico_e_rejeitada() -> None:
    """O nível aceito é no máximo o do indicador (RN-304); na etapa 1, GEN_n vale n."""
    with pytest.raises(ValueError, match="RN-304"):
        _observada(nivel=3, indicador_id="GEN_2")
    assert _observada(nivel=1, indicador_id="GEN_2").nivel == 1  # baixar é livre (RN-309)


@pytest.mark.parametrize("indicador_id", ["GEN_0", "GEN_5", "gen_2", "SINT_COMP_A_2"])
def test_rn304_competencia_observada_so_cita_indicador_generico(indicador_id: str) -> None:
    with pytest.raises(ValueError, match="RN-304"):
        _observada(indicador_id=indicador_id)


@pytest.mark.parametrize("nivel", [-1, 5, True])
def test_rn304_nivel_proposto_fora_de_0_a_4_e_rejeitado(nivel: object) -> None:
    with pytest.raises(ValueError, match="nivel_proposto"):
        _resposta(nivel_proposto=nivel)
    with pytest.raises(ValueError, match="nivel"):
        _observada(nivel=nivel)
    with pytest.raises(ValueError, match="nivel_atual"):
        _avaliacao(nivel_atual=nivel)


def test_secao4_resposta_estruturada_aceita_tem_exemplo_e_exemplo_incoerentes() -> None:
    """Quem decide se há exemplo válido é a classificação (RN-509, RN-510), não a entidade."""
    assert _resposta(tem_exemplo=False).exemplo is not None
    assert _resposta(tem_exemplo=True, exemplo=None).exemplo is None


def test_rn305_evidencia_de_curriculo_nao_tem_exemplo() -> None:
    evidencia = fabricas.evidencia_de_curriculo()
    with pytest.raises(ValueError, match="RN-305"):
        dataclasses.replace(evidencia, exemplo=fabricas.exemplo())


def test_rn305_evidencia_de_conversa_pode_ter_ou_nao_exemplo() -> None:
    com = fabricas.evidencia_de_conversa()
    assert com.exemplo is not None
    assert dataclasses.replace(com, exemplo=None).exemplo is None


@pytest.mark.parametrize(
    ("inicio", "fim"),
    [(-1, 3), (3, 3), (5, 2), (True, 3)],
)
def test_secao4_evidencia_com_posicoes_sem_sentido_e_rejeitada(inicio: object, fim: object) -> None:
    """Posições formam um intervalo não vazio [inicio, fim); a conferência na fonte é da 01.6."""
    with pytest.raises(ValueError, match="inicio"):
        dataclasses.replace(fabricas.evidencia_de_curriculo(), inicio=inicio, fim=fim)


@pytest.mark.parametrize("campo", ["id", "fonte_id"])
def test_secao4_evidencia_sem_identificador_e_rejeitada(campo: str) -> None:
    with pytest.raises(ValueError, match=campo):
        dataclasses.replace(fabricas.evidencia_de_curriculo(), **{campo: " "})


def test_secao4_evidencia_ids_repetidos_sao_rejeitados() -> None:
    with pytest.raises(ValueError, match="evidencia_ids"):
        _observada(evidencia_ids=("ev-1", "ev-1"))


def test_rn301_evidencia_ids_como_texto_solto_e_rejeitado() -> None:
    """Um texto viraria uma tupla de letras e sustentaria nível sem evidência de verdade."""
    with pytest.raises(ValueError, match="evidencia_ids"):
        _observada(evidencia_ids="ev-1")
    with pytest.raises(ValueError, match="evidencia_ids"):
        _avaliacao(evidencia_ids="ev-1")


@pytest.mark.parametrize("indicador_id", [7, "", " "])
def test_secao4_resposta_estruturada_com_indicador_que_nao_e_texto_e_rejeitada(
    indicador_id: object,
) -> None:
    with pytest.raises(ValueError, match="indicador_id"):
        _resposta(indicador_id=indicador_id)


def test_secao4_entidades_sao_imutaveis_e_guardam_tuplas() -> None:
    observada = _observada(evidencia_ids=["ev-cv-1"])
    assert observada.evidencia_ids == ("ev-cv-1",)
    with pytest.raises(dataclasses.FrozenInstanceError):
        observada.nivel = 4  # type: ignore[misc]


def test_secao4_fabrica_monta_evidencia_nas_posicoes_da_fonte() -> None:
    fonte = fabricas.FRASES_SINTETICAS[1]
    evidencia = fabricas.evidencia_de_curriculo(fonte, "duas pessoas do time")
    assert isinstance(evidencia, Evidencia)
    assert fonte[evidencia.inicio : evidencia.fim] == evidencia.trecho == "duas pessoas do time"
