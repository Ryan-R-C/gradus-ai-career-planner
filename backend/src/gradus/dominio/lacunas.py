"""Lacunas, prioridade, ordem e pontos fortes (RN-503 a RN-506).

Tudo aqui é decidido por código, a partir das avaliações aceitas, da matriz e do degrau-alvo;
nenhum valor vem do LLM. As mesmas entradas dão sempre o mesmo resultado, em qualquer ordem
das avaliações.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import Final

from gradus.dominio.modelos import (
    NIVEL_MIN,
    AvaliacaoCompetencia,
    Degrau,
    Importancia,
    Lacuna,
    Matriz,
    Prioridade,
    TipoLacuna,
    prioridade_da_importancia,
)

_POSICAO_DA_PRIORIDADE: Final = {Prioridade.ALTA: 0, Prioridade.MEDIA: 1, Prioridade.BAIXA: 2}
_IMPORTANCIAS_DE_PONTO_FORTE: Final = frozenset({Importancia.ESSENCIAL, Importancia.IMPORTANTE})


def _exigir_texto(campo: str, valor: object) -> None:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{campo} precisa ser um texto não vazio: {valor!r}")


@dataclass(frozen=True, kw_only=True)
class MapaLacunas:
    """Lacunas de um objetivo, com a matriz, a versão e o degrau usados no cálculo.

    As lacunas ficam na ordem de pergunta, com `ordem` de 1 a n, sem buraco, e uma por
    competência. Guardar matriz e versão permite mostrar o mapa depois que a matriz mudar.
    """

    matriz_id: str
    matriz_versao: str
    degrau_id: str
    lacunas: tuple[Lacuna, ...]

    def __post_init__(self) -> None:
        _exigir_texto("matriz_id", self.matriz_id)
        _exigir_texto("matriz_versao", self.matriz_versao)
        _exigir_texto("degrau_id", self.degrau_id)
        if isinstance(self.lacunas, str) or not isinstance(self.lacunas, Iterable):
            raise ValueError("lacunas precisa ser uma coleção de Lacuna")
        lacunas = tuple(self.lacunas)
        for lacuna in lacunas:
            if not isinstance(lacuna, Lacuna):
                raise ValueError(f"lacunas só aceita Lacuna: {type(lacuna).__name__}")
        _exigir_competencias_unicas(lacuna.competencia_id for lacuna in lacunas)
        ordens = [lacuna.ordem for lacuna in lacunas]
        if ordens != list(range(1, len(lacunas) + 1)):
            raise ValueError(f"ordem das lacunas precisa ir de 1 a {len(lacunas)}: {ordens}")
        object.__setattr__(self, "lacunas", lacunas)


def _exigir_competencias_unicas(ids: Iterable[str]) -> None:
    vistos: set[str] = set()
    for competencia_id in ids:
        if competencia_id in vistos:
            raise ValueError(f"competência repetida: {competencia_id!r}")
        vistos.add(competencia_id)


def _exigir_matriz(matriz: object) -> Matriz:
    if not isinstance(matriz, Matriz):
        raise ValueError(f"matriz precisa ser uma Matriz: {type(matriz).__name__}")
    return matriz


def _degrau(matriz: Matriz, degrau_id: str) -> Degrau:
    degrau = matriz.degrau(degrau_id)
    if degrau is None:
        raise ValueError(f"degrau {degrau_id!r} não existe na matriz {matriz.id}")
    for competencia in matriz.competencias:
        if competencia.id not in degrau.nivel_esperado:
            raise ValueError(
                f"degrau {degrau.id} não tem nível esperado de {competencia.id}; "
                "a matriz não passou pela validação"
            )
    return degrau


def _niveis_atuais(matriz: Matriz, avaliacoes: Iterable[AvaliacaoCompetencia]) -> dict[str, int]:
    """Nível atual por competência; quem não tem avaliação fica no nível 0 (RN-301)."""
    if isinstance(avaliacoes, str) or not isinstance(avaliacoes, Iterable):
        raise ValueError("avaliacoes precisa ser uma coleção de AvaliacaoCompetencia")
    atuais: dict[str, int] = {}
    for avaliacao in avaliacoes:
        if not isinstance(avaliacao, AvaliacaoCompetencia):
            raise ValueError(
                f"avaliacoes só aceita AvaliacaoCompetencia: {type(avaliacao).__name__}"
            )
        if matriz.competencia(avaliacao.competencia_id) is None:
            raise ValueError(
                f"avaliação de {avaliacao.competencia_id!r}, que não é competência da matriz"
            )
        if avaliacao.competencia_id in atuais:
            raise ValueError(f"avaliação repetida de {avaliacao.competencia_id!r}")
        atuais[avaliacao.competencia_id] = avaliacao.nivel_atual
    return {c.id: atuais.get(c.id, NIVEL_MIN) for c in matriz.competencias}


def _chave_de_ordem(lacuna: Lacuna, posicao: dict[str, int]) -> tuple[int, int, int]:
    """RN-505: prioridade (ALTA primeiro), maior distância, posição da competência na matriz."""
    return (
        _POSICAO_DA_PRIORIDADE[lacuna.prioridade],
        -lacuna.distancia,
        posicao[lacuna.competencia_id],
    )


def ordenar_lacunas(lacunas: Iterable[Lacuna], matriz: Matriz) -> tuple[Lacuna, ...]:
    """RN-505: devolve as lacunas na ordem de pergunta, com `ordem` renumerada de 1 a n.

    Tipo, aprofundamentos e níveis de cada lacuna não mudam.
    """
    matriz = _exigir_matriz(matriz)
    posicao = {competencia.id: i for i, competencia in enumerate(matriz.competencias)}
    if isinstance(lacunas, str) or not isinstance(lacunas, Iterable):
        raise ValueError("lacunas precisa ser uma coleção de Lacuna")
    lacunas = tuple(lacunas)
    for lacuna in lacunas:
        if not isinstance(lacuna, Lacuna):
            raise ValueError(f"lacunas só aceita Lacuna: {type(lacuna).__name__}")
        if lacuna.competencia_id not in posicao:
            raise ValueError(
                f"lacuna de {lacuna.competencia_id!r}, que não é competência da matriz"
            )
    _exigir_competencias_unicas(lacuna.competencia_id for lacuna in lacunas)
    ordenadas = sorted(lacunas, key=lambda lacuna: _chave_de_ordem(lacuna, posicao))
    return tuple(replace(lacuna, ordem=i) for i, lacuna in enumerate(ordenadas, start=1))


def calcular_lacunas(
    matriz: Matriz, degrau_id: str, avaliacoes: Iterable[AvaliacaoCompetencia]
) -> MapaLacunas:
    """RN-503, RN-504 e RN-505: lacunas do degrau-alvo, já com prioridade e ordem.

    É lacuna toda competência com nível esperado maior que o atual (RN-503); `distancia` é a
    diferença. A prioridade vem da importância (RN-504), e a ordem segue a RN-505. Toda
    lacuna nova começa NAO_CLASSIFICADA e sem aprofundamento.
    """
    matriz = _exigir_matriz(matriz)
    degrau = _degrau(matriz, degrau_id)
    atuais = _niveis_atuais(matriz, avaliacoes)
    lacunas: list[Lacuna] = []
    for competencia in matriz.competencias:
        atual = atuais[competencia.id]
        esperado = degrau.nivel_esperado[competencia.id]
        if esperado > atual:
            lacunas.append(
                Lacuna(
                    competencia_id=competencia.id,
                    nivel_atual=atual,
                    nivel_esperado=esperado,
                    distancia=esperado - atual,
                    importancia=competencia.importancia,
                    prioridade=prioridade_da_importancia(competencia.importancia),
                    ordem=len(lacunas) + 1,
                    tipo=TipoLacuna.NAO_CLASSIFICADA,
                    aprofundamentos=0,
                )
            )
    return MapaLacunas(
        matriz_id=matriz.id,
        matriz_versao=matriz.versao,
        degrau_id=degrau.id,
        lacunas=ordenar_lacunas(lacunas, matriz),
    )


def _exigir_mapa_da_matriz(mapa: object, matriz: Matriz) -> MapaLacunas:
    if not isinstance(mapa, MapaLacunas):
        raise ValueError(f"mapa precisa ser um MapaLacunas: {type(mapa).__name__}")
    if (mapa.matriz_id, mapa.matriz_versao) != (matriz.id, matriz.versao):
        raise ValueError(
            f"mapa calculado com {mapa.matriz_id} {mapa.matriz_versao}, "
            f"mas a matriz recebida é {matriz.id} {matriz.versao}"
        )
    return mapa


def pontos_fortes(
    matriz: Matriz, mapa: MapaLacunas, avaliacoes: Iterable[AvaliacaoCompetencia]
) -> frozenset[str]:
    """RN-506: competências ESSENCIAL ou IMPORTANTE com nível atual igual ou acima do esperado.

    O degrau é o do mapa, e o mapa precisa ser da mesma matriz e versão. Competência que está
    no mapa de lacunas não é ponto forte: pela resposta da Q-01-5 (issue #2), a lacuna que
    vira INFORMACAO continua lacuna, com o nível aceito, e não conta como ponto forte.
    Devolve o conjunto de IDs; a ordem de exibição é decidida na montagem do plano.
    """
    matriz = _exigir_matriz(matriz)
    mapa = _exigir_mapa_da_matriz(mapa, matriz)
    degrau = _degrau(matriz, mapa.degrau_id)
    atuais = _niveis_atuais(matriz, avaliacoes)
    no_mapa = {lacuna.competencia_id for lacuna in mapa.lacunas}
    return frozenset(
        competencia.id
        for competencia in matriz.competencias
        if competencia.importancia in _IMPORTANCIAS_DE_PONTO_FORTE
        and competencia.id not in no_mapa
        and atuais[competencia.id] >= degrau.nivel_esperado[competencia.id]
    )
