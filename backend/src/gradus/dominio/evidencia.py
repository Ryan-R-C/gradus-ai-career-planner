"""Evidência: normalização, conferência e localização do trecho na fonte (RN-302) e teto do
trecho curto (RN-303).

Quem confere a evidência é o código, nunca o LLM. Este módulo traz a normalização (tarefa
01.5), a conferência e a localização do trecho na fonte (tarefa 01.6), o teto do trecho curto
(RN-303, tarefa 01.7) e o que faz uma evidência sustentar nível, com o exemplo concreto da
conversa (RN-305 e RN-509 (parcial), tarefa 01.8); o nível aceito entra na tarefa 01.9.
Só biblioteca padrão.

O que depende da Q-01-2 (issue #2), com a opção 1 como leitura provisória, fica em três
pontos: `UNIFICACAO_ASPAS_E_TRAVESSOES`, `ESPACOS` e a decisão de manter os invisíveis.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from itertools import chain
from types import MappingProxyType
from typing import Final

from gradus.dominio.modelos import (
    NIVEL_MAX,
    Evidencia,
    ExemploConcreto,
    OrigemEvidencia,
    RespostaEstruturada,
    contexto_sustenta_nivel,
)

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
    pedaço `[a, b)` do texto normalizado. Cada pedaço que a NFC normaliza junto é tratado como
    indivisível: fora dos limites, o corte cai dentro de um desses pedaços (um caractere
    composto ou uma minúscula de dois caracteres) e nem sempre tem um correspondente no
    original. A exclusão é conservadora: às vezes recusa um corte que teria correspondente,
    como "q" em "q" + acento combinante, mas nunca aceita um que não tenha.
    """
    fim = len(mapa) - 1
    return tuple(k for k in range(fim + 1) if k in (0, fim) or mapa[k] != mapa[k - 1])


def normalizar_texto(texto: str) -> str:
    """RN-302: normalização usada para comparar trecho e fonte (ver `normalizar_com_mapa`)."""
    return normalizar_com_mapa(texto)[0]


def _tem_letra_ou_digito(texto: str) -> bool:
    """RN-302, provisório (opção 1 da Q-01-2): trecho sem letra nem dígito não é evidência.

    Sem esta trava, um trecho vazio, só de espaços ou só de pontuação ("—") seria "pedaço
    contínuo" de quase qualquer fonte e, pelo teto do trecho curto, sustentaria nível 1.
    Letra é a categoria Unicode L*; dígito é Nd. Diferente de `str.isalnum()`, que aceita
    também números como "①", "½", "²" e "Ⅳ", comuns como marcadores de lista em PDF.
    """
    return any(
        unicodedata.category(caractere)[0] == "L" or unicodedata.category(caractere) == "Nd"
        for caractere in texto
    )


def _cortes(texto: str) -> frozenset[int]:
    """Posições do original em que um corte não separa um caractere composto.

    São os inícios dos pedaços que a NFC normaliza de forma independente, mais o fim do texto.
    Cortar em outra posição separaria, por exemplo, "e" do acento combinante que o acompanha.
    """
    return frozenset(inicio for inicio, _ in _segmentos(texto)) | {len(texto)}


def _posicoes_validas(texto_fonte: str, inicio: int, fim: int) -> bool:
    if not 0 <= inicio < fim <= len(texto_fonte):
        return False
    cortes = _cortes(texto_fonte)
    return inicio in cortes and fim in cortes


