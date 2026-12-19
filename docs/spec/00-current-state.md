# Estado atual (adoção)

Mapa do Gradus na adoção da Trama (18/12/2026), sem mudar código do app, como pede o modo de adoção da Trama. O estado do dia a dia continua em `docs/ESTADO.md`.

## Stack

Hoje: Python 3.12 com uv, pacote `backend/src/gradus` com Pydantic v2 e PyYAML; `frontend/` só tem `src/i18n/`. Previsto no ADR 0001, e adicionado na etapa que precisar: FastAPI, PostgreSQL com SQLAlchemy 2 e Alembic, Presidio; frontend React + Vite + TypeScript.

## Checagem

`cd backend && uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run lint-imports`

## Testes

pytest com Hypothesis, ruff, mypy (strict no domínio) e import-linter em `backend/`. O hook Stop roda as checagens ao fim da sessão.

## Fontes da verdade

- `docs/regras-de-negocio.md`: regras de negócio (RN-xxx)
- `CLAUDE.md`, seção "Regras de ouro": os não negociáveis, que citam as RN de cada um
- `docs/adr/0001-stack-and-architecture.pt-BR.md`: decisão de stack e arquitetura
- Plano: `docs/plano/` (tarefas por etapa; índice em `docs/plano/README.md`).

## Skills e hooks do projeto

`planejar`, `proxima-tarefa`, `implementar-rn`, `verificar`; subagentes `planejador-etapa`, `revisor-rn`, `guardiao-privacidade`; hooks em `.claude/hooks/`.

## Lacunas conhecidas

O `frontend/` ainda não tem `package.json`, então a checagem cobre só o backend. O estado do dia (tarefa em curso, PRs abertos) fica em `docs/ESTADO.md`.
