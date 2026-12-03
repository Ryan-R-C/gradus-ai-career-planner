"""Cópias locais fictícias da ESCO e da CBO, geradas pelo script real (RN-405).

Usa as fixtures de `tests/scripts/fixtures/` (códigos 9999xx, domínio `.invalid`) e grava só
no diretório recebido, nunca em `dados/referencias/`. Serve aos testes do adaptador de
referências e, depois, aos do comando de validação das matrizes.
"""

import json
from pathlib import Path
from typing import Any

from scripts.baixar_referencias import gerar_referencias

FIXTURES = Path(__file__).parent / "scripts" / "fixtures"
CBO_FIXTURES = FIXTURES / "cbo"
ESCO_FIXTURES = FIXTURES / "esco"
MAPEAMENTO_ESCO: dict[str, Any] = json.loads(
    (FIXTURES / "mapeamento_esco_ficticio.json").read_text(encoding="utf-8")
)

OCUPACAO_CBO = "999901"
OCUPACAO_ESCO = "http://exemplo.invalid/esco/ocupacao/ficticia-3"
HABILIDADE_ESCO = "http://exemplo.invalid/esco/habilidade/ficticia-c"


def gerar_copias(saida: Path, *, cbo: bool = True, esco: bool = True) -> Path:
    """Gera em `saida` as cópias no formato exato da tarefa 02.4 e devolve `saida`."""
    argumentos: dict[str, object] = {"saida": saida, "data_coleta": "2026-12-03"}
    if cbo:
        argumentos["cbo_origem"] = CBO_FIXTURES
    if esco:
        argumentos |= {
            "esco_dir": ESCO_FIXTURES,
            "esco_versao": "v0.0.0-ficticia",
            "esco_mapeamento": MAPEAMENTO_ESCO,
        }
    gerar_referencias(**argumentos)  # type: ignore[arg-type]
    return saida
