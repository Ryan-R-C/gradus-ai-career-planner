"""Architecture rules that import-linter does not cover by itself.

CLAUDE.md, "Architecture": the domain only imports the standard library.
CLAUDE.md, "Conventions": a pure domain, without I/O, system clock or randomness.
"""

import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2] / "src" / "gradus"
DOMAIN = ROOT / "domain"

# Stdlib modules that break the domain's purity (I/O, clock, randomness, network).
FORBIDDEN_IN_DOMAIN = {
    "random",
    "secrets",
    "time",
    "os",
    "io",
    "socket",
    "subprocess",
    "shutil",
    "pathlib",
    "tempfile",
    "logging",
    "urllib",
    "http",
    "sqlite3",
}


def _domain_files() -> list[Path]:
    return sorted(DOMAIN.rglob("*.py"))


def _imported_modules(file: Path) -> set[str]:
    tree = ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module.split(".")[0])
    return modules


def test_domain_exists() -> None:
    assert (DOMAIN / "__init__.py").is_file()


@pytest.mark.parametrize("file", _domain_files(), ids=lambda p: p.name)
def test_domain_only_imports_stdlib_or_the_domain_itself(file: Path) -> None:
    for module in _imported_modules(file):
        if module == "gradus":
            continue  # imports inside the domain; import-linter blocks the other layers
        assert module in sys.stdlib_module_names, (
            f"{file.relative_to(ROOT)} imports '{module}', which is not in the standard library"
        )


@pytest.mark.parametrize("file", _domain_files(), ids=lambda p: p.name)
def test_domain_without_io_clock_or_randomness(file: Path) -> None:
    forbidden = _imported_modules(file) & FORBIDDEN_IN_DOMAIN
    assert not forbidden, (
        f"{file.relative_to(ROOT)} imports {sorted(forbidden)}; "
        "use the ports (e.g. Clock) instead of I/O, clock or randomness in the domain"
    )


CLOCK_CALLS = {"now", "today", "utcnow", "fromtimestamp"}
IO_CALLS = {"open", "print", "input"}


@pytest.mark.parametrize("file", _domain_files(), ids=lambda p: p.name)
def test_domain_does_not_read_the_clock_or_do_io(file: Path) -> None:
    tree = ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Attribute) and node.func.attr in CLOCK_CALLS:
            pytest.fail(
                f"{file.name}:{node.lineno} reads the clock; take the date from the Clock port"
            )
        if isinstance(node.func, ast.Name) and node.func.id in IO_CALLS:
            pytest.fail(f"{file.name}:{node.lineno} calls {node.func.id}(); the domain does no I/O")
