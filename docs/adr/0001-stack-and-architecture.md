# ADR 0001 — Stack and architecture

[Português](0001-stack-and-architecture.pt-BR.md)

- Status: accepted
- Date: 2026-12-01

## Context

CLAUDE.md proposed an initial stack and asked for confirmation before the first commit.

## Decision

The stack in the "Stack" section of CLAUDE.md is confirmed: Python 3.12 with uv, FastAPI,
PostgreSQL with SQLAlchemy 2 and Alembic, Pydantic v2, pypdf or pdfplumber and python-docx,
Presidio with spaCy (pt and en), lingua, WeasyPrint, pytest with Hypothesis, ruff, mypy and
import-linter in the backend; React with Vite, TypeScript and react-i18next in the frontend.
LLM, web search and email providers sit behind ports, chosen by environment variable.

The architecture is the Clean Architecture described in CLAUDE.md. The contracts between layers
are checked in CI by import-linter (`backend/pyproject.toml`) and by the tests in
`backend/tests/architecture/` (a domain with only the standard library, without I/O, clock or
randomness).

Runtime dependencies are added with `uv add` in the stage that needs them, not before.

## Consequences

- Replacing a part of the stack requires a new ADR that supersedes this one.
- mypy runs with maximum strictness on `domain` and `ports`, and in default mode on the rest.
