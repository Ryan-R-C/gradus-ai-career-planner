"""Escalas, enums, mapeamentos e entidades do domínio (seções 2 e 4; tarefas 01.1, 01.3 e 01.4)."""

import copy
import dataclasses
import pickle
from collections.abc import Callable
from datetime import UTC, date, datetime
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
    Degrau,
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
    TipoProva,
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


# ---------------------------------------------------------------- matriz, objetivo e lacuna (01.4)


def test_rn304_matriz_localiza_competencia_e_nivel_do_indicador() -> None:
    matriz = fabricas.matriz_ficticia()
    localizado = matriz.localizar_indicador("IND-FIC-A-3")
    assert localizado is not None
    competencia, nivel = localizado
    assert competencia.id == "COMP-FIC-A"
    assert nivel == 3
    assert matriz.localizar_indicador("IND-FIC-B-1") == (matriz.competencia("COMP-FIC-B"), 1)


@pytest.mark.parametrize("indicador_id", ["IND-INEXISTENTE", "GEN_3", "", "ind-fic-a-3"])
def test_rn304_indicador_que_nao_esta_na_matriz_nao_e_localizado(indicador_id: str) -> None:
    assert fabricas.matriz_ficticia().localizar_indicador(indicador_id) is None


def test_rn304_matriz_com_id_de_indicador_repetido_e_rejeitada() -> None:
    a = fabricas.competencia("A")
    b = dataclasses.replace(
        fabricas.competencia("B"),
        indicadores={1: (Indicador(id="IND-FIC-A-1", texto=fabricas.texto("repetido")),)},
    )
    with pytest.raises(ValueError, match="IND-FIC-A-1"):
        fabricas.matriz_ficticia(competencias=(a, b), degraus=())


def test_rn304_competencia_com_id_de_indicador_repetido_entre_niveis_e_rejeitada() -> None:
    indicador = Indicador(id="IND-FIC-X", texto=fabricas.texto("x"))
    with pytest.raises(ValueError, match="IND-FIC-X"):
        dataclasses.replace(
            fabricas.competencia("A"), indicadores={1: (indicador,), 2: (indicador,)}
        )


@pytest.mark.parametrize("nivel", [0, 5, -1, True, 2.0, "2"])
def test_secao4_indicadores_so_nos_niveis_1_a_4(nivel: object) -> None:
    indicador = Indicador(id="IND-FIC-X", texto=fabricas.texto("x"))
    with pytest.raises(ValueError, match="1 a 4"):
        dataclasses.replace(fabricas.competencia("A"), indicadores={nivel: (indicador,)})


def test_secao4_competencia_guarda_indicadores_imutaveis_e_ordenados_por_nivel() -> None:
    competencia = fabricas.competencia("A", niveis=(3, 1))
    assert list(competencia.indicadores) == [1, 3]
    assert isinstance(competencia.indicadores[1], tuple)
    with pytest.raises(TypeError):
        competencia.indicadores[2] = ()  # type: ignore[index]


@pytest.mark.parametrize("nivel", [0, 5, -1, True, 2.5, "3"])
def test_rn503_nivel_esperado_fora_de_1_a_4_e_rejeitado(nivel: object) -> None:
    with pytest.raises(ValueError, match="nivel_esperado"):
        Degrau(
            id="DEG-FIC-X",
            nome=fabricas.texto("x"),
            ordem=1,
            nivel_esperado={"COMP-FIC-A": nivel},  # type: ignore[dict-item]
        )


def test_secao4_matriz_com_id_de_competencia_repetido_e_rejeitada() -> None:
    a = fabricas.competencia("A")
    b = dataclasses.replace(fabricas.competencia("B"), id="COMP-FIC-A")
    with pytest.raises(ValueError, match="COMP-FIC-A"):
        fabricas.matriz_ficticia(competencias=(a, b), degraus=())


