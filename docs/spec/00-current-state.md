# Estado atual (adoção)

Mapa do Gradus na adoção da Trama (18/12/2026), sem mudar código do app (RN-802 e RN-804). O estado do dia a dia continua em `docs/ESTADO.md`.

## Stack

Python 3.12 com uv, FastAPI, PostgreSQL com SQLAlchemy 2 e Alembic, Pydantic v2, Presidio; frontend React + Vite + TypeScript.

## Checagem

`cd backend && uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run lint-imports`

## Testes

pytest com Hypothesis, ruff, mypy (strict no domínio) e import-linter em `backend/`. O hook Stop roda as checagens ao fim da sessão.

## Fontes da verdade

- `docs/regras-de-negocio.md`: regras de negócio (RN-xxx) e regras de ouro
- `docs/adr/0001-stack-and-architecture.pt-BR.md`: decisão de stack e arquitetura
- Plano: `docs/plano/` (tarefas por etapa; índice em `docs/plano/README.md`).

## Skills e hooks do projeto

`planejar`, `proxima-tarefa`, `implementar-rn`, `verificar`; subagentes `planejador-etapa`, `revisor-rn`, `guardiao-privacidade`; hooks em `.claude/hooks/`.

## Lacunas conhecidas

A main precisa do PR #64 antes do #63. A tarefa 01.18 tem três tentativas; a válida ainda não entrou.
