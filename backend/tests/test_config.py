"""Parâmetros da seção 13 em `config.py` (tarefa 01.2)."""

import dataclasses
import re
from pathlib import Path

import pytest

from gradus.config import ParametroInvalido, Parametros, carregar_parametros
from gradus.dominio.modelos import Importancia

ESPECIFICACAO = Path(__file__).resolve().parents[2] / "docs" / "regras-de-negocio.md"


def test_secao13_config_valor_inicial_min_palavras_6() -> None:
    assert carregar_parametros({}).min_palavras_evidencia_nivel == 6


def test_secao13_config_valores_iniciais_de_peso_minimo_e_simultaneos() -> None:
    parametros = carregar_parametros({})
    assert dict(parametros.peso_importancia) == {
        Importancia.ESSENCIAL: 3,
        Importancia.IMPORTANTE: 2,
        Importancia.DESEJAVEL: 1,
    }
    assert parametros.min_horas_item == 4
    assert parametros.max_itens_simultaneos == 2


def test_secao13_config_sobrescrita_por_variavel_de_ambiente() -> None:
    assert carregar_parametros({"TETO_PERGUNTAS": "20"}).teto_perguntas == 20


def test_secao13_config_peso_importancia_pelo_ambiente() -> None:
    parametros = carregar_parametros({"PESO_IMPORTANCIA": "ESSENCIAL=5, IMPORTANTE=3,DESEJAVEL=1"})
    assert dict(parametros.peso_importancia) == {
        Importancia.ESSENCIAL: 5,
        Importancia.IMPORTANTE: 3,
        Importancia.DESEJAVEL: 1,
    }


def test_config_variaveis_que_nao_sao_parametros_sao_ignoradas() -> None:
    assert carregar_parametros({"PATH": "/usr/bin", "teto_perguntas": "99"}) == Parametros()


@pytest.mark.parametrize(
    ("nome", "valor"),
    [
        ("TETO_PERGUNTAS", "quinze"),
        ("TETO_PERGUNTAS", ""),
        ("TETO_PERGUNTAS", "15.5"),
        ("TETO_PERGUNTAS", "1_5"),
        ("TETO_PERGUNTAS", "\N{ARABIC-INDIC DIGIT FIVE}"),  # int() aceitaria
        ("MAX_PRAZO_MESES", "0"),
        ("MAX_HORAS_SEMANA", "-1"),
        ("HORIZONTE_SEMANAS", "0"),
        ("MIN_PALAVRAS_EVIDENCIA_NIVEL", "0"),
        ("MIN_HORAS_ITEM", "0"),
        ("MAX_ITENS_SIMULTANEOS", "0"),
        ("MAX_APROFUNDAMENTOS", "-1"),
    ],
)
def test_secao13_config_valor_invalido_falha_com_o_nome_do_parametro(nome: str, valor: str) -> None:
    with pytest.raises(ParametroInvalido, match=nome):
        carregar_parametros({nome: valor})


def test_secao13_config_max_aprofundamentos_aceita_0() -> None:
    assert carregar_parametros({"MAX_APROFUNDAMENTOS": "0"}).max_aprofundamentos == 0


def test_secao13_config_aceita_o_minimo_1_e_espacos_em_volta() -> None:
    parametros = carregar_parametros({"MAX_PRAZO_MESES": "1", "MAX_HORAS_SEMANA": " 12\n"})
    assert (parametros.max_prazo_meses, parametros.max_horas_semana) == (1, 12)


@pytest.mark.parametrize(
    "valor",
    [
        "9" * 5000,  # int() falharia sem dizer o nome do parâmetro
        "\N{NO-BREAK SPACE}12",  # só espaço comum, tabulação e quebra de linha são aparados
        "+12",
    ],
)
def test_secao13_config_formatos_recusados_dizem_o_nome(valor: str) -> None:
    with pytest.raises(ParametroInvalido, match="MAX_HORAS_SEMANA"):
        carregar_parametros({"MAX_HORAS_SEMANA": valor})


@pytest.mark.parametrize(
    "valor",
    [
        "ESSENCIAL=3,IMPORTANTE=2",  # falta uma importância
        "ESSENCIAL=3,IMPORTANTE=2,DESEJAVEL=1,OUTRA=1",  # importância que não existe
        "ESSENCIAL=3,IMPORTANTE=2,DESEJAVEL=1,ESSENCIAL=5",  # completa, mas repetida
        "ESSENCIAL=3,IMPORTANTE=dois,DESEJAVEL=1",
        "ESSENCIAL=3,IMPORTANTE=0,DESEJAVEL=1",
        "essencial=3,importante=2,desejavel=1",
        "ESSENCIAL 3,IMPORTANTE 2,DESEJAVEL 1",
        "",
    ],
)
def test_secao13_config_peso_importancia_invalido_falha_com_o_nome(valor: str) -> None:
    with pytest.raises(ParametroInvalido, match="PESO_IMPORTANCIA"):
        carregar_parametros({"PESO_IMPORTANCIA": valor})


