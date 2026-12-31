---
name: implement-rule
description: Implements one specific Gradus business rule (RN-xxx) test first and with traceability. Use when the request cites an RN by its ID, for example "@claude /implement-rule RN-510".
argument-hint: "RN-xxx [RN-yyy ...]"
---

# /implement-rule $ARGUMENTS

1. Read in `docs/business-rules.md` the full text of each requested rule, the rules it cites and
   the section 13 parameters it uses. Find in `docs/plan/` the task that cites the rule and note
   its id (e.g.: `01.9`) and its stage (`NN`). Check, as in step 1 of `/next-task`, that its
   dependencies are on `main` (or in an open PR of the stack you branch from) and that it has no open PR (if it has one, continue on that PR's
   branch). If no plan task covers the rule, stop and say so: no plan task, no code.
2. If the rule is ambiguous, incomplete or conflicts with another rule or with the code, stop:
   open a `duvida-rn` issue with the sections of the "Rule question" template (through `gh api`,
   as in `/next-task`) and answer with the link.
3. Create the task's branch following the plan's pattern, `stage-NN/<task-id>-<slug>` (the id
   found in step 1, e.g.: `stage-01/01.9-accepted-level`), from the branch of the last open PR of
   the stack (`origin/main` when none is open), in its own worktree if you are not on it yet:
   `git fetch origin && git worktree add -b stage-NN/<task-id>-<slug> <scratchpad>/wt/<task-id> origin/<base>`.
   If the task already has a branch (including an older `etapa-NN/...` one), use that branch.
4. Write the tests first, one per step or condition of the rule, in the format
   `test_rnXXX_<step>_<behavior>`, covering the edges (equal, zero, maximum, empty). For numeric
   rules, a Hypothesis property test.
5. Implement in the right layer (a pure rule goes in the domain), with the RN in the docstring
   and the parameters coming from `config.py`. Use the names of `docs/business-rules.md`, which
   are the code's names (`docs/glossary.md` maps the Portuguese ones; if a name is missing, add
   its row to both versions of the glossary).
6. Run `/verify` until everything passes. Ask, in parallel, the `rule-reviewer` subagent and,
   if the change touches text from the person, an LLM, persistence, logs or the API,
   `privacy-guardian` for a review. Fix the valid findings (a finding that depends on the author
   becomes a `duvida-rn` issue) and follow step 5 of `/next-task` to deliver: the task's `- [x]`
   goes in its own PR.
