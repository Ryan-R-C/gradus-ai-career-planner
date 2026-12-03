"""Escalas, enums e entidades do domínio (docs/regras-de-negocio.md, seções 2 e 4).

Nomes e valores dos enums são exatamente os da especificação (CLAUDE.md, "Convenções"): o
valor de cada membro é o próprio nome, para o que sai em JSON, banco e schema de LLM ser o
mesmo texto da regra. Só biblioteca padrão.
"""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, fields
from datetime import date, datetime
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


# ---------------------------------------------------------------- matriz, objetivo e lacuna

NIVEL_MIN_ESPERADO: Final = 1
"""Seção 4 (`Degrau.nivel_esperado`: 1..4): todo nível esperado é de 1 a 4."""


def _exigir_inteiro_minimo(campo: str, valor: object, minimo: int) -> None:
    if not _e_inteiro(valor) or valor < minimo:  # type: ignore[operator]
        raise ValueError(f"{campo} precisa ser um inteiro maior ou igual a {minimo}: {valor!r}")


def _exigir_nivel_esperado(campo: str, valor: object) -> None:
    if not _e_inteiro(valor) or not NIVEL_MIN_ESPERADO <= valor <= NIVEL_MAX:  # type: ignore[operator]
        raise ValueError(
            f"{campo} precisa ser um inteiro de {NIVEL_MIN_ESPERADO} a {NIVEL_MAX}: {valor!r}"
        )


def _exigir_texto_opcional(campo: str, valor: object) -> None:
    if valor is not None:
        _exigir_texto(campo, valor)


def _exigir_url(campo: str, valor: object) -> None:
    """URL absoluta http(s), sem espaços. Se a página existe é conferido fora do domínio."""
    if (
        not isinstance(valor, str)
        or not valor.startswith(("http://", "https://"))
        or len(valor.split("://", 1)[1]) == 0
        or any(caractere.isspace() for caractere in valor)
    ):
        raise ValueError(f"{campo} precisa ser uma URL http(s) sem espaços: {valor!r}")


def _tupla_de(campo: str, valores: Iterable[object], tipo: type) -> tuple[object, ...]:
    if isinstance(valores, (str, Mapping)):
        raise ValueError(f"{campo} precisa ser uma coleção de {tipo.__name__}: {valores!r}")
    try:
        itens = tuple(valores)
    except TypeError:
        raise ValueError(
            f"{campo} precisa ser uma coleção de {tipo.__name__}: {valores!r}"
        ) from None
    for item in itens:
        if not isinstance(item, tipo):
            raise ValueError(f"{campo} só aceita {tipo.__name__}: {item!r}")
    return itens


def _reconstruir[T](cls: Callable[..., T], campos: Mapping[str, object]) -> T:
    """Recria a entidade pelo construtor, que refaz as conferências (cópia e pickle)."""
    return cls(**campos)


def _ids_unicos(campo: str, ids: Iterable[str]) -> None:
    vistos: set[str] = set()
    for id_ in ids:
        if id_ in vistos:
            raise ValueError(f"{campo} repete o ID {id_!r}")
        vistos.add(id_)


@dataclass(frozen=True, kw_only=True)
class TextoBilingue:
    """Seção 4 (`{pt, en}`): o mesmo texto em português e inglês (RN-105)."""

    pt: str
    en: str

    def __post_init__(self) -> None:
        _exigir_texto("texto pt", self.pt)
        _exigir_texto("texto en", self.en)


@dataclass(frozen=True, kw_only=True)
class Indicador:
    """Seção 4. Comportamento observável associado a um nível de uma competência."""

    id: str
    texto: TextoBilingue

    def __post_init__(self) -> None:
        _exigir_texto("id", self.id)
        if not isinstance(self.texto, TextoBilingue):
            raise ValueError("texto do indicador precisa ser um TextoBilingue")