def test_secao4_matriz_com_id_ou_ordem_de_degrau_repetido_e_rejeitada() -> None:
    d1 = Degrau(id="DEG-FIC-1", nome=fabricas.texto("1"), ordem=1, nivel_esperado={})
    with pytest.raises(ValueError, match="DEG-FIC-1"):
        fabricas.matriz_ficticia(degraus=(d1, dataclasses.replace(d1, ordem=2)))
    with pytest.raises(ValueError, match="ordem"):
        fabricas.matriz_ficticia(degraus=(d1, dataclasses.replace(d1, id="DEG-FIC-2")))


def test_secao4_matriz_acha_competencia_e_degrau_pelo_id() -> None:
    matriz = fabricas.matriz_ficticia()
    competencia = matriz.competencia("COMP-FIC-B")
    assert competencia is not None
    assert competencia.importancia is Importancia.DESEJAVEL
    degrau = matriz.degrau("DEG-FIC-2")
    assert degrau is not None
    assert degrau.nivel_esperado["COMP-FIC-A"] == 3
    assert matriz.competencia("COMP-INEXISTENTE") is None
    assert matriz.degrau("DEG-INEXISTENTE") is None


def test_secao4_matriz_guarda_colecoes_em_tuplas() -> None:
    matriz = fabricas.matriz_ficticia()
    campos = ("referencias", "degraus", "competencias", "requisitos_formais", "tipos_prova")
    com_listas = dataclasses.replace(matriz, **{c: list(getattr(matriz, c)) for c in campos})
    for campo in campos:
        assert isinstance(getattr(com_listas, campo), tuple)
    assert com_listas == matriz
    with pytest.raises(dataclasses.FrozenInstanceError):
        matriz.versao = "outra"  # type: ignore[misc]


@pytest.mark.parametrize(("pt", "en"), [("", "x"), ("x", ""), ("  ", "x"), ("x", None)])
def test_secao4_texto_bilingue_exige_pt_e_en(pt: object, en: object) -> None:
    with pytest.raises(ValueError, match="texto"):
        TextoBilingue(pt=pt, en=en)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "url",
    ["", "exemplo.invalid/fonte", "ftp://exemplo.invalid/x", "https://", "https://a b.invalid"],
)
def test_secao4_fonte_oficial_e_fontes_da_curadoria_sao_urls(url: str) -> None:
    with pytest.raises(ValueError, match="URL"):
        RequisitoFormal(
            id="REQ-FIC-X",
            tipo=TipoRequisito.FORMACAO,
            descricao=fabricas.texto("x"),
            fonte_oficial=url,
        )
    with pytest.raises(ValueError, match="URL"):
        Curadoria(autor="Curadoria fictícia", data=date(2026, 1, 1), fontes=(url,))


def test_secao4_referencia_externa_tem_sistema_e_codigo() -> None:
    referencia = ReferenciaExterna(sistema="ESCADA_PUBLICADA", codigo_ou_url=fabricas.URL_FICTICIA)  # type: ignore[arg-type]
    assert referencia.sistema is SistemaReferencia.ESCADA_PUBLICADA
    with pytest.raises(ValueError, match="OUTRO"):
        ReferenciaExterna(sistema="OUTRO", codigo_ou_url="x")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="codigo_ou_url"):
        ReferenciaExterna(sistema=SistemaReferencia.CBO, codigo_ou_url=" ")


def test_secao4_tipo_de_prova_tem_id_nome_e_descricao() -> None:
    prova = TipoProva(id="PROVA-FIC-1", nome=fabricas.texto("p"), descricao=fabricas.texto("d"))
    assert prova.nome.pt == "p (pt)"
    with pytest.raises(ValueError, match="id"):
        TipoProva(id="", nome=fabricas.texto("p"), descricao=fabricas.texto("d"))


