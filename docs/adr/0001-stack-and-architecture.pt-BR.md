# ADR 0001 — Stack e arquitetura

[English](0001-stack-and-architecture.md)

- Status: aceita
- Data: 01/12/2026

## Contexto

O CLAUDE.md propôs uma stack inicial e pediu confirmação antes do primeiro commit.

## Decisão

Fica confirmada a stack da seção "Stack" do CLAUDE.md: Python 3.12 com uv, FastAPI,
PostgreSQL com SQLAlchemy 2 e Alembic, Pydantic v2, pypdf ou pdfplumber e python-docx,
Presidio com spaCy (pt e en), lingua, WeasyPrint, pytest com Hypothesis, ruff, mypy e
import-linter no backend; React com Vite, TypeScript e react-i18next no frontend.
Provedores de LLM, busca na web e e-mail ficam atrás de portas, escolhidos por variável de
ambiente.

A arquitetura é a Clean Architecture descrita no CLAUDE.md. Os contratos entre camadas são
conferidos no CI pelo import-linter (`backend/pyproject.toml`) e pelos testes em
`backend/tests/architecture/` (domínio só com biblioteca padrão, sem I/O, relógio ou
aleatoriedade).

Dependências de execução entram com `uv add` na etapa que precisar delas, não antes.

## Consequências

- Trocar uma peça da stack exige um novo ADR que substitua este.
- O mypy roda com rigor máximo em `domain` e `ports`, e no modo padrão no resto.