def conferir_trecho(texto_fonte: str, trecho: str, inicio: int, fim: int) -> bool:
    """RN-302: diz se o trecho é um pedaço contínuo da fonte nas posições `[inicio, fim)`.

    A conferência é estrita: o trecho normalizado (`normalizar_texto`) precisa ser igual ao
    pedaço `texto_fonte[inicio:fim]` normalizado. As posições contam caracteres do texto da
    fonte (o texto anonimizado), precisam estar dentro dele, com `inicio < fim`, e não podem
    cortar um caractere composto ao meio. Trecho sem letra nem dígito é inválido (provisório,
    Q-01-2). Posição inválida devolve `False`, nunca levanta exceção.
    """
    if not _tem_letra_ou_digito(normalizar_texto(trecho)):
        return False
    if not _posicoes_validas(texto_fonte, inicio, fim):
        return False
    return normalizar_texto(texto_fonte[inicio:fim]) == normalizar_texto(trecho)


def localizar_trecho(texto_fonte: str, trecho: str) -> tuple[tuple[int, int], ...]:
    """RN-302: uma posição `(inicio, fim)` por ocorrência do trecho na fonte, em ordem.

    A busca compara os textos normalizados e devolve posições do original, inclusive de
    ocorrências sobrepostas. Só valem ocorrências que começam e terminam em limite de pedaço
    (`limites_de_pedaco`); uma ocorrência dentro de um caractere composto ou da minúscula de
    dois caracteres ("İ") não conta. Cada posição devolvida passa em `conferir_trecho`.

    Uma ocorrência no texto normalizado dá uma única posição no original. Quando o trecho
    começa ou termina num espaço colapsado, a posição cobre a sequência de espaços inteira,
    embora `conferir_trecho` aceite também cortes no meio dela. Trecho sem letra nem dígito
    não é localizado (provisório, Q-01-2). Qual ocorrência vira a evidência é decisão de quem
    chama (Q-01-1).
    """
    alvo = normalizar_texto(trecho)
    if not _tem_letra_ou_digito(alvo):
        return ()
    normalizado, mapa = normalizar_com_mapa(texto_fonte)
    limites = frozenset(limites_de_pedaco(mapa))
    ocorrencias: list[tuple[int, int]] = []
    inicio = normalizado.find(alvo)
    while inicio != -1:
        fim = inicio + len(alvo)
        if inicio in limites and fim in limites:
            ocorrencias.append((mapa[inicio], mapa[fim]))
        inicio = normalizado.find(alvo, inicio + 1)
    return tuple(ocorrencias)


def trecho_literal(texto_fonte: str, inicio: int, fim: int) -> str:
    """RN-302: o trecho que fica guardado é o pedaço literal da fonte, não o texto do LLM.

    Depois da conferência, "o trecho guardado é a própria evidência". Guardar o pedaço da
    fonte, e não o que o LLM escreveu, preserva caixa, aspas e acentos do original.
    Levanta `ValueError` se as posições estiverem fora do texto ou cortarem um caractere.
    """
    if not _posicoes_validas(texto_fonte, inicio, fim):
        msg = f"RN-302: posições [{inicio}, {fim}) inválidas para um texto de {len(texto_fonte)}"
        raise ValueError(msg)
    return texto_fonte[inicio:fim]


MARCADORES_DO_ANONIMIZADOR: Final = re.compile(
    r"\[(?:nome|email|telefone|endereco|documento|nascimento|link_[0-9]+)\]"
)
"""Marcadores que o anonimizador põe no texto (tabela da seção 5), já normalizados.

`[NOME]`, `[EMAIL]`, `[TELEFONE]`, `[ENDERECO]`, `[DOCUMENTO]`, `[NASCIMENTO]` e `[LINK_n]`,
em minúsculas porque a contagem de palavras da RN-303 trabalha no texto normalizado. O número
do link só tem dígitos ASCII, como o anonimizador gera.
"""

TETO_DO_TRECHO_CURTO: Final = 1
"""RN-303: nível máximo que uma evidência curta sustenta."""


