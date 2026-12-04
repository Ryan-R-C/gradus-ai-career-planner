"""Evidência: normalização de texto com mapa de posições (RN-302; tarefa 01.5).

A tabela de aspas e travessões, o conjunto de espaços e a decisão de manter invisíveis seguem
a leitura provisória da Q-01-2 (issue #2, opção 1). Os testes que dependem dela dizem
"provisório" no nome. Caracteres invisíveis ou parecidos entre si aparecem como escape
nomeado (\\N{...}).
"""

import dataclasses
import sys
import unicodedata
from itertools import pairwise

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from gradus.dominio.evidencia import (
    ESPACOS,
    UNIFICACAO_ASPAS_E_TRAVESSOES,
    FonteTexto,
    MotivoDescarte,
    conferir_trecho,
    contar_palavras,
    exemplo_sustenta_nivel,
    limites_de_pedaco,
    localizar_trecho,
    motivo_para_nao_sustentar,
    normalizar_com_mapa,
    normalizar_texto,
    teto_trecho_curto,
    trecho_da_resposta_na_mensagem,
    trecho_literal,
)
from gradus.dominio.modelos import (
    ContextoExemplo,
    DeclaraSaber,
    Evidencia,
    OrigemEvidencia,
    RespostaEstruturada,
)
from tests.dominio import fabricas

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
    """Q-01-2: todo espaço Unicode vira um espaço (opção 1); as pontas não são aparadas (d)."""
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
@example(f"a\N{NO-BREAK SPACE}\N{NO-BREAK SPACE}{ACENTO_AGUDO} b")  # espaço não ASCII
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
@example("c\N{TIBETAN VOWEL SIGN II}\N{COMBINING CEDILLA}")  # NFD começa por acento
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
@example("c\N{TIBETAN VOWEL SIGN II}\N{COMBINING CEDILLA}")
def test_rn302_propriedade_igual_a_normalizar_o_texto_inteiro(texto: str) -> None:
    """Normalizar por pedaços dá o mesmo que normalizar o texto inteiro de uma vez.

    A exceção é "Σ": str.lower() escolhe "ς" ou "σ" pelo contexto, e a normalização é por
    pedaço justamente para não depender do contexto.
    """
    assert normalizar_texto(texto) == _normalizar_inteiro(texto)


# --------------------------------------------------------------------------------------------
# Conferência e localização do trecho na fonte (RN-302; tarefa 01.6).
#
# `conferir_trecho` é estrita: o trecho normalizado precisa ser igual ao pedaço [inicio, fim)
# da fonte normalizado, e as posições precisam cair em limites de caractere do original.
# `localizar_trecho` acha as ocorrências. As duas servem a qualquer resposta da Q-01-1.
# A trava "sem letra nem dígito é inválido" é a leitura provisória da Q-01-2 (opção 1).
# --------------------------------------------------------------------------------------------

FONTE = (
    "Em 2023, migrei o sistema de cobrança para filas \N{EM DASH} e reduzi o tempo de "
    "\N{LEFT DOUBLE QUOTATION MARK}fechamento\N{RIGHT DOUBLE QUOTATION MARK} em 30%."
)
TRECHO = "migrei o sistema de cobrança para filas"
PONTO_ACIMA = "\N{COMBINING DOT ABOVE}"


def _posicoes(fonte: str, pedaco: str) -> tuple[int, int]:
    inicio = fonte.index(pedaco)
    return inicio, inicio + len(pedaco)


def _tem_letra_ou_digito(texto: str) -> bool:
    """Oráculo dos testes, independente da implementação: categoria L* ou Nd."""
    return any(unicodedata.category(c)[0] == "L" or unicodedata.category(c) == "Nd" for c in texto)


def _cortes_no_original(texto: str) -> list[int]:
    """Posições do original em que um corte não separa um caractere (pelo mapa da 01.5)."""
    _, mapa = normalizar_com_mapa(texto)
    return sorted({mapa[k] for k in limites_de_pedaco(mapa)})


def test_rn302_trecho_nas_posicoes_certas_e_valido() -> None:
    inicio, fim = _posicoes(FONTE, TRECHO)
    assert conferir_trecho(FONTE, TRECHO, inicio, fim)


