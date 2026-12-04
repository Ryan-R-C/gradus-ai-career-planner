"""Regras de conteúdo da matriz (RN-403, RN-404; tarefa 02.1).

Duas camadas, como diz o plano da etapa 2:
- o que a entidade `Matriz` já recusa ao ser construída (IDs, textos pt e en, URLs, versão);
- o que `validar_matriz` confere e devolve como lista de erros, todos de uma vez.

Matrizes e códigos ESCO e CBO são fictícios (regra de ouro 4).
"""

import dataclasses
from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parametros
from gradus.dominio.matriz import CodigoErroMatriz, ErroMatriz, validar_matriz
from gradus.dominio.modelos import (
    Curadoria,
    Degrau,
    FonteMatriz,
    Indicador,
    Matriz,
    ReferenciaExterna,
    RequisitoFormal,
    SistemaReferencia,
    TextoBilingue,
    TipoRequisito,
)
from tests.dominio import fabricas

PARAMETROS = Parametros()
E = CodigoErroMatriz


def _validar(matriz: Matriz) -> tuple[ErroMatriz, ...]:
    return validar_matriz(
        matriz,
        min_competencias=PARAMETROS.min_competencias_matriz,
        max_competencias=PARAMETROS.max_competencias_matriz,
        referencia_existe=fabricas.referencia_existe_ficticia,
        habilidade_esco_existe=fabricas.habilidade_esco_existe_ficticia,
    )


def _erro(codigo: CodigoErroMatriz, *caminho: str) -> ErroMatriz:
    return ErroMatriz(codigo=codigo, caminho=caminho)


def _rascunho(matriz: Matriz) -> Matriz:
    return dataclasses.replace(matriz, fonte=FonteMatriz.RASCUNHO)


# ---------------------------------------------------------------- matriz completa


def test_rn403_matriz_curada_completa_nao_tem_erros() -> None:
    assert _validar(fabricas.matriz_curada_completa()) == ()


# ---------------------------------------------------------------- só curada


@pytest.mark.parametrize(("quantidade", "valida"), [(7, False), (8, True), (15, True), (16, False)])
def test_rn403_numero_de_competencias_fora_de_min_max_e_erro(quantidade: int, valida: bool) -> None:
    matriz = fabricas.matriz_curada_completa(quantidade)
    esperado = () if valida else (_erro(E.NUMERO_DE_COMPETENCIAS, "competencias"),)
    assert _validar(matriz) == esperado


@pytest.mark.parametrize(
    ("quantidade", "valida"), [(9, False), (10, True), (12, True), (13, False)]
)
def test_rn403_numero_de_competencias_segue_os_parametros_recebidos(
    quantidade: int, valida: bool
) -> None:
    """Os limites vêm da seção 13 (`config.py`), nunca fixos no domínio."""
    erros = validar_matriz(
        fabricas.matriz_curada_completa(quantidade),
        min_competencias=10,
        max_competencias=12,
        referencia_existe=fabricas.referencia_existe_ficticia,
        habilidade_esco_existe=fabricas.habilidade_esco_existe_ficticia,
    )
    assert erros == (() if valida else (_erro(E.NUMERO_DE_COMPETENCIAS, "competencias"),))


def test_rn403_numero_de_competencias_so_vale_para_curada() -> None:
    """O plano da etapa 2: se MIN e MAX valem para o rascunho, quem decide é a etapa 11."""
    assert _validar(_rascunho(fabricas.matriz_curada_completa(3))) == ()


def test_rn403_curada_sem_autor_data_ou_fontes_na_curadoria_e_erro() -> None:
    matriz = fabricas.matriz_curada_completa()
    assert _validar(dataclasses.replace(matriz, curadoria=None)) == (
        _erro(E.CURADORIA_AUSENTE, "curadoria"),
    )
    sem_fontes = Curadoria(autor="Curadoria fictícia", data=date(2026, 1, 1), fontes=())
    assert _validar(dataclasses.replace(matriz, curadoria=sem_fontes)) == (
        _erro(E.CURADORIA_SEM_FONTES, "curadoria", "fontes"),
    )
    with pytest.raises(ValueError, match="autor"):
        Curadoria(autor=" ", data=date(2026, 1, 1), fontes=(fabricas.URL_FICTICIA,))
    with pytest.raises(ValueError, match="data"):
        Curadoria(autor="Curadoria fictícia", data=None, fontes=(fabricas.URL_FICTICIA,))  # type: ignore[arg-type]


