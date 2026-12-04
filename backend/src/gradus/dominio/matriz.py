"""Regras de conteúdo da matriz (RN-403 e RN-404), conferidas depois do schema.

A entidade `Matriz` (seção 4) já recusa ao ser construída o que é forma: IDs repetidos,
textos sem pt ou en, URLs inválidas, versão vazia, degrau com competência desconhecida. Aqui
fica o que é conteúdo e precisa ser listado de uma vez, para quem cura a matriz corrigir tudo
numa passada: indicadores nos quatro níveis, degraus completos, curadoria, referências e
códigos ESCO e CBO existentes nas cópias locais.

Regras próprias do rascunho (referência ESCO por competência, rótulo de rascunho e lista de
requisitos formais vazia) ficam para a etapa 11; até lá, um rascunho passa só pelas regras
comuns.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from gradus.dominio.modelos import NIVEL_MAX, FonteMatriz, Matriz, SistemaReferencia

ReferenciaExiste = Callable[[SistemaReferencia, str], bool]
"""Diz se a ocupação ESCO (URI) ou CBO (6 dígitos) existe na cópia local; é o que
`Matriz.referencias` cita (ADR 0003). Vem de quem chama (porta `Referencias`), para o domínio
não ler arquivo."""

HabilidadeEscoExiste = Callable[[str], bool]
"""Diz se a habilidade ESCO (URI) existe na cópia local; é o que `referencia_esco` de uma
competência cita (ADR 0003). Ocupação no lugar de habilidade, ou o contrário, não é aceita."""

SISTEMAS_COM_COPIA_LOCAL: Final = (SistemaReferencia.ESCO, SistemaReferencia.CBO)
"""RN-404: só ESCO e CBO têm cópia local; QBQ e escada publicada não são conferidas."""

_NIVEIS_COM_INDICADOR: Final = range(1, NIVEL_MAX + 1)


class CodigoErroMatriz(StrEnum):
    """O que está errado no conteúdo da matriz. O texto para quem cura fica fora do domínio."""

    INDICADOR_AUSENTE = "INDICADOR_AUSENTE"
    NIVEL_ESPERADO_AUSENTE = "NIVEL_ESPERADO_AUSENTE"
    CODIGO_INEXISTENTE = "CODIGO_INEXISTENTE"
    NUMERO_DE_COMPETENCIAS = "NUMERO_DE_COMPETENCIAS"
    DEGRAU_AUSENTE = "DEGRAU_AUSENTE"
    CURADORIA_AUSENTE = "CURADORIA_AUSENTE"
    CURADORIA_SEM_FONTES = "CURADORIA_SEM_FONTES"
    REFERENCIA_ESCO_AUSENTE = "REFERENCIA_ESCO_AUSENTE"
    REFERENCIA_CBO_AUSENTE = "REFERENCIA_CBO_AUSENTE"
    TIPO_PROVA_AUSENTE = "TIPO_PROVA_AUSENTE"


@dataclass(frozen=True, kw_only=True)
class ErroMatriz:
    """Um erro de conteúdo: o código e o caminho do campo, sem texto livre.

    O caminho usa nomes de campo da seção 4 e IDs da própria matriz, por exemplo
    `("competencias", "COMP-X", "indicadores", "3")`.
    """

    codigo: CodigoErroMatriz
    caminho: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "codigo", CodigoErroMatriz(self.codigo))
        if isinstance(self.caminho, str) or not isinstance(self.caminho, Iterable):
            raise ValueError("caminho precisa ser uma sequência de partes")
        caminho = tuple(self.caminho)
        if not caminho or not all(isinstance(parte, str) and parte for parte in caminho):
            raise ValueError("caminho precisa ter ao menos uma parte, todas texto não vazio")
        object.__setattr__(self, "caminho", caminho)


def _exigir_limites(min_competencias: object, max_competencias: object) -> None:
    for nome, valor in (
        ("min_competencias", min_competencias),
        ("max_competencias", max_competencias),
    ):
        if isinstance(valor, bool) or not isinstance(valor, int) or valor < 1:
            raise ValueError(f"{nome} precisa ser um inteiro maior ou igual a 1: {valor!r}")
    if min_competencias > max_competencias:  # type: ignore[operator]
        raise ValueError(
            f"min_competencias ({min_competencias}) maior que max_competencias ({max_competencias})"
        )


def _regras_comuns(
    matriz: Matriz,
    referencia_existe: ReferenciaExiste,
    habilidade_esco_existe: HabilidadeEscoExiste,
) -> list[ErroMatriz]:
    erros: list[ErroMatriz] = []
    for competencia in matriz.competencias:
        caminho = ("competencias", competencia.id)
        for nivel in _NIVEIS_COM_INDICADOR:
            if not competencia.indicadores.get(nivel):
                erros.append(
                    ErroMatriz(
                        codigo=CodigoErroMatriz.INDICADOR_AUSENTE,
                        caminho=(*caminho, "indicadores", str(nivel)),
                    )
                )
        if competencia.referencia_esco is not None and not habilidade_esco_existe(
            competencia.referencia_esco
        ):
            erros.append(
                ErroMatriz(
                    codigo=CodigoErroMatriz.CODIGO_INEXISTENTE,
                    caminho=(*caminho, "referencia_esco"),
                )
            )
    for degrau in matriz.degraus:
        for competencia in matriz.competencias:
            if competencia.id not in degrau.nivel_esperado:
                erros.append(
                    ErroMatriz(
                        codigo=CodigoErroMatriz.NIVEL_ESPERADO_AUSENTE,
                        caminho=("degraus", degrau.id, "nivel_esperado", competencia.id),
                    )
                )
    for posicao, referencia in enumerate(matriz.referencias):
        if referencia.sistema in SISTEMAS_COM_COPIA_LOCAL and not referencia_existe(
            referencia.sistema, referencia.codigo_ou_url
        ):
            erros.append(
                ErroMatriz(
                    codigo=CodigoErroMatriz.CODIGO_INEXISTENTE,
                    caminho=("referencias", str(posicao)),
                )
            )
    return erros


def _regras_da_curada(
    matriz: Matriz, *, min_competencias: int, max_competencias: int
) -> list[ErroMatriz]:
    erros: list[ErroMatriz] = []

    def erro(codigo: CodigoErroMatriz, *caminho: str) -> None:
        erros.append(ErroMatriz(codigo=codigo, caminho=caminho))

    if not min_competencias <= len(matriz.competencias) <= max_competencias:
        erro(CodigoErroMatriz.NUMERO_DE_COMPETENCIAS, "competencias")
    if not matriz.degraus:
        erro(CodigoErroMatriz.DEGRAU_AUSENTE, "degraus")
    if matriz.curadoria is None:
        erro(CodigoErroMatriz.CURADORIA_AUSENTE, "curadoria")
    elif not matriz.curadoria.fontes:
        erro(CodigoErroMatriz.CURADORIA_SEM_FONTES, "curadoria", "fontes")
    sistemas = {referencia.sistema for referencia in matriz.referencias}
    if SistemaReferencia.ESCO not in sistemas:
        erro(CodigoErroMatriz.REFERENCIA_ESCO_AUSENTE, "referencias")
    if SistemaReferencia.CBO not in sistemas:
        erro(CodigoErroMatriz.REFERENCIA_CBO_AUSENTE, "referencias")
    if not matriz.tipos_prova:
        erro(CodigoErroMatriz.TIPO_PROVA_AUSENTE, "tipos_prova")
    return erros


def validar_matriz(
    matriz: Matriz,
    *,
    min_competencias: int,
    max_competencias: int,
    referencia_existe: ReferenciaExiste,
    habilidade_esco_existe: HabilidadeEscoExiste,
) -> tuple[ErroMatriz, ...]:
    """RN-403 e RN-404: todos os erros de conteúdo da matriz, de uma vez e em ordem fixa.

    Comuns a curada e rascunho: indicador em cada nível de 1 a 4, nível esperado de toda
    competência em todo degrau e códigos ESCO e CBO existentes na cópia local: as referências
    da matriz como ocupação e a `referencia_esco` de cada competência como habilidade ESCO.

    Só da curada: de `min_competencias` a `max_competencias` competências, ao menos um degrau
    (Q-02-6, #3), bloco de curadoria com fontes, ao menos uma referência ESCO e uma CBO e ao
    menos um tipo de prova. A lista de requisitos formais pode ser vazia.

    Ordem: competências na ordem da matriz, depois degraus, depois referências, depois as
    regras da curada. Lista vazia é matriz válida.
    """
    if not isinstance(matriz, Matriz):
        raise ValueError(f"matriz precisa ser uma Matriz: {type(matriz).__name__}")
    _exigir_limites(min_competencias, max_competencias)
    if not callable(referencia_existe):
        raise ValueError("referencia_existe precisa ser uma função (sistema, código) -> bool")
    if not callable(habilidade_esco_existe):
        raise ValueError("habilidade_esco_existe precisa ser uma função (uri) -> bool")
    erros = _regras_comuns(matriz, referencia_existe, habilidade_esco_existe)
    if matriz.fonte is FonteMatriz.CURADA:
        erros += _regras_da_curada(
            matriz, min_competencias=min_competencias, max_competencias=max_competencias
        )
    return tuple(erros)
