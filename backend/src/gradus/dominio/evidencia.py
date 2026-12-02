"""Evidência: normalização de texto para conferir o trecho na fonte (RN-302).

Quem confere a evidência é o código, nunca o LLM. Este módulo começa pela normalização usada
nessa conferência; as outras regras de evidência entram nas próximas tarefas da etapa 01.
Só biblioteca padrão.

O que depende da Q-01-2 (issue #2), com a opção 1 como leitura provisória, fica em três
pontos: `UNIFICACAO_ASPAS_E_TRAVESSOES`, `ESPACOS` e a decisão de manter os invisíveis.
"""

import unicodedata
from collections.abc import Mapping
from itertools import chain
from types import MappingProxyType
from typing import Final

UNIFICACAO_ASPAS_E_TRAVESSOES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "\N{LEFT DOUBLE QUOTATION MARK}": '"',
        "\N{RIGHT DOUBLE QUOTATION MARK}": '"',
        "\N{LEFT SINGLE QUOTATION MARK}": "'",
        "\N{RIGHT SINGLE QUOTATION MARK}": "'",
        "\N{EN DASH}": "-",
        "\N{EM DASH}": "-",
    }
)
"""RN-302: aspas e travessões unificados na normalização.

Provisório: opção 1 da Q-01-2. Aspas simples e duplas continuam diferentes, o hífen comum é
o destino dos travessões, e as outras variantes (« » „ ‚ ′ ″ ‐ ‑ ‒ ― −) ficam como estão.
"""

ESPACOS: Final = frozenset(
    map(
        chr,
        chain(
            range(0x0009, 0x000E),  # tabulação, quebras de linha, tabulação vertical, avanço
            (0x0020, 0x0085, 0x00A0, 0x1680),
            range(0x2000, 0x200B),  # espaços tipográficos (EN QUAD a HAIR SPACE)
            (0x2028, 0x2029, 0x202F, 0x205F, 0x3000),
        ),
    )
)
"""RN-302: caracteres que contam como espaço no colapso.

Provisório: opção 1 da Q-01-2 ("todo espaço Unicode vira um espaço"). São os 25 caracteres
com a propriedade White_Space do Unicode. Difere de `str.isspace()`, que inclui também os
separadores de informação U+001C a U+001F. O espaço de largura zero (U+200B) e o hífen
condicional (U+00AD) não são espaço e ficam no texto.
"""

_TRADUCAO: Final = str.maketrans(dict(UNIFICACAO_ASPAS_E_TRAVESSOES))


def _nfc(texto: str) -> str:
    return unicodedata.normalize("NFC", texto)


def _pode_cortar_antes(segmento: str, caractere: str) -> bool:
    """Diz se a NFC trata `caractere` à parte do `segmento` que vem antes dele.

    Todo espaço fica sozinho no seu pedaço: nenhuma composição canônica começa por espaço,
    e assim um espaço que some no colapso não leva junto o acento combinante que vem depois
    dele. Fora isso, só se corta antes de um caractere cuja decomposição começa por um
    caractere de base (classe combinante 0), porque um acento combinante pode ser reordenado
    com os anteriores. E só se a composição não juntar os dois lados, como "e" + acento ou
    os jamos hangul, que compõem em cadeia (L + V e depois LV + T).
    """
    if segmento in ESPACOS:
        return True
    if unicodedata.combining(unicodedata.normalize("NFD", caractere)[0]) != 0:
        return False
    return _nfc(segmento + caractere) == _nfc(segmento) + _nfc(caractere)


def _segmentos(texto: str) -> list[tuple[int, int]]:
    """Divide o texto em pedaços `[inicio, fim)` que a NFC normaliza de forma independente."""
    limites: list[tuple[int, int]] = []
    inicio = 0
    for posicao in range(1, len(texto)):
        if _pode_cortar_antes(texto[inicio:posicao], texto[posicao]):
            limites.append((inicio, posicao))
            inicio = posicao
    if texto:
        limites.append((inicio, len(texto)))
    return limites


def _normalizar_segmento(segmento: str) -> str:
    """NFC, minúsculas, NFC de novo e a tabela de aspas e travessões.

    A segunda NFC é necessária porque a minúscula pode criar uma sequência que compõe: "J" +
    caron não tem forma composta, mas "j" + caron tem ("ǰ").
    """
    return _nfc(_nfc(segmento).lower()).translate(_TRADUCAO)


def normalizar_com_mapa(texto: str) -> tuple[str, tuple[int, ...]]:
    """RN-302: normaliza o texto e devolve, junto, o mapa de posições para o original.

    A normalização é a da RN-302: NFC, minúsculas, espaços colapsados, aspas e travessões
    unificados (`UNIFICACAO_ASPAS_E_TRAVESSOES`). Cada sequência de caracteres de `ESPACOS`
    vira um único " ", sem aparar as pontas (leitura literal de "espaços colapsados").
    Invisíveis como o hífen condicional e o espaço de largura zero são mantidos.

    O texto é tratado em pedaços que a NFC normaliza de forma independente. Por isso a
    minúscula não depende do contexto: "Σ" vira sempre "σ", e a normalização de um pedaço
    do original é o pedaço correspondente da normalização.

    `mapa[k]` é a posição, no original, do início do pedaço que gerou o caractere `k` do
    texto normalizado. Um caractere que vira dois em minúsculas ("İ") dá duas entradas
    iguais, e um espaço colapsado aponta para o início da sequência de espaços. O mapa tem
    uma entrada a mais no fim, igual a `len(texto)`, e nunca decresce. Posições contam
    caracteres (code points), como no fatiamento do Python.

    Só as posições de `limites_de_pedaco(mapa)` correspondem a um corte no original: um
    trecho `[a, b)` do texto normalizado é o pedaço `[mapa[a], mapa[b])` do original apenas
    quando `a` e `b` são limites. Cortar em outra posição separaria, por exemplo, "e" do
    acento que o acompanha.
    """
    caracteres: list[str] = []
    mapa: list[int] = []
    for inicio, fim in _segmentos(texto):
        for caractere in _normalizar_segmento(texto[inicio:fim]):
            if caractere in ESPACOS:
                if caracteres and caracteres[-1] == " ":
                    continue
                caractere = " "
            caracteres.append(caractere)
            mapa.append(inicio)
    mapa.append(len(texto))
    return "".join(caracteres), tuple(mapa)


def limites_de_pedaco(mapa: tuple[int, ...]) -> tuple[int, ...]:
    """RN-302: posições do texto normalizado em que um corte corresponde a um corte no original.

    São o início, o fim e toda posição `k` em que o mapa muda (`mapa[k] != mapa[k - 1]`).
    Entre dois limites `a < b`, `normalizar_texto(original[mapa[a]:mapa[b]])` é igual ao
    pedaço `[a, b)` do texto normalizado. Fora deles, o corte cai no meio de um caractere
    composto ou de uma minúscula de dois caracteres e não corresponde a nada no original.
    """
    fim = len(mapa) - 1
    return tuple(k for k in range(fim + 1) if k in (0, fim) or mapa[k] != mapa[k - 1])


def normalizar_texto(texto: str) -> str:
    """RN-302: normalização usada para comparar trecho e fonte (ver `normalizar_com_mapa`)."""
    return normalizar_com_mapa(texto)[0]
