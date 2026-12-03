"""Porta das cópias locais de referência (ESCO e CBO)."""

from typing import Protocol

from gradus.dominio.modelos import SistemaReferencia


class CopiaLocalAusente(RuntimeError):
    """A cópia local de um sistema falta ou está incompleta; a mensagem diz como gerá-la.

    Fica na porta, e não no adaptador, para os casos de uso poderem tratá-la.
    """


class Referencias(Protocol):
    """Consulta às cópias locais de `dados/referencias/`.

    Os códigos são comparados na forma canônica do ADR 0003, sem normalizar: 6 dígitos da
    ocupação na CBO e URI completo do conceito na ESCO. Ocupação e habilidade ESCO não se
    trocam: `Matriz.referencias` cita ocupações, e `referencia_esco` de competência, uma
    habilidade. A busca por cargo da etapa 11 entra nesta porta depois.

    Os dois métodos levantam `CopiaLocalAusente` quando a cópia do sistema consultado falta.
    """

    def existe(self, sistema: SistemaReferencia, identificador: str) -> bool:
        """RN-404: a ocupação existe na cópia local. Só ESCO e CBO; outro sistema é ValueError."""
        ...

    def habilidade_esco_existe(self, uri: str) -> bool:
        """RN-404: a habilidade ESCO existe na cópia local."""
        ...