@pytest.mark.parametrize(
    ("trecho", "pedaco_da_fonte"),
    [
        ("MIGREI O SISTEMA DE COBRANÇA", "migrei o sistema de cobrança"),
        ("migrei  o\nsistema\N{NO-BREAK SPACE}de", "migrei o sistema de"),
        ("cobranc\N{COMBINING CEDILLA}a para filas", "cobrança para filas"),
        ("filas \N{EN DASH} e reduzi", "filas \N{EM DASH} e reduzi"),
        ("filas - e reduzi", "filas \N{EM DASH} e reduzi"),
        (
            'de "fechamento" em 30%',
            "de \N{LEFT DOUBLE QUOTATION MARK}fechamento\N{RIGHT DOUBLE QUOTATION MARK} em 30%",
        ),
    ],
)
def test_rn302_diferenca_so_de_caixa_espacos_aspas_ou_travessao_continua_valida(
    trecho: str, pedaco_da_fonte: str
) -> None:
    inicio, fim = _posicoes(FONTE, pedaco_da_fonte)
    assert conferir_trecho(FONTE, trecho, inicio, fim)


@pytest.mark.parametrize(
    "trecho",
    [
        "migrei o sistema de pagamentos para filas",
        "migrei o sistema de cobranca para filas",  # sem cedilha: é outra palavra
        "migrei o sistema de cobrança para as filas",
        "migrei o sistema de cobrança para filas.",  # ponto que não está na fonte
    ],
)
def test_rn302_trecho_fora_da_fonte_e_invalido(trecho: str) -> None:
    inicio, fim = _posicoes(FONTE, TRECHO)
    assert not conferir_trecho(FONTE, trecho, inicio, fim)
    assert localizar_trecho(FONTE, trecho) == ()


@pytest.mark.parametrize("deslocamento", [(-2, -2), (2, 2), (0, -1), (0, 1), (1, 0)])
def test_rn302_posicoes_que_nao_conferem_invalidam(deslocamento: tuple[int, int]) -> None:
    inicio, fim = _posicoes(FONTE, TRECHO)
    assert not conferir_trecho(FONTE, TRECHO, inicio + deslocamento[0], fim + deslocamento[1])


@pytest.mark.parametrize(
    ("trecho", "inicio", "fim"),
    [
        ("30%.", -4, len(FONTE)),  # FONTE[-4:] é "30%.": índice negativo não vale
        ("em 30%.", -7, len(FONTE)),
        ("Em 2023", 0, len(FONTE) + 1),  # fim além do texto
        ("Em 2023", 7, 0),  # início depois do fim
        ("Em 2023", 7, 7),  # pedaço vazio
        ("30%.", len(FONTE), len(FONTE) + 4),
    ],
)
def test_rn302_posicoes_fora_do_texto_invalidam(trecho: str, inicio: int, fim: int) -> None:
    assert _tem_letra_ou_digito(trecho)  # o caso falha pelas posições, não pela trava
    assert not conferir_trecho(FONTE, trecho, inicio, fim)
    with pytest.raises(ValueError, match="RN-302"):
        trecho_literal(FONTE, inicio, fim)


@pytest.mark.parametrize(
    "trecho",
    [
        "\N{EM DASH}",
        " ",
        "%.",
        '"',
        "\N{SOFT HYPHEN}",
        "\N{CIRCLED DIGIT ONE}",  # número (No), não dígito: marcador de lista
        "\N{VULGAR FRACTION ONE HALF}",
        "\N{SUPERSCRIPT TWO}",
        "\N{ROMAN NUMERAL FOUR}",  # número (Nl)
    ],
)
def test_rn302_trecho_sem_letra_nem_digito_e_invalido_provisorio(trecho: str) -> None:
    fonte = f"Python {trecho} SQL"
    inicio, fim = _posicoes(fonte, trecho)
    assert not conferir_trecho(fonte, trecho, inicio, fim)
    assert localizar_trecho(fonte, trecho) == ()


def test_rn302_trecho_vazio_e_invalido_provisorio() -> None:
    assert not conferir_trecho(FONTE, "", 3, 3)
    assert localizar_trecho(FONTE, "") == ()


def test_rn302_corte_no_meio_de_um_caractere_composto_invalida_pelo_fim() -> None:
    fonte = "Ganhei o prêmio de cafe" + ACENTO_AGUDO + " do ano"  # "café" decomposto (NFD)
    inicio = fonte.index("cafe")
    assert not conferir_trecho(fonte, "cafe", inicio, inicio + 4)
    assert conferir_trecho(fonte, "café", inicio, inicio + 5)
    with pytest.raises(ValueError, match="RN-302"):
        trecho_literal(fonte, inicio, inicio + 4)


