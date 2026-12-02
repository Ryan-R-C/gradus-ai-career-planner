"""Construtores de dados de teste do domínio, todos sintéticos (RN-901).

Frases, sistemas e organizações são inventados e visivelmente fictícios ("Sistema Fictício
Alfa", "Empresa Exemplo Beta"). Nenhum nome de pessoa, documento ou contato. O exemplo
concreto padrão só resume a mensagem padrão, sem acrescentar fatos (RN-305).
"""

from gradus.dominio.modelos import (
    ContextoExemplo,
    Evidencia,
    ExemploConcreto,
    OrigemEvidencia,
)

FRASES_SINTETICAS = (
    "Conduzi a migração do Sistema Fictício Alfa para filas de mensagens em produção",
    "Revisei o código de duas pessoas do time na Empresa Exemplo Beta toda semana",
    "Python",
    "Escrevi testes automatizados para o módulo de cobrança do Sistema Fictício Gama",
    "Coordenei a escala de plantão da unidade fictícia Delta durante seis meses",
)
"""Frases de currículo inventadas. A terceira é um item curto de lista de habilidades."""

MENSAGEM_SINTETICA = (
    "Quando o Sistema Fictício Alfa perdia pedidos no pico, migrei o processamento para filas "
    "de mensagens e os pedidos deixaram de se perder"
)
"""Resposta inventada da etapa 3, com situação, ação e resultado no próprio texto."""


def exemplo(
    *,
    situacao: str = "O Sistema Fictício Alfa perdia pedidos no pico",
    acao: str = "Migrou o processamento para filas de mensagens",
    resultado: str = "Os pedidos deixaram de se perder",
    contexto: ContextoExemplo = ContextoExemplo.TRABALHO,
) -> ExemploConcreto:
    """Exemplo que resume `MENSAGEM_SINTETICA`, sem fato que não esteja nela."""
    return ExemploConcreto(situacao=situacao, acao=acao, resultado=resultado, contexto=contexto)


def evidencia_de_curriculo(
    texto_fonte: str = FRASES_SINTETICAS[0],
    trecho: str | None = None,
    *,
    id: str = "ev-cv-1",
    fonte_id: str = "curriculo-sessao-1",
) -> Evidencia:
    """Evidência cujo trecho é um pedaço literal de `texto_fonte` (o texto inteiro, por padrão)."""
    trecho = texto_fonte if trecho is None else trecho
    inicio = texto_fonte.index(trecho)
    return Evidencia(
        id=id,
        origem=OrigemEvidencia.CURRICULO,
        trecho=trecho,
        fonte_id=fonte_id,
        inicio=inicio,
        fim=inicio + len(trecho),
        exemplo=None,
    )


def evidencia_de_conversa(
    texto_fonte: str = MENSAGEM_SINTETICA,
    trecho: str | None = None,
    *,
    id: str = "ev-conv-1",
    fonte_id: str = "mensagem-1",
    exemplo_concreto: ExemploConcreto | None = None,
) -> Evidencia:
    """Evidência de conversa com o exemplo padrão, que resume `MENSAGEM_SINTETICA`."""
    trecho = texto_fonte if trecho is None else trecho
    inicio = texto_fonte.index(trecho)
    return Evidencia(
        id=id,
        origem=OrigemEvidencia.CONVERSA,
        trecho=trecho,
        fonte_id=fonte_id,
        inicio=inicio,
        fim=inicio + len(trecho),
        exemplo=exemplo() if exemplo_concreto is None else exemplo_concreto,
    )