def test_secao4_cargo_atual_com_degrau_exige_matriz() -> None:
    cargo = CargoAtual(
        matriz_id="MATRIZ_FICTICIA",
        degrau_id="DEG-FIC-1",
        texto="Cargo fictício",
        area=Area.TECNOLOGIA,
    )
    assert cargo.area is Area.TECNOLOGIA
    livre = CargoAtual(matriz_id=None, degrau_id=None, texto="Cargo fictício livre", area="OUTRA")  # type: ignore[arg-type]
    assert livre.area is Area.OUTRA
    with pytest.raises(ValueError, match="degrau_id"):
        CargoAtual(matriz_id=None, degrau_id="DEG-FIC-1", texto="x", area=Area.TECNOLOGIA)


def _objetivo(**mudancas: object) -> Objetivo:
    dados: dict[str, object] = {
        "matriz_id": "MATRIZ_FICTICIA",
        "matriz_versao": "0.0.0-ficticia",
        "degrau_id": "DEG-FIC-2",
        "prazo_meses": 3,
        "horas_semana": 5,
        "tipo_empresa": None,
        "tipo_transicao": TipoTransicao.SUBIR_NIVEL,
    }
    dados.update(mudancas)
    return Objetivo(**dados)  # type: ignore[arg-type]


def test_rn410_objetivo_registra_matriz_id_e_versao() -> None:
    objetivo = _objetivo()
    assert (objetivo.matriz_id, objetivo.matriz_versao) == ("MATRIZ_FICTICIA", "0.0.0-ficticia")
    for campo in ("matriz_id", "matriz_versao", "degrau_id"):
        with pytest.raises(ValueError, match=campo):
            _objetivo(**{campo: ""})


@pytest.mark.parametrize(
    ("campo", "valor"),
    [("prazo_meses", 0), ("horas_semana", 0), ("prazo_meses", True), ("horas_semana", 1.5)],
)
def test_secao4_objetivo_prazo_e_horas_sao_inteiros_positivos(campo: str, valor: object) -> None:
    """Os tetos (MAX_PRAZO_MESES, MAX_HORAS_SEMANA) são parâmetros e ficam na tarefa 01.11."""
    with pytest.raises(ValueError, match=campo):
        _objetivo(**{campo: valor})


def test_secao4_objetivo_tipo_de_empresa_e_opcional_mas_nao_vazio() -> None:
    assert _objetivo(tipo_empresa="Startup fictícia").tipo_empresa == "Startup fictícia"
    with pytest.raises(ValueError, match="tipo_empresa"):
        _objetivo(tipo_empresa="  ")


def _lacuna(**mudancas: object) -> Lacuna:
    dados: dict[str, object] = {
        "competencia_id": "COMP-FIC-A",
        "nivel_atual": 1,
        "nivel_esperado": 3,
        "distancia": 2,
        "importancia": Importancia.ESSENCIAL,
        "prioridade": Prioridade.ALTA,
        "ordem": 1,
        "tipo": TipoLacuna.NAO_CLASSIFICADA,
        "aprofundamentos": 0,
    }
    dados.update(mudancas)
    return Lacuna(**dados)  # type: ignore[arg-type]


def test_rn503_lacuna_tem_distancia_igual_ao_esperado_menos_o_atual() -> None:
    assert _lacuna().distancia == 2
    with pytest.raises(ValueError, match="nível esperado maior que o atual"):
        _lacuna(distancia=1)


@pytest.mark.parametrize(
    "tipo",
    [
        TipoLacuna.EVIDENCIA,
        TipoLacuna.COMPETENCIA,
        TipoLacuna.PENDENTE,
        TipoLacuna.NAO_CLASSIFICADA,
    ],
)
def test_rn503_lacuna_sem_distancia_positiva_e_rejeitada(tipo: TipoLacuna) -> None:
    with pytest.raises(ValueError, match="nível esperado maior que o atual"):
        _lacuna(nivel_atual=3, nivel_esperado=3, distancia=0, tipo=tipo)