@pytest.mark.parametrize(
    ("fonte", "trecho", "inicio", "fim"),
    [
        ("e" + ACENTO_AGUDO + "x", ACENTO_AGUDO + "x", 1, 3),  # a fonte diz "éx"
        (HANGUL_L + HANGUL_V + " ok", HANGUL_V + " ok", 1, 5),  # jamos que compõem "가"
    ],
)
def test_rn302_corte_no_meio_de_um_caractere_composto_invalida_pelo_inicio(
    fonte: str, trecho: str, inicio: int, fim: int
) -> None:
    assert normalizar_texto(trecho) not in normalizar_texto(fonte)
    assert not conferir_trecho(fonte, trecho, inicio, fim)
    with pytest.raises(ValueError, match="RN-302"):
        trecho_literal(fonte, inicio, fim)


@pytest.mark.parametrize(
    ("fonte", "trecho"),
    [
        (I_COM_PONTO + "stanbul", "i"),  # "İ" vira "i" + ponto: o "i" sozinho não é a fonte
        ("x" + I_COM_PONTO + "y", "xi"),
        ("x" + I_COM_PONTO + "y", PONTO_ACIMA + "y"),
        (
            "\N{LATIN SMALL LETTER E WITH DOT BELOW}" + ACENTO_AGUDO + " ok",
            "\N{LATIN SMALL LETTER E WITH DOT BELOW}",
        ),
    ],
)
def test_rn302_nao_localiza_dentro_de_um_caractere_composto(fonte: str, trecho: str) -> None:
    assert normalizar_texto(trecho) in normalizar_texto(fonte)  # casa no texto normalizado...
    assert localizar_trecho(fonte, trecho) == ()  # ...mas não é pedaço da fonte


def test_rn302_localiza_todas_as_ocorrencias_em_ordem() -> None:
    fonte = "Liderei o time de vendas. Depois, liderei o  TIME de dados."
    primeira = fonte.index("Liderei o time")
    segunda = fonte.index("liderei o  TIME")
    assert localizar_trecho(fonte, "liderei o time") == (
        (primeira, primeira + len("Liderei o time")),
        (segunda, segunda + len("liderei o  TIME")),
    )


def test_rn302_localiza_ocorrencias_sobrepostas() -> None:
    assert localizar_trecho("banana", "ana") == ((1, 4), (3, 6))


def test_rn302_localiza_com_diferenca_de_aspas_e_travessao() -> None:
    trecho = 'filas - e reduzi o tempo de "fechamento"'
    pedaco = (
        "filas \N{EM DASH} e reduzi o tempo de "
        "\N{LEFT DOUBLE QUOTATION MARK}fechamento\N{RIGHT DOUBLE QUOTATION MARK}"
    )
    assert localizar_trecho(FONTE, trecho) == (_posicoes(FONTE, pedaco),)


def test_rn302_localizar_cobre_a_sequencia_de_espacos_inteira() -> None:
    fonte = "a   migrei\n\n o sistema  "
    assert localizar_trecho(fonte, " migrei") == ((1, 10),)
    assert localizar_trecho(fonte, "migrei o sistema ") == ((4, 24),)
    # A conferência também aceita cortes no meio da sequência, que são pedaços literais.
    assert all(conferir_trecho(fonte, " migrei", i, 10) for i in (1, 2, 3))
    assert conferir_trecho(fonte, "migrei o sistema ", 4, 23)


def test_rn302_trecho_guardado_e_o_literal_da_fonte() -> None:
    trecho_do_llm = 'De "FECHAMENTO" em 30%'
    [(inicio, fim)] = localizar_trecho(FONTE, trecho_do_llm)
    guardado = trecho_literal(FONTE, inicio, fim)
    assert guardado == FONTE[inicio:fim]
    assert guardado == (
        "de \N{LEFT DOUBLE QUOTATION MARK}fechamento\N{RIGHT DOUBLE QUOTATION MARK} em 30%"
    )
    assert conferir_trecho(FONTE, guardado, inicio, fim)


def _variacao(pedaco: str, escolha: int) -> str:
    """Variações que a normalização deve absorver (ou não), para sortear trechos."""
    variacoes = [
        pedaco,
        pedaco.upper(),
        unicodedata.normalize("NFD", pedaco),
        pedaco.replace(" ", "\n\N{NO-BREAK SPACE}"),
        pedaco.replace("\N{EM DASH}", "-").replace("\N{LEFT DOUBLE QUOTATION MARK}", '"'),
        " " + pedaco + " ",
    ]
    return variacoes[escolha % len(variacoes)]


