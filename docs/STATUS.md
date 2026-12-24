# Gradus status

Updated on 2026-12-24 from GitHub. Up to 30 lines; the status of each task lives in `docs/plan/`.

## On main

- Stage 01 (pure domain): 27 of 28 tasks done. Only 01.27 is left, blocked by the `MAX_PALAVRAS_ITEM_LISTA` entry in section 13 of the rules.
- Stage 02 (matrices and references): 02.1 to 02.6 and 02.13 done (02.6 in #79, 02.13 in #76). 02.7 waits for the CBO CSVs and the ESCO package that the author downloads by hand; 02.8 to 02.11 follow it.
- Stage 03 (test set): started. 03.1 (synthetic personal data, #81) is done.
- Stage 07 (plan and web search): 07.7 (#83), 07.18 (#86), 07.19 (#87) and 07.21 (#82) done; 07.20 waits in #92.
- Stages 04, 05, 06 and 08 to 14: not started. There is no API, persistence or frontend yet beyond `frontend/src/i18n/`.
- The stage files are in English under `docs/plan/stage-NN-*.md` since #89.
- Merged on 2026-12-23: #65 (Trama adoption), #76, #78 (01.21), #79, #80 (01.26), #81, #82, #83, #84 (README cover), #85 (MIT license), #86 and #87.
- CI on `main` is green (Backend, Frontend, Traceability).

## Next step

Open stack, green, merge in this order: #92 (brings #88 and #90, 07.20, to `main`), then #94 (07.1, plan entities). Then 07.8 (safeguards for generated text, on 07.1) or 07.23 (link checker).

## Blockers

- 02.7 waits for the author to download the CBO from `cbo.mte.gov.br` and the ESCO package; 02.8 to 02.11 and 03.2 depend on it.
- Open rule questions: #77 (items outside the horizon; plan assembly needs it) and #93 (the five `Plan`/`PlanItem` extensions of 07.1 that section 4 does not name).
- 01.27 waits for `MAX_PALAVRAS_ITEM_LISTA` in section 13 of the rules.

## Trama

- Adopted on 2026-12-23 (#65). Still open: the owner creates the first release tag on trama, installs the plugin and the CLI from it, and approves the spec in their own terminal with `trama approve spec docs/spec/02-rules.md`.
