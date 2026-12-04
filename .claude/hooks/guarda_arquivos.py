#!/usr/bin/env python3
"""PreToolUse (Edit|Write|NotebookEdit): barra gravações que quebram as regras de ouro.

- Segredos no texto (CLAUDE.md, "Convenções": segredos só em .env).
- Edição manual de dados/referencias/ (RN-405: geradas por script).
- Caso de avaliação sem `synthetic: true` (RN-901), em backend/evaluation/data/ ou no caminho
  antigo backend/avaliacao/dados/.

Nega com uma explicação que o Claude lê e usa para corrigir o rumo.
"""

import json
import os
import re
import sys
from pathlib import Path

PADROES_SEGREDO = [
    r"sk-ant-[A-Za-z0-9_\-]{20,}",
    r"sk-[A-Za-z0-9]{32,}",
    r"ghp_[A-Za-z0-9]{30,}",
    r"github_pat_[A-Za-z0-9_]{30,}",
    r"AKIA[0-9A-Z]{16}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
]


def negar(motivo: str) -> None:
    saida = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": motivo,
        }
    }
    print(json.dumps(saida, ensure_ascii=False))
    sys.exit(0)


def main() -> None:
    dados = json.load(sys.stdin)
    ferramenta = dados.get("tool_name", "")
    entrada = dados.get("tool_input") or {}
    caminho = entrada.get("file_path") or entrada.get("notebook_path") or ""
    texto = entrada.get("content") or entrada.get("new_string") or entrada.get("new_source") or ""

    raiz = Path(os.environ.get("CLAUDE_PROJECT_DIR") or dados.get("cwd") or ".").resolve()
    try:
        relativo = Path(caminho).resolve().relative_to(raiz).as_posix()
    except ValueError:
        relativo = caminho

    if any(re.search(padrao, texto) for padrao in PADROES_SEGREDO):
        negar(
            "O texto parece conter um segredo (chave de API, token ou chave privada). "
            "Segredos ficam só em .env, fora do git; use variáveis de ambiente e .env.example."
        )

    if relativo.startswith("dados/referencias/") and not relativo.endswith(".gitkeep"):
        negar(
            "RN-405: as cópias da ESCO e da CBO em dados/referencias/ são geradas por "
            "backend/scripts/download_references.py e não podem ser editadas à mão. "
            "Mude o script e rode-o."
        )

    # A marca é `synthetic: true` no caminho novo e `sintetico: true` no antigo, como chave inteira
    # (`not_synthetic: true` não vale).
    marca = "sintetico" if relativo.startswith("backend/avaliacao/dados/") else "synthetic"
    if (
        ferramenta == "Write"
        and relativo.startswith(("backend/evaluation/data/", "backend/avaliacao/dados/"))
        and Path(relativo).suffix in {".yaml", ".yml", ".json"}
        and not re.search(rf"""(?<![\w])["']?{marca}["']?\s*:\s*true\b""", texto, re.IGNORECASE)
    ):
        negar(
            "RN-901: todo caso em backend/evaluation/data/ declara `synthetic: true` nos "
            "metadados. Use só currículos sintéticos, com dados pessoais gerados por script."
        )

    sys.exit(0)


if __name__ == "__main__":
    main()