def test_rn503_lacuna_informacao_aceita_distancia_pela_q_01_5_provisorio() -> None:
    """Q-01-5 (issue #2): depois do passo 2 da RN-510, a distância ainda está em aberto.

    Até a resposta, a entidade não impõe a coerência da distância a uma lacuna INFORMACAO;
    só confere as faixas. A atualização da lacuna pelo passo 2 é a tarefa 01.17, bloqueada.
    """
    for atual, distancia in ((4, 0), (4, -2), (1, 1)):
        lacuna = _lacuna(
            tipo=TipoLacuna.INFORMACAO, nivel_atual=atual, nivel_esperado=2, distancia=distancia
        )
        assert lacuna.tipo is TipoLacuna.INFORMACAO


def test_rn504_lacuna_com_prioridade_diferente_da_importancia_e_rejeitada() -> None:
    with pytest.raises(ValueError, match="RN-504"):
        _lacuna(importancia=Importancia.DESEJAVEL, prioridade=Prioridade.ALTA)


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("nivel_atual", 5),
        ("nivel_esperado", 0),
        ("nivel_esperado", 5),
        ("ordem", 0),
        ("aprofundamentos", -1),
        ("competencia_id", ""),
    ],
)
def test_secao4_lacuna_com_valor_fora_da_faixa_e_rejeitada(campo: str, valor: object) -> None:
    with pytest.raises(ValueError, match=campo):
        _lacuna(**{campo: valor})


def test_secao4_matriz_rascunho_sem_curadoria_e_aceita() -> None:
    """As regras de conteúdo de rascunho (RN-406 a RN-408) entram nas etapas 2 e 11."""
    matriz = dataclasses.replace(
        fabricas.matriz_ficticia(),
        fonte=FonteMatriz.RASCUNHO,
        curadoria=None,
        requisitos_formais=(),
    )
    assert matriz.fonte is FonteMatriz.RASCUNHO


@pytest.mark.parametrize(
    "mudancas",
    [
        {"nivel_atual": 2, "nivel_esperado": 3, "distancia": True},
        {"tipo": TipoLacuna.INFORMACAO, "distancia": 1.5},
        {"tipo": TipoLacuna.INFORMACAO, "distancia": "2"},
    ],
)
def test_secao4_lacuna_com_distancia_nao_inteira_e_rejeitada(mudancas: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="distancia precisa ser um inteiro"):
        _lacuna(**mudancas)


# achado 2: bordas do nível esperado


@pytest.mark.parametrize("nivel", [1, 4])
def test_rn503_nivel_esperado_nas_bordas_1_e_4_e_aceito(nivel: int) -> None:
    degrau = Degrau(
        id="DEG-FIC-X", nome=fabricas.texto("x"), ordem=1, nivel_esperado={"COMP-FIC-A": nivel}
    )
    assert degrau.nivel_esperado["COMP-FIC-A"] == nivel
    lacuna = _lacuna(nivel_atual=0, nivel_esperado=nivel, distancia=nivel)
    assert lacuna.nivel_esperado == nivel


def test_secao4_lacuna_aceita_nivel_atual_nas_bordas() -> None:
    assert _lacuna(nivel_atual=0, nivel_esperado=1, distancia=1).nivel_atual == 0
    informacao = _lacuna(tipo=TipoLacuna.INFORMACAO, nivel_atual=4, nivel_esperado=4, distancia=0)
    assert informacao.nivel_atual == 4


# achado 3: localizar pela chave do nível e em qualquer posição


def test_rn304_matriz_localiza_pelo_nivel_da_chave_mesmo_com_niveis_salteados() -> None:
    matriz = fabricas.matriz_ficticia(
        competencias=(fabricas.competencia("A", niveis=(2, 4)),), degraus=()
    )
    assert matriz.localizar_indicador("IND-FIC-A-4") == (matriz.competencias[0], 4)
    assert matriz.localizar_indicador("IND-FIC-A-2") == (matriz.competencias[0], 2)


