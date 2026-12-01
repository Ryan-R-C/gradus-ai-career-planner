---
name: verificar
description: Roda todas as checagens do Gradus (testes, lint, formatação, mypy, contratos de arquitetura, rastreabilidade e, quando a mudança pede, a avaliação com metas zero). Use antes de dar qualquer tarefa por concluída e antes de abrir PR.
---

# /verificar

Rode tudo e só declare sucesso se tudo passar. Corrija o que falhar; não enfraqueça teste,
regra de lint ou conferência de evidência para passar.

## Backend

```bash
cd backend
uv sync --frozen
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run lint-imports
uv run pytest -q
```

## Matrizes

Se existir `backend/src/gradus/adaptadores/matrizes/__main__.py`:

```bash
uv run python -m gradus.adaptadores.matrizes
```

## Frontend

Se existir `frontend/package.json`: `npm ci && npm run lint && npm run typecheck && npm test`
(use os scripts que existirem no package.json).

## Rastreabilidade

```bash
python3 scripts/rastreabilidade_rn.py           # o plano cobre toda RN
python3 scripts/rastreabilidade_rn.py --codigo  # informativo
```

## Avaliação (RN-905)

Se a mudança tocou anonimização, evidência, avaliação, lacunas, classificação, plano, prompts
ou matrizes, e `backend/avaliacao/rodar.py` já existe:

```bash
cd backend && uv run python -m avaliacao.rodar
```

Nenhuma métrica com meta 0 (RN-904) pode passar de 0. Se a avaliação precisar de chave de LLM
que não está no ambiente, diga isso no PR em vez de pular em silêncio.

## Resposta

Uma linha por checagem (passou / falhou e por quê). Nada de "deve passar": rode.