@given(textos, st.data())
@example("Liderei o time", None)
@example("a" + ACENTO_AGUDO + "b  c" + SIGMA + "d", None)
def test_rn302_propriedade_todo_pedaco_da_fonte_com_letra_e_valido_nas_suas_posicoes(
    texto: str, data: st.DataObject | None
) -> None:
    cortes = _cortes_no_original(texto)
    pares = [(i, f) for i in cortes for f in cortes if i < f]
    if data is not None and pares:
        pares = [data.draw(st.sampled_from(pares))]
    for inicio, fim in pares:
        pedaco = texto[inicio:fim]
        if _tem_letra_ou_digito(normalizar_texto(pedaco)):
            assert conferir_trecho(texto, pedaco, inicio, fim)
            assert trecho_literal(texto, inicio, fim) == pedaco


@given(textos, st.data())
@example("banana", None)
@example("x  y" + I_COM_PONTO + "z", None)
def test_rn302_propriedade_pedaco_da_fonte_e_sempre_localizado(
    texto: str, data: st.DataObject | None
) -> None:
    cortes = _cortes_no_original(texto)
    pares = [(i, f) for i in cortes for f in cortes if i < f]
    if data is not None and pares:
        pares = [data.draw(st.sampled_from(pares))]
    for inicio, fim in pares:
        trecho = texto[inicio:fim]
        if _tem_letra_ou_digito(normalizar_texto(trecho)):
            assert (inicio, fim) in localizar_trecho(texto, trecho)


@given(textos, st.data())
@example("x" + I_COM_PONTO + "y", None)
def test_rn302_propriedade_posicoes_localizadas_sempre_conferem(
    texto: str, data: st.DataObject | None
) -> None:
    cortes = _cortes_no_original(texto)
    pares = [(i, f) for i in cortes for f in cortes if i < f] or [(0, 0)]
    if data is None:
        trechos = ["i", "xi", PONTO_ACIMA + "y", "x" + I_COM_PONTO]
    else:
        inicio, fim = data.draw(st.sampled_from(pares))
        trechos = [
            _variacao(texto[inicio:fim], data.draw(st.integers(0, 5))),
            data.draw(textos),
        ]
    for trecho in trechos:
        ocorrencias = localizar_trecho(texto, trecho)
        assert list(ocorrencias) == sorted(set(ocorrencias))
        for i, f in ocorrencias:
            assert conferir_trecho(texto, trecho, i, f)
            assert normalizar_texto(texto[i:f]) == normalizar_texto(trecho)


@given(textos, st.data())
@example("e" + ACENTO_AGUDO + "x", None)
@example(HANGUL_L + HANGUL_V + " ok", None)
def test_rn302_propriedade_trecho_aceito_esta_na_fonte_normalizada(
    texto: str, data: st.DataObject | None
) -> None:
    """Regra de ouro 1: conferência verdadeira implica trecho dentro da fonte normalizada."""
    n = len(texto)
    if data is None:
        trechos = [texto[i:] for i in range(n)]
        pares = [(i, f) for i in range(-2, n + 3) for f in range(-2, n + 3)]
    else:
        cortes = _cortes_no_original(texto)
        base = data.draw(
            st.sampled_from([(i, f) for i in cortes for f in cortes if i < f] or [(0, 0)])
        )
        trechos = [
            _variacao(texto[base[0] : base[1]], data.draw(st.integers(0, 5))),
            data.draw(textos),
        ]
        pares = data.draw(
            st.lists(st.tuples(st.integers(-2, n + 2), st.integers(-2, n + 2)), max_size=25)
        )
    fonte_normalizada = normalizar_texto(texto)
    for trecho in trechos:
        for inicio, fim in pares:
            if conferir_trecho(texto, trecho, inicio, fim):
                assert normalizar_texto(trecho) in fonte_normalizada
                assert normalizar_texto(texto[inicio:fim]) == normalizar_texto(trecho)


letras_ou_digitos = st.characters(categories=["Lu", "Ll", "Nd"])