def test_rn403_rascunho_sem_curadoria_nao_e_erro_nesta_etapa() -> None:
    rascunho = _rascunho(fabricas.matriz_curada_completa())
    assert _validar(dataclasses.replace(rascunho, curadoria=None)) == ()


ESCO = ReferenciaExterna(sistema=SistemaReferencia.ESCO, codigo_ou_url=fabricas.ESCO_FICTICIA)
CBO = ReferenciaExterna(sistema=SistemaReferencia.CBO, codigo_ou_url=fabricas.CBO_FICTICIA)
QBQ = ReferenciaExterna(sistema=SistemaReferencia.QBQ, codigo_ou_url="qbq-ficticio:1")


@pytest.mark.parametrize(
    ("referencias", "faltam"),
    [
        ((CBO,), (E.REFERENCIA_ESCO_AUSENTE,)),
        ((ESCO,), (E.REFERENCIA_CBO_AUSENTE,)),
        ((), (E.REFERENCIA_ESCO_AUSENTE, E.REFERENCIA_CBO_AUSENTE)),
        ((QBQ,), (E.REFERENCIA_ESCO_AUSENTE, E.REFERENCIA_CBO_AUSENTE)),
    ],
    ids=["so-cbo", "so-esco", "nenhuma", "so-qbq"],
)
def test_rn403_curada_sem_referencia_esco_ou_sem_cbo_e_erro(
    referencias: tuple[ReferenciaExterna, ...], faltam: tuple[CodigoErroMatriz, ...]
) -> None:
    matriz = dataclasses.replace(fabricas.matriz_curada_completa(), referencias=referencias)
    assert _validar(matriz) == tuple(_erro(codigo, "referencias") for codigo in faltam)
    assert _validar(_rascunho(matriz)) == ()


def test_rn403_curada_sem_degrau_e_erro() -> None:
    """Q-02-6 (#3), opção (A): todo cargo curado tem ao menos um degrau (RN-102, RN-401)."""
    matriz = dataclasses.replace(fabricas.matriz_curada_completa(), degraus=())
    assert _validar(matriz) == (_erro(E.DEGRAU_AUSENTE, "degraus"),)
    assert _validar(_rascunho(matriz)) == ()


def test_rn403_curada_com_um_degrau_so_e_valida() -> None:
    matriz = fabricas.matriz_curada_completa()
    assert _validar(dataclasses.replace(matriz, degraus=matriz.degraus[:1])) == ()


def test_rn403_curada_sem_tipo_de_prova_e_erro() -> None:
    matriz = dataclasses.replace(fabricas.matriz_curada_completa(), tipos_prova=())
    assert _validar(matriz) == (_erro(E.TIPO_PROVA_AUSENTE, "tipos_prova"),)
    assert _validar(_rascunho(matriz)) == ()


def test_rn403_curada_pode_ter_lista_de_requisitos_formais_vazia() -> None:
    """RN-403: "requisitos formais, cada um com fonte_oficial (a lista pode ser vazia)"."""
    matriz = dataclasses.replace(fabricas.matriz_curada_completa(), requisitos_formais=())
    assert _validar(matriz) == ()


# ---------------------------------------------------------------- comuns a curada e rascunho


