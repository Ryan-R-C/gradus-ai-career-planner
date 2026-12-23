# Stage 11 — Draft matrix and area change

> Origin: CLAUDE.md, "Implementation order", item 11.
> Status: PENDING

## Goal

The person can write any target role: the code suggests occupations from the local copies, the
person confirms one, and the system uses the equivalent curated matrix or generates a validated
draft matrix, which the person can edit and which appears labeled on every screen and export. Area
changes, including to a role without a curated matrix, use only the target's matrix and have their
own test cases in the evaluation set.

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-103 | Target role without a curated matrix uses a draft matrix | yes |
| RN-104 | Transition type with a draft target or a current role in free text; the type does not change the calculation | partial (base derivation in stage 1) |
| RN-105 | Draft with texts in pt and en | partial (stages 2, 9 and 10) |
| RN-204 | The person's text (typed role, name of an added competency) anonymized before the LLM | partial (anonymizer in stage 4) |
| RN-205 | Anonymizer failure blocks the occupation suggestion and the draft editing | partial (stage 4) |
| RN-207 | Stage 2 messages go through the anonymizer | partial (stage 4) |
| RN-402 | Lexical search, up to `MAX_SUGGESTED_OCCUPATIONS`, the LLM only reorders, confirmation, equivalence with a curated role | yes (base search in 10.1) |
| RN-403 | RN-403 limits applied to the draft according to Q-11-8 | partial (curated ones in stages 2 and 10) |
| RN-404 | Draft validation, with `esco_reference` checked against the local copy | yes (curated ones in stages 2 and 10) |
| RN-406 | Generation, validation, new attempts and error with a curated role suggestion | yes |
| RN-407 | Label on every screen and export, editing by the person, draft only in the account | yes |
| RN-408 | Draft without formal requirements; notice in place of the block | yes (curated ones in stages 7 and 10) |
| RN-409 | Assessment only with the target's matrix; evidence from any area counts | yes |
| RN-410 | The draft's `matrix_id` and `matrix_version` recorded | partial (stages 2, 6 and 12) |
| RN-501 | Assessment against a draft matrix | partial (stages 5 and 6) |
| RN-503 | Gaps recalculated when the person edits the draft | partial (stage 1) |
| RN-514 | Goal change between different matrices, by `id` and by `esco_reference` | partial (change within the same matrix in stage 6) |
| RN-601 | Draft matrix notice at the start of the plan | partial (template in stage 7) |
| RN-605 | The draft's proof types come from `data/default_proof_types.yaml` | partial (stage 7) |
| RN-613 | Export with the draft label | partial (stage 7) |
| RN-803, RN-805, RN-806 | Draft stored in the account, deleted with it and included in "download my data" | partial (stage 8) |
| RN-808 | Occupation explanation and draft texts go through the forbidden terms list | partial (stage 7) |
| RN-811 | Gap map with the draft label | partial (stage 9) |
| RN-812, RN-813 | New texts in pt-BR and en; new screens in WCAG 2.2 AA | partial (stage 9) |
| RN-814 | Draft generation and editing respect the cost pause | partial (stage 8 or 9) |
| RN-901, RN-902, RN-903 | `MIN_AREA_CHANGE_CASES` and `MIN_DRAFT_CASES` synthetic cases, with personas | partial (stages 3 and 10) |
| RN-904, RN-905, RN-908 | Separate metrics for area change and draft; draft prompt version in the report | partial (stages 6, 10 and 13) |

## Depends on

- Stage 10: search in the local copies (10.1, which 11.1 to 11.7 depend on); the six curated
  matrices (10.15), for the area change cases (11.13).
- Stage 2: matrix validator, `References` port and local copies. ESCO needs to bring skills and the
  occupation–skill link; if it does not, 11.3 extends `download_references.py` (RN-405).
- Stage 4: anonymizer.
- Stage 5: LLM adapter with schema, new attempt and prompt version.
- Stage 5: assessment against the matrix (RN-501, task 05.13).
- Stage 6: state machine in the GOAL stage, RN-514 within the same matrix (06.6), full
  `evaluation.run`.
- Stage 7: plan template, RN-605, export (RN-613), forbidden terms filter (RN-808).
- Stage 8: persistence per account, deletion, "download my data" and demo limits.
- Stage 9: goal, gaps, interview, plan and export screens; i18n; accessibility check.

## Deliverables

