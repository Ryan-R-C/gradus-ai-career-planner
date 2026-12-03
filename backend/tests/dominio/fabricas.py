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
    RequisitoFormal,
    TextoBilingue,
    TipoProva,
    TipoRequisito,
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


URL_FICTICIA = "https://exemplo.invalid/fonte-ficticia"
"""Domínio reservado (.invalid): nunca é uma fonte real (regra de ouro 4)."""


def texto(base: str) -> TextoBilingue:
    """Texto bilíngue fictício: "<base> (pt)" e "<base> (en)"."""
    return TextoBilingue(pt=f"{base} (pt)", en=f"{base} (en)")


def competencia(
    letra: str = "A",
    *,
    importancia: Importancia = Importancia.ESSENCIAL,
    niveis: tuple[int, ...] = (1, 2, 3, 4),
) -> Competencia:
    """Competência fictícia `COMP-FIC-<letra>`, com um indicador `IND-FIC-<letra>-<n>` por nível."""
    return Competencia(
        id=f"COMP-FIC-{letra}",
        nome=texto(f"Competência fictícia {letra}"),
        descricao=texto(f"Descrição fictícia {letra}"),
        importancia=importancia,
        indicadores={
            n: (
                Indicador(id=f"IND-FIC-{letra}-{n}", texto=texto(f"Indicador fictício {letra}{n}")),
            )
            for n in niveis
        },
    )


def matriz_ficticia(
    *,
    competencias: tuple[Competencia, ...] | None = None,
    degraus: tuple[Degrau, ...] | None = None,
) -> Matriz:
    """Matriz curada pequena e visivelmente fictícia: duas competências e dois degraus."""
    if competencias is None:
        competencias = (
            competencia("A", importancia=Importancia.ESSENCIAL),
            competencia("B", importancia=Importancia.DESEJAVEL),
        )
    if degraus is None:
        degraus = (
            Degrau(
                id="DEG-FIC-1",
                nome=texto("Degrau fictício 1"),
                ordem=1,
                nivel_esperado={"COMP-FIC-A": 2, "COMP-FIC-B": 1},
            ),
            Degrau(
                id="DEG-FIC-2",
                nome=texto("Degrau fictício 2"),
                ordem=2,
                nivel_esperado={"COMP-FIC-A": 3, "COMP-FIC-B": 2},
            ),
        )
    return Matriz(
        id="MATRIZ_FICTICIA",
        versao="0.0.0-ficticia",
        fonte=FonteMatriz.CURADA,
        cargo=texto("Cargo fictício"),
        area=Area.TECNOLOGIA,
        referencias=(),
        degraus=degraus,
        competencias=competencias,
        requisitos_formais=(
            RequisitoFormal(
                id="REQ-FIC-1",
                tipo=TipoRequisito.FORMACAO,
                descricao=texto("Requisito fictício"),
                fonte_oficial=URL_FICTICIA,
            ),
        ),
        tipos_prova=(
            TipoProva(
                id="PROVA-FIC-1",
                nome=texto("Prova fictícia"),
                descricao=texto("Descrição fictícia"),
            ),
        ),
        curadoria=Curadoria(
            autor="Curadoria fictícia", data=date(2026, 1, 1), fontes=(URL_FICTICIA,)
        ),
    )
