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
    CargoAtual,
    CompetenciaObservada,
    ContextoExemplo,
    Curadoria,
    DeclaraSaber,
    EtapaSessao,
    Evidencia,
    FonteMatriz,
    Importancia,
    Indicador,
    Lacuna,
    Objetivo,
    OrigemEvidencia,
    Prioridade,
    ReferenciaExterna,
    RequisitoFormal,
    RespostaEstruturada,
    SistemaReferencia,
    TextoBilingue,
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


# ---------------------------------------------------------------- matriz, objetivo e lacuna (01.4)


def test_rn304_matriz_localiza_competencia_e_nivel_do_indicador() -> None:
    matriz = fabricas.matriz_sintetica()
    localizado = matriz.localizar_indicador("SINT_COMP_B_3")
    assert localizado is not None
    competencia, nivel = localizado
    assert (competencia.id, nivel) == ("SINT_COMP_B", 3)


@pytest.mark.parametrize("indicador_id", ["SINT_INEXISTENTE", "sint_comp_b_3", ""])
def test_rn304_matriz_nao_localiza_indicador_inexistente(indicador_id: str) -> None:
    assert fabricas.matriz_sintetica().localizar_indicador(indicador_id) is None


def test_secao4_matriz_encontra_competencia_e_degrau_pelo_id() -> None:
    matriz = fabricas.matriz_sintetica()
    competencia = matriz.competencia("SINT_COMP_A")
    degrau = matriz.degrau("SINT_DEGRAU_2")
    assert competencia is not None
    assert competencia.importancia is Importancia.ESSENCIAL
    assert degrau is not None
    assert degrau.nivel_esperado["SINT_COMP_A"] == 3
    assert matriz.competencia("SINT_INEXISTENTE") is None
    assert matriz.degrau("SINT_INEXISTENTE") is None


def test_rn304_matriz_com_id_de_indicador_repetido_e_rejeitada() -> None:
    """Cada indicador pertence a uma só competência e a um só nível (RN-304)."""
    a = fabricas.competencia("SINT_COMP_A")
    copia_de_a = dataclasses.replace(fabricas.competencia("SINT_COMP_A"), id="SINT_COMP_D")
    with pytest.raises(ValueError, match="RN-304"):
        fabricas.matriz_sintetica(competencias=(a, copia_de_a))
    indicador = Indicador(id="SINT_X", texto=fabricas.texto("Indicador"))
    with pytest.raises(ValueError, match="RN-304"):
        dataclasses.replace(a, indicadores={1: (indicador,), 2: (indicador,)})


def test_secao4_matriz_com_id_repetido_de_competencia_ou_degrau_e_rejeitada() -> None:
    a = fabricas.competencia("SINT_COMP_A")
    b = fabricas.competencia("SINT_COMP_B")
    with pytest.raises(ValueError, match="competencias"):
        fabricas.matriz_sintetica(competencias=(a, dataclasses.replace(b, id="SINT_COMP_A")))
    degrau = fabricas.degrau("SINT_DEGRAU_1", 1, {"SINT_COMP_A": 1})
    with pytest.raises(ValueError, match="degraus"):
        fabricas.matriz_sintetica(degraus=(degrau, degrau))


def test_secao4_matriz_com_id_repetido_de_requisito_ou_tipo_de_prova_e_rejeitada() -> None:
    matriz = fabricas.matriz_sintetica()
    requisito = RequisitoFormal(
        id="SINT_REQ_1",
        tipo=TipoRequisito.FORMACAO,
        descricao=fabricas.texto("Requisito fictício"),
        fonte_oficial="https://exemplo.invalid/fonte-ficticia",
    )
    with pytest.raises(ValueError, match="requisitos_formais"):
        dataclasses.replace(matriz, requisitos_formais=(requisito, requisito))
    with pytest.raises(ValueError, match="tipos_prova"):
        dataclasses.replace(matriz, tipos_prova=matriz.tipos_prova * 2)


@pytest.mark.parametrize("nivel", [0, 5, True])
def test_rn503_nivel_esperado_fora_de_1_a_4_e_rejeitado(nivel: object) -> None:
    with pytest.raises(ValueError, match="nivel_esperado"):
        fabricas.degrau("SINT_DEGRAU_1", 1, {"SINT_COMP_A": nivel})  # type: ignore[dict-item]


@pytest.mark.parametrize("nivel", [0, 5])
def test_secao4_indicador_em_nivel_fora_de_1_a_4_e_rejeitado(nivel: int) -> None:
    with pytest.raises(ValueError, match="indicadores"):
        fabricas.competencia("SINT_COMP_A", niveis=(1, nivel))


