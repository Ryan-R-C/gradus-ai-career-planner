---
name: verify
description: Runs every Gradus check (tests, lint, formatting, mypy, architecture contracts, traceability and, when the change calls for it, the evaluation with zero targets). Use before calling any task done and before opening a PR.
---

# /verify

Run everything from the repository root and only declare success if everything passes. Fix
whatever fails; do not weaken a test, a lint rule or the evidence check to make it pass. Each
block runs in a `( ... )` subshell, so the directory goes back to the root at the end of it.

## Backend

The same steps as the Backend job of `.github/workflows/ci.yml`. `CI=1` loads the Hypothesis
`ci` profile (500 examples, in `backend/tests/domain/conftest.py`), as in GitHub Actions.

```bash
(cd backend \
  && uv sync --locked \
  && uv run ruff check . \
  && uv run ruff format --check . \
  && uv run mypy src \
  && uv run lint-imports \
  && CI=1 uv run pytest -q)
```

## Matrices

Only if `backend/src/gradus/adapters/matrices/__main__.py` exists (task 02.6):

```bash
if [ -f backend/src/gradus/adapters/matrices/__main__.py ]; then
  (cd backend && uv run python -m gradus.adapters.matrices)
else
  echo "Matrices: skipped (task 02.6's command does not exist yet)"
fi
```

## Frontend

Only if `frontend/package.json` exists (task 09.10). Scripts missing from `package.json` are
skipped, as in CI:

```bash
if [ -f frontend/package.json ]; then
  (cd frontend \
    && npm ci \
    && npm run lint --if-present \
    && npm run typecheck --if-present \
    && npm test --if-present \
    && npm run build --if-present)
else
  echo "Frontend: skipped (there is no frontend/package.json yet)"
fi
```

## Traceability

At the repository root:

```bash
python3 scripts/rn_traceability.py         # the plan covers every RN (must exit 0)
python3 scripts/rn_traceability.py --code  # informational
```

## Evaluation (RN-905)

If the change touched anonymization, evidence, evaluation, gaps, classification, the plan,
prompts or matrices, and `backend/evaluation/run.py` already exists (task 04.16):

```bash
if [ -f backend/evaluation/run.py ]; then
  (cd backend && uv run python -m evaluation.run)
else
  echo "Evaluation: skipped (backend/evaluation/run.py does not exist yet)"
fi
```

No metric with a target of 0 (RN-904) may go above 0. If the evaluation needs an LLM key that is
not in the environment, say so in the PR instead of skipping it silently.

## Answer

One line per check (passed / failed and why; skipped and why). No "should pass": run it.
