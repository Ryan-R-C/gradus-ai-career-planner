# Current state (adoption)

A map of Gradus at its Trama adoption (2026-12-18), without changing the app's code, as Trama's adoption mode asks. The day-to-day status stays in `docs/STATUS.md`.

## Stack

Today: Python 3.12 with uv, the `backend/src/gradus` package with Pydantic v2 and PyYAML; `frontend/` only has `src/i18n/`. Planned in ADR 0001, and added in the stage that needs it: FastAPI, PostgreSQL with SQLAlchemy 2 and Alembic, Presidio; a React + Vite + TypeScript frontend.

## Check

`cd backend && uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run lint-imports`

## Tests

pytest with Hypothesis, ruff, mypy (strict in the domain) and import-linter in `backend/`. The Stop hook runs the checks at the end of the session.

## Sources of truth

- `docs/business-rules.md`: business rules (RN-xxx), the source; `docs/regras-de-negocio.md` is its Portuguese translation
- `CLAUDE.md`, "Golden rules" section: the non-negotiables, which cite the RN of each one
- `docs/adr/0001-stack-and-architecture.md`: stack and architecture decision
- Plan: `docs/plano/` (tasks by stage; index in `docs/plano/README.md`).

## Project skills and hooks

`plan`, `next-task`, `implement-rule`, `verify`; subagents `stage-planner`, `rule-reviewer`, `privacy-guardian`; hooks in `.claude/hooks/`. (At adoption they still had Portuguese names; they were renamed on 2026-12-19.)

## Known gaps

`frontend/` has no `package.json` yet, so the check covers only the backend. The day's status (task in progress, open PRs) lives in `docs/STATUS.md`.