@dataclass(frozen=True, kw_only=True)
class Competencia:
    """Seção 4. Competência de uma matriz, com indicadores por nível (1 a 4).

    `indicadores` fica imutável e ordenado por nível. A entidade confere só a forma: níveis de
    1 a 4, IDs de indicador sem repetição e nenhum ID `GEN_1` a `GEN_4`, que a seção 2.1 reserva
    às descrições genéricas (sem isso, um `GEN_n` citado contra a matriz teria dois níveis).
    Exigir um indicador em cada nível é regra de conteúdo (RN-403), comum a curada e rascunho,
    conferida por `validar_matriz` em `dominio/matriz.py`.

    Cópia e pickle funcionam (`__reduce__`); `dataclasses.asdict` não, por causa do
    `MappingProxyType`: adaptadores convertem campo a campo.
    """

    id: str
    nome: TextoBilingue
    descricao: TextoBilingue
    importancia: Importancia
    indicadores: Mapping[int, tuple[Indicador, ...]] = field(hash=False)
    referencia_esco: str | None = None
    adicionada_pela_pessoa: bool = False

    def __post_init__(self) -> None:
        _exigir_texto("id", self.id)
        for campo in ("nome", "descricao"):
            if not isinstance(getattr(self, campo), TextoBilingue):
                raise ValueError(f"{campo} da competência precisa ser um TextoBilingue")
        object.__setattr__(self, "importancia", Importancia(self.importancia))
        _exigir_texto_opcional("referencia_esco", self.referencia_esco)
        _exigir_booleano("adicionada_pela_pessoa", self.adicionada_pela_pessoa)
        if not isinstance(self.indicadores, Mapping):
            raise ValueError("indicadores precisa ser um mapa {nível: indicadores}")
        por_nivel: dict[int, tuple[Indicador, ...]] = {}
        for nivel, indicadores in self.indicadores.items():
            if not _e_inteiro(nivel) or not NIVEL_MIN_ESPERADO <= nivel <= NIVEL_MAX:
                msg = f"indicadores só existem nos níveis {NIVEL_MIN_ESPERADO} a {NIVEL_MAX}"
                raise ValueError(f"{msg}: {nivel!r}")
            por_nivel[nivel] = _tupla_de("indicadores", indicadores, Indicador)  # type: ignore[assignment]
        ids = [indicador.id for nivel in sorted(por_nivel) for indicador in por_nivel[nivel]]
        _ids_unicos(f"indicadores da competência {self.id}", ids)
        for id_ in ids:
            if nivel_do_indicador_generico(id_) is not None:
                raise ValueError(f"seção 2.1: {id_!r} é reservado às descrições genéricas")
        ordenado = {nivel: por_nivel[nivel] for nivel in sorted(por_nivel)}
        object.__setattr__(self, "indicadores", MappingProxyType(ordenado))

    def __reduce__(self) -> tuple[object, ...]:
        campos = {f.name: getattr(self, f.name) for f in fields(self)}
        campos["indicadores"] = dict(self.indicadores)
        return (_reconstruir, (type(self), campos))


@dataclass(frozen=True, kw_only=True)
class Degrau:
    """Seção 4. Posição dentro de um cargo, com o nível esperado de cada competência (1 a 4).

    `ordem` de 1 em diante, sem repetição na matriz: decisão técnica, sem RN (a seção 4 só diz
    `int`); a ordem posiciona o degrau no cargo, e repetida deixaria essa posição ambígua.
    O mapa `nivel_esperado` é copiado e fica imutável. Cópia e pickle como em `Competencia`.
    """

    id: str
    nome: TextoBilingue
    ordem: int
    nivel_esperado: Mapping[str, int] = field(hash=False)

    def __post_init__(self) -> None:
        _exigir_texto("id", self.id)
        if not isinstance(self.nome, TextoBilingue):
            raise ValueError("nome do degrau precisa ser um TextoBilingue")
        _exigir_inteiro_minimo("ordem", self.ordem, 1)
        if not isinstance(self.nivel_esperado, Mapping):
            raise ValueError("nivel_esperado precisa ser um mapa {competencia_id: nível}")
        for competencia_id, nivel in self.nivel_esperado.items():
            _exigir_texto("competencia_id de nivel_esperado", competencia_id)
            _exigir_nivel_esperado(f"nivel_esperado de {competencia_id}", nivel)
        object.__setattr__(
            self, "nivel_esperado", MappingProxyType(dict(sorted(self.nivel_esperado.items())))
        )

    def __reduce__(self) -> tuple[object, ...]:
        campos = {f.name: getattr(self, f.name) for f in fields(self)}
        campos["nivel_esperado"] = dict(self.nivel_esperado)
        return (_reconstruir, (type(self), campos))


@dataclass(frozen=True, kw_only=True)
class RequisitoFormal:
    """Seção 4. Exigência que não é competência; vem só de matriz curada, com fonte oficial."""

    id: str
    tipo: TipoRequisito
    descricao: TextoBilingue
    fonte_oficial: str

    def __post_init__(self) -> None:
        _exigir_texto("id", self.id)
        object.__setattr__(self, "tipo", TipoRequisito(self.tipo))
        if not isinstance(self.descricao, TextoBilingue):
            raise ValueError("descricao do requisito precisa ser um TextoBilingue")
        _exigir_url("fonte_oficial", self.fonte_oficial)


