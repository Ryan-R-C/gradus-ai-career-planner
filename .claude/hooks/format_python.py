#!/usr/bin/env python3
"""PostToolUse (Edit|MultiEdit|Write): formats and fixes the backend Python file just edited.

Runs `ruff format` and `ruff check --fix` on the touched file only. `--unfixable F401` keeps ruff
from deleting an import that is not used yet: in TDD the import is often written in one edit and
used in the next. An unused import does not block here; the Stop hook, `/verify` and CI demand it
at the end. If another lint error is left, the hook exits with code 2: Claude Code shows stderr
to Claude, which fixes it next.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Rules the hook neither fixes nor demands while editing.
DEFERRED = ("F401",)


def main() -> None:
    payload = json.load(sys.stdin)
    path = (payload.get("tool_input") or {}).get("file_path") or ""
    if not path.endswith(".py"):
        return

    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".").resolve()
    backend = root / "backend"
    file = Path(path).resolve()
    if backend not in file.parents or not (backend / "pyproject.toml").is_file():
        return
    if not shutil.which("uv") or not file.is_file():
        return

    base = ["uv", "run", "--frozen", "--quiet", "ruff"]
    subprocess.run([*base, "format", str(file)], cwd=backend, capture_output=True, timeout=60)
    check = subprocess.run(
        [
            *base,
            "check",
            "--fix",
            *(f"--unfixable={rule}" for rule in DEFERRED),
            "--output-format",
            "concise",
            str(file),
        ],
        cwd=backend,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if check.returncode == 0:
        return
    problems = [
        line
        for line in check.stdout.splitlines()
        if ": " in line and not any(f" {rule} " in line for rule in DEFERRED)
    ]
    if problems:
        print(
            f"ruff still reports problems in {file.relative_to(root)}:\n" + "\n".join(problems),
            file=sys.stderr,
        )
        sys.exit(2)


if __name__ == "__main__":
    main()
