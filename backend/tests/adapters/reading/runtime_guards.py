"""Runtime guards shared by the reading tests (RN-208): touching the disk while reading fails."""

import builtins
import io
import os
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager

import pytest


def forbidden(name: str) -> Callable[..., object]:
    """A stand-in that fails the test when called."""

    def fail(*_: object, **__: object) -> object:
        raise AssertionError(f"{name} was called while reading the resume (RN-208)")

    return fail


@contextmanager
def disk_forbidden(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Inside the block, opening a file or creating a temporary file fails the test."""
    with monkeypatch.context() as patch:
        for module, name in (
            (builtins, "open"),
            (io, "open"),
            (io, "FileIO"),
            (os, "open"),
            (tempfile, "mkstemp"),
            (tempfile, "mkdtemp"),
            (tempfile, "NamedTemporaryFile"),
            (tempfile, "TemporaryFile"),
            (tempfile, "SpooledTemporaryFile"),
            (tempfile, "TemporaryDirectory"),
        ):
            patch.setattr(module, name, forbidden(f"{module.__name__}.{name}"))
        yield
