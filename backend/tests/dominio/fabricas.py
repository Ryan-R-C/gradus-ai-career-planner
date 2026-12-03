"""Construtores de dados de teste do domínio, todos sintéticos (RN-901).

Frases, sistemas e organizações são inventados e visivelmente fictícios ("Sistema Fictício
Alfa", "Empresa Exemplo Beta"). Nenhum nome de pessoa, documento ou contato. O exemplo
concreto padrão só resume a mensagem padrão, sem acrescentar fatos (RN-305).
"""

import dataclasses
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
    ReferenciaExterna,
    RequisitoFormal,
    SistemaReferencia,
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


# Códigos visivelmente fictícios, sem o formato de URI da ESCO nem os 6 dígitos da CBO:
# nenhum código real de ESCO ou CBO (regra de ouro 4).
ESCO_FICTICIA = "esco-ficticio:ocupacao-1"
CBO_FICTICIA = "cbo-ficticio:ocupacao-1"

OCUPACOES_DA_COPIA_LOCAL_FICTICIA = frozenset(
    {(SistemaReferencia.ESCO, ESCO_FICTICIA), (SistemaReferencia.CBO, CBO_FICTICIA)}
)
HABILIDADES_ESCO_DA_COPIA_LOCAL_FICTICIA = frozenset(
    f"esco-ficticio:habilidade-{letra}" for letra in "ABCDEFGHIJKLMNOP"
)
"""Fazem o papel das cópias locais de `dados/referencias/` nos testes do domínio."""


def referencia_existe_ficticia(sistema: SistemaReferencia, codigo: str) -> bool:
    """Ocupação ESCO ou CBO na cópia local fictícia (RN-404, ADR 0003)."""
    return (sistema, codigo) in OCUPACOES_DA_COPIA_LOCAL_FICTICIA


def habilidade_esco_existe_ficticia(uri: str) -> bool:
    """Habilidade ESCO na cópia local fictícia (RN-404, ADR 0003)."""
    return uri in HABILIDADES_ESCO_DA_COPIA_LOCAL_FICTICIA


_IMPORTANCIAS = (Importancia.ESSENCIAL, Importancia.IMPORTANTE, Importancia.DESEJAVEL)


def matriz_curada_completa(quantidade: int = 8) -> Matriz:
    """Matriz curada fictícia que passa em todas as regras de conteúdo (RN-403, RN-404).

    `quantidade` competências `COMP-FIC-A`, `COMP-FIC-B`..., cada uma com um indicador em cada
    nível de 1 a 4 e referência ESCO fictícia; dois degraus com o nível esperado de todas;
    referências ESCO e CBO fictícias, um tipo de prova e o bloco de curadoria.
    """
    letras = "ABCDEFGHIJKLMNOP"[:quantidade]
    competencias = tuple(
        dataclasses.replace(
            competencia(letra, importancia=_IMPORTANCIAS[i % 3]),
            referencia_esco=f"esco-ficticio:habilidade-{letra}",
        )
        for i, letra in enumerate(letras)
    )
    degraus = tuple(
        Degrau(
            id=f"DEG-FIC-{ordem}",
            nome=texto(f"Degrau fictício {ordem}"),
            ordem=ordem,
            nivel_esperado={c.id: min(ordem + i % 2, 4) for i, c in enumerate(competencias)},
        )
        for ordem in (1, 2)
    )
    return dataclasses.replace(
        matriz_ficticia(competencias=competencias, degraus=degraus),
        referencias=(
            ReferenciaExterna(sistema=SistemaReferencia.ESCO, codigo_ou_url=ESCO_FICTICIA),
            ReferenciaExterna(sistema=SistemaReferencia.CBO, codigo_ou_url=CBO_FICTICIA),
        ),
    )
