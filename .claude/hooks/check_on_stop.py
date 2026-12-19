#!/usr/bin/env python3
"""Stop: antes de o Claude encerrar, roda as checagens do backend se houve mudança nele
(no diretório de trabalho ou em commits do branch desde a origin/main).

Se algo falhar, devolve {"decision": "block"} com o resumo dos erros, e o Claude
continua trabalhando para corrigir. Proteções contra laço:
- não bloqueia quando o Claude já está continuando por causa deste hook (stop_hook_active);
- bloqueia no máximo MAX_BLOQUEIOS vezes por sessão.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_BLOQUEIOS = 3
LINHAS_POR_FALHA = 30

CHECAGENS = [
    ("ruff check", ["ruff", "check", "."]),
    ("ruff format", ["ruff", "format", "--check", "."]),
    ("mypy", ["mypy", "src"]),
    ("lint-imports", ["lint-imports"]),
    ("pytest", ["pytest", "-q", "-x", "--no-header", "-p", "no:cacheprovider"]),
]


def _arquivo_do_backend(caminho: str) -> bool:
    return caminho.endswith((".py", "pyproject.toml", "uv.lock"))


def houve_mudanca_no_backend(raiz: Path) -> bool:
    """Mudança ainda não commitada ou já commitada no branch (desde a origin/main)."""
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all", "--", "backend"],
        cwd=raiz,
        capture_output=True,
        text=True,
        timeout=30,
    )
    for linha in status.stdout.splitlines():
        if _arquivo_do_backend(linha[3:].strip().strip('"')):
            return True
    # Sem isto, o trabalho já commitado passava sem as checagens.
    no_branch = subprocess.run(
        ["git", "diff", "--name-only", "origin/main...HEAD", "--", "backend"],
        cwd=raiz,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if no_branch.returncode != 0:  # sem origin/main (clone raso, sem remoto)
        return False
    return any(_arquivo_do_backend(c.strip()) for c in no_branch.stdout.splitlines())


def main() -> None:
    dados = json.load(sys.stdin)
    if dados.get("stop_hook_active"):
        return

    raiz = Path(os.environ.get("CLAUDE_PROJECT_DIR") or dados.get("cwd") or ".").resolve()
    backend = raiz / "backend"
    if not (backend / "pyproject.toml").is_file() or not shutil.which("uv"):
        return
    if not houve_mudanca_no_backend(raiz):
        return

    sessao = str(dados.get("session_id") or "sem-sessao").replace("/", "_")
    contador = Path(tempfile.gettempdir()) / f"gradus-stop-{sessao}"
    bloqueios = int(contador.read_text()) if contador.is_file() else 0
    if bloqueios >= MAX_BLOQUEIOS:
        return

    falhas: list[str] = []
    for nome, comando in CHECAGENS:
        try:
            resultado = subprocess.run(
                ["uv", "run", "--frozen", "--quiet", *comando],
                cwd=backend,
                capture_output=True,
                text=True,
                timeout=300,
            )
        except subprocess.TimeoutExpired:
            falhas.append(f"### {nome}\n(passou de 5 minutos)")
            continue
        sem_testes = nome == "pytest" and resultado.returncode == 5
        if resultado.returncode != 0 and not sem_testes:
            saida = (resultado.stdout + resultado.stderr).strip().splitlines()
            falhas.append(f"### {nome}\n" + "\n".join(saida[-LINHAS_POR_FALHA:]))

    if falhas:
        contador.write_text(str(bloqueios + 1))
        motivo = (
            "As checagens do backend falharam. Corrija antes de encerrar; se a falha for "
            "esperada (ex.: teste vermelho de propósito no TDD), diga isso explicitamente.\n\n"
            + "\n\n".join(falhas)
        )
        print(json.dumps({"decision": "block", "reason": motivo}, ensure_ascii=False))


if __name__ == "__main__":
    main()
