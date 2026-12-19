---
name: verificar
description: Roda todas as checagens do Gradus (testes, lint, formatação, mypy, contratos de arquitetura, rastreabilidade e, quando a mudança pede, a avaliação com metas zero). Use antes de dar qualquer tarefa por concluída e antes de abrir PR.
---

# /verificar

Rode tudo a partir da raiz do repositório e só declare sucesso se tudo passar. Corrija o que
falhar; não enfraqueça teste, regra de lint ou conferência de evidência para passar. Cada bloco
roda num subshell `( ... )`, então o diretório volta para a raiz ao fim dele.

## Backend

Os mesmos passos do job Backend do `.github/workflows/ci.yml`. `CI=1` carrega o perfil `ci` do
Hypothesis (500 exemplos, em `backend/tests/domain/conftest.py`), como no GitHub Actions.

```bash
(cd backend \
  && uv sync --locked \
  && uv run ruff check . \
  && uv run ruff format --check . \
  && uv run mypy src \
  && uv run lint-imports \
  && CI=1 uv run pytest -q)
```

## Matrizes

Só se existir `backend/src/gradus/adapters/matrices/__main__.py` (tarefa 02.6):

```bash
if [ -f backend/src/gradus/adapters/matrices/__main__.py ]; then
  (cd backend && uv run python -m gradus.adapters.matrices)
else
  echo "Matrizes: pulado (o comando da tarefa 02.6 ainda não existe)"
fi
```

## Frontend

Só se existir `frontend/package.json` (tarefa 09.10). Os scripts que não existirem no
`package.json` são pulados, como no CI:

```bash
if [ -f frontend/package.json ]; then
  (cd frontend \
    && npm ci \
    && npm run lint --if-present \
    && npm run typecheck --if-present \
    && npm test --if-present \
    && npm run build --if-present)
else
  echo "Frontend: pulado (ainda não há frontend/package.json)"
fi
```

## Rastreabilidade

Na raiz do repositório:

```bash
python3 scripts/rn_traceability.py         # o plano cobre toda RN (precisa sair com 0)
python3 scripts/rn_traceability.py --code  # informativo
```

## Avaliação (RN-905)

Se a mudança tocou anonimização, evidência, avaliação, lacunas, classificação, plano, prompts
ou matrizes, e `backend/evaluation/run.py` já existe (tarefa 04.16):

```bash
if [ -f backend/evaluation/run.py ]; then
  (cd backend && uv run python -m evaluation.run)
else
  echo "Avaliação: pulada (backend/evaluation/run.py ainda não existe)"
fi
```

Nenhuma métrica com meta 0 (RN-904) pode passar de 0. Se a avaliação precisar de chave de LLM
que não está no ambiente, diga isso no PR em vez de pular em silêncio.

## Resposta

Uma linha por checagem (passou / falhou e por quê; pulada e por quê). Nada de "deve passar":
rode.