@given(textos, textos, letras_ou_digitos, st.data())
def test_rn302_propriedade_trecho_com_caractere_ausente_da_fonte_nunca_e_valido(
    fonte: str, prefixo: str, ausente: str, data: st.DataObject
) -> None:
    normal = normalizar_texto(ausente)
    if not normal or normal in normalizar_texto(fonte):
        return
    trecho = prefixo + ausente
    if normal not in normalizar_texto(trecho):
        return  # o caractere compôs com o prefixo; o caso não testa o que queremos
    cortes = _cortes_no_original(fonte)
    pares = [(i, f) for i in cortes for f in cortes if i < f]
    for inicio, fim in data.draw(st.lists(st.sampled_from(pares), max_size=10)) if pares else []:
        assert not conferir_trecho(fonte, trecho, inicio, fim)
    assert localizar_trecho(fonte, trecho) == ()


# --------------------------------------------------------------------------------------------
# Teto do trecho curto (RN-303; tarefa 01.7).
#
# Leitura provisória da Q-01-3 (issue #2): palavra é uma sequência sem espaço, no texto
# normalizado, com ao menos uma letra ou dígito; marcadores do anonimizador não contam (a1);
# com várias evidências, vale a melhor (b1).
# --------------------------------------------------------------------------------------------

MIN_PALAVRAS = 6  # valor inicial de MIN_PALAVRAS_EVIDENCIA_NIVEL (seção 13)


@pytest.mark.parametrize(
    "trecho",
    ["Python", "SQL, Docker", "desenvolvi a API em Python"],  # 1, 2 e 5 palavras
)
def test_rn303_menos_de_min_palavras_limita_a_1(trecho: str) -> None:
    assert contar_palavras(trecho) < MIN_PALAVRAS
    assert teto_trecho_curto([trecho], min_palavras_evidencia_nivel=MIN_PALAVRAS) == 1


def test_rn303_exatamente_min_palavras_nao_limita() -> None:
    trecho = "desenvolvi a API de pagamentos sozinho"
    assert contar_palavras(trecho) == MIN_PALAVRAS
    assert teto_trecho_curto([trecho], min_palavras_evidencia_nivel=MIN_PALAVRAS) == 4


def test_rn303_usa_o_parametro_recebido() -> None:
    trecho = "desenvolvi a API em Python"  # 5 palavras
    assert teto_trecho_curto([trecho], min_palavras_evidencia_nivel=5) == 4
    assert teto_trecho_curto([trecho], min_palavras_evidencia_nivel=6) == 1


@pytest.mark.parametrize(
    ("trecho", "palavras"),
    [
        ("desenvolvi  a\nAPI", 3),  # espaços de qualquer tipo separam
        ("full-stack Node.js C#", 3),  # pontuação dentro da palavra não separa
        ("Python \N{EN DASH} Django \N{BULLET} Flask", 3),  # pontuação solta não conta
        ("de 2019 a 2023", 4),  # dígitos contam
        ("apresentei a [NOME] o projeto [LINK_1]", 4),  # marcadores não contam
        ("[NOME], [EMAIL] e [TELEFONE]", 1),  # sobra só o "e"
        ("e-mail:[EMAIL]", 1),
        ("", 0),
        ("  \N{EM DASH}  ", 0),
        ("[CARGO] não é marcador da RN-204", 6),  # só os marcadores da RN-204 saem
        ("dev[NOME]bot", 1),  # marcador colado entre letras não separa a palavra
        ("[ENDERECO] [DOCUMENTO] [NASCIMENTO] [LINK_12]", 0),
        ("[LINK_\N{ARABIC-INDIC DIGIT THREE}]", 1),  # o anonimizador só gera dígitos ASCII
        ("a\x1cb", 1),  # separador de informação não é espaço
        ("a\N{ZERO WIDTH SPACE}b", 1),  # nem o espaço de largura zero
    ],
)
def test_rn303_conta_palavras_do_texto_normalizado_provisorio(trecho: str, palavras: int) -> None:
    assert contar_palavras(trecho) == palavras


def test_rn303_varias_evidencias_vale_a_melhor_provisorio() -> None:
    trechos = ["Python", "desenvolvi a API de pagamentos em Python com testes automatizados"]
    assert teto_trecho_curto(trechos, min_palavras_evidencia_nivel=MIN_PALAVRAS) == 4
    assert teto_trecho_curto(trechos[:1], min_palavras_evidencia_nivel=MIN_PALAVRAS) == 1


def test_rn303_sem_evidencia_e_erro() -> None:
    with pytest.raises(ValueError, match="RN-303"):
        teto_trecho_curto([], min_palavras_evidencia_nivel=MIN_PALAVRAS)


