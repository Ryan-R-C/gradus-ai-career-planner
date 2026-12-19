## What changes

<!-- One or two sentences. -->

## Plan and rules

- Plan task: <!-- e.g.: 01.3 (docs/plano/etapa-01-...md) -->
- Rules implemented: <!-- e.g.: RN-304, RN-303 -->
- Issues: <!-- Closes #N / Related to #N -->

## Checks

- [ ] Tests written first, with the rule ID in the name (`test_rnXXX_...`)
- [ ] `/verify` passed (pytest, ruff, mypy, lint-imports, traceability)
- [ ] Review by the `rule-reviewer` subagent with no pending findings
- [ ] Review by `privacy-guardian` (if it touches text from the person, an LLM, persistence, logs or the API)
- [ ] Evaluation with no zero-target metric above 0 (if it touches anonymization, evidence, gaps, classification, the plan, prompts or matrices)
- [ ] No invented fact (URL, certification, CBO/ESCO, formal requirement, salary)
- [ ] Task ticked `- [x]` in its stage file in this PR (only this PR's task), and `docs/STATUS.md` updated if the stage is done
- [ ] If a rule changed: `docs/business-rules.md` and `docs/regras-de-negocio.md` changed together

## Left out

<!-- Open questions filed as duvida-rn issues, known limitations. -->