- `backend/src/gradus/use_cases/set_goal.py`: occupation suggestion and confirmation.
- `backend/src/gradus/use_cases/generate_draft_matrix.py` and `edit_draft_matrix.py` (new).
- `backend/src/gradus/domain/matrix.py`: draft rules (RN-406, RN-407, RN-408).
- `backend/src/gradus/adapters/llm/prompts/`: `reorder_occupations`, `draft_matrix` and
  `added_competency_indicators`, versioned.
- `backend/src/gradus/adapters/persistence/`: draft table per account and Alembic migration.
- `backend/src/gradus/config.py`: `MAX_SUGGESTED_OCCUPATIONS`, `MAX_DRAFT_ATTEMPTS`,
  `MIN_AREA_CHANGE_CASES`, `MIN_DRAFT_CASES` (the ones that do not exist yet).
- `data/default_proof_types.yaml`.
- `frontend/src/`: free-text role and draft editing screens; keys in `pt-BR.json` and `en.json`.
- `backend/evaluation/data/`: area change and draft cases.

## Tasks

Each task becomes a `stage-11/<slug>` branch and a PR. Execution order from top to bottom.

- [ ] **11.1 Occupation suggestion for a free-text role** · RN-402, RN-204, RN-205, RN-207, RN-808, RN-814 · Size M · Depends on: 10.1, stages 4 and 5
  - Test first: `test_rn402_search_returns_at_most_max_suggested_occupations`;
    `test_rn402_search_covers_esco_pt_esco_en_and_cbo`; `test_rn402_llm_only_reorders_search_results`
    (fake LLM that returns a code outside the list, or omits one: the code discards the reordering
    and keeps the lexical order); `test_rn207_typed_role_goes_through_anonymizer_before_llm`;
    `test_rn205_anonymizer_failure_does_not_call_llm_in_suggestion`.
  - Implementation: `set_goal.suggest_occupations(text, language)`, with the search from 10.1;
    `MAX_SUGGESTED_OCCUPATIONS` in `config.py`; `reorder_occupations` prompt that receives only the
    anonymized text and the results and returns, through a schema, the order of the codes and a short
    explanation, filtered by RN-808.
  - Done when: `uv run pytest -k "rn402 or rn207 or rn205"` passes; `uv run lint-imports` passes.

- [ ] **11.2 Occupation confirmation and equivalent curated matrix** · RN-402, RN-103 · Size M · Depends on: 11.1, stage 6
  - Test first: `test_rn402_stage_only_advances_with_confirmed_occupation` (session stays in
    GOAL); `test_rn402_occupation_outside_suggestions_is_refused`;
    `test_rn402_occupation_with_same_references_uses_curated_matrix`;
    `test_rn103_occupation_without_curated_role_goes_to_draft`.
  - Implementation: `set_goal.confirm_occupation(code)`; the suggestions shown stay in the session
    state; the resolution to a curated matrix uses the `references` of the matrices in `data/matrices/`.
  - Blocked by: Q-11-1 (only the equivalence rule and the corresponding test).
  - Done when: the tests pass with fake ports.

- [ ] **11.3 Draft generation by the LLM** · RN-406, RN-105, RN-204, RN-408, RN-814 · Size M · Depends on: 11.2, stage 5
  - Test first: `test_rn406_llm_input_has_only_occupation_dimensions_and_scale` (the assembled prompt
    contains no text from the person: not the typed role, nor the resume, nor messages);
    `test_rn406_confirmed_occupation_brings_description_and_skills_from_local_copy`;
    `test_rn105_draft_has_texts_in_pt_and_en`; `test_rn408_draft_schema_has_no_formal_requirements`.
  - Implementation: versioned `draft_matrix` prompt; Pydantic schema of the output (competencies with
    name and description in pt/en, importance, indicators 1 to 4, `esco_reference` or cross-cutting
    mark, rungs and expected level), with no formal requirements field; temperature 0. If the local
    copy does not have skills and the occupation–skill link, extend
    `backend/scripts/download_references.py` and run it (never edit `data/references/` by hand).
  - Blocked by: Q-11-2 (CBO-only occupation), Q-11-6 (draft rungs).
  - Done when: the tests pass with a fake LLM.