@given(st.lists(textos, min_size=1, max_size=4), st.integers(1, 12))
def test_rn303_propriedade_teto_e_1_ou_4(trechos: list[str], minimo: int) -> None:
    teto = teto_trecho_curto(trechos, min_palavras_evidencia_nivel=minimo)
    assert teto in (1, 4)
    assert (teto == 4) == (max(contar_palavras(t) for t in trechos) >= minimo)


@given(textos)
def test_rn303_propriedade_contagem_nao_muda_com_a_normalizacao(trecho: str) -> None:
    assert contar_palavras(trecho) == contar_palavras(normalizar_texto(trecho))


LISTA_COM_LINK = "Habilidades: Python, Django, SQL, Docker [LINK_1]"


@pytest.mark.parametrize(
    ("trecho", "palavras"),
    [
        ("Python, Django, SQL, Docker [LINK_1]", 4),
        ("Python, Django, SQL, Docker [LINK_1", 4),  # corta o "]"
        ("Python, Django, SQL, Docker [L", 4),
        ("Habilidades: Python, Django, SQL, Docker [LINK_", 5),
        ("NK_1]", 0),
    ],
)
def test_rn303_pedaco_de_marcador_na_ponta_nao_conta_provisorio(trecho: str, palavras: int) -> None:
    """Q-01-12: a conferência aceita cortar um marcador na ponta; o pedaço não vira palavra."""
    inicio, fim = _posicoes(LISTA_COM_LINK, trecho)
    assert conferir_trecho(LISTA_COM_LINK, trecho, inicio, fim)
    assert contar_palavras(trecho) == palavras
    assert teto_trecho_curto([trecho], min_palavras_evidencia_nivel=5) == (
        4 if palavras >= 5 else 1
    )


def test_rn303_pedaco_de_marcador_no_inicio_nao_conta_provisorio() -> None:
    fonte = "[NOME] [EMAIL] Python Django SQL Docker AWS"
    trecho = "ME] [EMAIL] Python Django SQL Docker AWS"
    inicio, fim = _posicoes(fonte, trecho)
    assert conferir_trecho(fonte, trecho, inicio, fim)
    assert contar_palavras(trecho) == 5


def test_rn303_trecho_so_de_marcador_limita_a_1_provisorio() -> None:
    """Q-01-12: se um trecho que é só marcador vale como evidência, ele sustenta no máximo 1."""
    assert contar_palavras("[NOME]") == 0
    assert teto_trecho_curto(["[NOME]"], min_palavras_evidencia_nivel=MIN_PALAVRAS) == 1


def test_rn303_vale_a_melhor_evidencia_e_nao_a_soma_provisorio() -> None:
    trechos = ["Python, Django, SQL", "Docker, Kubernetes, AWS"]  # 3 + 3 palavras
    assert teto_trecho_curto(trechos, min_palavras_evidencia_nivel=MIN_PALAVRAS) == 1


@pytest.mark.parametrize("minimo", [0, -1])
def test_rn303_minimo_de_palavras_menor_que_1_e_erro(minimo: int) -> None:
    with pytest.raises(ValueError, match="RN-303"):
        teto_trecho_curto(["[NOME]"], min_palavras_evidencia_nivel=minimo)


# ---------------------------------------------------------------- RN-305 e RN-509 (01.8)

FONTES = {
    "mensagem-1": FonteTexto(origem=OrigemEvidencia.CONVERSA, texto=fabricas.MENSAGEM_SINTETICA),
    "curriculo-sessao-1": FonteTexto(
        origem=OrigemEvidencia.CURRICULO, texto=fabricas.FRASES_SINTETICAS[0]
    ),
}


def test_rn305_exemplo_completo_de_trabalho_sustenta_nivel() -> None:
    assert exemplo_sustenta_nivel(fabricas.exemplo())
    assert motivo_para_nao_sustentar(fabricas.evidencia_de_conversa(), FONTES) is None


@pytest.mark.parametrize(
    "contexto",
    [
        ContextoExemplo.TRABALHO,
        ContextoExemplo.ESTAGIO,
        ContextoExemplo.VOLUNTARIADO,
        ContextoExemplo.PROJETO_PROPRIO,
    ],
)
def test_rn305_cada_contexto_aceito_sustenta(contexto: ContextoExemplo) -> None:
    exemplo = fabricas.exemplo(contexto=contexto)
    assert exemplo_sustenta_nivel(exemplo)
    evidencia = fabricas.evidencia_de_conversa(exemplo_concreto=exemplo)
    assert motivo_para_nao_sustentar(evidencia, FONTES) is None


