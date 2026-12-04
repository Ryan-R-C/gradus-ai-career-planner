"""Safeguards for the whole suite.

- `dados/referencias/` must end the session exactly as it started (RN-405: the local copies only
  change through the script, never through a test).
"""

from collections.abc import Iterator
from pathlib import Path

import pytest

REFERENCES = Path(__file__).resolve().parents[2] / "dados" / "referencias"


def _snapshot() -> dict[str, bytes]:
    if not REFERENCES.exists():
        return {}
    return {
        str(p.relative_to(REFERENCES)): p.read_bytes()
        for p in sorted(REFERENCES.rglob("*"))
        if p.is_file()
    }


@pytest.fixture(scope="session", autouse=True)
def references_untouched() -> Iterator[None]:
    before = _snapshot()
    yield
    assert _snapshot() == before, "a test wrote to dados/referencias/"
