"""Construtores de dados de teste do domínio, todos sintéticos (RN-901).

Frases, sistemas e organizações são inventados e visivelmente fictícios ("Sistema Fictício
Alfa", "Empresa Exemplo Beta"). Nenhum nome de pessoa, documento ou contato. O exemplo
concreto padrão só resume a mensagem padrão, sem acrescentar fatos (RN-305).
"""

from datetime import date

from gradus.dominio.modelos import (
    Area,
    Competencia,
    ContextoExemplo,
    Curadoria,
    Degrau,
    Evidencia,
    ExemploConcreto,
    FonteMatriz,
    Importancia,
    Indicador,
    Matriz,
    OrigemEvidencia,
    TextoBilingue,
    TipoProva,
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


# ---------------------------------------------------------------- matriz sintética


def texto(rotulo: str) -> TextoBilingue:
    """Texto bilíngue fictício: o rótulo com a marca do idioma."""
    return TextoBilingue(pt=f"{rotulo} (pt)", en=f"{rotulo} (en)")


def competencia(
    id: str,
    importancia: Importancia = Importancia.ESSENCIAL,
    *,
    niveis: tuple[int, ...] = (1, 2, 3, 4),
) -> Competencia:
    """Competência fictícia com um indicador `<id>_<nível>` em cada nível pedido."""
    return Competencia(
        id=id,
        nome=texto(f"Competência fictícia {id}"),
        descricao=texto(f"Descrição fictícia de {id}"),
        importancia=importancia,
        indicadores={
            nivel: (Indicador(id=f"{id}_{nivel}", texto=texto(f"Indicador fictício {id} {nivel}")),)
            for nivel in niveis
        },
        referencia_esco=None,
    )


def degrau(id: str, ordem: int, nivel_esperado: dict[str, int]) -> Degrau:
    return Degrau(
        id=id, nome=texto(f"Degrau fictício {id}"), ordem=ordem, nivel_esperado=nivel_esperado
    )


def matriz_sintetica(
    *,
    competencias: tuple[Competencia, ...] | None = None,
    degraus: tuple[Degrau, ...] | None = None,
    versao: str = "1.0",
    fonte: FonteMatriz = FonteMatriz.CURADA,
) -> Matriz:
    """Matriz pequena e fictícia: três competências (uma de cada importância) e dois degraus.

    Serve às regras do domínio, não à validação de conteúdo: como matriz curada, ela seria
    recusada (tem menos competências que o mínimo, nenhuma referência ESCO ou CBO e nenhuma
    fonte de curadoria). Sem referências porque código de classificação só vem das cópias
    locais (regra de ouro 4).
    """
    if competencias is None:
        competencias = (
            competencia("SINT_COMP_A", Importancia.ESSENCIAL),
            competencia("SINT_COMP_B", Importancia.IMPORTANTE),
            competencia("SINT_COMP_C", Importancia.DESEJAVEL),
        )
    if degraus is None:
        degraus = (
            degrau("SINT_DEGRAU_1", 1, {"SINT_COMP_A": 2, "SINT_COMP_B": 2, "SINT_COMP_C": 1}),
            degrau("SINT_DEGRAU_2", 2, {"SINT_COMP_A": 3, "SINT_COMP_B": 3, "SINT_COMP_C": 2}),
        )
    return Matriz(
        id="SINT_MATRIZ",
        versao=versao,
        fonte=fonte,
        cargo=texto("Cargo fictício"),
        area=Area.OUTRA,
        referencias=(),
        degraus=degraus,
        competencias=competencias,
        requisitos_formais=(),
        tipos_prova=(
            TipoProva(
                id="SINT_PROVA_1", nome=texto("Prova fictícia"), descricao=texto("Descrição")
            ),
        ),
        curadoria=Curadoria(autor="Curadoria fictícia", data=date(2026, 1, 1), fontes=()),
    )
