#!/usr/bin/env bash
# SessionStart: prepares the environment (only in cloud sessions) and gives Claude context.
# What this script prints to stdout goes into the session's context.
set -u
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  if [ -f backend/pyproject.toml ] && command -v uv >/dev/null 2>&1; then
    (cd backend && uv sync --frozen -q) >/dev/null 2>&1 \
      || echo "Warning: 'uv sync' failed in the backend; run it before the tests."
  fi
  if [ -f frontend/package-lock.json ]; then
    (cd frontend && npm ci --silent) >/dev/null 2>&1 \
      || echo "Warning: 'npm ci' failed in the frontend."
  fi
  if [ -f backend/alembic.ini ] && command -v docker >/dev/null 2>&1; then
    docker compose up -d db >/dev/null 2>&1 \
      || echo "Warning: could not start PostgreSQL with 'docker compose up -d db'."
  fi
fi

echo "## Gradus context (SessionStart hook)"
# On a detached HEAD, `git branch --show-current` prints nothing: show the commit instead.
branch=$(git branch --show-current 2>/dev/null)
[ -n "$branch" ] || branch="(detached HEAD at $(git rev-parse --short HEAD 2>/dev/null || echo '?'))"
echo "- Current branch: $branch"
echo "- Status (docs/STATUS.md):"
head -n 40 docs/STATUS.md 2>/dev/null | sed '/^$/d; s/^/  /'

if [ -f .claude/MEMORY.md ]; then
  echo "- Working memory (.claude/MEMORY.md; read it, and update it at the end of each plan step):"
  head -n 60 .claude/MEMORY.md | sed '/^$/d; s/^/  /'
fi

if [ ! -f docs/plan/README.md ]; then
  echo "- There is no development plan in docs/plan/ yet. Before writing code, run /plan."
else
  echo "- Development plan: docs/plan/README.md. To go on by yourself, use /next-task."
fi

if command -v gh >/dev/null 2>&1; then
  # REST, not GraphQL: GitHub's GraphQL is unavailable in cloud sessions.
  # Without access (no token, no network, wrong repository), gh exits with a code != 0 or returns
  # an error object instead of a list: in those cases nothing is shown as an open question.
  if questions=$(timeout 10 gh api 'repos/{owner}/{repo}/issues?labels=duvida-rn&state=open&per_page=20' \
      --jq 'if type == "array" then .[] | select(.pull_request == null) | "  #\(.number) \(.title)" else empty end' \
      2>/dev/null) && [ -n "$questions" ]; then
    echo "- Open rule questions (label duvida-rn; do not implement what depends on them):"
    echo "$questions"
  fi
fi
exit 0