@pytest.mark.parametrize("fonte", [FonteMatriz.CURADA, FonteMatriz.RASCUNHO])
def test_rn403_competencia_sem_indicador_em_algum_nivel_de_1_a_4_e_erro(fonte: FonteMatriz) -> None:
    matriz = fabricas.matriz_curada_completa()
    sem_3 = dataclasses.replace(fabricas.competencia("B", niveis=(1, 2, 4)), referencia_esco=None)
    indicador = Indicador(id="IND-FIC-D-1", texto=fabricas.texto("d1"))
    nivel_2_vazio = dataclasses.replace(
        matriz.competencias[3],
        indicadores={**matriz.competencias[3].indicadores, 2: ()} | {1: (indicador,)},
    )
    competencias = list(matriz.competencias)
    competencias[1], competencias[3] = sem_3, nivel_2_vazio
    matriz = dataclasses.replace(matriz, competencias=tuple(competencias), fonte=fonte)
    assert _validar(matriz) == (
        _erro(E.INDICADOR_AUSENTE, "competencias", "COMP-FIC-B", "indicadores", "3"),
        _erro(E.INDICADOR_AUSENTE, "competencias", "COMP-FIC-D", "indicadores", "2"),
    )


@pytest.mark.parametrize("fonte", [FonteMatriz.CURADA, FonteMatriz.RASCUNHO])
def test_rn403_degrau_sem_nivel_esperado_de_alguma_competencia_e_erro(fonte: FonteMatriz) -> None:
    matriz = fabricas.matriz_curada_completa()
    tirar = {"DEG-FIC-1": ("COMP-FIC-C", "COMP-FIC-F"), "DEG-FIC-2": ("COMP-FIC-A",)}
    degraus = tuple(
        dataclasses.replace(
            degrau,
            nivel_esperado={
                c: n for c, n in degrau.nivel_esperado.items() if c not in tirar[degrau.id]
            },
        )
        for degrau in matriz.degraus
    )
    matriz = dataclasses.replace(matriz, degraus=degraus, fonte=fonte)
    assert _validar(matriz) == (
        _erro(E.NIVEL_ESPERADO_AUSENTE, "degraus", "DEG-FIC-1", "nivel_esperado", "COMP-FIC-C"),
        _erro(E.NIVEL_ESPERADO_AUSENTE, "degraus", "DEG-FIC-1", "nivel_esperado", "COMP-FIC-F"),
        _erro(E.NIVEL_ESPERADO_AUSENTE, "degraus", "DEG-FIC-2", "nivel_esperado", "COMP-FIC-A"),
    )


def test_rn403_degrau_com_competencia_desconhecida_e_erro() -> None:
    """A entidade recusa ao construir (01.4); o schema da 02.2 devolve o erro legível antes."""
    matriz = fabricas.matriz_curada_completa()
    orfao = Degrau(
        id="DEG-FIC-9",
        nome=fabricas.texto("Degrau fictício 9"),
        ordem=9,
        nivel_esperado={"COMP-INEXISTENTE": 2},
    )
    with pytest.raises(ValueError, match="COMP-INEXISTENTE"):
        dataclasses.replace(matriz, degraus=(*matriz.degraus, orfao))


def test_rn403_fonte_que_nao_e_url_http_e_erro() -> None:
    """A entidade recusa ao construir: `Curadoria.fontes` e `RequisitoFormal.fonte_oficial`."""
    for fonte in ("ftp://exemplo.invalid/x", "exemplo.invalid/x", "https://a b.invalid"):
        with pytest.raises(ValueError, match="URL"):
            Curadoria(autor="Curadoria fictícia", data=date(2026, 1, 1), fontes=(fonte,))


def test_rn408_requisito_formal_sem_fonte_oficial_e_erro() -> None:
    for fonte in ("", "  ", "Conselho fictício"):
        with pytest.raises(ValueError, match="fonte_oficial"):
            RequisitoFormal(
                id="REQ-FIC-X",
                tipo=TipoRequisito.REGISTRO_PROFISSIONAL,
                descricao=fabricas.texto("Requisito fictício"),
                fonte_oficial=fonte,
            )


@pytest.mark.parametrize(("pt", "en"), [("", "x"), ("x", ""), ("x", "  "), (None, "x")])
def test_rn105_texto_sem_pt_ou_en_e_erro(pt: object, en: object) -> None:
    with pytest.raises(ValueError, match="texto"):
        TextoBilingue(pt=pt, en=en)  # type: ignore[arg-type]