@dataclass(frozen=True, kw_only=True)
class TipoProva:
    """Seção 4. Tipo de prova aceito na área (usado pela RN-605 na etapa 7)."""

    id: str
    nome: TextoBilingue
    descricao: TextoBilingue

    def __post_init__(self) -> None:
        _exigir_texto("id", self.id)
        for campo in ("nome", "descricao"):
            if not isinstance(getattr(self, campo), TextoBilingue):
                raise ValueError(f"{campo} do tipo de prova precisa ser um TextoBilingue")


@dataclass(frozen=True, kw_only=True)
class ReferenciaExterna:
    """Seção 4 (`Matriz.referencias`): sistema e código ou URL. O código é conferido nas
    cópias locais pela validação da matriz (etapa 2), nunca escrito de memória."""

    sistema: SistemaReferencia
    codigo_ou_url: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "sistema", SistemaReferencia(self.sistema))
        _exigir_texto("codigo_ou_url", self.codigo_ou_url)


@dataclass(frozen=True, kw_only=True)
class Curadoria:
    """Seção 4 (`Matriz.curadoria`): autor, data e fontes da revisão humana."""

    autor: str
    data: date
    fontes: tuple[str, ...]

    def __post_init__(self) -> None:
        _exigir_texto("autor", self.autor)
        if not isinstance(self.data, date) or isinstance(self.data, datetime):
            raise ValueError(f"data da curadoria precisa ser uma data: {self.data!r}")
        fontes = _tupla_de("fontes", self.fontes, str)
        for fonte in fontes:
            _exigir_url("fonte da curadoria", fonte)
        object.__setattr__(self, "fontes", fontes)


@dataclass(frozen=True, kw_only=True)
class Matriz:
    """Seção 4. Competências de um cargo, com degraus, requisitos formais e tipos de prova.

    Invariantes locais: IDs únicos de competência, de indicador (em toda a matriz, para a
    RN-304 achar a competência de um indicador sem ambiguidade), de degrau, de requisito e de
    tipo de prova; ordem de degrau sem repetição; e `nivel_esperado` de cada degrau só com
    competências da matriz. Que todo degrau tenha todas as competências é regra de conteúdo,
    como as demais: ficam em `dominio/matriz.py` (`validar_matriz`), e as próprias do
    rascunho, na etapa 11.
    """

    id: str
    versao: str
    fonte: FonteMatriz
    cargo: TextoBilingue
    area: Area
    referencias: tuple[ReferenciaExterna, ...]
    degraus: tuple[Degrau, ...]
    competencias: tuple[Competencia, ...]
    requisitos_formais: tuple[RequisitoFormal, ...]
    tipos_prova: tuple[TipoProva, ...]
    curadoria: Curadoria | None

    def __post_init__(self) -> None:
        _exigir_texto("id", self.id)
        _exigir_texto("versao", self.versao)
        object.__setattr__(self, "fonte", FonteMatriz(self.fonte))
        object.__setattr__(self, "area", Area(self.area))
        if not isinstance(self.cargo, TextoBilingue):
            raise ValueError("cargo da matriz precisa ser um TextoBilingue")
        if self.curadoria is not None and not isinstance(self.curadoria, Curadoria):
            raise ValueError("curadoria precisa ser uma Curadoria ou None")
        for campo, tipo in (
            ("referencias", ReferenciaExterna),
            ("degraus", Degrau),
            ("competencias", Competencia),
            ("requisitos_formais", RequisitoFormal),
            ("tipos_prova", TipoProva),
        ):
            object.__setattr__(self, campo, _tupla_de(campo, getattr(self, campo), tipo))
        _ids_unicos("competencias", (c.id for c in self.competencias))
        _ids_unicos(
            "indicadores da matriz",
            (
                indicador.id
                for competencia in self.competencias
                for indicadores in competencia.indicadores.values()
                for indicador in indicadores
            ),
        )
        _ids_unicos("degraus", (d.id for d in self.degraus))
        ids_competencias = {c.id for c in self.competencias}
        for degrau in self.degraus:
            for competencia_id in degrau.nivel_esperado:
                if competencia_id not in ids_competencias:
                    raise ValueError(
                        f"degrau {degrau.id} tem nível esperado de {competencia_id!r}, "
                        "que não é competência da matriz"
                    )
        ordens = [d.ordem for d in self.degraus]
        if len(set(ordens)) != len(ordens):
            raise ValueError(f"degraus repetem a ordem: {ordens!r}")
        _ids_unicos("requisitos_formais", (r.id for r in self.requisitos_formais))
        _ids_unicos("tipos_prova", (p.id for p in self.tipos_prova))

    def competencia(self, competencia_id: str) -> Competencia | None:
        """Competência da matriz com esse ID, ou None."""
        return next((c for c in self.competencias if c.id == competencia_id), None)

    def degrau(self, degrau_id: str) -> Degrau | None:
        """Degrau da matriz com esse ID, ou None."""
        return next((d for d in self.degraus if d.id == degrau_id), None)

    def localizar_indicador(self, indicador_id: str) -> tuple[Competencia, int] | None:
        """RN-304: competência e nível em que o indicador aparece na matriz, ou None.

        None é "indicador inexistente", que dá nível 0. Se o indicador é da competência
        avaliada, quem confere é a aceitação do nível (tarefa 01.9).
        """
        for competencia in self.competencias:
            for nivel, indicadores in competencia.indicadores.items():
                if any(indicador.id == indicador_id for indicador in indicadores):
                    return competencia, nivel
        return None


