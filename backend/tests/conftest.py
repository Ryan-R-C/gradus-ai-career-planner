"""Proteções que valem para a suíte inteira.

- `dados/referencias/` precisa terminar a sessão exatamente como começou (RN-405: as cópias
  locais só mudam pelo script, nunca por teste).
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

REFERENCIAS = Path(__file__).resolve().parents[2] / "dados" / "referencias"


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
