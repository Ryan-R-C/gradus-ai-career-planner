"""Protege dados/referencias/ dos testes do script (RN-405).

- Toda chamada que use a saída padrão grava num diretório temporário, nunca no repositório.
- No fim da sessão, dados/referencias/ precisa estar exatamente como estava no começo.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
import scripts.baixar_referencias as script

REFERENCIAS = Path(__file__).resolve().parents[3] / "dados" / "referencias"


def _retrato() -> dict[str, bytes]:
    if not REFERENCIAS.exists():
        return {}
    return {
        str(p.relative_to(REFERENCIAS)): p.read_bytes()
        for p in sorted(REFERENCIAS.rglob("*"))
        if p.is_file()
    }


@pytest.fixture(scope="session", autouse=True)
def dados_referencias_intactos() -> Iterator[None]:
    antes = _retrato()
    yield
    assert _retrato() == antes, "um teste gravou em dados/referencias/"


@pytest.fixture(autouse=True)
def saida_padrao_temporaria(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> Path:
    destino = tmp_path_factory.mktemp("saida_padrao")
    monkeypatch.setattr(script, "SAIDA_PADRAO", destino)
    return destino