def test_rn304_matriz_localiza_o_segundo_indicador_do_mesmo_nivel() -> None:
    primeiro = Indicador(id="IND-FIC-A-3a", texto=fabricas.texto("a"))
    segundo = Indicador(id="IND-FIC-A-3b", texto=fabricas.texto("b"))
    competencia = dataclasses.replace(
        fabricas.competencia("A"), indicadores={3: (primeiro, segundo)}
    )
    matriz = fabricas.matriz_ficticia(competencias=(competencia,), degraus=())
    assert matriz.localizar_indicador("IND-FIC-A-3b") == (competencia, 3)


# achado 7: GEN_n é reservado às descrições genéricas


@pytest.mark.parametrize("indicador_id", ["GEN_1", "GEN_2", "GEN_3", "GEN_4"])
def test_secao2_1_competencia_com_indicador_gen_n_e_rejeitada(indicador_id: str) -> None:
    indicador = Indicador(id=indicador_id, texto=fabricas.texto("genérico"))
    with pytest.raises(ValueError, match=indicador_id):
        dataclasses.replace(fabricas.competencia("A"), indicadores={3: (indicador,)})


def test_secao2_1_ids_parecidos_com_gen_n_sao_aceitos_na_matriz() -> None:
    """Só os quatro IDs exatos da seção 2.1 são reservados (comparação exata, como na RN-304)."""
    indicadores = {
        1: (Indicador(id="GEN_0", texto=fabricas.texto("a")),),
        2: (Indicador(id="gen_2", texto=fabricas.texto("b")),),
        3: (Indicador(id="GEN_03", texto=fabricas.texto("c")),),
    }
    competencia = dataclasses.replace(fabricas.competencia("A"), indicadores=indicadores)
    assert list(competencia.indicadores) == [1, 2, 3]


# achado 4: degrau só com competências da matriz


def test_secao4_degrau_com_competencia_fora_da_matriz_e_rejeitado() -> None:
    orfao = Degrau(
        id="DEG-FIC-X",
        nome=fabricas.texto("x"),
        ordem=3,
        nivel_esperado={"COMP-FIC-A": 2, "COMP-INEXISTENTE": 4},
    )
    with pytest.raises(ValueError, match="COMP-INEXISTENTE"):
        fabricas.matriz_ficticia(degraus=(orfao,))


def test_secao4_degrau_sem_todas_as_competencias_fica_para_a_rn403() -> None:
    """Completude do degrau é conteúdo da RN-403, conferida na validação da matriz (etapa 2)."""
    parcial = Degrau(
        id="DEG-FIC-X", nome=fabricas.texto("x"), ordem=1, nivel_esperado={"COMP-FIC-A": 2}
    )
    assert fabricas.matriz_ficticia(degraus=(parcial,)).degrau("DEG-FIC-X") == parcial


# achado 5: cópia e pickle


def test_secao4_matriz_sobrevive_a_copia_e_pickle() -> None:
    matriz = fabricas.matriz_ficticia()
    for copia in (copy.deepcopy(matriz), pickle.loads(pickle.dumps(matriz))):
        assert copia == matriz
        assert hash(copia) == hash(matriz)
        assert copia.localizar_indicador("IND-FIC-A-3") == (copia.competencia("COMP-FIC-A"), 3)
        degrau = copia.degrau("DEG-FIC-2")
        assert degrau is not None
        with pytest.raises(TypeError):
            degrau.nivel_esperado["COMP-FIC-A"] = 1  # type: ignore[index]


# achado 6: decisões técnicas sobre degrau, requisito e tipo de prova


@pytest.mark.parametrize("ordem", [0, -1, True, 1.0])
def test_secao4_degrau_com_ordem_menor_que_1_ou_nao_inteira_e_rejeitado(ordem: object) -> None:
    with pytest.raises(ValueError, match="ordem"):
        Degrau(id="DEG-FIC-X", nome=fabricas.texto("x"), ordem=ordem, nivel_esperado={})  # type: ignore[arg-type]