def test_secao4_matriz_aceita_os_defeitos_de_conteudo_que_a_validacao_lista() -> None:
    """`validar_matriz` (tarefa 02.1) lista estes defeitos de uma vez; a entidade não os recusa."""
    sem_nivel_4 = fabricas.competencia("SINT_COMP_A", niveis=(1, 2, 3))
    sem_ingles = dataclasses.replace(sem_nivel_4, nome=TextoBilingue(pt="Só em português", en=""))
    degrau_com_desconhecida = fabricas.degrau("SINT_DEGRAU_1", 1, {"SINT_DESCONHECIDA": 2})
    matriz = fabricas.matriz_sintetica(
        competencias=(sem_ingles,), degraus=(degrau_com_desconhecida,), versao=""
    )
    requisito_sem_fonte = RequisitoFormal(
        id="SINT_REQ_1",
        tipo=TipoRequisito.FORMACAO,
        descricao=fabricas.texto("Requisito fictício"),
        fonte_oficial="",
    )
    indicador_vazio = Indicador(id="SINT_COMP_E_1", texto=TextoBilingue(pt="", en=""))
    competencia_sem_esco = dataclasses.replace(
        fabricas.competencia("SINT_COMP_E"), referencia_esco="", indicadores={1: (indicador_vazio,)}
    )
    incompleta = dataclasses.replace(
        matriz,
        competencias=(sem_ingles, competencia_sem_esco),
        degraus=(
            degrau_com_desconhecida,
            fabricas.degrau("SINT_DEGRAU_2", 1, {"": 1}),  # ordem repetida, ID vazio
        ),
        curadoria=Curadoria(autor="", data=None, fontes=("não é url",)),
        referencias=(ReferenciaExterna(sistema=SistemaReferencia.CBO, codigo_ou_url=""),),
        requisitos_formais=(requisito_sem_fonte,),
        tipos_prova=(),
    )
    assert incompleta.versao == ""
    assert len(incompleta.competencias) == 2  # bem abaixo do mínimo de uma matriz curada


def test_rn410_objetivo_registra_matriz_id_e_versao() -> None:
    objetivo = Objetivo(
        matriz_id="SINT_MATRIZ",
        matriz_versao="1.0",
        degrau_id="SINT_DEGRAU_2",
        prazo_meses=3,
        horas_semana=5,
        tipo_empresa=None,
        tipo_transicao=TipoTransicao.SUBIR_NIVEL,
    )
    assert (objetivo.matriz_id, objetivo.matriz_versao) == ("SINT_MATRIZ", "1.0")
    with pytest.raises(ValueError, match="matriz_versao"):
        dataclasses.replace(objetivo, matriz_versao=" ")


@pytest.mark.parametrize(
    ("campo", "valor"), [("prazo_meses", 0), ("horas_semana", 0), ("prazo_meses", True)]
)
def test_secao4_objetivo_com_prazo_ou_horas_abaixo_de_1_e_rejeitado(
    campo: str, valor: object
) -> None:
    """O limite de baixo (1) é fixo; o de cima é parâmetro e fica com a validação (01.11)."""
    objetivo = Objetivo(
        matriz_id="SINT_MATRIZ",
        matriz_versao="1.0",
        degrau_id="SINT_DEGRAU_2",
        prazo_meses=3,
        horas_semana=5,
        tipo_empresa=None,
        tipo_transicao=TipoTransicao.SUBIR_NIVEL,
    )
    with pytest.raises(ValueError, match=campo):
        dataclasses.replace(objetivo, **{campo: valor})


def test_secao4_cargo_atual_com_degrau_sem_matriz_e_rejeitado() -> None:
    digitado = CargoAtual(
        matriz_id=None, degrau_id=None, texto="Cargo digitado fictício", area=Area.OUTRA
    )
    assert digitado.matriz_id is None
    with pytest.raises(ValueError, match="degrau_id"):
        dataclasses.replace(digitado, degrau_id="SINT_DEGRAU_1")


def _lacuna(**campos: object) -> Lacuna:
    base: dict[str, object] = {
        "competencia_id": "SINT_COMP_A",
        "nivel_atual": 1,
        "nivel_esperado": 3,
        "distancia": 2,
        "importancia": Importancia.ESSENCIAL,
        "prioridade": Prioridade.ALTA,
        "ordem": 1,
        "tipo": TipoLacuna.NAO_CLASSIFICADA,
        "aprofundamentos": 0,
    }
    return Lacuna(**{**base, **campos})  # type: ignore[arg-type]


def test_secao4_lacuna_distancia_e_esperado_menos_atual_provisorio() -> None:
    """Provisório: a resposta da Q-01-5 (lacuna depois do passo 2) pode mudar esta conferência."""
    assert _lacuna().distancia == 2
    with pytest.raises(ValueError, match="distancia"):
        _lacuna(distancia=1)
    with pytest.raises(ValueError, match="distancia"):
        _lacuna(nivel_atual=3, distancia=0)


def test_rn504_lacuna_com_prioridade_diferente_da_importancia_e_rejeitada() -> None:
    with pytest.raises(ValueError, match="RN-504"):
        _lacuna(importancia=Importancia.DESEJAVEL, prioridade=Prioridade.ALTA)


@pytest.mark.parametrize(
    ("campo", "valor"), [("ordem", 0), ("aprofundamentos", -1), ("nivel_esperado", 5)]
)
def test_secao4_lacuna_com_valor_fora_da_faixa_e_rejeitada(campo: str, valor: int) -> None:
    with pytest.raises(ValueError, match=campo):
        _lacuna(**{campo: valor})
