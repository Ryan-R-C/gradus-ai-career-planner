#!/usr/bin/env python3
"""PostToolUse (Edit|MultiEdit|Write): formata e corrige o arquivo Python do backend recém-editado.

Roda `ruff format` e `ruff check --fix` só no arquivo tocado. `--unfixable F401` impede que o
ruff apague um import ainda sem uso: no TDD é comum gravar o import numa edição e o uso na
seguinte. O import sem uso não bloqueia aqui; o hook Stop, o `/verificar` e o CI o cobram no
fim. Se sobrar outro erro de lint, sai com código 2: o Claude Code mostra o stderr ao Claude,
que corrige em seguida.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Regras que o hook não corrige nem cobra durante a edição.
ADIADAS = ("F401",)


def main() -> None:
    dados = json.load(sys.stdin)
    caminho = (dados.get("tool_input") or {}).get("file_path") or ""
    if not caminho.endswith(".py"):
        return

    raiz = Path(os.environ.get("CLAUDE_PROJECT_DIR") or dados.get("cwd") or ".").resolve()
    backend = raiz / "backend"
    arquivo = Path(caminho).resolve()
    if backend not in arquivo.parents or not (backend / "pyproject.toml").is_file():
        return
    if not shutil.which("uv") or not arquivo.is_file():
        return

    base = ["uv", "run", "--frozen", "--quiet", "ruff"]
    subprocess.run([*base, "format", str(arquivo)], cwd=backend, capture_output=True, timeout=60)
    checagem = subprocess.run(
        [
            *base,
            "check",
            "--fix",
            *(f"--unfixable={regra}" for regra in ADIADAS),
            "--output-format",
            "concise",
            str(arquivo),
        ],
        cwd=backend,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if checagem.returncode == 0:
        return
    problemas = [
        linha
        for linha in checagem.stdout.splitlines()
        if ": " in linha and not any(f" {regra} " in linha for regra in ADIADAS)
    ]
    if problemas:
        print(
            f"ruff ainda aponta problemas em {arquivo.relative_to(raiz)}:\n" + "\n".join(problemas),
            file=sys.stderr,
        )
        sys.exit(2)


if __name__ == "__main__":
    main()
