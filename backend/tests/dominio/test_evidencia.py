"""Evidência: normalização de texto com mapa de posições (RN-302; tarefa 01.5).

A tabela de aspas e travessões, o conjunto de espaços e a decisão de manter invisíveis seguem
a leitura provisória da Q-01-2 (issue #2, opção 1). Os testes que dependem dela dizem
"provisório" no nome. Caracteres invisíveis ou parecidos entre si aparecem como escape
nomeado (\\N{...}).
"""

import sys
import unicodedata
from itertools import pairwise

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from gradus.dominio.evidencia import (
    ESPACOS,
    UNIFICACAO_ASPAS_E_TRAVESSOES,
    limites_de_pedaco,
    normalizar_com_mapa,
    normalizar_texto,
)

I_COM_PONTO = "\N{LATIN CAPITAL LETTER I WITH DOT ABOVE}"  # minúscula tem dois caracteres
ACENTO_AGUDO = "\N{COMBINING ACUTE ACCENT}"
CARON = "\N{COMBINING CARON}"
HANGUL_L = "\N{HANGUL CHOSEONG KIYEOK}"
HANGUL_V = "\N{HANGUL JUNGSEONG A}"
HANGUL_T = "\N{HANGUL JONGSEONG KIYEOK}"
SIGMA = "\N{GREEK CAPITAL LETTER SIGMA}"  # str.lower() decide "σ" ou "ς" pelo contexto
SEPARADORES_DE_INFORMACAO = ["\x1c", "\x1d", "\x1e", "\x1f"]  # str.isspace() diz que sim

# Caracteres que costumam quebrar normalização e mapa de posições: composição na NFC,
# minúscula que muda o tamanho, composição que só aparece depois da minúscula ("J" + caron),
# jamos hangul que compõem em cadeia, sinais com decomposição canônica, espaços Unicode,
# separadores que não são espaço, aspas e travessões da tabela e invisíveis comuns em PDF.
DIFICEIS = [
    I_COM_PONTO,
    "e",
    "E",
    "J",
    ACENTO_AGUDO,
    CARON,
    "\N{COMBINING CEDILLA}",
    HANGUL_L,
    HANGUL_V,
    HANGUL_T,
    "\N{HANGUL SYLLABLE GA}",
    SIGMA,
    "\N{ANGSTROM SIGN}",
    "\N{OHM SIGN}",
    " ",
    "\n",
    "\t",
    "\r",
    "\N{NO-BREAK SPACE}",
    "\N{EN QUAD}",
    "\N{EM SPACE}",
    "\N{IDEOGRAPHIC SPACE}",
    *SEPARADORES_DE_INFORMACAO,
    "\N{LEFT DOUBLE QUOTATION MARK}",
    "\N{RIGHT DOUBLE QUOTATION MARK}",
    "\N{LEFT SINGLE QUOTATION MARK}",
    "\N{RIGHT SINGLE QUOTATION MARK}",
    "\N{EN DASH}",
    "\N{EM DASH}",
    "-",
    '"',
    "'",
    "\N{SOFT HYPHEN}",
    "\N{ZERO WIDTH SPACE}",
    "a",
    "Ç",
]

textos = st.text(alphabet=st.one_of(st.characters(), st.sampled_from(DIFICEIS)), max_size=40)


# ---------------------------------------------------------------- exemplos


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Migrei o Sistema de COBRANÇA", "migrei o sistema de cobrança"),
        (f"cafe{ACENTO_AGUDO}", "café"),  # acento combinante vira o caractere composto
        ("CAFÉ", "café"),
        (I_COM_PONTO, "i\N{COMBINING DOT ABOVE}"),
        (f"J{CARON}", "\N{LATIN SMALL LETTER J WITH CARON}"),  # compõe depois da minúscula
        ("a  b", "a b"),
        ("a   b  c", "a b c"),
        ("", ""),
    ],
)
def test_rn302_normaliza_nfc_minusculas_e_espacos(texto: str, esperado: str) -> None:
    assert normalizar_texto(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("a \t\n\r  b", "a b"),
        ("a\N{NO-BREAK SPACE}b", "a b"),
        ("a\N{EM SPACE}\N{IDEOGRAPHIC SPACE}b", "a b"),
        ("a\N{LINE SEPARATOR}\N{NARROW NO-BREAK SPACE}b", "a b"),
        ("  início e fim  ", " início e fim "),  # colapsa, não apara
    ],
)
def test_rn302_espacos_unicode_viram_um_espaco_provisorio(texto: str, esperado: str) -> None:
    """Q-01-2, opção 1: todo espaço Unicode vira um espaço; as pontas não são aparadas."""
    assert normalizar_texto(texto) == esperado


