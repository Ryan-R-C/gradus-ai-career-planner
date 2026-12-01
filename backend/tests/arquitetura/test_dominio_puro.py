"""Regras de arquitetura que o import-linter não cobre sozinho.

CLAUDE.md, "Arquitetura": o domínio só importa a biblioteca padrão.
CLAUDE.md, "Convenções": domínio puro, sem I/O, sem relógio do sistema e sem aleatoriedade.
"""

import ast
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2] / "src" / "gradus"
DOMINIO = RAIZ / "dominio"

# Módulos da stdlib que quebram a pureza do domínio (I/O, relógio, aleatoriedade, rede).
PROIBIDOS_NO_DOMINIO = {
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


def _arquivos_do_dominio() -> list[Path]:
    return sorted(DOMINIO.rglob("*.py"))


def _modulos_importados(arquivo: Path) -> set[str]:
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"), filename=str(arquivo))
    modulos: set[str] = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            modulos.update(alias.name.split(".")[0] for alias in no.names)
        elif isinstance(no, ast.ImportFrom) and no.level == 0 and no.module:
            modulos.add(no.module.split(".")[0])
    return modulos


def test_dominio_existe() -> None:
    assert (DOMINIO / "__init__.py").is_file()


@pytest.mark.parametrize("arquivo", _arquivos_do_dominio(), ids=lambda p: p.name)
def test_dominio_so_importa_stdlib_ou_o_proprio_dominio(arquivo: Path) -> None:
    for modulo in _modulos_importados(arquivo):
        if modulo == "gradus":
            continue  # imports internos ao domínio; o import-linter barra as outras camadas
        assert modulo in sys.stdlib_module_names, (
            f"{arquivo.relative_to(RAIZ)} importa '{modulo}', que não é da biblioteca padrão"
        )


@pytest.mark.parametrize("arquivo", _arquivos_do_dominio(), ids=lambda p: p.name)
def test_dominio_sem_io_relogio_ou_aleatoriedade(arquivo: Path) -> None:
    proibidos = _modulos_importados(arquivo) & PROIBIDOS_NO_DOMINIO
    assert not proibidos, (
        f"{arquivo.relative_to(RAIZ)} importa {sorted(proibidos)}; "
        "use as portas (ex.: Relogio) em vez de I/O, relógio ou aleatoriedade no domínio"
    )


CHAMADAS_DE_RELOGIO = {"now", "today", "utcnow", "fromtimestamp"}
CHAMADAS_DE_IO = {"open", "print", "input"}


@pytest.mark.parametrize("arquivo", _arquivos_do_dominio(), ids=lambda p: p.name)
def test_dominio_nao_le_o_relogio_nem_faz_io(arquivo: Path) -> None:
    arvore = ast.parse(arquivo.read_text(encoding="utf-8"), filename=str(arquivo))
    for no in ast.walk(arvore):
        if not isinstance(no, ast.Call):
            continue
        if isinstance(no.func, ast.Attribute) and no.func.attr in CHAMADAS_DE_RELOGIO:
            pytest.fail(
                f"{arquivo.name}:{no.lineno} lê o relógio; receba a data pela porta Relogio"
            )
        if isinstance(no.func, ast.Name) and no.func.id in CHAMADAS_DE_IO:
            pytest.fail(f"{arquivo.name}:{no.lineno} chama {no.func.id}(); o domínio não faz I/O")
