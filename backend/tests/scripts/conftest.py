"""Protege dados/referencias/ dos testes do script (RN-405).

Toda chamada que use a saída padrão grava num diretório temporário, nunca no repositório. A
conferência de que dados/referencias/ termina a sessão intacto fica em tests/conftest.py e vale
para a suíte inteira.
"""

from pathlib import Path

import pytest
import scripts.baixar_referencias as script


@pytest.fixture(autouse=True)
def saida_padrao_temporaria(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> Path:
    destino = tmp_path_factory.mktemp("saida_padrao")
    monkeypatch.setattr(script, "SAIDA_PADRAO", destino)
    return destino
