#!/usr/bin/env python3
"""PreToolUse (Edit|MultiEdit|Write|NotebookEdit): barra gravações que quebram as regras de ouro.

- Segredos no texto novo (CLAUDE.md, "Convenções": segredos só em .env).
- Edição manual de dados/referencias/ (RN-405: geradas por script).
- Caso de avaliação em backend/evaluation/data/ sem `synthetic: true` (RN-901). Vale para Write e
  também para Edit e MultiEdit: o hook calcula o conteúdo final do arquivo (o atual com cada
  old_string trocado pelo new_string) e confere a marca nele, então uma edição que troca
  `synthetic: true` por `false` ou apaga a linha é barrada.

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

PASTA_CASOS = "backend/evaluation/data/"
EXTENSOES_CASO = {".yaml", ".yml", ".json"}
# Chave inteira, com ou sem aspas (`not_synthetic: true` não vale).
MARCA_SINTETICO = re.compile(r"""(?<![\w])["']?synthetic["']?\s*:\s*true\b""", re.IGNORECASE)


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


def edicoes(ferramenta: str, entrada: dict) -> list[dict]:
    """As trocas old_string → new_string pedidas, na ordem em que a ferramenta as aplica."""
    if ferramenta == "MultiEdit":
        return [e for e in entrada.get("edits") or [] if isinstance(e, dict)]
    if ferramenta == "Edit":
        return [entrada]
    return []


def texto_novo(ferramenta: str, entrada: dict) -> str:
    """Só o texto que a ferramenta acrescenta (para a busca de segredos)."""
    if ferramenta in {"Edit", "MultiEdit"}:
        return "\n".join(str(e.get("new_string") or "") for e in edicoes(ferramenta, entrada))
    return str(entrada.get("content") or entrada.get("new_source") or "")


def conteudo_final(ferramenta: str, entrada: dict, arquivo: Path) -> str | None:
    """O conteúdo do arquivo depois da gravação, ou None se não der para calcular."""
    if ferramenta == "Write":
        return str(entrada.get("content") or "")
    if ferramenta not in {"Edit", "MultiEdit"}:
        return None
    try:
        conteudo = arquivo.read_text(encoding="utf-8") if arquivo.is_file() else ""
    except (OSError, UnicodeDecodeError):
        return None
    for edicao in edicoes(ferramenta, entrada):
        antigo = str(edicao.get("old_string") or "")
        novo = str(edicao.get("new_string") or "")
        if not antigo:  # Edit com old_string vazio cria o arquivo com new_string
            conteudo = novo if not conteudo else conteudo
            continue
        conteudo = conteudo.replace(antigo, novo, -1 if edicao.get("replace_all") else 1)
    return conteudo


def main() -> None:
    dados = json.load(sys.stdin)
    ferramenta = dados.get("tool_name", "")
    entrada = dados.get("tool_input") or {}
    caminho = entrada.get("file_path") or entrada.get("notebook_path") or ""

    raiz = Path(os.environ.get("CLAUDE_PROJECT_DIR") or dados.get("cwd") or ".").resolve()
    arquivo = Path(caminho) if Path(caminho).is_absolute() else raiz / caminho
    try:
        relativo = arquivo.resolve().relative_to(raiz).as_posix()
    except ValueError:
        relativo = caminho

    if any(re.search(padrao, texto_novo(ferramenta, entrada)) for padrao in PADROES_SEGREDO):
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

    if relativo.startswith(PASTA_CASOS) and Path(relativo).suffix in EXTENSOES_CASO:
        final = conteudo_final(ferramenta, entrada, arquivo)
        if final is not None and not MARCA_SINTETICO.search(final):
            negar(
                "RN-901: todo caso em backend/evaluation/data/ declara `synthetic: true` nos "
                "metadados, e a gravação deixaria o arquivo sem essa marca. Use só currículos "
                "sintéticos, com dados pessoais gerados por script."
            )

    sys.exit(0)


if __name__ == "__main__":
    main()