def test_rn105_nome_descricao_ou_indicador_sem_pt_ou_en_e_erro() -> None:
    """Nome, descrição e indicador são `TextoBilingue`, que exige os dois idiomas."""
    competencia = fabricas.competencia("A")
    for campo in ("nome", "descricao"):
        with pytest.raises(ValueError, match=campo):
            dataclasses.replace(competencia, **{campo: "só em português"})
    with pytest.raises(ValueError, match="texto"):
        Indicador(id="IND-FIC-X", texto="só em português")  # type: ignore[arg-type]


@pytest.mark.parametrize("versao", ["", "  ", None])
def test_rn410_matriz_sem_versao_e_erro(versao: object) -> None:
    with pytest.raises(ValueError, match="versao"):
        dataclasses.replace(fabricas.matriz_curada_completa(), versao=versao)


# ---------------------------------------------------------------- códigos nas cópias locais


@pytest.mark.parametrize("fonte", [FonteMatriz.CURADA, FonteMatriz.RASCUNHO])
def test_rn404_codigo_esco_ou_cbo_ausente_da_copia_local_e_erro(fonte: FonteMatriz) -> None:
    inexistentes = (
        ReferenciaExterna(sistema=SistemaReferencia.ESCO, codigo_ou_url="esco-ficticio:nao-existe"),
        ReferenciaExterna(sistema=SistemaReferencia.CBO, codigo_ou_url="cbo-ficticio:nao-existe"),
    )
    matriz = dataclasses.replace(
        fabricas.matriz_curada_completa(), referencias=(ESCO, CBO, *inexistentes), fonte=fonte
    )
    assert _validar(matriz) == (
        _erro(E.CODIGO_INEXISTENTE, "referencias", "2"),
        _erro(E.CODIGO_INEXISTENTE, "referencias", "3"),
    )


def test_rn404_so_esco_e_cbo_sao_conferidos_na_copia_local() -> None:
    """QBQ e escada publicada não têm cópia local: a RN-404 só fala de ESCO e CBO."""
    consultas: list[tuple[SistemaReferencia, str]] = []

    def espiao(sistema: SistemaReferencia, codigo: str) -> bool:
        consultas.append((sistema, codigo))
        return fabricas.referencia_existe_ficticia(sistema, codigo)

    escada = ReferenciaExterna(
        sistema=SistemaReferencia.ESCADA_PUBLICADA, codigo_ou_url=fabricas.URL_FICTICIA
    )
    matriz = dataclasses.replace(
        fabricas.matriz_curada_completa(), referencias=(ESCO, QBQ, CBO, escada)
    )
    erros = validar_matriz(
        matriz,
        min_competencias=8,
        max_competencias=15,
        referencia_existe=espiao,
        habilidade_esco_existe=fabricas.habilidade_esco_existe_ficticia,
    )
    assert erros == ()
    assert {sistema for sistema, _ in consultas} == {SistemaReferencia.ESCO, SistemaReferencia.CBO}
    assert (SistemaReferencia.CBO, fabricas.CBO_FICTICIA) in consultas


@pytest.mark.parametrize("fonte", [FonteMatriz.CURADA, FonteMatriz.RASCUNHO])
def test_rn404_referencia_esco_de_competencia_ausente_da_copia_local_e_erro(
    fonte: FonteMatriz,
) -> None:
    matriz = fabricas.matriz_curada_completa()
    competencias = list(matriz.competencias)
    competencias[2] = dataclasses.replace(
        competencias[2], referencia_esco="esco-ficticio:nao-existe"
    )
    competencias[5] = dataclasses.replace(competencias[5], referencia_esco=None)
    matriz = dataclasses.replace(matriz, competencias=tuple(competencias), fonte=fonte)
    assert _validar(matriz) == (
        _erro(E.CODIGO_INEXISTENTE, "competencias", "COMP-FIC-C", "referencia_esco"),
    )