def test_rn302_espacos_sao_os_white_space_do_unicode_provisorio() -> None:
    """Q-01-2, opção 1: os 25 caracteres White_Space, isto é, `str.isspace()` sem U+001C-1F."""
    isspace = {chr(c) for c in range(sys.maxunicode + 1) if chr(c).isspace()}
    assert len(ESPACOS) == 25
    assert set(ESPACOS) == isspace - set(SEPARADORES_DE_INFORMACAO)


@pytest.mark.parametrize("separador", SEPARADORES_DE_INFORMACAO)
def test_rn302_separadores_de_informacao_nao_sao_espaco_provisorio(separador: str) -> None:
    assert normalizar_texto(f"a{separador}b") == f"a{separador}b"


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("\N{LEFT DOUBLE QUOTATION MARK}filas\N{RIGHT DOUBLE QUOTATION MARK}", '"filas"'),
        ("\N{LEFT SINGLE QUOTATION MARK}filas\N{RIGHT SINGLE QUOTATION MARK}", "'filas'"),
        ("2019\N{EN DASH}2021", "2019-2021"),
        ("APIs \N{EM DASH} REST e gRPC", "apis - rest e grpc"),
        ("full-stack", "full-stack"),
    ],
)
def test_rn302_unifica_aspas_e_travessoes_provisorio(texto: str, esperado: str) -> None:
    """Q-01-2, opção 1: “ ” viram ", ‘ ’ viram ', – e — viram -."""
    assert normalizar_texto(texto) == esperado


def test_rn302_tabela_de_aspas_e_travessoes_provisorio() -> None:
    """Q-01-2, opção 1. Aspas simples e duplas continuam diferentes."""
    assert dict(UNIFICACAO_ASPAS_E_TRAVESSOES) == {
        "\N{LEFT DOUBLE QUOTATION MARK}": '"',
        "\N{RIGHT DOUBLE QUOTATION MARK}": '"',
        "\N{LEFT SINGLE QUOTATION MARK}": "'",
        "\N{RIGHT SINGLE QUOTATION MARK}": "'",
        "\N{EN DASH}": "-",
        "\N{EM DASH}": "-",
    }


@pytest.mark.parametrize(
    "caractere",
    [
        "\N{LEFT-POINTING DOUBLE ANGLE QUOTATION MARK}",
        "\N{RIGHT-POINTING DOUBLE ANGLE QUOTATION MARK}",
        "\N{DOUBLE LOW-9 QUOTATION MARK}",
        "\N{SINGLE LOW-9 QUOTATION MARK}",
        "\N{PRIME}",
        "\N{DOUBLE PRIME}",
        "\N{HYPHEN}",
        "\N{NON-BREAKING HYPHEN}",
        "\N{FIGURE DASH}",
        "\N{HORIZONTAL BAR}",
        "\N{MINUS SIGN}",
    ],
)
def test_rn302_variantes_fora_da_tabela_ficam_como_estao_provisorio(caractere: str) -> None:
    """Q-01-2, opção 1: « » „ ‚ ′ ″ ‐ ‑ ‒ ― − não são unificados (seriam na opção 2)."""
    assert normalizar_texto(f"a{caractere}b") == f"a{caractere}b"


@pytest.mark.parametrize("invisivel", ["\N{SOFT HYPHEN}", "\N{ZERO WIDTH SPACE}"])
def test_rn302_invisiveis_sao_mantidos_provisorio(invisivel: str) -> None:
    """Q-01-2, opção 1: hífen condicional e espaço de largura zero não são removidos."""
    assert normalizar_texto(f"inter{invisivel}net") == f"inter{invisivel}net"


def test_rn302_mapa_de_composicao_e_de_minuscula_que_vira_dois() -> None:
    texto = f"É{'e' + ACENTO_AGUDO}{I_COM_PONTO}"  # posições: É 0, e 1, acento 2, İ 3
    normalizado, mapa = normalizar_com_mapa(texto)
    assert normalizado == "éé" + "i\N{COMBINING DOT ABOVE}"
    assert mapa == (0, 1, 3, 3, 4)


