#!/usr/bin/env bash
# SessionStart: prepara o ambiente (só em sessões na nuvem) e dá contexto ao Claude.
# O que este script imprime em stdout entra no contexto da sessão.
set -u
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 0

if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  if [ -f backend/pyproject.toml ] && command -v uv >/dev/null 2>&1; then
    (cd backend && uv sync --frozen -q) >/dev/null 2>&1 \
      || echo "Aviso: 'uv sync' falhou no backend; rode-o antes dos testes."
  fi
  if [ -f frontend/package-lock.json ]; then
    (cd frontend && npm ci --silent) >/dev/null 2>&1 \
      || echo "Aviso: 'npm ci' falhou no frontend."
  fi
  if [ -f backend/alembic.ini ] && command -v docker >/dev/null 2>&1; then
    docker compose up -d db >/dev/null 2>&1 \
      || echo "Aviso: não consegui subir o PostgreSQL com 'docker compose up -d db'."
  fi
fi

echo "## Contexto do Gradus (hook SessionStart)"
# Em HEAD destacado, `git branch --show-current` sai vazio: mostra o commit.
branch=$(git branch --show-current 2>/dev/null)
[ -n "$branch" ] || branch="(HEAD destacado em $(git rev-parse --short HEAD 2>/dev/null || echo '?'))"
echo "- Branch atual: $branch"
echo "- Estado (docs/ESTADO.md):"
head -n 40 docs/ESTADO.md 2>/dev/null | sed '/^$/d; s/^/  /'

if [ ! -f docs/plano/README.md ]; then
  echo "- Ainda não há plano de desenvolvimento em docs/plano/. Antes de escrever código, rode /planejar."
else
  echo "- Plano de desenvolvimento: docs/plano/README.md. Para seguir sozinho, use /proxima-tarefa."
fi

if command -v gh >/dev/null 2>&1; then
  # REST, não GraphQL: o GraphQL do GitHub não está disponível nas sessões na nuvem.
  # Sem acesso (sem token, sem rede, repositório errado), o gh sai com código != 0 ou devolve
  # um objeto de erro em vez de uma lista: nesses casos nada é mostrado como dúvida.
  if duvidas=$(timeout 10 gh api 'repos/{owner}/{repo}/issues?labels=duvida-rn&state=open&per_page=20' \
      --jq 'if type == "array" then .[] | select(.pull_request == null) | "  #\(.number) \(.title)" else empty end' \
      2>/dev/null) && [ -n "$duvidas" ]; then
    echo "- Dúvidas de regra em aberto (não implemente o que depende delas):"
    echo "$duvidas"
  fi
fi
exit 0