@pytest.mark.parametrize("contexto", [ContextoExemplo.CURSO, ContextoExemplo.OUTRO])
def test_rn305_curso_ou_outro_nao_sustenta(contexto: ContextoExemplo) -> None:
    exemplo = fabricas.exemplo(contexto=contexto)
    assert not exemplo_sustenta_nivel(exemplo)
    evidencia = fabricas.evidencia_de_conversa(exemplo_concreto=exemplo)
    assert motivo_para_nao_sustentar(evidencia, FONTES) is MotivoDescarte.EXEMPLO_INSUFICIENTE


@pytest.mark.parametrize("campo", ["situacao", "acao", "resultado"])
@pytest.mark.parametrize("vazio", ["", "   ", "\n\t", "\N{NO-BREAK SPACE}"])
def test_rn305_campo_vazio_ou_so_espacos_nao_sustenta(campo: str, vazio: str) -> None:
    exemplo = fabricas.exemplo(**{campo: vazio})
    assert not exemplo_sustenta_nivel(exemplo)
    evidencia = fabricas.evidencia_de_conversa(exemplo_concreto=exemplo)
    assert motivo_para_nao_sustentar(evidencia, FONTES) is MotivoDescarte.EXEMPLO_INSUFICIENTE


def test_rn305_conversa_sem_exemplo_nao_sustenta() -> None:
    sem_exemplo = dataclasses.replace(fabricas.evidencia_de_conversa(), exemplo=None)
    assert not exemplo_sustenta_nivel(None)
    assert motivo_para_nao_sustentar(sem_exemplo, FONTES) is MotivoDescarte.EXEMPLO_INSUFICIENTE


def test_rn305_curriculo_nao_precisa_de_exemplo() -> None:
    assert motivo_para_nao_sustentar(fabricas.evidencia_de_curriculo(), FONTES) is None


def test_rn302_fonte_desconhecida_descarta_a_evidencia() -> None:
    for evidencia in (fabricas.evidencia_de_curriculo(), fabricas.evidencia_de_conversa()):
        outra_fonte = dataclasses.replace(evidencia, fonte_id="fonte-que-nao-existe")
        motivo = motivo_para_nao_sustentar(outra_fonte, FONTES)
        assert motivo is MotivoDescarte.FONTE_DESCONHECIDA
    assert motivo_para_nao_sustentar(fabricas.evidencia_de_curriculo(), {}) is (
        MotivoDescarte.FONTE_DESCONHECIDA
    )


def test_rn302_trecho_que_nao_confere_descarta_a_evidencia() -> None:
    evidencia = fabricas.evidencia_de_curriculo(trecho="migração do Sistema Fictício Alfa")
    deslocada = dataclasses.replace(evidencia, inicio=evidencia.inicio + 1, fim=evidencia.fim + 1)
    assert deslocada.fim < len(fabricas.FRASES_SINTETICAS[0])
    inventada = dataclasses.replace(evidencia, trecho="liderei a migração do sistema fictício")
    for invalida in (deslocada, inventada):
        assert motivo_para_nao_sustentar(invalida, FONTES) is MotivoDescarte.TRECHO_INVALIDO


def test_rn302_trecho_invalido_vem_antes_do_exemplo_insuficiente() -> None:
    """Um motivo por evidência, na ordem: fonte, trecho, exemplo."""
    curso = fabricas.evidencia_de_conversa(exemplo_concreto=fabricas.exemplo(contexto="CURSO"))
    invalida = dataclasses.replace(curso, trecho="trecho que a pessoa não escreveu")
    assert motivo_para_nao_sustentar(invalida, FONTES) is MotivoDescarte.TRECHO_INVALIDO
    sem_fonte = dataclasses.replace(invalida, fonte_id="fonte-que-nao-existe")
    assert motivo_para_nao_sustentar(sem_fonte, FONTES) is MotivoDescarte.FONTE_DESCONHECIDA


def test_rn305_trecho_de_mensagem_rotulado_curriculo_nao_dispensa_exemplo() -> None:
    """Só a fonte diz se a evidência é do currículo; o rótulo da evidência não basta."""
    frase = "migrei o processamento para filas de mensagens"
    inicio = fabricas.MENSAGEM_SINTETICA.index(frase)
    rotulada_curriculo = Evidencia(
        id="ev-rotulo-errado",
        origem=OrigemEvidencia.CURRICULO,
        trecho=frase,
        fonte_id="mensagem-1",
        inicio=inicio,
        fim=inicio + len(frase),
    )
    assert motivo_para_nao_sustentar(rotulada_curriculo, FONTES) is (
        MotivoDescarte.FONTE_DESCONHECIDA
    )
    conversa_no_curriculo = dataclasses.replace(
        fabricas.evidencia_de_conversa(fabricas.FRASES_SINTETICAS[0]),
        fonte_id="curriculo-sessao-1",
    )
    assert motivo_para_nao_sustentar(conversa_no_curriculo, FONTES) is (
        MotivoDescarte.FONTE_DESCONHECIDA
    )