def contar_palavras(trecho: str) -> int:
    """RN-303, provisório (opção a1 da Q-01-3): número de palavras do trecho.

    Palavra é uma sequência sem espaço, no texto normalizado (`normalizar_texto`), com ao
    menos uma letra (L*) ou dígito (Nd). Pontuação solta ("–", "•") não conta; pontuação
    dentro da palavra não separa ("full-stack", "Node.js" e "C#" são uma palavra cada).
    Marcadores do anonimizador (`MARCADORES_DO_ANONIMIZADOR`) não contam: o texto foi posto
    pelo anonimizador, não escrito pela pessoa. Um marcador colado entre letras some sem
    separar a palavra ("dev[NOME]bot" é uma palavra).

    Pedaço de marcador também não conta (provisório e estrito, Q-01-12): a conferência da
    RN-302 aceita um trecho que corta um marcador da fonte na ponta, como "Docker [LINK_1"
    ou "ME] Python". Por isso a primeira palavra com "]" sem "[" e a última com "[" sem "]"
    ficam de fora. No meio do trecho, um marcador está sempre inteiro.
    """
    texto = MARCADORES_DO_ANONIMIZADOR.sub("", normalizar_texto(trecho))
    palavras = [palavra for palavra in texto.split(" ") if palavra]
    if palavras and "]" in palavras[0] and "[" not in palavras[0]:
        palavras = palavras[1:]
    if palavras and "[" in palavras[-1] and "]" not in palavras[-1]:
        palavras = palavras[:-1]
    return sum(1 for palavra in palavras if _tem_letra_ou_digito(palavra))


def teto_trecho_curto(trechos: Iterable[str], *, min_palavras_evidencia_nivel: int) -> int:
    """RN-303: teto de nível dado pelas evidências válidas de uma competência.

    Evidência com menos de `MIN_PALAVRAS_EVIDENCIA_NIVEL` palavras sustenta no máximo nível 1.
    Com várias evidências, vale a melhor (provisório, opção b1 da Q-01-3): basta uma com
    palavras suficientes para não haver teto (`NIVEL_MAX`, o topo da escala). O parâmetro vem
    de quem chama, lido de `config.py`. Sem nenhuma evidência não há teto a calcular, porque
    sem evidência válida o nível é 0; a chamada levanta `ValueError`.
    """
    if min_palavras_evidencia_nivel < 1:
        msg = (
            "RN-303: MIN_PALAVRAS_EVIDENCIA_NIVEL precisa ser ao menos 1, "
            f"não {min_palavras_evidencia_nivel}"
        )
        raise ValueError(msg)
    contagens = [contar_palavras(trecho) for trecho in trechos]
    if not contagens:
        msg = "RN-303: teto do trecho curto pedido sem nenhuma evidência"
        raise ValueError(msg)
    if max(contagens) >= min_palavras_evidencia_nivel:
        return NIVEL_MAX
    return TETO_DO_TRECHO_CURTO


# ---------------------------------------------------------------- o que sustenta nível (01.8)


class MotivoDescarte(StrEnum):
    """Por que uma evidência é descartada (RN-304 (parcial): o nível aceito é a tarefa 01.9).

    Conta-se por motivo, sem texto da pessoa (RN-804).
    """

    TRECHO_INVALIDO = "TRECHO_INVALIDO"
    FONTE_DESCONHECIDA = "FONTE_DESCONHECIDA"
    EXEMPLO_INSUFICIENTE = "EXEMPLO_INSUFICIENTE"
    INDICADOR_INVALIDO = "INDICADOR_INVALIDO"


def exemplo_sustenta_nivel(exemplo: ExemploConcreto | None) -> bool:
    """RN-305: o exemplo tem situação, ação e resultado preenchidos e um contexto que sustenta.

    Campo só com espaços conta como vazio. Contexto CURSO ou OUTRO não sustenta. Se os campos
    resumem o trecho sem acrescentar fatos, quem mede é a avaliação (RN-904).
    """
    if exemplo is None:
        return False
    if not isinstance(exemplo, ExemploConcreto):
        raise ValueError(f"exemplo precisa ser um ExemploConcreto: {type(exemplo).__name__}")
    campos = (exemplo.situacao, exemplo.acao, exemplo.resultado)
    return all(campo.strip() for campo in campos) and contexto_sustenta_nivel(exemplo.contexto)