def test_rn404_ocupacao_e_habilidade_esco_nao_se_trocam() -> None:
    """ADR 0003: a matriz cita ocupações; a competência cita uma habilidade. Um URI que existe
    na cópia, mas do outro tipo, é código inexistente para aquele campo."""
    matriz = fabricas.matriz_curada_completa()
    habilidade_como_ocupacao = ReferenciaExterna(
        sistema=SistemaReferencia.ESCO, codigo_ou_url="esco-ficticio:habilidade-A"
    )
    competencias = list(matriz.competencias)
    competencias[1] = dataclasses.replace(competencias[1], referencia_esco=fabricas.ESCO_FICTICIA)
    matriz = dataclasses.replace(
        matriz,
        competencias=tuple(competencias),
        referencias=(ESCO, CBO, habilidade_como_ocupacao),
    )
    assert _validar(matriz) == (
        _erro(E.CODIGO_INEXISTENTE, "competencias", "COMP-FIC-B", "referencia_esco"),
        _erro(E.CODIGO_INEXISTENTE, "referencias", "2"),
    )


def test_rn404_todos_os_erros_sao_listados_de_uma_vez() -> None:
    matriz = fabricas.matriz_curada_completa(7)
    sem_4 = dataclasses.replace(
        fabricas.competencia("A", niveis=(1, 2, 3)), referencia_esco="esco-ficticio:nao-existe"
    )
    matriz = dataclasses.replace(
        matriz,
        competencias=(sem_4, *matriz.competencias[1:]),
        degraus=(),
        referencias=(CBO,),
        tipos_prova=(),
        curadoria=None,
    )
    assert _validar(matriz) == (
        _erro(E.INDICADOR_AUSENTE, "competencias", "COMP-FIC-A", "indicadores", "4"),
        _erro(E.CODIGO_INEXISTENTE, "competencias", "COMP-FIC-A", "referencia_esco"),
        _erro(E.NUMERO_DE_COMPETENCIAS, "competencias"),
        _erro(E.DEGRAU_AUSENTE, "degraus"),
        _erro(E.CURADORIA_AUSENTE, "curadoria"),
        _erro(E.REFERENCIA_ESCO_AUSENTE, "referencias"),
        _erro(E.TIPO_PROVA_AUSENTE, "tipos_prova"),
    )


def test_rn404_erros_seguem_a_ordem_da_matriz_e_nao_a_alfabetica() -> None:
    """Competências e degraus na ordem em que estão na matriz; em cada competência, indicadores
    antes do código ESCO; em cada degrau, as competências na ordem da matriz."""
    matriz = fabricas.matriz_curada_completa()
    por_letra = {c.id[-1]: c for c in matriz.competencias}
    so_codigo = dataclasses.replace(por_letra["C"], referencia_esco="esco-ficticio:nao-existe")
    sem_indicador_e_codigo = dataclasses.replace(
        fabricas.competencia("A", niveis=(2, 3, 4)), referencia_esco="esco-ficticio:nao-existe"
    )
    competencias = (so_codigo, por_letra["B"], sem_indicador_e_codigo, *matriz.competencias[3:])
    degraus = tuple(
        dataclasses.replace(
            degrau,
            nivel_esperado={
                c: n
                for c, n in degrau.nivel_esperado.items()
                if c not in ("COMP-FIC-A", "COMP-FIC-C")
            },
        )
        for degrau in reversed(matriz.degraus)
    )
    matriz = dataclasses.replace(matriz, competencias=competencias, degraus=degraus)
    assert _validar(matriz) == (
        _erro(E.CODIGO_INEXISTENTE, "competencias", "COMP-FIC-C", "referencia_esco"),
        _erro(E.INDICADOR_AUSENTE, "competencias", "COMP-FIC-A", "indicadores", "1"),
        _erro(E.CODIGO_INEXISTENTE, "competencias", "COMP-FIC-A", "referencia_esco"),
        _erro(E.NIVEL_ESPERADO_AUSENTE, "degraus", "DEG-FIC-2", "nivel_esperado", "COMP-FIC-C"),
        _erro(E.NIVEL_ESPERADO_AUSENTE, "degraus", "DEG-FIC-2", "nivel_esperado", "COMP-FIC-A"),
        _erro(E.NIVEL_ESPERADO_AUSENTE, "degraus", "DEG-FIC-1", "nivel_esperado", "COMP-FIC-C"),
        _erro(E.NIVEL_ESPERADO_AUSENTE, "degraus", "DEG-FIC-1", "nivel_esperado", "COMP-FIC-A"),
    )


