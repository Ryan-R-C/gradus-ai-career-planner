# Gradus status

Updated on 2026-12-31 from GitHub. Up to 30 lines; the status of each task lives in `docs/plan/`, the working memory in `.claude/MEMORY.md`.

## On main (tasks done / total)

- Stage 01 (pure domain) 28/29: 01.27 waits for `MAX_PALAVRAS_ITEM_LISTA` in section 13. Stage 02 (matrices) 7/12: 02.7 waits for the CBO and ESCO downloads. Stage 03 (test set) 1/9.
- Stage 04 (reading and anonymization) 4/17: 04.1 to 04.4; 04.6 partial (#127, lingua). Stage 05 (LLM adapter) 3/15: 05.1 to 05.3 (#128). Stage 07 (plan) 13/34.
- Stages 06 and 08 to 14: not started. CI on `main` is green.

## Open stack, all green and without conflict; merge in this order

1. #130 (04.5 PDF) · 2. #132 (04.7 anonymizer base) · 3. #135 (04.8 phone and documents) · 4. #136 (04.10 links)
5. #137 (04.12 the person's name) · 6. #138 (04.9 address, CEP, birth date, age) · 7. #139 (04.13 `prepare_resume`, partial: #117)
8. #142 (04.14 messages) · 9. #143 (CLAUDE.md: stacked PRs, worktrees, `.claude/MEMORY.md`) · 10. this STATUS PR.
After each merge, the next PR's base moves to `main`.

## Next step

04.11 (proof domains, data only, the author reviews). 04.15 and 04.16 need 03.2 (after 02.7); 04.17 waits for #116; 04.18 needs 04.15 and 04.16.

## Blockers and questions for the author

- 02.7: the author downloads the CBO CSVs and the ESCO package; 02.8 to 02.11 and 03.2 follow.
- Open rule questions: #102, #108, #112, #113, #116, #117, #121, #129, #131, #133, #134, #140 (message language), #141 (resume without a name).

## Trama

- Adopted on 2026-12-23 (#65). The owner approves the spec in their own terminal: `trama approve spec docs/spec/02-rules.md`.
