# Gradus status

Updated on 2026-12-22. Up to 30 lines; the status of each task lives in `docs/plano/`.

## On main

- Stage 01 (pure domain): in progress. Which tasks are left is marked in `docs/plano/etapa-01-dominio-puro.md` (the `- [x]` comes with each task's PR), not here.
- Stage 02 (matrices and references): 02.1 to 02.5 done. 02.7 waits for the CBO CSVs and the ESCO package that the author downloads by hand (#18, Q-02-1).
- Stages 03 to 14: not started. There is no API, persistence, evaluation or frontend yet beyond `frontend/src/i18n/`.
- Agent tooling and conventions are in English since 2026-12-19 (`CLAUDE.md`, "Conventions"); the stage files are still in Portuguese until the follow-up in `CLAUDE.md`, "The plan".

## Next step

The merge order from the 2026-12-18 review is done: #64, #62, #59, #67 (01.17), #69 (01.20) and #71 (01.24) are on `main`, and #55, #56, #57, #58, #60 and #61 are closed. Of that list, 01.21 (weekly schedule) was the last one; #72 was answered on 2026-12-22 (leftover hours of a week are not used), and its PR implements it. Before starting another stage 01 task, check GitHub for open PRs.

## Blockers

- 02.7 waits for the author to download the CBO from `cbo.mte.gov.br` and the ESCO package; 02.11 depends on 02.7.
- #73 (whether a removed gap's RESUME_ADJUSTMENT items leave with it) and #77 (how items that never start in the horizon show in the plan, and items cut below the minimum) block no stage 01 task; plan assembly (stage 7) needs them.
- Translating and renaming the stage files (to `docs/plan/stage-NN-*.md`) waits for the open stage-01 PRs to merge.

## Trama

- Adopted on 2026-12-18 (the `trama-agent` plugin PR). Still open: the owner creates the `trama-agent-v0.1.1` tag on trama, installs the plugin and the CLI from it, and approves the spec in their own terminal with `trama approve spec docs/spec/02-rules.md`.