def test_secao4_matriz_com_id_de_requisito_ou_tipo_de_prova_repetido_e_rejeitada() -> None:
    matriz = fabricas.matriz_ficticia()
    requisito = matriz.requisitos_formais[0]
    with pytest.raises(ValueError, match="REQ-FIC-1"):
        dataclasses.replace(matriz, requisitos_formais=(requisito, requisito))
    prova = matriz.tipos_prova[0]
    with pytest.raises(ValueError, match="PROVA-FIC-1"):
        dataclasses.replace(matriz, tipos_prova=(prova, prova))


# achado 8: conversões, cópias e tipos


def test_secao4_lacuna_e_objetivo_convertem_texto_em_enum() -> None:
    lacuna = _lacuna(tipo="INFORMACAO", nivel_atual=4, nivel_esperado=2, distancia=0)
    assert lacuna.tipo is TipoLacuna.INFORMACAO
    with pytest.raises(ValueError, match="nível esperado maior que o atual"):
        _lacuna(tipo="EVIDENCIA", nivel_atual=4, nivel_esperado=2, distancia=0)
    assert _objetivo(tipo_transicao="MUDANCA_AREA").tipo_transicao is TipoTransicao.MUDANCA_AREA
    assert _lacuna(importancia="IMPORTANTE", prioridade="MEDIA").prioridade is Prioridade.MEDIA


def test_secao4_degrau_e_competencia_copiam_o_mapa_recebido() -> None:
    niveis = {"COMP-FIC-A": 2}
    degrau = Degrau(id="DEG-FIC-X", nome=fabricas.texto("x"), ordem=1, nivel_esperado=niveis)
    niveis["COMP-FIC-A"] = 4
    assert degrau.nivel_esperado["COMP-FIC-A"] == 2
    indicadores = {1: (Indicador(id="IND-FIC-X", texto=fabricas.texto("x")),)}
    competencia = dataclasses.replace(fabricas.competencia("A"), indicadores=indicadores)
    indicadores[2] = ()
    assert list(competencia.indicadores) == [1]


def test_secao4_entidades_recusam_tipos_errados() -> None:
    with pytest.raises(ValueError, match="data"):
        Curadoria(autor="Curadoria fictícia", data=datetime(2026, 1, 1, tzinfo=UTC), fontes=())
    with pytest.raises(ValueError, match="texto"):
        Indicador(id="IND-FIC-X", texto="só pt")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="curadoria"):
        dataclasses.replace(fabricas.matriz_ficticia(), curadoria="Curadoria fictícia")
    with pytest.raises(ValueError, match="referencia_esco"):
        dataclasses.replace(fabricas.competencia("A"), referencia_esco=" ")


@pytest.mark.parametrize(
    "construir",
    [
        lambda: dataclasses.replace(fabricas.matriz_ficticia(), referencias=None),
        lambda: dataclasses.replace(
            fabricas.competencia("A"),
            indicadores={1: Indicador(id="IND-FIC-X", texto=fabricas.texto("x"))},
        ),
        lambda: Curadoria(autor="Curadoria fictícia", data=date(2026, 1, 1), fontes=None),
        lambda: dataclasses.replace(fabricas.matriz_ficticia(), degraus="DEG-FIC-1"),
    ],
)
def test_secao4_colecao_que_nao_e_colecao_da_value_error(construir: Callable[[], object]) -> None:
    with pytest.raises(ValueError, match="coleção"):
        construir()


def test_secao4_objetivo_aceita_prazo_e_horas_iguais_a_1() -> None:
    objetivo = _objetivo(prazo_meses=1, horas_semana=1)
    assert (objetivo.prazo_meses, objetivo.horas_semana) == (1, 1)