def test_config_parametros_sao_imutaveis() -> None:
    parametros = carregar_parametros({})
    with pytest.raises(dataclasses.FrozenInstanceError):
        parametros.teto_perguntas = 1  # type: ignore[misc]
    with pytest.raises(TypeError):
        parametros.peso_importancia[Importancia.ESSENCIAL] = 9  # type: ignore[index]


def test_config_parametros_construidos_no_codigo_tambem_sao_validados() -> None:
    with pytest.raises(ParametroInvalido, match="MIN_HORAS_ITEM"):
        Parametros(min_horas_item=0)
    with pytest.raises(ParametroInvalido, match="TETO_PERGUNTAS"):
        Parametros(teto_perguntas=True)
    with pytest.raises(ParametroInvalido, match="PESO_IMPORTANCIA"):
        Parametros(peso_importancia=None)  # type: ignore[arg-type]


def test_secao13_config_pesos_construidos_com_texto_viram_importancia() -> None:
    parametros = Parametros(peso_importancia={"ESSENCIAL": 3, "IMPORTANTE": 2, "DESEJAVEL": 1})  # type: ignore[dict-item]
    assert all(type(chave) is Importancia for chave in parametros.peso_importancia)


# ---------------------------------------------------------------- seção 13 do documento


def _tabela_da_secao_13() -> dict[str, str]:
    texto = ESPECIFICACAO.read_text(encoding="utf-8")
    secao = texto.split("## 13. Parâmetros", 1)[1].split("\n## ", 1)[0]
    linhas = re.findall(r"^\| `([A-Z_]+)` \| ([^|]+) \|", secao, flags=re.MULTILINE)
    return {nome: valor.strip() for nome, valor in linhas}


_PESOS_NO_DOCUMENTO = re.compile(r"ESSENCIAL (\d+) · IMPORTANTE (\d+) · DESEJAVEL (\d+)")
# Inteiro com ponto de milhar e comentário opcional: "6", "30.000", "13 (cerca de 90 dias)".
_INTEIRO_NO_DOCUMENTO = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(?: \([^)]*\))?")


def _valor_inicial_do_documento(nome: str, texto: str) -> object:
    """Lê o valor da tabela exigindo o formato inteiro; "6,5" ou "6 a 8" fazem o teste falhar."""
    if nome == "PESO_IMPORTANCIA":
        pesos = _PESOS_NO_DOCUMENTO.fullmatch(texto)
        assert pesos, f"{nome}: valor inicial {texto!r} fora do formato esperado"
        return dict(zip(Importancia, map(int, pesos.groups()), strict=True))
    numero = _INTEIRO_NO_DOCUMENTO.fullmatch(texto)
    assert numero, f"{nome}: valor inicial {texto!r} não é um inteiro"
    return int(numero[1].replace(".", ""))


@pytest.mark.parametrize("campo", dataclasses.fields(Parametros), ids=lambda campo: campo.name)
def test_secao13_valores_iniciais_iguais_a_tabela_do_documento(
    campo: dataclasses.Field[object],
) -> None:
    """Cada parâmetro de `config.py` está na seção 13 com o mesmo valor inicial."""
    tabela = _tabela_da_secao_13()
    nome = campo.name.upper()
    assert nome in tabela, f"{nome} não está na tabela da seção 13"
    valor = getattr(Parametros(), campo.name)
    if nome == "PESO_IMPORTANCIA":
        valor = dict(valor)
    assert valor == _valor_inicial_do_documento(nome, tabela[nome])


def test_secao13_config_tamanho_da_matriz_vale_8_a_15_por_padrao() -> None:
    parametros = carregar_parametros({})
    assert (parametros.min_competencias_matriz, parametros.max_competencias_matriz) == (8, 15)


@pytest.mark.parametrize(
    "ambiente",
    [
        {"MIN_COMPETENCIAS_MATRIZ": "16"},
        {"MAX_COMPETENCIAS_MATRIZ": "7"},
        {"MIN_COMPETENCIAS_MATRIZ": "10", "MAX_COMPETENCIAS_MATRIZ": "9"},
    ],
)
def test_secao13_config_min_maior_que_max_falha_ao_carregar(ambiente: dict[str, str]) -> None:
    with pytest.raises(
        ParametroInvalido, match=r"MAX_COMPETENCIAS_MATRIZ.*MIN_COMPETENCIAS_MATRIZ"
    ):
        carregar_parametros(ambiente)
    with pytest.raises(ParametroInvalido, match="MAX_COMPETENCIAS_MATRIZ"):
        Parametros(min_competencias_matriz=12, max_competencias_matriz=11)


def test_secao13_config_min_igual_a_max_e_aceito() -> None:
    parametros = carregar_parametros(
        {"MIN_COMPETENCIAS_MATRIZ": "10", "MAX_COMPETENCIAS_MATRIZ": "10"}
    )
    assert parametros.min_competencias_matriz == parametros.max_competencias_matriz == 10