- [ ] **11.4 Draft validation, new attempts and error** · RN-404, RN-406, RN-408, RN-403 · Size M · Depends on: 11.3
  - Test first: `test_rn406_nonexistent_esco_reference_rejects_draft`;
    `test_rn406_cross_cutting_competency_without_reference_is_accepted`;
    `test_rn406_tries_again_up_to_max_draft_attempts`;
    `test_rn406_after_last_failure_shows_error_and_suggests_curated_role`;
    `test_rn408_draft_always_without_formal_requirements`;
    `test_rn404_valid_draft_has_draft_source_and_empty_curation`.
  - Implementation: `domain/matrix.validate_draft(matrix, existing_esco_codes)`, pure (the use case
    passes the set of codes read from the `References` port); attempt loop in
    `generate_draft_matrix`; the code assembles `formal_requirements = []`, `curation = None` and
    `source = DRAFT`. Discards counted in the metrics, without text.
  - Blocked by: Q-11-3 (cross-cutting dimension mark and link with the occupation), Q-11-4 (attempt
    count), Q-11-5 (closest curated role).
  - Done when: the tests pass; `uv run mypy src` passes.

- [ ] **11.5 Default proof types for a draft** · RN-605 · Size S · Depends on: stage 7
  - Test first: `test_rn605_draft_uses_default_proof_types`;
    `test_rn605_default_proof_types_have_name_and_description_in_pt_and_en`.
  - Implementation: `data/default_proof_types.yaml` with generic, area-independent types, in its own
    PR and with review by the author (if stage 7 already created the file, the task only adds the
    draft test). The code fills the draft's `proof_types` with this file; the LLM does not choose.
  - Done when: the tests pass; the author has merged.

- [ ] **11.6 Draft stored only in the person's account** · RN-407, RN-410, RN-803, RN-805, RN-806 · Size M · Depends on: 11.4, stage 8
  - Test first: `test_rn407_draft_is_only_read_by_owner_account`;
    `test_rn407_no_path_writes_draft_to_data_matrices` (architecture test: the curated matrices
    adapter has no write method); `test_rn410_plan_with_draft_records_matrix_id_and_version`;
    `test_rn805_deleting_account_deletes_drafts`; `test_rn806_download_my_data_includes_drafts`.
  - Implementation: draft table per account and Alembic migration; `MatrixRepository` returns the
    curated one from the YAML and the draft from the database, always filtering by account.
  - Done when: `uv run alembic upgrade head` applies the migration; the tests pass.

- [ ] **11.7 Draft editing by the person** · RN-407, RN-503, RN-204, RN-205, RN-207 · Size M · Depends on: 11.6
  - Test first: `test_rn407_added_competency_is_marked_and_without_esco_reference`;
    `test_rn407_invalid_indicators_twice_do_not_add_competency`;
    `test_rn207_added_competency_name_goes_through_anonymizer`;
    `test_rn407_remove_competency_and_change_importance_and_expected_level`;
    `test_rn503_editing_expected_level_recalculates_gaps`;
    `test_rn407_editing_respects_competency_limits`.
  - Implementation: `use_cases/edit_draft_matrix.py`; `added_competency_indicators` prompt
    (receives the anonymized name and description); the code validates the schema and revalidates
    the draft.
  - Blocked by: Q-11-8 (limits after editing and draft version).
  - Done when: the tests pass.

- [ ] **11.8 Plan and export with a draft matrix** · RN-407, RN-408, RN-601, RN-613, RN-812 · Size M · Depends on: 11.6, stage 7
  - Test first: `test_rn601_draft_plan_starts_with_draft_notice`;
    `test_rn408_draft_plan_shows_notice_in_place_of_requirements` (exact pt-BR text from RN-408);
    `test_rn613_pdf_and_markdown_export_of_draft_has_label`;
    `test_rn407_draft_plan_records_draft_matrix_true`.
  - Implementation: plan template and export from stage 7; RN-407 label and RN-408 notice as
    translation keys.
  - Blocked by: Q-11-11 (only the English texts).
  - Done when: the tests pass; the PDF and the Markdown of a synthetic draft plan show the label.

- [ ] **11.9 Area change** · RN-409, RN-104, RN-501 · Size M · Depends on: 11.4, stage 6
  - Test first: `test_rn409_assessment_sends_llm_only_target_matrix`;
    `test_rn409_evidence_from_other_area_supports_target_indicator` (test matrices in `tests/`;
    fake LLM cites an indicator of the target matrix with evidence from another area; level accepted
    by RN-304); `test_rn409_evidence_that_does_not_support_target_indicator_does_not_count`;
    `test_rn104_draft_target_derives_transition_type`;
    `test_rn104_transition_type_does_not_change_gaps_or_hours` (Hypothesis: the same inputs with
    different types give the same gaps, priorities and hours).
  - Implementation: mostly tests; draft area and type derivation according to Q-11-7.
  - Blocked by: Q-11-7 (only the derivation with a draft target or a current role in free text).
  - Done when: the tests pass.