@dataclass(frozen=True, kw_only=True)
class FonteTexto:
    """Texto anonimizado de uma fonte, com a origem dela: o currículo ou uma mensagem da pessoa.

    A origem vem de quem guarda a fonte, nunca do rótulo da evidência: é ela que diz se a
    evidência precisa de exemplo concreto (RN-305).
    """

    origem: OrigemEvidencia
    texto: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "origem", OrigemEvidencia(self.origem))
        if not isinstance(self.texto, str):
            raise ValueError(f"texto da fonte precisa ser texto: {type(self.texto).__name__}")


def motivo_para_nao_sustentar(
    evidencia: Evidencia, fontes: Mapping[str, FonteTexto]
) -> MotivoDescarte | None:
    """RN-302 e RN-305: por que a evidência não sustenta nível, ou None se sustenta.

    `fontes` leva cada fonte pelo `fonte_id`. Um motivo só, na ordem: fonte desconhecida (não
    está em `fontes`, ou tem origem diferente da evidência), trecho que não confere nas
    posições (RN-302) e, para evidência de CONVERSA, exemplo insuficiente (RN-305). Evidência
    do currículo não precisa de exemplo, e só a fonte decide que ela é do currículo: uma frase
    da conversa com o rótulo CURRICULO é descartada. O indicador é conferido junto com o nível
    aceito (tarefa 01.9).
    """
    if not isinstance(evidencia, Evidencia):
        raise ValueError(f"evidencia precisa ser uma Evidencia: {type(evidencia).__name__}")
    if not isinstance(fontes, Mapping):
        raise ValueError("fontes precisa ser um mapa {fonte_id: FonteTexto}")
    fonte = fontes.get(evidencia.fonte_id)
    if fonte is None:
        return MotivoDescarte.FONTE_DESCONHECIDA
    if not isinstance(fonte, FonteTexto):
        raise ValueError(f"fontes só aceita FonteTexto: {type(fonte).__name__}")
    if fonte.origem is not evidencia.origem:
        return MotivoDescarte.FONTE_DESCONHECIDA
    if not conferir_trecho(fonte.texto, evidencia.trecho, evidencia.inicio, evidencia.fim):
        return MotivoDescarte.TRECHO_INVALIDO
    if evidencia.origem is OrigemEvidencia.CONVERSA and not exemplo_sustenta_nivel(
        evidencia.exemplo
    ):
        return MotivoDescarte.EXEMPLO_INSUFICIENTE
    return None


def trecho_da_resposta_na_mensagem(
    resposta: RespostaEstruturada, mensagem: str
) -> tuple[int, int] | None:
    """RN-509 (parcial: a nova tentativa do schema é da etapa 5): posição do exemplo na mensagem.

    Devolve `(inicio, fim)` da primeira ocorrência do trecho na mensagem, que é a posição da
    evidência a criar (Q-01-1, opção (A), issue #2: o LLM não informa posições). Devolve None,
    e a resposta conta como sem exemplo, quando o LLM não disse que há exemplo, não trouxe o
    exemplo ou o trecho não está na mensagem. Se o exemplo sustenta nível é a RN-305
    (`exemplo_sustenta_nivel`), conferida sobre a evidência criada.
    """
    if not isinstance(resposta, RespostaEstruturada):
        raise ValueError(f"resposta precisa ser uma RespostaEstruturada: {type(resposta).__name__}")
    if not isinstance(mensagem, str):
        raise ValueError(f"mensagem precisa ser texto: {type(mensagem).__name__}")
    if not resposta.tem_exemplo or resposta.exemplo is None:
        return None
    ocorrencias = localizar_trecho(mensagem, resposta.trecho)
    return ocorrencias[0] if ocorrencias else None
