"""Adaptador da porta `Referencias`: lê as cópias locais e monta índices em memória.

Os arquivos e as colunas são os que `scripts/baixar_referencias.py` grava (tarefa 02.4):

- ocupação CBO: `cbo/ocupacoes.csv`, coluna `codigo` (6 dígitos da coluna CODIGO de
  `cbo2002-ocupacao.csv`). Famílias e sinônimos não são ocupação e não entram;
- ocupação ESCO: `esco/ocupacoes_pt.csv` e `esco/ocupacoes_en.csv`, coluna `uri`;
- habilidade ESCO: `esco/habilidades_pt.csv` e `esco/habilidades_en.csv`, coluna `uri`.

Sem normalização: o ADR 0003 fixa a forma canônica de cada código, e o script já grava
assim. Cada índice é lido na primeira consulta e fica em memória; uma cópia ausente só falha
quando aquele índice é consultado.
"""

import csv
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Final

from gradus.dominio.modelos import SistemaReferencia
from gradus.portas.referencias import CopiaLocalAusente, Referencias

_COMANDO = "uv run python scripts/baixar_referencias.py"
_IDIOMAS: Final = ("pt", "en")

_OCUPACAO_CBO: Final = "ocupação CBO"
_OCUPACAO_ESCO: Final = "ocupação ESCO"
_HABILIDADE_ESCO: Final = "habilidade ESCO"

_ARQUIVOS: Final[Mapping[str, tuple[tuple[str, str], ...]]] = MappingProxyType(
    {
        _OCUPACAO_CBO: (("cbo/ocupacoes.csv", "codigo"),),
        _OCUPACAO_ESCO: tuple((f"esco/ocupacoes_{idioma}.csv", "uri") for idioma in _IDIOMAS),
        _HABILIDADE_ESCO: tuple((f"esco/habilidades_{idioma}.csv", "uri") for idioma in _IDIOMAS),
    }
)
"""Arquivo e coluna do identificador de cada índice."""

_INDICE_DA_OCUPACAO: Final[Mapping[SistemaReferencia, str]] = MappingProxyType(
    {SistemaReferencia.CBO: _OCUPACAO_CBO, SistemaReferencia.ESCO: _OCUPACAO_ESCO}
)


class ReferenciasLocais(Referencias):
    """`Referencias` sobre o diretório das cópias (em geral `dados/referencias/`)."""

    def __init__(self, diretorio: Path) -> None:
        self._diretorio = Path(diretorio)
        self._indices: dict[str, frozenset[str]] = {}

    def existe(self, sistema: SistemaReferencia, identificador: str) -> bool:
        """RN-404: a ocupação está na cópia local do sistema, exatamente como escrita."""
        sistema = SistemaReferencia(sistema)
        if sistema not in _INDICE_DA_OCUPACAO:
            raise ValueError(f"{sistema.value} não tem cópia local; só ESCO e CBO têm")
        return self._contem(_INDICE_DA_OCUPACAO[sistema], identificador)

    def habilidade_esco_existe(self, uri: str) -> bool:
        """RN-404: a habilidade está na cópia local da ESCO, exatamente como escrita."""
        return self._contem(_HABILIDADE_ESCO, uri)

    def _contem(self, indice: str, identificador: object) -> bool:
        if not isinstance(identificador, str):
            raise ValueError(f"identificador precisa ser texto: {type(identificador).__name__}")
        if indice not in self._indices:
            self._indices[indice] = self._carregar(indice)
        return identificador in self._indices[indice]

    def _carregar(self, indice: str) -> frozenset[str]:
        identificadores: set[str] = set()
        for relativo, coluna in _ARQUIVOS[indice]:
            caminho = self._diretorio / relativo
            if not caminho.is_file():
                raise CopiaLocalAusente(
                    f"RN-404: a cópia local ({indice}) não está em {self._diretorio} "
                    f"(falta {relativo}). Gere com `{_COMANDO}` (RN-405)."
                )
            with caminho.open(encoding="utf-8", newline="") as arquivo:
                leitor = csv.DictReader(arquivo)
                if coluna not in (leitor.fieldnames or []):
                    raise CopiaLocalAusente(
                        f"RN-404: {caminho} não tem a coluna {coluna!r}; a cópia local "
                        f"({indice}) está incompleta. Gere de novo com `{_COMANDO}` (RN-405)."
                    )
                identificadores.update(linha[coluna] for linha in leitor if linha[coluna])
        return frozenset(identificadores)
