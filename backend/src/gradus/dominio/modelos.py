"""Escalas, enums e entidades do domínio (docs/regras-de-negocio.md, seções 2 e 4).

Nomes e valores dos enums são exatamente os da especificação (CLAUDE.md, "Convenções"): o
valor de cada membro é o próprio nome, para o que sai em JSON, banco e schema de LLM ser o
mesmo texto da regra. Só biblioteca padrão.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final, assert_never

# ---------------------------------------------------------------- escala de nível (seção 2.1)

NIVEL_MIN: Final = 0
"""Seção 2.1: nível 0, "Sem evidência" (nenhuma evidência válida)."""

NIVEL_MAX: Final = 4
"""Seção 2.1: nível 4, "Define a direção"."""


# ---------------------------------------------------------------- enums da especificação


class Area(StrEnum):
    """Seção 4 (`CargoAtual.area`, `Matriz.area`)."""

    TECNOLOGIA = "TECNOLOGIA"
    ENFERMAGEM = "ENFERMAGEM"
    OUTRA = "OUTRA"


class Importancia(StrEnum):
    """Seção 4 (`Competencia.importancia`); define a prioridade pela RN-504."""

    ESSENCIAL = "ESSENCIAL"
    IMPORTANTE = "IMPORTANTE"
    DESEJAVEL = "DESEJAVEL"


class Prioridade(StrEnum):
    """Seção 2.3 e RN-504."""

    ALTA = "ALTA"
    MEDIA = "MEDIA"
    BAIXA = "BAIXA"


class TipoLacuna(StrEnum):
    """Seção 2.2 (tipos de lacuna) e seção 4 (`Lacuna.tipo`)."""

    INFORMACAO = "INFORMACAO"
    EVIDENCIA = "EVIDENCIA"
    COMPETENCIA = "COMPETENCIA"
    PENDENTE = "PENDENTE"
    NAO_CLASSIFICADA = "NAO_CLASSIFICADA"


class OrigemEvidencia(StrEnum):
    """Seção 2.4 e seção 4 (`Evidencia.origem`).

    Prova pública não é valor de `Evidencia.origem` (seção 4): só reforça e não sustenta
    nível (seção 2.4).
    """

    CURRICULO = "CURRICULO"
    CONVERSA = "CONVERSA"


class ContextoExemplo(StrEnum):
    """Seção 4 (`ExemploConcreto.contexto`); quais sustentam nível está na RN-305."""

    TRABALHO = "TRABALHO"
    ESTAGIO = "ESTAGIO"
    VOLUNTARIADO = "VOLUNTARIADO"
    PROJETO_PROPRIO = "PROJETO_PROPRIO"
    CURSO = "CURSO"
    OUTRO = "OUTRO"


class DeclaraSaber(StrEnum):
    """Seção 4 (`RespostaEstruturada.declara_saber`)."""

    SIM = "SIM"
    NAO = "NAO"
    INDEFINIDO = "INDEFINIDO"


class Autopercepcao(StrEnum):
    """Seção 4 (`Perfil.autopercepcao`). Não existe valor de "superestimação"."""

    ALINHADA = "ALINHADA"
    SUBESTIMACAO = "SUBESTIMACAO"
    SEM_EVIDENCIA_DO_NIVEL_DECLARADO = "SEM_EVIDENCIA_DO_NIVEL_DECLARADO"


class TipoTransicao(StrEnum):
    """Seção 4 (`Objetivo.tipo_transicao`); só muda textos e métricas, nunca um cálculo."""

    SUBIR_NIVEL = "SUBIR_NIVEL"
    MUDANCA_FUNCAO = "MUDANCA_FUNCAO"
    MUDANCA_AREA = "MUDANCA_AREA"


class EtapaSessao(StrEnum):
    """Seção 4 (`Sessao.etapa`): estados da máquina de estados da sessão."""

    CURRICULO = "CURRICULO"
    OBJETIVO = "OBJETIVO"
    LACUNAS = "LACUNAS"
    PLANO = "PLANO"
    CHECKIN = "CHECKIN"
    CONCLUIDA = "CONCLUIDA"


class FonteMatriz(StrEnum):
    """Glossário e seção 4 (`Matriz.fonte`)."""

    CURADA = "CURADA"
    RASCUNHO = "RASCUNHO"


class SistemaReferencia(StrEnum):
    """Seção 4 (`Matriz.referencias`)."""

    ESCO = "ESCO"
    CBO = "CBO"
    QBQ = "QBQ"
    ESCADA_PUBLICADA = "ESCADA_PUBLICADA"


class TipoRequisito(StrEnum):
    """Seção 4 (`RequisitoFormal.tipo`)."""

    FORMACAO = "FORMACAO"
    REGISTRO_PROFISSIONAL = "REGISTRO_PROFISSIONAL"
    CERTIFICACAO_OBRIGATORIA = "CERTIFICACAO_OBRIGATORIA"


class TipoItemPlano(StrEnum):
    """Seção 4 (`ItemPlano.tipo`): ajuste no currículo, prova a construir e estudo."""

    AJUSTE_CURRICULO = "AJUSTE_CURRICULO"
    PROVA = "PROVA"
    ESTUDO = "ESTUDO"


# ---------------------------------------------------------------- regras sobre os enums


def prioridade_da_importancia(importancia: Importancia) -> Prioridade:
    """RN-504: prioridade pela importância da competência na matriz (tabela da seção 2.3)."""
    match importancia:
        case Importancia.ESSENCIAL:
            return Prioridade.ALTA
        case Importancia.IMPORTANTE:
            return Prioridade.MEDIA
        case Importancia.DESEJAVEL:
            return Prioridade.BAIXA
        case _:
            assert_never(importancia)


_NIVEL_POR_INDICADOR_GENERICO: Final[Mapping[str, int]] = MappingProxyType(
    {f"GEN_{nivel}": nivel for nivel in range(NIVEL_MIN + 1, NIVEL_MAX + 1)}
)


def nivel_do_indicador_generico(indicador_id: str) -> int | None:
    """RN-304 e seção 2.1: na etapa 1, o indicador `GEN_n` vale n, de 1 a 4.

    A comparação é exata, sem normalizar caixa, espaços ou dígitos: `gen_1`, `GEN_01`, `GEN_0`
    e `GEN_5` devolvem None, e quem chama trata como indicador inexistente (nível 0, RN-304).
    """
    return _NIVEL_POR_INDICADOR_GENERICO.get(indicador_id)


CONTEXTOS_QUE_SUSTENTAM_NIVEL: Final = frozenset(
    {
        ContextoExemplo.TRABALHO,
        ContextoExemplo.ESTAGIO,
        ContextoExemplo.VOLUNTARIADO,
        ContextoExemplo.PROJETO_PROPRIO,
    }
)
"""RN-305: contextos de exemplo que podem sustentar nível. CURSO e OUTRO não sustentam."""


def contexto_sustenta_nivel(contexto: ContextoExemplo) -> bool:
    """RN-305: só exemplos de TRABALHO, ESTAGIO, VOLUNTARIADO ou PROJETO_PROPRIO sustentam nível.

    É uma das condições da RN-305; as outras (trecho válido e exemplo completo) ficam em
    `evidencia.py`.
    """
    return contexto in CONTEXTOS_QUE_SUSTENTAM_NIVEL


# ---------------------------------------------------------------- conferências locais


def _e_inteiro(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


def _exigir_nivel(campo: str, valor: object) -> None:
    if not _e_inteiro(valor) or not NIVEL_MIN <= valor <= NIVEL_MAX:  # type: ignore[operator]
        raise ValueError(f"{campo} precisa ser um inteiro de {NIVEL_MIN} a {NIVEL_MAX}: {valor!r}")


def _exigir_texto(campo: str, valor: object) -> None:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f"{campo} precisa ser um texto não vazio: {valor!r}")


def _exigir_booleano(campo: str, valor: object) -> None:
    if not isinstance(valor, bool):
        raise ValueError(f"{campo} precisa ser verdadeiro ou falso: {valor!r}")


def _tupla_de_ids(campo: str, valores: Iterable[str]) -> tuple[str, ...]:
    if isinstance(valores, str):  # um texto viraria uma tupla de letras
        raise ValueError(f"{campo} precisa ser uma coleção de IDs, não um texto: {valores!r}")
    ids = tuple(valores)
    for valor in ids:
        _exigir_texto(campo, valor)
    if len(set(ids)) != len(ids):
        raise ValueError(f"{campo} tem IDs repetidos: {ids!r}")
    return ids


def _exigir_sustentacao(
    campo: str, nivel: int, evidencia_ids: tuple[str, ...], indicador_id: str | None
) -> None:
    """RN-301 e RN-304: nível 1 ou mais só com evidência e com o indicador que o justifica.

    A entidade confere só a presença. Se a evidência é válida (trecho na fonte, exemplo da
    conversa) e se o indicador existe na matriz, quem confere é a aceitação do nível, em
    `evidencia.py`, que é o único caminho que produz nível.
    """
    if nivel >= 1 and not evidencia_ids:
        raise ValueError(
            f"RN-301: {campo} {nivel} sem nenhuma evidência; sem evidência, o nível é 0"
        )
    if nivel >= 1 and indicador_id is None:
        raise ValueError(f"RN-304: {campo} {nivel} sem indicador; indicador inexistente dá nível 0")


# ---------------------------------------------------------------- entidades de evidência


@dataclass(frozen=True, kw_only=True)
class ExemploConcreto:
    """Seção 4. Se o exemplo sustenta nível, quem decide é a RN-305 (`evidencia.py`)."""

    situacao: str
    acao: str
    resultado: str
    contexto: ContextoExemplo

    def __post_init__(self) -> None:
        for campo in ("situacao", "acao", "resultado"):
            if not isinstance(getattr(self, campo), str):
                raise ValueError(f"{campo} precisa ser texto")
        object.__setattr__(self, "contexto", ContextoExemplo(self.contexto))


@dataclass(frozen=True, kw_only=True)
class Evidencia:
    """Seção 4. Trecho literal do texto anonimizado de uma fonte (currículo ou mensagem).

    A entidade confere a forma: posições formam um intervalo `[inicio, fim)` não vazio, e
    evidência de currículo não tem exemplo (RN-305). Se o trecho está mesmo na fonte, quem
    confere é a conferência do trecho, ao criar a evidência.
    """

    id: str
    origem: OrigemEvidencia
    trecho: str
    fonte_id: str
    inicio: int
    fim: int
    exemplo: ExemploConcreto | None = None

    def __post_init__(self) -> None:
        _exigir_texto("id", self.id)
        _exigir_texto("fonte_id", self.fonte_id)
        if not isinstance(self.trecho, str):
            raise ValueError("trecho precisa ser texto")
        if not (_e_inteiro(self.inicio) and _e_inteiro(self.fim) and 0 <= self.inicio < self.fim):
            raise ValueError(
                "inicio e fim precisam formar um intervalo não vazio: "
                f"{self.inicio!r}, {self.fim!r}"
            )
        object.__setattr__(self, "origem", OrigemEvidencia(self.origem))
        if self.exemplo is not None and not isinstance(self.exemplo, ExemploConcreto):
            raise ValueError("exemplo precisa ser um ExemploConcreto")
        if self.origem is OrigemEvidencia.CURRICULO and self.exemplo is not None:
            raise ValueError("RN-305: só evidência de conversa tem exemplo; a de currículo, não")


@dataclass(frozen=True, kw_only=True)
class CompetenciaObservada:
    """Seção 4. Competência da etapa 1, com rótulo livre e indicador `GEN_n`.

    `nivel` é o nível aceito pelo código (RN-304). Por isso ele nunca passa do nível do
    indicador genérico citado; a pessoa pode baixá-lo livremente na edição do perfil.
    """

    rotulo: str
    nivel: int
    evidencia_ids: tuple[str, ...]
    indicador_id: str | None
    editada_pela_pessoa: bool = False

    def __post_init__(self) -> None:
        _exigir_texto("rotulo", self.rotulo)
        _exigir_nivel("nivel", self.nivel)
        _exigir_booleano("editada_pela_pessoa", self.editada_pela_pessoa)
        object.__setattr__(
            self, "evidencia_ids", _tupla_de_ids("evidencia_ids", self.evidencia_ids)
        )
        _exigir_sustentacao("nivel", self.nivel, self.evidencia_ids, self.indicador_id)
        if self.indicador_id is not None:
            nivel_do_indicador = nivel_do_indicador_generico(self.indicador_id)
            if nivel_do_indicador is None:
                raise ValueError(
                    f"RN-304: na etapa 1 o indicador é GEN_1 a GEN_4: {self.indicador_id!r}"
                )
            if self.nivel > nivel_do_indicador:
                raise ValueError(
                    f"RN-304: nivel {self.nivel} acima do indicador {self.indicador_id}"
                )


@dataclass(frozen=True, kw_only=True)
class AvaliacaoCompetencia:
    """Seção 4. Nível atual de uma competência da matriz-alvo.

    O indicador é um ID da matriz; se ele existe e pertence à competência, quem confere é a
    aceitação do nível contra a matriz.
    """

    competencia_id: str
    nivel_atual: int
    evidencia_ids: tuple[str, ...]
    indicador_id: str | None
    com_prova_publica: bool = False
    editada_pela_pessoa: bool = False

    def __post_init__(self) -> None:
        _exigir_texto("competencia_id", self.competencia_id)
        _exigir_nivel("nivel_atual", self.nivel_atual)
        _exigir_booleano("com_prova_publica", self.com_prova_publica)
        _exigir_booleano("editada_pela_pessoa", self.editada_pela_pessoa)
        if self.indicador_id is not None:
            _exigir_texto("indicador_id", self.indicador_id)
        object.__setattr__(
            self, "evidencia_ids", _tupla_de_ids("evidencia_ids", self.evidencia_ids)
        )
        _exigir_sustentacao("nivel_atual", self.nivel_atual, self.evidencia_ids, self.indicador_id)


@dataclass(frozen=True, kw_only=True)
class RespostaEstruturada:
    """Seção 4. Saída do LLM para uma resposta da etapa 3, já no schema.

    A entidade aceita `tem_exemplo` e `exemplo` incoerentes entre si: o LLM só pode tirar um
    exemplo, nunca acrescentar, e quem decide se há exemplo válido é a classificação.
    """

    competencia_id: str
    trecho: str
    tem_exemplo: bool
    exemplo: ExemploConcreto | None
    nivel_proposto: int
    indicador_id: str | None
    declara_saber: DeclaraSaber

    def __post_init__(self) -> None:
        _exigir_texto("competencia_id", self.competencia_id)
        if not isinstance(self.trecho, str):
            raise ValueError("trecho precisa ser texto")
        _exigir_booleano("tem_exemplo", self.tem_exemplo)
        if self.exemplo is not None and not isinstance(self.exemplo, ExemploConcreto):
            raise ValueError("exemplo precisa ser um ExemploConcreto")
        _exigir_nivel("nivel_proposto", self.nivel_proposto)
        if self.indicador_id is not None:
            _exigir_texto("indicador_id", self.indicador_id)
        object.__setattr__(self, "declara_saber", DeclaraSaber(self.declara_saber))
