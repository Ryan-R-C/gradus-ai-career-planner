"""Protects dados/referencias/ from the script tests (RN-405).

Every call that uses the default output writes to a temporary directory, never to the
repository. The check that dados/referencias/ ends the session untouched lives in
tests/conftest.py and covers the whole suite.
"""

from pathlib import Path

import pytest
import scripts.download_references as script


@pytest.fixture(autouse=True)
def temporary_default_output(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> Path:
    target = tmp_path_factory.mktemp("default_output")
    monkeypatch.setattr(script, "DEFAULT_OUTPUT", target)
    return target