def test_rn302_mapa_de_espacos_colapsados_aponta_para_o_inicio_da_sequencia() -> None:
    normalizado, mapa = normalizar_com_mapa("a \n\t b")
    assert normalizado == "a b"
    assert mapa == (0, 1, 5, 6)


def test_rn302_mapa_de_texto_vazio() -> None:
    assert normalizar_com_mapa("") == ("", (0,))


def test_rn302_limites_de_pedaco_excluem_corte_no_meio_de_um_caractere() -> None:
    """Entre "i" e o ponto combinante (minúscula de "İ") não há corte no original."""
    _, mapa = normalizar_com_mapa(f"{I_COM_PONTO}x")
    assert mapa == (0, 0, 1, 2)
    assert limites_de_pedaco(mapa) == (0, 2, 3)


# ---------------------------------------------------------------- propriedades


@given(textos)
@example(f"ΟΔΟ{SIGMA}")
@example(HANGUL_L + HANGUL_V + HANGUL_T)
def test_rn302_propriedade_normalizar_e_idempotente(texto: str) -> None:
    normalizado = normalizar_texto(texto)
    assert normalizar_texto(normalizado) == normalizado


@given(textos)
@example(I_COM_PONTO)
@example(f"e{ACENTO_AGUDO}\n")
def test_rn302_propriedade_mapa_aponta_para_o_texto_original(texto: str) -> None:
    normalizado, mapa = normalizar_com_mapa(texto)
    assert normalizado == normalizar_texto(texto)
    assert len(mapa) == len(normalizado) + 1
    assert mapa[-1] == len(texto)
    assert all(0 <= posicao < len(texto) for posicao in mapa[:-1])
    assert all(a <= b for a, b in pairwise(mapa))


@given(textos)
@example(f"{HANGUL_L}{HANGUL_V}{HANGUL_T} x")
@example(f"a  {ACENTO_AGUDO} b")
def test_rn302_propriedade_cada_pedaco_do_mapa_normaliza_para_o_mesmo_trecho(texto: str) -> None:
    """Entre dois limites do mapa, o pedaço do original normaliza para o mesmo pedaço.

    Confere todos os pedaços entre limites vizinhos, todos os prefixos e todos os sufixos.
    """
    normalizado, mapa = normalizar_com_mapa(texto)
    limites = limites_de_pedaco(mapa)
    fim = len(normalizado)
    assert limites[0] == 0
    assert limites[-1] == fim
    pares = [*pairwise(limites), *((0, k) for k in limites), *((k, fim) for k in limites)]
    for a, b in pares:
        assert normalizar_texto(texto[mapa[a] : mapa[b]]) == normalizado[a:b]


@given(textos)
@example(f"J{CARON}")
def test_rn302_propriedade_resultado_esta_em_nfc(texto: str) -> None:
    assert unicodedata.is_normalized("NFC", normalizar_texto(texto))


def _normalizar_inteiro(texto: str) -> str:
    """Referência: a mesma sequência aplicada ao texto inteiro de uma vez."""
    texto = unicodedata.normalize("NFC", unicodedata.normalize("NFC", texto).lower())
    texto = texto.translate(str.maketrans(dict(UNIFICACAO_ASPAS_E_TRAVESSOES)))
    saida: list[str] = []
    for caractere in texto:
        if caractere in ESPACOS:
            if not saida or saida[-1] != " ":
                saida.append(" ")
        else:
            saida.append(caractere)
    return "".join(saida)


@given(textos.filter(lambda texto: SIGMA not in texto))
@example(HANGUL_L + HANGUL_V + HANGUL_T)
@example(f"J{CARON} e{ACENTO_AGUDO} {I_COM_PONTO}")
def test_rn302_propriedade_igual_a_normalizar_o_texto_inteiro(texto: str) -> None:
    """Normalizar por pedaços dá o mesmo que normalizar o texto inteiro de uma vez.

    A exceção é "Σ": str.lower() escolhe "ς" ou "σ" pelo contexto, e a normalização é por
    pedaço justamente para não depender do contexto.
    """
    assert normalizar_texto(texto) == _normalizar_inteiro(texto)