- [ ] **11.10 Goal change between different matrices** · RN-514 · Size M · Depends on: 11.6, stage 6
  - Test first: `test_rn514_kind_and_evidence_kept_by_same_id_across_matrices`;
    `test_rn514_kind_and_evidence_kept_by_same_esco_reference` (curated → draft and back);
    `test_rn514_empty_esco_reference_does_not_match`; `test_rn514_questions_asked_restarts`.
  - Implementation: extend the goal change from stage 6 to different matrices.
  - Blocked by: Q-11-9 (semantics of matching by `esco_reference`) and Q-10-7 (IDs across matrices).
  - Done when: the tests pass.

- [ ] **11.11 Frontend: free-text role, suggestions and confirmation** · RN-402, RN-406, RN-812, RN-813 · Size M · Depends on: 11.2, 11.4, stage 9
  - Test first: `test_rn402_api_suggests_occupations_and_only_accepts_confirmation_among_them`
    (FastAPI); component tests "RN-402: shows only the occupations returned by the API" and "RN-406:
    draft error shows the curated role suggestion".
  - Implementation: routes in `api/`; goal screen with a free-text field, suggestion list,
    confirmation and error; pt-BR and en keys.
  - Done when: `uv run pytest -k rn402` and the frontend tests, lint and build pass; the stage 9
    accessibility check passes on the new screens.

- [ ] **11.12 Frontend: label on every screen and draft editing** · RN-407, RN-811, RN-812, RN-813 · Size M · Depends on: 11.7, 11.8, 11.11
  - Test first: `test_rn407_api_marks_draft_source_in_every_response_with_the_matrix`; component
    test "RN-407: label appears in goal, gaps, interview, plan and export".
  - Implementation: a single label component used on every screen that receives a matrix; editing
    screen (remove and add a competency, change importance and expected level).
  - Done when: the frontend tests, lint and build pass; the accessibility check passes.

- [ ] **11.13 Area change cases** · RN-901, RN-902, RN-903, RN-409, RN-104 · Size L (RN-902 requires `MIN_AREA_CHANGE_CASES` cases at once; a partial set fails the composition test) · Depends on: 11.9, 10.15, stage 3
  - Test first: `test_rn902_set_has_min_area_change_cases`;
    `test_rn104_area_change_case_has_area_change_type_in_label`.
  - Implementation: synthetic cases with a current role in another area (TECHNOLOGY ↔ NURSING and
    OTHER → curated), curated target, half pt and half en; at least one with evidence from another
    area that supports a target indicator and one where it does not; gold label and persona as in
    the stage 10 protocol; review by the author.
  - Blocked by: Q-11-12 (only the count, if cases can count in more than one category).
  - Done when: `uv run pytest -k rn902` passes; `uv run python -m evaluation.run` with no target-0
    metric above 0; the author has merged.

- [ ] **11.14 Cases with a target role without a curated matrix** · RN-901, RN-902, RN-903, RN-406 · Size L (same reason as 11.13, with `MIN_DRAFT_CASES`) · Depends on: 11.4, 11.6, stage 3
  - Test first: `test_rn902_set_has_min_draft_cases`;
    `test_rn902_draft_case_points_to_occupation_existing_in_local_copy`.
  - Implementation: target occupations chosen with `query_references.py` (codes only from the local
    copies); synthetic resumes and personas; gold label in the format Q-11-10 defines.
  - Blocked by: Q-11-10 (gold label format with a generated matrix) and Q-11-12.
  - Done when: as in 11.13.

- [ ] **11.15 Evaluation with area change and draft** · RN-904, RN-905, RN-908 · Size M · Depends on: 11.13, 11.14
  - Test first: `test_rn904_report_separates_area_change_and_draft`;
    `test_rn908_report_records_draft_prompt_version`;
    `test_rn904_draft_attempts_and_failures_counted_without_text`.
  - Implementation: `evaluation/run.py` includes the new cases in all RN-904 metrics, with a
    breakdown by category; for drafts, it records the prompt version and the occupation code.
  - Done when: `uv run python -m evaluation.run` writes a report with the new categories and no
    target-0 metric above 0.

## Technical decisions

- **Draft errors in the log.** If the draft reuses the schema and the error path from 02.2
  (`MatrixFileError`), only the `code` goes to the log: the draft has competencies added by the
  person and text written by the LLM (RN-407), and an ID or key from it is not repository content
  like that of a curated matrix (RN-804).
