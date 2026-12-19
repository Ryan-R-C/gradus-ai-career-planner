---
name: plan
description: Creates or redoes the Gradus development plan in docs/plano/, with stage-planner subagents working in parallel in a worktree, and opens a PR with the plan. Use when docs/plano/README.md does not exist, when the author asks for replanning or after a large change in the rules.
argument-hint: "[stages to (re)plan, e.g.: 7-9; empty = all pending ones]"
---

# /plan

Plan the stages requested in `$ARGUMENTS` (empty: every stage of the "Implementation order" in
CLAUDE.md that is not done yet). The plan is executed later by `/next-task`, without you
around, so it has to be concrete.

New and replanned stage files are written in English (`docs/plano/_modelo.md` is the template).
The existing stage files are still in Portuguese; `CLAUDE.md`, "The plan", says how they will be
translated. Do not translate a stage you were not asked to replan.

## 1. Prepare the worktree

```bash
git fetch origin
DATE=$(date +%Y-%m-%d)
git worktree add .worktrees/plan-$DATE -b plan/$DATE origin/main
```

Every plan file is written in `.worktrees/plan-$DATE/docs/plano/`. The worktree isolates the
planning from whatever is in progress in the main checkout.

## 2. Read the context

Read `CLAUDE.md`, `docs/business-rules.md`, `docs/plano/_modelo.md`, the current plan (if any),
`docs/adr/` and the `duvida-rn` issues (open and closed: the author's answers in the comments
count as decisions; do not contradict them):

```bash
gh api 'repos/{owner}/{repo}/issues?labels=duvida-rn&state=all&per_page=100' --jq '.[] | "#\(.number) [\(.state)] \(.title)"'
gh api repos/{owner}/{repo}/issues/N/comments --jq '.[].body'
```

Always use `gh api` (REST): GitHub's GraphQL is unavailable in cloud sessions, so `gh issue ...`
and `gh pr ...` fail there.

## 3. Split and dispatch in parallel

Group the stages into 3 to 5 batches of similar size, keeping together the ones that depend
heavily on each other. For the 14 stages, a good starting point is: 1–2, 3–6, 7–9, 10–14.

Launch **one `stage-planner` subagent per batch, all in the same message**, so they run in
parallel. Each request states: the absolute path of the worktree, the batch's stages, what
already exists in the code and the decisions already made in `duvida-rn` issues.

## 4. Consolidate

When they all return:

1. Read each stage file and fix inconsistencies between batches (dependencies, file names,
   duplicated or orphan tasks).
2. Write `docs/plano/README.md` with: how the plan is executed (the `/next-task` flow), the table
   of stages (number, title, status, dependencies, file), the critical path, and the
   consolidated list of open questions.
3. Run `python3 scripts/rn_traceability.py` in the worktree. Every RN must appear in some stage;
   fix it until it exits with code 0.

## 5. Publish

Before the PR, write its body to `/tmp/plan-summary.md`, following
`.github/pull_request_template.md`: under "What changes", the (re)planned stages and the number
of tasks in each; under "Plan and rules", the output of `python3 scripts/rn_traceability.py`;
under "Left out", the open questions that block the start (stage 1's first).

```bash
cd .worktrees/plan-$DATE
git add docs/plano && git commit -m "docs(plan): development plan ($DATE)"
git push -u origin plan/$DATE
gh api repos/{owner}/{repo}/pulls -f title="Development plan ($DATE)" \
  -f head=plan/$DATE -f base=main -F body=@/tmp/plan-summary.md
```

Create **one `duvida-rn` issue per stage** that has new questions, with the labels `duvida-rn`
and `etapa-NN` (the label names are historical and stay as they are), the full text of the
questions as a checklist (`- [ ] **Q-NN-k** ...`) and instructions for the author to answer
citing the ID; write the body to `/tmp/questions-stage-NN.md` before the command below. Cite the
issue number at the top of each stage's "Open questions" section and in the plan README's
table. Questions that already have an issue are not repeated.

```bash
gh api repos/{owner}/{repo}/issues -f title='[stage-NN] Rule questions: <title> (K questions)' \
  -F body=@/tmp/questions-stage-NN.md -f 'labels[]=duvida-rn' -f 'labels[]=etapa-NN'
```
Then: `git worktree remove .worktrees/plan-$DATE`.

## 6. Report

A short answer: the PR link, the number of stages and tasks, the open questions that block the
start (stage 1's first) and the next step.