@dataclass(frozen=True, kw_only=True)
class CargoAtual:
    """Seção 4. Cargo atual confirmado pela pessoa (RN-310), curado ou escrito por ela."""

    matriz_id: str | None
    degrau_id: str | None
    texto: str
    area: Area

    def __post_init__(self) -> None:
        _exigir_texto_opcional("matriz_id", self.matriz_id)
        _exigir_texto_opcional("degrau_id", self.degrau_id)
        if self.degrau_id is not None and self.matriz_id is None:
            raise ValueError("degrau_id só existe junto com matriz_id (cargo curado)")
        _exigir_texto("texto", self.texto)
        object.__setattr__(self, "area", Area(self.area))


@dataclass(frozen=True, kw_only=True)
class Objetivo:
    """Seção 4. Cargo e degrau-alvo, com o ID e a versão da matriz registrados.

    A entidade confere que prazo e horas são inteiros de 1 para cima. Os tetos
    (`MAX_PRAZO_MESES`, `MAX_HORAS_SEMANA`) são parâmetros e ficam na validação do objetivo.
    """

    matriz_id: str
    matriz_versao: str
    degrau_id: str
    prazo_meses: int
    horas_semana: int
    tipo_empresa: str | None
    tipo_transicao: TipoTransicao

    def __post_init__(self) -> None:
        _exigir_texto("matriz_id", self.matriz_id)
        _exigir_texto("matriz_versao", self.matriz_versao)
        _exigir_texto("degrau_id", self.degrau_id)
        _exigir_inteiro_minimo("prazo_meses", self.prazo_meses, 1)
        _exigir_inteiro_minimo("horas_semana", self.horas_semana, 1)
        _exigir_texto_opcional("tipo_empresa", self.tipo_empresa)
        object.__setattr__(self, "tipo_transicao", TipoTransicao(self.tipo_transicao))


@dataclass(frozen=True, kw_only=True)
class Lacuna:
    """Seção 4. Competência com nível esperado maior que o atual.

    Invariantes: faixas dos níveis, `ordem` de 1 em diante, `aprofundamentos` de 0 em diante
    e prioridade igual à da importância (RN-504). Fora do tipo INFORMACAO, a distância é
    o esperado menos o atual e é positiva (definição de lacuna; o cálculo é da tarefa 01.13).
    Numa lacuna INFORMACAO a distância fica em aberto até a resposta da Q-01-5 (issue #2), e a
    entidade só confere que ela é inteira (provisório).
    """

    competencia_id: str
    nivel_atual: int
    nivel_esperado: int
    distancia: int
    importancia: Importancia
    prioridade: Prioridade
    ordem: int
    tipo: TipoLacuna
    aprofundamentos: int

    def __post_init__(self) -> None:
        _exigir_texto("competencia_id", self.competencia_id)
        _exigir_nivel("nivel_atual", self.nivel_atual)
        _exigir_nivel_esperado("nivel_esperado", self.nivel_esperado)
        if not _e_inteiro(self.distancia):
            raise ValueError(f"distancia precisa ser um inteiro: {self.distancia!r}")
        _exigir_inteiro_minimo("ordem", self.ordem, 1)
        _exigir_inteiro_minimo("aprofundamentos", self.aprofundamentos, 0)
        object.__setattr__(self, "importancia", Importancia(self.importancia))
        object.__setattr__(self, "prioridade", Prioridade(self.prioridade))
        object.__setattr__(self, "tipo", TipoLacuna(self.tipo))
        if self.prioridade is not prioridade_da_importancia(self.importancia):
            raise ValueError(
                f"RN-504: prioridade {self.prioridade} não corresponde à importância "
                f"{self.importancia}"
            )
        if self.tipo is not TipoLacuna.INFORMACAO:
            esperada = self.nivel_esperado - self.nivel_atual
            if self.distancia != esperada or esperada <= 0:
                raise ValueError(
                    f"lacuna {self.tipo} precisa de nível esperado maior que o atual e "
                    f"distancia = esperado - atual ({esperada}); veio {self.distancia}"
                )
