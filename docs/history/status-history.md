# History of the "Current state" of CLAUDE.md

Moved from `CLAUDE.md` on 2026-12-18 without changing its content, and translated to English on
2026-12-19. Today's status lives in `docs/STATUS.md`.

- 2026-11-30: product decisions and business rules (v1.0) closed.
- 2026-12-01: repository created and set up for agent-driven development (stack confirmed,
  architecture contracts in CI, hooks, skills and subagents). Development plan in `docs/plano/`,
  under review in its PR. No domain code yet. Next step: stage 1, after the plan is merged.
- 2026-12-04: stages 1 and 2 in progress (see `docs/plano/`). The code started being written in
  English, with the rules ↔ code glossary in `docs/glossary.md`; README, ADRs and business rules
  get pt-BR and en-US versions.
- 2026-12-19: agent tooling and conventions switched to English: `CLAUDE.md`, skills
  (`/plan`, `/next-task`, `/verify`, `/implement-rule`), subagents (`stage-planner`,
  `rule-reviewer`, `privacy-guardian`), hooks, templates, commits and PRs. `docs/business-rules.md`
  became the source of the rules and `docs/regras-de-negocio.md` its translation; `dados/` became
  `data/`, `docs/ESTADO.md` became `docs/STATUS.md` and `docs/memoria/` became `docs/history/`.