# ---------------------------------------------------------------- forma do resultado


def test_rn404_erro_tem_codigo_e_caminho_sem_texto_livre() -> None:
    assert [campo.name for campo in dataclasses.fields(ErroMatriz)] == ["codigo", "caminho"]
    erro = _erro(E.TIPO_PROVA_AUSENTE, "tipos_prova")
    assert erro.codigo is E.TIPO_PROVA_AUSENTE
    for caminho in ((), ("",), ("tipos_prova", ""), ("tipos_prova", 1)):
        with pytest.raises(ValueError, match="caminho"):
            ErroMatriz(codigo=E.TIPO_PROVA_AUSENTE, caminho=caminho)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="caminho"):
        ErroMatriz(codigo=E.TIPO_PROVA_AUSENTE, caminho="tipos_prova")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="OUTRO"):
        ErroMatriz(codigo="OUTRO", caminho=("x",))  # type: ignore[arg-type]
    assert ErroMatriz(codigo="TIPO_PROVA_AUSENTE", caminho=["tipos_prova"]) == erro  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("minimo", "maximo"), [(0, 15), (16, 15), (True, 15), (8, 15.0), ("8", 15)]
)
def test_secao13_validar_matriz_recusa_limites_invalidos(minimo: object, maximo: object) -> None:
    with pytest.raises(ValueError, match="competencias"):
        validar_matriz(
            fabricas.matriz_curada_completa(),
            min_competencias=minimo,  # type: ignore[arg-type]
            max_competencias=maximo,  # type: ignore[arg-type]
            referencia_existe=fabricas.referencia_existe_ficticia,
            habilidade_esco_existe=fabricas.habilidade_esco_existe_ficticia,
        )


def test_rn404_validar_matriz_recusa_o_que_nao_e_matriz_ou_conferencia() -> None:
    with pytest.raises(ValueError, match="Matriz"):
        validar_matriz(
            "MATRIZ_FICTICIA",  # type: ignore[arg-type]
            min_competencias=8,
            max_competencias=15,
            referencia_existe=fabricas.referencia_existe_ficticia,
            habilidade_esco_existe=fabricas.habilidade_esco_existe_ficticia,
        )
    with pytest.raises(ValueError, match="referencia_existe"):
        validar_matriz(
            fabricas.matriz_curada_completa(),
            min_competencias=8,
            max_competencias=15,
            referencia_existe=None,  # type: ignore[arg-type]
            habilidade_esco_existe=fabricas.habilidade_esco_existe_ficticia,
        )
    with pytest.raises(ValueError, match="habilidade_esco_existe"):
        validar_matriz(
            fabricas.matriz_curada_completa(),
            min_competencias=8,
            max_competencias=15,
            referencia_existe=fabricas.referencia_existe_ficticia,
            habilidade_esco_existe="sim",  # type: ignore[arg-type]
        )


@given(
    faltas=st.sets(
        st.tuples(st.sampled_from("ABCDEFGH"), st.integers(min_value=1, max_value=4)), max_size=10
    )
)
def test_rn403_propriedade_cada_nivel_sem_indicador_vira_exatamente_um_erro(
    faltas: set[tuple[str, int]],
) -> None:
    matriz = fabricas.matriz_curada_completa()
    competencias = tuple(
        dataclasses.replace(
            competencia,
            indicadores={
                nivel: indicadores
                for nivel, indicadores in competencia.indicadores.items()
                if (competencia.id[-1], nivel) not in faltas
            },
        )
        for competencia in matriz.competencias
    )
    erros = _validar(dataclasses.replace(matriz, competencias=competencias))
    esperados = tuple(
        _erro(E.INDICADOR_AUSENTE, "competencias", f"COMP-FIC-{letra}", "indicadores", str(nivel))
        for letra, nivel in sorted(faltas)
    )
    assert erros == esperados
    assert _validar(dataclasses.replace(matriz, competencias=competencias)) == erros
