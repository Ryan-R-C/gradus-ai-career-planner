---
name: next-task
description: Takes the next free task of the plan in docs/plan/, implements it with TDD on its own branch, goes through the checks and the reviewers and opens the PR. Use to move Gradus development forward autonomously, one task at a time.
argument-hint: "[task id, e.g.: 01.3; empty = the next free one]"
---

# /next-task

> **GitHub only through REST.** In Claude Code cloud sessions GitHub's GraphQL is unavailable,
> and `gh pr create`, `gh pr list`, `gh issue create` and `gh issue list` depend on it. Use
> `gh api` with the commands below (they also work in GitHub Actions):
>
> ```bash
> # Open PRs and their branches
> gh api 'repos/{owner}/{repo}/pulls?state=open&per_page=100' --jq '.[] | "#\(.number) \(.head.ref) \(.title)"'
> # Open rule question issues
> gh api 'repos/{owner}/{repo}/issues?labels=duvida-rn&state=open' --jq '.[] | "#\(.number) \(.title)"'
> # Open a rule question issue (body with the sections of .github/ISSUE_TEMPLATE/rule-question.yml)
> gh api repos/{owner}/{repo}/issues -f title='[RN-xxx] ...' -F body=@/tmp/question.md -f 'labels[]=duvida-rn'
> # Open a PR (body following .github/pull_request_template.md)
> gh api repos/{owner}/{repo}/pulls -f title='...' -f head="$(git branch --show-current)" -f base=main -F body=@/tmp/pr.md
> # CI status of the branch's last commit
> gh api "repos/{owner}/{repo}/commits/$(git rev-parse HEAD)/check-runs" --jq '.check_runs[] | "\(.name): \(.status) \(.conclusion)"'
> ```

## 1. Choose

If `$ARGUMENTS` has an id, use that task. Otherwise, in `docs/plan/README.md` and the
`stage-*.md` files, take the
**first `- [ ]` task** that:

- belongs to the stage in progress (or to the next one, if the current one is done);
- has its dependencies done (`- [x]` on `origin/main`, or in an open PR of the stack the new branch is based on);
- is not blocked by an open `duvida-rn` issue;
- has no open PR (look for the id in the branch or the title of the open PRs, with the command
  above; older branches are named `etapa-NN/...`, newer ones `stage-NN/...`).

If none is free, stop and say which `duvida-rn` issues are holding the work.

## 2. Prepare

```bash
# one worktree per task, from the last open PR of the stack (origin/main when none is open)
git fetch origin && git worktree add -b stage-NN/<id>-<slug> <scratchpad>/wt/<id> origin/<base>
cd <scratchpad>/wt/<id>/backend && uv sync --locked
```

The PR's base is that same branch, and its first line gives the merge order (`CLAUDE.md`, "Stacked PRs").

Read the task, the RN it cites (full text in `docs/business-rules.md`) and the code it touches.

## 3. TDD

1. Write the tests the task names (`test_rnXXX_...`, the rest of the name in English), covering the happy path, the RN's edges and,
   when the rule is numeric or about allocation, a Hypothesis property.
2. Run them and watch them fail for the right reason.
3. Implement the minimum to pass, with the RN in the docstring. Use the names of
   `docs/business-rules.md`, which are the code's names (`docs/glossary.md` maps the Portuguese
   ones).
4. Refactor with the tests green.

If, midway, the RN turns out to be ambiguous or conflicting: **do not invent**. Open an issue
with the "Rule question" template (issue command above), mark the task in the plan with
`(blocked by #N)`, commit whatever is independent and go back to step 1.

## 4. Verify and review

1. Run `/verify` until everything passes.
2. Ask, in parallel, the `rule-reviewer` subagent and, if the task touches text from the person,
   an LLM, persistence, logs or the API, `privacy-guardian` for a review.
3. Fix the valid findings. A finding that depends on a decision by the author becomes a
   `duvida-rn` issue.

## 5. Deliver

1. Mark the task as `- [x]` in the stage file, in this same PR (the mark reaches `main` with the
   merge; do not open a PR just to tick it and do not tick another PR's task). If the whole stage
   is done, change its status and update `docs/STATUS.md` (up to 30 lines).
2. Commit following `type(scope): summary (RN-xxx)`, in English, for example
   `feat(domain): accepted level by the lowest ceiling (RN-304)`.
3. `git push -u origin HEAD` and open the PR with the command above, the body following the
   repository's template, in English. Never merge: the author reviews and merges.
4. Follow CI (check-runs command above) and fix whatever fails on the same branch.
5. Answer in a few lines: the task, the PR, what was left out and the next free task.
