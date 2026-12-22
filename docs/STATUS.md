# Gradus status

Updated on 2026-12-19. Up to 30 lines; the status of each task lives in `docs/plano/`.

## On main

- Stage 01 (pure domain): in progress. Which tasks are left is marked in `docs/plano/etapa-01-dominio-puro.md` (the `- [x]` comes with each task's PR), not here.
- Stage 02 (matrices and references): 02.1 to 02.5 done. 02.7 is blocked by network access to the official domains (#18).
- Stages 03 to 14: not started. There is no API, persistence, evaluation or frontend yet beyond `frontend/src/i18n/`.
- Agent tooling and conventions are in English since 2026-12-19 (`CLAUDE.md`, "Conventions"); the stage files are still in Portuguese until the follow-up in `CLAUDE.md`, "The plan".

## Next step: the merge order from the 2026-12-18 review

1. #64: 01.15 and 01.16 (classification by the target matrix). Goes in first.
2. #62: 01.18. Keep only this one; the other versions of 01.18 are dropped.
3. #59 (01.23), after it is fixed as the review asked.
4. #56 (01.17), redone on top of #64.
5. 01.20 and 01.21 redone from `main`; then 01.24 redone.

The review recommends closing #58 (it carries #57's 01.18) and #60 (it came out of order). Do not start another stage 01 task before these items. The open PRs change with each merge: check GitHub before starting.

## Blockers

- 02.7 depends on network access (#18); 02.11 depends on 02.7.
- Translating and renaming the stage files (to `docs/plan/stage-NN-*.md`) waits for the open stage-01 PRs to merge.

## Trama

- Adopted on 2026-12-18 (the `trama-agent` plugin PR). Still open: the owner creates the `trama-agent-v0.1.1` tag on trama, installs the plugin and the CLI from it, and approves the spec in their own terminal with `trama approve spec docs/spec/02-rules.md`.