- **The LLM only reorders:** the reordering is accepted only if it is an exact permutation of the
  codes returned by the search; any other output is discarded and the lexical order applies.
- **Generation with temperature 0**, like RN-501, to reduce variation between runs.
- **One draft per (account, occupation, prompt version)**, reused if the person confirms the same
  occupation again (keeps the edits and avoids cost; RN-814).
- **Draft identifier** generated by the code (prefix `RASCUNHO_` and a UUID), never by the LLM;
  increasing integer version, according to Q-11-8.
- **Pure validation in the domain**, receiving the set of existing ESCO codes; the use case does the
  reading through the `References` port.
- **New use cases** `generate_draft_matrix` and `edit_draft_matrix`, called by `set_goal`.
- **Every API response that carries a matrix reports the `source`**, so the frontend labels it
  without its own logic.

## Risks

- **Generic or invented competencies in the draft.** Mitigation: `esco_reference` checked against
  the local copy, validation, "generated by AI" label and editing by the person.
- **The person's text in the draft prompt.** Mitigation: the 11.3 test on the assembled prompt and
  review by `privacy-guardian`.
- **Unstable evaluation**, because the draft varies between runs. Mitigation: temperature 0, reused
  draft and Q-11-10.
- **Local copy without ESCO skills.** Mitigation: 11.3 extends the collection script (RN-405).
- **Label forgotten on some screen.** Mitigation: `source` in every response and a single component
  (11.12).
- **Overlap with stages 6, 7 and 9** (RN-514, RN-605 and screens). Mitigation: each task says what
  it reuses; if the other stage already delivered it, the task only adds the draft case.

## Open questions about the rules

> Author's answers in issue #12 (one `duvida-rn` issue per stage, with these questions as a
> checklist).

- **Q-11-1** (RN-402): "If the confirmed occupation has the same references as a curated role, the
  curated matrix applies." The confirmed occupation has one code (ESCO or CBO); the curated matrix
  has several. What is "the same references"? Options: (a) the occupation's code is among the
  `references` of the same system in the matrix; (b) equality of all codes (almost never happens);
  (c) (a) plus an ESCO–CBO correspondence, if there is an official source in the local copies. And
  if two curated matrices have the same code? (i) the validator forbids a repeated code across
  curated matrices; (ii) the person chooses between them; (iii) the first one in order applies.
  Blocked tasks: 11.2 (equivalence) and, with answer (i), a new check on the stage 10 matrices.
- **Q-11-2** (RN-406, RN-402): the draft is generated "from the confirmed occupation (description
  and skills from the local copy)" and each competency needs an `esco_reference`. If the person
  confirms an occupation that exists only in the CBO, where do the skills and the ESCO references
  come from? Options: (a) only an ESCO occupation generates a draft; a CBO-only result serves to find
  a curated role; (b) a CBO occupation generates a draft with only cross-cutting competencies;
  (c) the competencies can cite ESCO skills found by lexical search in the local copy, even without
  a link to the occupation; (d) use a CBO–ESCO correspondence, if there is an official source in the
  local copies. Blocked tasks: 11.3 and 11.4 (only for CBO occupations).
- **Q-11-3** (RN-406, section 4): how is a competency marked "as a cross-cutting dimension"? The
  model has `esco_reference: str | None` and `added_by_person`, but no field for this. Options:
  (a) `esco_reference = None` and `added_by_person = false` means cross-cutting; (b) a new field
  `dimensao_transversal` with one of the five dimensions of the glossary; (c) a reserved value in
  `esco_reference`. And does the `esco_reference` need to be a skill **linked to the confirmed
  occupation**, or is it enough for it to exist in the local copy? Blocked tasks: 11.4 (mark and
  check).
- **Q-11-4** (RN-406, CLAUDE.md "Conventions"): "the LLM tries again up to `MAX_DRAFT_ATTEMPTS`
  times". With the value 2, is it 2 attempts in total or 1 + 2 = 3? And does the generic new attempt
  for an invalid schema (CLAUDE.md) count within that limit or is it separate? Options: (a) 2 in
  total, counting invalid schema and failed validation; (b) 1 + 2, counting both kinds of failure;
  (c) invalid schema with its own new attempt, and `MAX_DRAFT_ATTEMPTS` only for failing RN-404.
  Blocked tasks: 11.4 (`test_rn406_tries_again_up_to_max_draft_attempts`).