def test_motivo_para_nao_sustentar_recusa_entrada_de_outro_tipo() -> None:
    with pytest.raises(ValueError, match="Evidencia"):
        motivo_para_nao_sustentar("ev-cv-1", FONTES)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="fontes"):
        motivo_para_nao_sustentar(fabricas.evidencia_de_curriculo(), ["texto"])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="FonteTexto"):
        motivo_para_nao_sustentar(
            fabricas.evidencia_de_curriculo(),
            {"curriculo-sessao-1": fabricas.FRASES_SINTETICAS[0]},  # type: ignore[dict-item]
        )
    with pytest.raises(ValueError, match="OUTRA"):
        FonteTexto(origem="OUTRA", texto="x")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="texto"):
        FonteTexto(origem=OrigemEvidencia.CONVERSA, texto=None)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="ExemploConcreto"):
        exemplo_sustenta_nivel("exemplo")  # type: ignore[arg-type]


def _resposta(**mudancas: object) -> RespostaEstruturada:
    dados: dict[str, object] = {
        "competencia_id": "COMP-FIC-A",
        "trecho": "migrei o processamento para filas de mensagens",
        "tem_exemplo": True,
        "exemplo": fabricas.exemplo(),
        "nivel_proposto": 3,
        "indicador_id": "IND-FIC-A-3",
        "declara_saber": DeclaraSaber.SIM,
    }
    dados.update(mudancas)
    return RespostaEstruturada(**dados)  # type: ignore[arg-type]


def test_rn509_trecho_invalido_na_mensagem_conta_como_sem_exemplo() -> None:
    mensagem = fabricas.MENSAGEM_SINTETICA
    assert trecho_da_resposta_na_mensagem(_resposta(), mensagem) is not None
    for trecho in ("liderei a migração do sistema fictício", "", "   ", "—"):
        assert trecho_da_resposta_na_mensagem(_resposta(trecho=trecho), mensagem) is None


def test_rn509_trecho_e_localizado_pelo_codigo_na_primeira_ocorrencia() -> None:
    """Q-01-1 (A), issue #2: o LLM devolve só o trecho; o código o localiza na mensagem, na
    primeira ocorrência, e a posição devolvida confere (RN-302)."""
    mensagem = "Usei filas no Sistema Fictício Alfa. Depois usei filas no Sistema Fictício Beta."
    assert trecho_da_resposta_na_mensagem(_resposta(trecho="usei FILAS"), mensagem) == (0, 10)
    variado = _resposta(trecho="MIGREI  o processamento\npara filas de mensagens")
    inicio_fim = trecho_da_resposta_na_mensagem(variado, fabricas.MENSAGEM_SINTETICA)
    assert inicio_fim is not None
    assert conferir_trecho(fabricas.MENSAGEM_SINTETICA, variado.trecho, *inicio_fim)


def test_rn509_sem_exemplo_declarado_ou_sem_exemplo_estruturado_e_sem_exemplo() -> None:
    mensagem = fabricas.MENSAGEM_SINTETICA
    assert trecho_da_resposta_na_mensagem(_resposta(tem_exemplo=False), mensagem) is None
    assert trecho_da_resposta_na_mensagem(_resposta(exemplo=None), mensagem) is None


def test_trecho_da_resposta_recusa_entrada_de_outro_tipo() -> None:
    with pytest.raises(ValueError, match="RespostaEstruturada"):
        trecho_da_resposta_na_mensagem("resposta", fabricas.MENSAGEM_SINTETICA)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="mensagem"):
        trecho_da_resposta_na_mensagem(_resposta(), None)  # type: ignore[arg-type]


def test_motivos_de_descarte_sao_os_do_plano() -> None:
    assert [motivo.name for motivo in MotivoDescarte] == [
        "TRECHO_INVALIDO",
        "FONTE_DESCONHECIDA",
        "EXEMPLO_INSUFICIENTE",
        "INDICADOR_INVALIDO",
    ]
