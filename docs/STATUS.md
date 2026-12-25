# Gradus status

Updated on 2026-12-25 from GitHub. Up to 30 lines; the status of each task lives in `docs/plan/`.

## On main

- Stage 01 (pure domain): 27 of 28 tasks done. Only 01.27 is left, blocked by the `MAX_PALAVRAS_ITEM_LISTA` entry in section 13 of the rules.
- Stage 02 (matrices and references): 02.1 to 02.6 and 02.13 done (02.6 in #79, 02.13 in #76). 02.7 waits for the CBO CSVs and the ESCO package that the author downloads by hand; 02.8 to 02.11 follow it.
- Stage 03 (test set): started. 03.1 (synthetic personal data, #81) is done.
- Stage 07 (plan and web search): 07.1, 07.7, 07.8, 07.18 to 07.21 done on `main` (07.1's four fields wait in #99); 07.9 in #101, 07.3 in #103, 07.16's test in #104.
- Stages 04, 05, 06 and 08 to 14: not started. There is no API, persistence or frontend yet beyond `frontend/src/i18n/`.
- The stage files are in English under `docs/plan/stage-NN-*.md` since #89.
- Merged on 2026-12-23: #65 (Trama adoption), #76, #78 (01.21), #79, #80 (01.26), #81, #82, #83, #84 (README cover), #85 (MIT license), #86 and #87.
- CI on `main` is green (Backend, Frontend, Traceability).

## Next step

Open stack, green, merge in this order: #99 (brings #98, the #93 fields, to `main`), #101 (07.9), #103 (07.3), #104 (07.16 test), then this STATUS PR. Then 07.10 (forbidden terms content), 07.23 (link checker) or 07.5 (assembly, after 07.2).

## Blockers

- 02.7 waits for the author to download the CBO from `cbo.mte.gov.br` and the ESCO package; 02.8 to 02.11 and 03.2 depend on it.
- 01.27 waits for `MAX_PALAVRAS_ITEM_LISTA` in section 13 of the rules.
- Open rule question: #102 (RN-604 adjustments after a goal change, and the tie-break). 07.8's questions are in #96.

## Trama

- Adopted on 2026-12-23 (#65). Still open: the owner creates the first release tag on trama, installs the plugin and the CLI from it, and approves the spec (the new `docs/business-rules.md` hash from #93) in their own terminal with `trama approve spec docs/spec/02-rules.md`.