- **Q-11-5** (RN-406, RN-402): after the last failure, the stage "suggests the closest curated role
  through RN-402's search", but that search looks for occupations in the ESCO and CBO copies, not
  curated roles. How is the "closest" found? Options: (a) the same lexical search applied to the
  typed text against the pt and en names of the curated roles; (b) the results of the RN-402 search
  converted into a curated role through the `references`; (c) show all curated roles. And if none
  has a score above zero? Blocked tasks: 11.4 (only the error) and 11.11 (only the error screen).
- **Q-11-6** (RN-406, RN-401, glossary): how many rungs does a draft have, and with what names?
  RN-401 requires a target rung, ESCO has no ladder and RN-102 only talks about real names for
  curated nursing. Options: (a) always a single rung; (b) the LLM proposes rungs (names without a
  source); (c) a fixed set of generic rungs, with names defined by the author in the translation
  files. Blocked tasks: 11.3 (schema), 11.7 and 11.14.
- **Q-11-7** (RN-104, section 4): what is the `area` of a draft matrix and how is the transition
  type derived when the target is a draft? By RN-104, a current role in the OTHER area always gives
  AREA_CHANGE, even for someone who levels up in the same role outside technology and nursing.
  Options: (a) draft always OTHER, and RN-104 applies literally; (b) the person chooses the area when
  confirming the occupation; (c) area derived from the occupation's group by a table maintained by
  hand, with a source. And "same role" with a current role in free text: (i) it is never LEVEL_UP;
  (ii) compare the normalized text; (iii) the person indicates it. Blocked tasks: 11.9 (only
  `test_rn104_draft_target_derives_transition_type`).
- **Q-11-8** (RN-407, RN-403, RN-410): when the person edits the draft, (1) do the
  `MIN_MATRIX_COMPETENCIES` and `MAX_MATRIX_COMPETENCIES` limits and the "at least one indicator per
  level" apply? (2) does each edit generate a new `matrix_version`? (3) does editing after the plan
  exists change the plan immediately or only at the next check-in (RN-410)? Options for (1): (a) all
  limits apply and an edit that breaks them is refused; (b) only the schema ones apply, without
  minimum and maximum; (c) the person can go outside the limits with a warning. Blocked tasks: 11.7.
- **Q-11-9** (RN-514): matching "by the same `esco_reference`" needs edge rules. (1) `None` never
  matches `None`? (2) If two old competencies match a new one (or the other way around), which type
  applies? (3) Is the type kept even when the new `expected_level` contradicts it (for example,
  INFORMATION kept with an accepted level below the new expected one, which by RN-510 would be
  COMPETENCY)? (4) Conversation evidence carries the `indicator_id` of the old matrix; in the new
  one, by RN-304, an indicator of another competency is worth 0. Is it reassessed by RN-501 against
  the new indicators? Options: (a) keep type and evidence literally; (b) keep the evidence, reassess
  the level by RN-501 and reapply RN-510 to recalculate the type; (c) keep only types that do not
  depend on level (EVIDENCE, COMPETENCY by claim, PENDING). Blocked tasks: 11.10 and 12.8.
- **Q-11-10** (RN-902, RN-904): the gold label has competencies, levels and gaps by
  `competency_id`, but the draft is generated at run time, with IDs that may vary. How are gap
  precision and recall measured in the draft cases? Options: (a) freeze, per case, a draft reviewed
  by the author and evaluate the rest of the flow against it, measuring the generation only by the
  RN-404 validation; (b) gold label by `esco_reference`; (c) in the draft cases, only the target-0
  metrics and the judge's score. Blocked tasks: 11.14 (label format) and part of 11.15.
- **Q-11-11** (RN-407, RN-408, RN-812): RN-407 gives the label "Matriz rascunho, gerada por IA" and
  RN-408 gives the requirements notice only in Portuguese; the interface is also in English.
  Options: (a) the agent proposes the translation in the PR, the author approves and the RN is
  updated with the en text; (b) the author writes the en texts in the RN first. Blocked tasks: 11.8
  and 11.12 (only the en keys).
- **Q-11-12** (RN-902): are the RN-902 categories ("for each curated role", "plus" area change and
  draft cases) disjoint? Does an area change case with target TEC_DADOS also count for TEC_DADOS?
  Does a draft case with a current role in another area count as an area change? Options:
  (a) disjoint; (b) a case counts in every category it fits. If stage 3 already has an equivalent
  question, unify them. Blocked tasks: 11.13 and 11.14 (only the count).
