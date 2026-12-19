#!/usr/bin/env python3
"""Stop: before Claude stops, runs the backend checks if the backend changed
(in the working tree or in the branch's commits since origin/main).

If something fails, returns {"decision": "block"} with a summary of the errors, and Claude
keeps working to fix it. Loop protections:
- does not block when Claude is already continuing because of this hook (stop_hook_active);
- blocks at most MAX_BLOCKS times per session.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_BLOCKS = 3
LINES_PER_FAILURE = 30

CHECKS = [
    ("ruff check", ["ruff", "check", "."]),
    ("ruff format", ["ruff", "format", "--check", "."]),
    ("mypy", ["mypy", "src"]),
    ("lint-imports", ["lint-imports"]),
    ("pytest", ["pytest", "-q", "-x", "--no-header", "-p", "no:cacheprovider"]),
]


def _is_backend_file(path: str) -> bool:
    return path.endswith((".py", "pyproject.toml", "uv.lock"))


def backend_changed(root: Path) -> bool:
    """A change not committed yet, or already committed on the branch (since origin/main)."""
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all", "--", "backend"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=30,
    )
    for line in status.stdout.splitlines():
        if _is_backend_file(line[3:].strip().strip('"')):
            return True
    # Without this, work that was already committed would skip the checks.
    on_branch = subprocess.run(
        ["git", "diff", "--name-only", "origin/main...HEAD", "--", "backend"],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if on_branch.returncode != 0:  # no origin/main (shallow clone, no remote)
        return False
    return any(_is_backend_file(p.strip()) for p in on_branch.stdout.splitlines())


def main() -> None:
    payload = json.load(sys.stdin)
    if payload.get("stop_hook_active"):
        return

    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".").resolve()
    backend = root / "backend"
    if not (backend / "pyproject.toml").is_file() or not shutil.which("uv"):
        return
    if not backend_changed(root):
        return

    session = str(payload.get("session_id") or "no-session").replace("/", "_")
    counter = Path(tempfile.gettempdir()) / f"gradus-stop-{session}"
    blocks = int(counter.read_text()) if counter.is_file() else 0
    if blocks >= MAX_BLOCKS:
        return

    failures: list[str] = []
    for name, command in CHECKS:
        try:
            result = subprocess.run(
                ["uv", "run", "--frozen", "--quiet", *command],
                cwd=backend,
                capture_output=True,
                text=True,
                timeout=300,
            )
        except subprocess.TimeoutExpired:
            failures.append(f"### {name}\n(took more than 5 minutes)")
            continue
        no_tests = name == "pytest" and result.returncode == 5
        if result.returncode != 0 and not no_tests:
            output = (result.stdout + result.stderr).strip().splitlines()
            failures.append(f"### {name}\n" + "\n".join(output[-LINES_PER_FAILURE:]))

    if failures:
        counter.write_text(str(blocks + 1))
        reason = (
            "The backend checks failed. Fix them before stopping; if the failure is "
            "expected (e.g.: a test that is red on purpose in TDD), say so explicitly.\n\n"
            + "\n\n".join(failures)
        )
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))


if __name__ == "__main__":
    main()
