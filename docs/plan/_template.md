# Stage NN — Title

> Origin: CLAUDE.md, "Implementation order", item NN.
> Status: PENDING <!-- PENDING | IN_PROGRESS | DONE -->

## Goal

One or two sentences: what exists at the end of the stage that did not exist before.

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-xxx | ... | yes / partial (the rest in stage MM) |

## Depends on

- Stage MM (reason) · or "none".

## Deliverables

Files and folders created or changed (paths from the "Structure" section of CLAUDE.md).

## Tasks

Each task becomes a `stage-NN/<id>-<slug>` branch and a PR. Execution order from top to bottom.
Code names (files, functions, tests, rule names) are the names of `docs/business-rules.md`.

- [ ] **NN.1 Short title** · RN-xxx, RN-yyy · Size S/M/L · Depends on: —
  - Test first: `test_rnxxx_<step>_<behavior>` (what the test proves).
  - Implementation: files and functions.
  - Done when: a verifiable criterion (a command that passes, a metric, a file that exists).

## Technical decisions

Implementation choices this stage has to make that are not in the RN. The ones that are hard to
undo become an ADR in `docs/adr/`.

## Risks

What can go wrong and how the stage reduces the risk.

## Open questions about the rules

Ambiguities, gaps or conflicts found in the RN. **Do not resolve them here**: the stage's
questions go together, as a checklist, into one `duvida-rn` issue for the stage, and each one
blocks only the tasks listed.

- **Q-NN-1** (RN-xxx): an objective question. Possible options. Blocked tasks: NN.k.
