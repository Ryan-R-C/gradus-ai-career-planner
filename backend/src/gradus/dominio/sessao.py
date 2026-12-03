"""Máquina de estados da sessão (seção 4, `Sessao.etapa`): fluxo das etapas 1 a 4.

As transições ficam no domínio, numa tabela única; quem compõe a aplicação só aplica eventos
e pergunta quais são permitidos. CONCLUIDA e a sessão de check-in entram depois, conforme a
Q-01-11 (issue #2): até lá, nenhum evento sai dessas etapas nem chega a elas. Só biblioteca
padrão.
"""

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final

from gradus.dominio.modelos import EtapaSessao


class Evento(StrEnum):
    """O que faz a sessão mudar de etapa."""

    PERFIL_CONFIRMADO = "PERFIL_CONFIRMADO"
    OBJETIVO_CONFIRMADO = "OBJETIVO_CONFIRMADO"
    PERGUNTA_FEITA = "PERGUNTA_FEITA"
    ENTREVISTA_ENCERRADA = "ENTREVISTA_ENCERRADA"
    VOLTAR_AO_OBJETIVO = "VOLTAR_AO_OBJETIVO"


class TransicaoInvalida(ValueError):
    """O evento não é previsto na etapa atual da sessão.

    É um `ValueError`, como os outros erros de entrada do domínio; quem só quer distinguir a
    transição recusada de um evento desconhecido captura esta classe.
    """

    def __init__(self, etapa: EtapaSessao, evento: Evento) -> None:
        super().__init__(f"transição não prevista: {etapa} com {evento}")
        self.etapa = etapa
        self.evento = evento


_TRANSICOES: Final[Mapping[tuple[EtapaSessao, Evento], EtapaSessao]] = MappingProxyType(
    {
        (EtapaSessao.CURRICULO, Evento.PERFIL_CONFIRMADO): EtapaSessao.OBJETIVO,
        # OBJETIVO_CONFIRMADO vai para LACUNAS ou PLANO, conforme `ha_lacunas`.
        (EtapaSessao.OBJETIVO, Evento.OBJETIVO_CONFIRMADO): EtapaSessao.LACUNAS,
        (EtapaSessao.LACUNAS, Evento.PERGUNTA_FEITA): EtapaSessao.LACUNAS,
        (EtapaSessao.LACUNAS, Evento.ENTREVISTA_ENCERRADA): EtapaSessao.PLANO,
        (EtapaSessao.LACUNAS, Evento.VOLTAR_AO_OBJETIVO): EtapaSessao.OBJETIVO,
        (EtapaSessao.PLANO, Evento.VOLTAR_AO_OBJETIVO): EtapaSessao.OBJETIVO,
    }
)


@dataclass(frozen=True, kw_only=True)
class Sessao:
    """Seção 4. Uma execução das etapas 1 a 4 para uma conta."""

    id: str
    conta_id: str
    etapa: EtapaSessao
    perguntas_feitas: int = 0

    def __post_init__(self) -> None:
        for campo in ("id", "conta_id"):
            valor = getattr(self, campo)
            if not isinstance(valor, str) or not valor.strip():
                raise ValueError(f"{campo} precisa ser um texto não vazio: {valor!r}")
        object.__setattr__(self, "etapa", EtapaSessao(self.etapa))
        if (
            not isinstance(self.perguntas_feitas, int)
            or isinstance(self.perguntas_feitas, bool)
            or self.perguntas_feitas < 0
        ):
            raise ValueError(
                f"perguntas_feitas precisa ser um inteiro não negativo: {self.perguntas_feitas!r}"
            )


def nova_sessao_de_analise(*, id: str, conta_id: str) -> Sessao:
    """Sessão de análise nova: começa no currículo (etapa 1), sem perguntas feitas."""
    return Sessao(id=id, conta_id=conta_id, etapa=EtapaSessao.CURRICULO, perguntas_feitas=0)


def eventos_permitidos(etapa: EtapaSessao) -> frozenset[Evento]:
    """Eventos que a etapa aceita, para a API e a interface não copiarem a regra.

    Por exemplo, voltar ao objetivo (RN-514) só aparece em LACUNAS e PLANO.
    """
    etapa = EtapaSessao(etapa)
    return frozenset(evento for de, evento in _TRANSICOES if de is etapa)


def transicionar(sessao: Sessao, evento: Evento, *, ha_lacunas: bool | None = None) -> Sessao:
    """Aplica um evento e devolve a sessão seguinte; a original não muda.

    - RN-309: CURRICULO + PERFIL_CONFIRMADO → OBJETIVO.
    - RN-508: OBJETIVO + OBJETIVO_CONFIRMADO → LACUNAS, ou PLANO quando não há lacunas (a etapa
      3 é pulada). `ha_lacunas` diz se a lista de lacunas calculada contra o degrau-alvo não
      está vazia, a leitura literal de "sem lacunas"; não é "há lacuna ALTA a perguntar", que
      depende da Q-01-7. É obrigatório nesse evento e proibido nos outros.
    - RN-511: LACUNAS + PERGUNTA_FEITA → LACUNAS, com uma pergunta a mais (aprofundamento
      inclusive). Se a entrevista terminou é decidido fora daqui, pelas condições da RN-508.
    - RN-508: LACUNAS + ENTREVISTA_ENCERRADA → PLANO.
    - RN-514: LACUNAS ou PLANO + VOLTAR_AO_OBJETIVO → OBJETIVO, e `perguntas_feitas` recomeça.

    Qualquer outra combinação levanta `TransicaoInvalida`.
    """
    evento = Evento(evento)
    if evento is Evento.OBJETIVO_CONFIRMADO:
        if not isinstance(ha_lacunas, bool):
            raise ValueError(
                "OBJETIVO_CONFIRMADO exige ha_lacunas True ou False "
                f"(RN-508: sem lacunas, pula a 3): {ha_lacunas!r}"
            )
    elif ha_lacunas is not None:
        raise ValueError(f"ha_lacunas só vale para OBJETIVO_CONFIRMADO, não para {evento}")

    seguinte = _TRANSICOES.get((sessao.etapa, evento))
    if seguinte is None:
        raise TransicaoInvalida(sessao.etapa, evento)
    if evento is Evento.OBJETIVO_CONFIRMADO and not ha_lacunas:
        seguinte = EtapaSessao.PLANO
    perguntas = sessao.perguntas_feitas
    if evento is Evento.PERGUNTA_FEITA:
        perguntas += 1
    elif evento is Evento.VOLTAR_AO_OBJETIVO:
        perguntas = 0
    return dataclasses.replace(sessao, etapa=seguinte, perguntas_feitas=perguntas)
