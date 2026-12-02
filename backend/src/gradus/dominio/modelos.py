"""Escalas, enums e entidades do domínio (docs/regras-de-negocio.md, seções 2 e 4).

Nomes e valores dos enums são exatamente os da especificação (CLAUDE.md, "Convenções"): o
valor de cada membro é o próprio nome, para o que sai em JSON, banco e schema de LLM ser o
mesmo texto da regra. Só biblioteca padrão.
"""

from collections.abc import Mapping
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
