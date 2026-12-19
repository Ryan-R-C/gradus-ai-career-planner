# ADR 0002 — Desenvolvimento conduzido por agentes

[English](0002-agent-driven-development.md)

- Status: aceita
- Data: 01/12/2026

## Contexto

O Gradus é desenvolvido principalmente pelo Claude Code, com o autor revisando. O agente
precisa trabalhar sozinho por longos períodos sem quebrar as regras de ouro do CLAUDE.md.

## Decisão

1. **Plano versionado.** `docs/plano/` guarda o plano por etapa, com tarefas pequenas, RN
   citadas e critério de pronto. É gerado por `/plan`, com subagentes em paralelo numa
   worktree, e revisado pelo autor em PR.
2. **Uma tarefa, um branch, um PR.** `/next-task` escolhe a próxima tarefa livre,
   implementa com TDD, roda `/verify`, passa pelos subagentes `rule-reviewer` e
   `privacy-guardian` e abre o PR. O agente nunca faz merge nem push na `main`.
3. **Dúvida de regra vira issue.** Ambiguidade numa RN não é resolvida pelo agente: vira issue
   `duvida-rn`, bloqueia só as tarefas afetadas e o agente segue com o que for independente.
4. **Guardas automáticas.** Permissões e hooks em `.claude/settings.json`: formatação após cada
   edição, checagens antes de encerrar, bloqueio de segredos, de edição manual de
   `data/references/` e de caso de avaliação sem `synthetic: true`. Editar
   `docs/business-rules.md` ou `docs/regras-de-negocio.md` sempre pede aprovação.
5. **Portões no GitHub.** A `main` só aceita PR com o CI verde. O autor faz o merge.

## Consequências

- O progresso fica visível no plano, nas issues e nos PRs, não só nas conversas.
- O autor precisa responder às issues `duvida-rn` para destravar o trabalho bloqueado.

## Atualização (19/12/2026)

As ferramentas e convenções dos agentes passaram para o inglês: skills, subagentes e hooks
foram renomeados (`/plan`, `/next-task`, `/verify`, `rule-reviewer`, `privacy-guardian`), os
branches de tarefa se chamam `stage-NN/<id>-<slug>`, e `docs/business-rules.md` passou a ser a
fonte das regras, com `docs/regras-de-negocio.md` como tradução. As decisões acima não mudam.
