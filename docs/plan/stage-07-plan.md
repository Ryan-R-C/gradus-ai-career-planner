# Stage 07 — Plan: template, adjustments, proofs, track, allocation and web search

> Origin: CLAUDE.md, "Implementation order", item 7.
> Status: PENDING <!-- PENDING | IN_PROGRESS | DONE -->

## Goal

At the end of the stage, the `generate_plan` use case turns the interview result (stage 6) into a
complete `Plan`: formal requirements, gap map, strengths, resume adjustments, proofs, study track
with hours, "to confirm", overview and fixed notice. The structure, the items, the hours and the
links are decided by deterministic code; the LLM only writes text fields, under safeguards. The
resources come only from web search, on domains from the list maintained by hand, and are checked
before they appear. There is review by the person and export to Markdown and PDF. Still without a
database (plans and cache in memory; persistence in stage 8) and without a screen (stage 9).

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-105 | Generated texts, search query and resources in the interface language; evidence excerpts in the original language | partial (interface in stage 9; Q-07-5, Q-07-8) |
| RN-208 | `generate_plan` discards the anonymized resume text from the `SessionMemory` | partial (retention across requests in stage 8, Q-08-1) |
| RN-210 | Plan writing prompts receive no dates or gaps in time | partial (general rule in stages 4 to 6) |
| RN-401 | Company type only enters the writing, after the anonymizer | partial (validation in stage 1, form in 9) |
| RN-407 | Draft matrix label in the template and in the exports (translation key) | partial (draft in stage 11; en text in Q-11-11) |
| RN-408 | A formal requirement never becomes a gap or an item; a draft has no requirements and has the notice in their place | partial (draft in stage 11) |
| RN-410 | The plan records `matrix_id`, `matrix_version` and `profile_version` | partial (persistence in 8, check-in in 12) |
| RN-502 | Plan items, order, hours and links deterministic, without the LLM | partial (domain of stage 1) |
| RN-506 | Strengths enter the plan | partial (computation in stage 1; order in Q-01-10) |
| RN-512 | Every conversation evidence accepted in steps 2 and 3 of RN-510 becomes a RESUME_ADJUSTMENT item | yes (the classification belongs to stage 1) |
| RN-513 | PENDING and UNCLASSIFIED gaps go to "to confirm" | yes |
| RN-601 | Assembly by template, in the rule's order; LLM only in the text fields | yes (display in stage 9) |
| RN-602 | Every item points to `competency_id` and evidence | partial (display of the origin in stage 9) |
| RN-603 | Horizon used in the plan's allocation | partial (computation in stage 1, 01.11) |
| RN-604 | Adjustments: one per evidence, limit, priority, week 1, numbers checked | yes, except Q-07-5, Q-07-6 and Q-07-7 |
| RN-605 | Proofs: one item per EVIDENCE gap, type from the matrix, done criterion, certification rule | partial (default types for the draft in stage 11; Q-07-3) |
| RN-606 | Track: up to `MAX_TOPICS_PER_GAP` topics with the "how to know I learned it" criterion | yes, after Q-07-1 |
| RN-607 | Search: query without the person's data, domain list, link check, limit, cache, "no verified resource", LLM without URLs | yes, after Q-07-2, Q-07-9, Q-07-10 and Q-07-11 |
| RN-608 | Formal requirements block with official source and status marked by the person | partial (screen in stage 9) |
| RN-609 | "To confirm" without hours and outside the track | yes (tie-break in Q-01-10) |
| RN-610 | Integration of the stage 1 allocation into the PROOF and STUDY items; sentence "spend X h per week, in weeks A to B" | partial (algorithm in stage 1) |
| RN-611 | Items that leave the horizon appear in the overview, without hours | yes, after Q-01-8 |
| RN-612 | Mark DONE or DISCARDED, new text under the same rules, redistribution | partial (redistribution in Q-07-4; screen in stage 9) |
| RN-613 | Export to Markdown and PDF with date, version, matrix, draft label and fixed notice | partial (route and buttons in stage 9) |
| RN-704 | Marking DONE in the plan does not raise the level | partial (check-in in stage 12) |
| RN-807 | Exact fixed notice in the translation files and in the exports | partial (screen in stage 9) |
| RN-808 | Forbidden terms list (pt and en), filter, regeneration and neutral template | partial (fixed interface texts checked in stage 9) |
| RN-809 | Writing prompts with the same tone for strengths and gaps | partial (fixed texts in stage 9) |
| RN-812 | Backend fixed text catalog read from the translation files | partial (frontend in stage 9) |
| RN-904 | Metrics of links outside the list, broken links and numbers replaced with `[preencher]` | partial (other metrics in stages 4 to 6 and 13) |
| RN-905 | The evaluation workflow also runs when the search, the lists and the plan prompts change | partial (stage 6) |
| RN-908 | Version of the domain list and of the plan prompts recorded in the run | partial (stages 4 to 6) |

## Depends on

- Stage 1: entities and enums (`models.py`), gaps, priority and order (RN-505), strengths
  (RN-506), horizon (01.11), classification that returns the evidence accepted in steps 2 and 3
  (01.15), allocation (`distribute_hours`, `allocate_hours` and `schedule`, 01.19 to 01.21),
  `Parameters` in `config.py` and the `Clock` port.
- Stage 2: validated matrix (competencies, importance, indicators, `proof_types`,
  `formal_requirements`) and the TEC_DEV matrix.
- Stage 3: synthetic cases and runner (07.33).
- Stage 4: `SessionMemory`, anonymizer (company type), `LanguageDetector` port with the lingua
  adapter (page language) and `evaluation.run` with exit codes.
- Stage 5: `LLM` port, schema validation with one retry, versioned prompts.
- Stage 6: end-to-end interview (classified gaps and conversation evidence) and the evaluation
  script in CI.

Stages of other batches that depend on this one: 10 (NURSING domains in
`data/allowed_domains.yaml`, 10.2), 11 (default proof types, draft label and notice,
11.5 and 11.8), 12 (generation of a new version, RN-612 and the RN-808 filter) and 13 (the judge
reads the plans).

## Deliverables

- `backend/src/gradus/domain/models.py`: `Plan`, `PlanItem`, `Resource`, `Topic` and extensions
  (see Technical decisions).
- `backend/src/gradus/domain/plan.py`: "to confirm", strengths, requirements, items, hours,
  assembly and template sections, review (RN-601 to RN-612).
- `backend/src/gradus/domain/safeguards.py` (new): numbers (RN-604), URL, price, duration and
  rating (RN-607, step 5), forbidden terms (RN-808), certification name (RN-605).
- `backend/src/gradus/domain/resources.py` (new): allowed domain, key term and link limit
  (RN-607).
- `backend/src/gradus/ports/`: `web_search.py` (`WebSearch`), `link_checker.py`
  (`LinkChecker`), `search_cache.py` (`SearchCache`), `text_catalog.py` (`TextCatalog`),
  `lists.py` (`AllowedDomains`, `ForbiddenTerms`), `pdf_converter.py` (`PdfConverter`).
- `backend/src/gradus/use_cases/`: `writing.py`, `find_resources.py`, `generate_plan.py`,
  `review_plan.py`, `export_plan.py`.
- `backend/src/gradus/adapters/web_search/`: `fake.py`, `factory.py`, `http_checker.py`,
  `memory_cache.py` and the provider's adapter (07.22).
- `backend/src/gradus/adapters/lists/`: reading and validation of the domain and term YAML files,
  with `__main__.py` (`uv run python -m gradus.adapters.lists`).
- `backend/src/gradus/adapters/texts/json_catalog.py`.
- `backend/src/gradus/adapters/export/weasyprint_pdf.py`.
- `backend/src/gradus/adapters/llm/prompts/`: `write_resume_adjustment`, `write_proof`,
  `write_study_topic` (and the one for the topics' origin, if Q-07-1 calls for it), in the
  versioned format of stage 5.
- `backend/src/gradus/config.py`: `MAX_RESUME_ADJUSTMENTS`, `MAX_TOPICS_PER_GAP`,
  `MAX_LINKS_PER_TOPIC`, `SEARCH_CACHE_DAYS`, plus the technical search settings (timeout, bytes
  read, redirect hops) and the path of the translation files.
- `data/allowed_domains.yaml` and `data/forbidden_terms.yaml`.
- `frontend/src/i18n/pt-BR.json` and `frontend/src/i18n/en.json`: keys `plan.*`, `export.*`,
  `plan.neutral_item.*`, `interview.neutral_question`.
- `backend/evaluation/run.py` and the runner: plan at the end of each case and the new metrics.
- `.github/workflows/ci.yml` (validation of the lists, WeasyPrint system dependencies) and
  `.github/workflows/evaluation.yml` (new paths).
- ADR: backend fixed texts; HTTP client for the search (if there is not one from stage 5 yet).
- Tests in `backend/tests/domain/`, `backend/tests/use_cases/` and `backend/tests/adapters/`.

## Tasks

Each task becomes a `stage-07/<id>-<slug>` branch and a PR. Execution order from top to bottom.

### Plan structure (domain)

- [x] **07.1 Plan entities** (#93 answered: option A with four fields) · Section 4, RN-602, RN-410, RN-604 · Size S · Depends on: stage 1 (01.4)
  - Test first: `test_rn602_item_without_competency_id_is_invalid`;
    `test_rn410_plan_requires_matrix_id_matrix_version_and_profile_version`;
    `test_rn604_adjustment_item_stays_in_week_1_without_hours` (invariant of `PlanItem`);
    `test_rn607_resource_has_url_title_domain_language_and_date`.
  - Implementation: in `domain/models.py`, `Plan`, `PlanItem`, `Resource` (section 4) and `Topic`
    (competency, position and the fields that Q-07-1 and Q-07-2 settle), as frozen dataclasses
    with the enums `PlanItemType` (RESUME_ADJUSTMENT, PROOF, STUDY), `PlanItemStatus` and
    `RequirementStatus`; extensions, named in section 4 by the answer to #93: `Plan.language`
    (`ContentLanguage`), `Plan.prompt_versions` (read-only `{prompt: version}` mapping),
    `PlanItem.proof_type_id` (PROOF items only, None until the writing) and
    `PlanItem.neutral_text` (bool). No `Plan.items_outside_horizon`: by #77 (01.29), a gap that
    does not fit leaves whole to `Plan.overview`. Hours in `Fraction`, like the allocation.
  - Done when: `uv run pytest tests/domain/test_models.py -q` and `uv run mypy src` pass.

- [x] **07.2 "To confirm", strengths and formal requirements** · RN-609, RN-513, RN-506, RN-608, RN-408 · Size M · Depends on: 07.1, stage 2
  - Test first: `test_rn609_pending_and_unclassified_go_to_to_confirm`;
    `test_rn609_to_confirm_by_priority_high_before_medium_before_low` (only the priority level;
    the tie-break belongs to 07.6); `test_rn609_to_confirm_without_hours_and_outside_the_track`;
    `test_rn513_gap_not_resolved_at_the_end_of_the_interview_goes_to_to_confirm`;
    `test_rn506_strengths_from_the_stage_1_set_enter_the_plan`;
    `test_rn608_matrix_requirements_enter_with_official_source_and_not_provided`;
    `test_rn608_person_marks_have_do_not_have_or_in_progress`;
    `test_rn608_status_is_not_deduced_from_the_resume` (a profile with evidence that cites the
    requirement stays NOT_PROVIDED); `test_rn408_formal_requirement_never_becomes_a_gap_or_an_item`;
    `test_rn408_draft_matrix_without_requirements_and_with_notice`.
  - Implementation: in `domain/plan.py`, `competencies_to_confirm(gap_map)`,
    `plan_strengths(...)`, `plan_requirements(matrix)`,
    `mark_requirement(plan, requirement_id, status)` and `shows_draft_requirements_notice(matrix)`.
  - Done when: `uv run pytest tests/domain/test_plan.py -q` passes.

- [x] **07.3 Plan items: adjustments, proofs and study** · RN-604, RN-512, RN-605, RN-606, RN-602, RN-502 · Size M · Depends on: 07.1, stage 1 (01.15) · (#102 answered by the author on 2026-12-25: 1 (A), 2 (A), 3 (A), as implemented here)
  - Test first: `test_rn604_one_adjustment_per_accepted_conversation_evidence`;
    `test_rn604_at_most_max_resume_adjustments_of_the_highest_priority` (tie-break by the RN-505
    order and then by the order in which the interview accepted the evidence, #102);
    `test_rn604_adjustment_in_week_1_without_hours`;
    `test_rn512_adjustment_generated_even_when_the_gap_remains` (step 3 of RN-510);
    `test_rn605_one_proof_item_per_evidence_gap`;
    `test_rn606_at_most_max_topics_per_gap_per_competency_gap`;
    `test_rn606_pending_or_unclassified_gap_generates_no_item`;
    `test_rn602_every_item_points_to_competency_and_evidence` (adjustment: the conversation
    evidence; proof and study: the assessment's evidence, when there is any);
    `test_rn502_property_same_inputs_same_items` (Hypothesis, including with the input
    shuffled).
  - Implementation: in `domain/plan.py`, `adjustment_items(accepted_evidence, gap_map, *,
    max_resume_adjustments)`, `proof_items(gap_map, assessments)` and
    `study_items(gap_map, topics, assessments, *, max_topics_per_gap)`. The topics come in
    as ready data (the origin is 07.17); the text fields stay empty. The evidence that enters
    `adjustment_items` is what the stage 1 classification returns as accepted (provisional reading
    of Q-01-6). Parameters as keyword arguments, coming from `Parameters`.
  - Done when: `uv run pytest tests/domain/test_plan.py -q` passes; `MAX_RESUME_ADJUSTMENTS` and
    `MAX_TOPICS_PER_GAP` in `config.py` with the initial values of section 13 and override by
    environment variable.

- [ ] **07.4 Hours and weeks of the items** · RN-610, RN-611, RN-603 · Size M · Depends on: 07.3, 01.19, 01.20, 01.21 (the last two blocked by Q-01-8 and Q-01-9) (waits for #113 for adjustments of a gap in the overview)
  - Test first: `test_rn610_1_adjustment_does_not_enter_the_allocation`;
    `test_rn610_1_items_of_the_same_gap_become_allocatable_items_of_the_same_group`;
    `test_rn610_2_total_uses_the_rn603_horizon`;
    `test_rn610_5_property_sum_of_the_plan_hours_never_exceeds_the_total` (Hypothesis over
    whole plans, with the values the plan shows);
    `test_rn611_items_that_leave_stay_without_hours_and_outside_the_track`;
    `test_rn612_done_and_discarded_items_do_not_enter_the_allocation`.
  - Implementation: in `domain/plan.py`, `to_allocatable_items(items, gap_map)` (converts
    to `AllocatableItem`) and `schedule_items(items, *, weekly_hours, horizon_weeks, ...)`, which
    calls `allocate_hours` and `schedule` from stage 1 and fills in `weekly_hours`, `start_week`
    and `end_week`; by #77 (01.29), the gaps that do not fit leave whole, with their items, to
    `Plan.overview` (the `overview` of `ScheduleResult`).
  - Done when: `uv run pytest tests/domain/test_plan.py -q` passes.

- [x] **07.5 Plan assembly by template** · RN-601, RN-602, RN-410, RN-407, RN-408, RN-502, RN-807 · Size M · Depends on: 07.2, 07.3
  - Test first: `test_rn601_sections_in_the_template_order` (draft notice, requirements, gap
    map, strengths, adjustments, proofs, track, to confirm, overview, fixed notice);
    `test_rn601_draft_notice_only_with_draft_matrix`;
    `test_rn601_structure_assembled_without_llm` (the function receives no port at all);
    `test_rn410_plan_records_matrix_id_matrix_version_and_profile_version`;
    `test_rn807_last_section_is_always_the_fixed_notice`;
    `test_rn502_property_same_input_same_plan_without_texts`.
  - Implementation: in `domain/plan.py`, `assemble_plan(...) -> Plan`, which receives the
    scheduling as a function (`schedule_items` from 07.4 in production; a fake in the tests, so
    this task does not wait for Q-01-9), and `sections(plan) -> tuple[Section, ...]`, with fixed
    text keys (no literal text in the domain). STUDY items without a resource mark the "no
    verified resource" key.
  - Done when: `uv run pytest tests/domain/test_plan.py -q` and `uv run mypy src` pass.
  - Note: #113 (adjustments of a gap that leaves to the overview; #73 was closed without an
    answer) is not decided: `assemble_plan` refuses that case with a `ValueError` until the
    author answers.

- [ ] **07.6 Overview and display order** (Q-01-8 answered in #2: option (B); Q-01-10 answered in #2: option (A)) · RN-611, RN-609, RN-506 · Size S · Depends on: 07.4, 07.5
  - Test first: `test_rn611_overview_lists_what_left_the_horizon_by_priority`;
    `test_rn611_partial_exit_of_a_gap` (behavior defined by Q-01-8);
    `test_rn609_to_confirm_tie_break`; `test_rn506_order_of_the_strengths` (Q-01-10).
  - Implementation: fill in `Plan.overview` from the `overview` that `schedule` returns (the
    step 3 and #77 loop exits, 01.29) and sort the three lists as the answers define.
  - Done when: the tests pass.

### Fixed texts and safeguards

- [x] **07.7 Fixed text catalog in the backend** · RN-812, RN-807, RN-408, RN-407, RN-607 (step 7), RN-610, RN-604 · Size M · Depends on: —
  - Test first: `test_rn807_fixed_notice_is_exact_in_pt_br_and_en` (compares, character by
    character, with the RN-807 text); `test_rn408_draft_requirements_notice_is_exact_in_pt_br_and_en`;
    `test_rn812_backend_keys_exist_in_both_languages`;
    `test_rn812_interpolation_with_missing_parameter_fails`;
    `test_rn610_hours_sentence_has_x_a_and_b_in_both_languages`.
  - Implementation: ADR "Backend fixed texts" (single source in `frontend/src/i18n/`); port
    `TextCatalog.text(key, language, **params) -> str`; adapter
    `adapters/texts/json_catalog.py`, with the path in `config.py`; keys `plan.*`
    (section titles, "spend X h per week, in weeks A to B", "no verified resource",
    "[preencher]", "to confirm", "a certification recognized in the area", RN-407 label, RN-408
    notice, RN-807 notice), `export.*` and the neutral templates `plan.neutral_item.*`. The English
    versions of the texts the RN give only in Portuguese go in as a proposal marked in the PR
    (Q-07-12 and Q-11-11).
  - Done when: the tests pass; both JSON files are valid; the ADR is in the PR.

- [x] **07.8 Pure safeguards for generated text** · RN-604, RN-607 (step 5), RN-808, RN-605, RN-610 · Size M · Depends on: 07.1
  - Test first: `test_rn604_number_missing_from_the_excerpt_becomes_fill_in`;
    `test_rn604_number_present_in_the_excerpt_stays` ("30%", "1.200", "2023" literal in the
    excerpt); `test_rn604_property_no_number_outside_the_excerpt_remains` (Hypothesis);
    `test_rn607_5_text_with_url_is_a_violation`;
    `test_rn607_5_price_duration_or_rating_is_a_violation` (patterns coming from the list);
    `test_rn610_text_saying_how_long_it_takes_to_learn_is_a_violation`;
    `test_rn808_forbidden_term_matches_ignoring_case_and_accents`;
    `test_rn808_matches_whole_word_and_not_part_of_a_word`;
    `test_rn605_certification_name_outside_the_accepted_titles_is_a_violation`.
  - Implementation: `domain/safeguards.py` with `check_numbers(text, excerpt) -> (text, swaps)`
    (digits, literal comparison of the normalized token; numbers written out in words in 07.16) and
    `violations(text, *, terms, patterns, accepted_titles) -> tuple[ViolationType, ...]`, which
    returns only types, never the text. The lists come in as arguments.
  - Done when: `uv run pytest tests/domain/test_safeguards.py -q` passes.

- [x] **07.9 Forbidden terms list: structure, validation and port** · RN-808, RN-607 (step 5), RN-605 · Size S · Depends on: 07.8
  - Test first: `test_rn808_valid_list_loads_with_version`;
    `test_rn808_list_without_pt_or_without_en_is_refused`; `test_rn808_invalid_pattern_is_refused`;
    `test_rn808_entry_without_justification_is_refused`.
  - Implementation: `data/forbidden_terms.yaml` with `version` and, per language (`pt`, `en`), the
    categories `promise`, `market`, `derogatory`, `price_duration_rating`, `learning_time`
    and `certification`, each entry with `term` or `pattern` and `justification`; initial content
    only with RN-808's own examples ("garantido", "fraco", "ruim"); stage 12 adds the guilt and
    urgency section. Port `ForbiddenTerms`; adapter in `adapters/lists/`;
    `uv run python -m gradus.adapters.lists` validates; a new step in the Backend job of `ci.yml`,
    like the one for the matrices. If stage 6 has already created the file, this task only adjusts
    the structure.
  - Done when: `uv run python -m gradus.adapters.lists` exits with 0 and the step runs in CI.

- [ ] **07.10 Forbidden terms list: proposed content** · RN-808, RN-607 (step 5), RN-610 · Size S · Depends on: 07.9
  - Test first: `test_rn808_fixed_texts_of_the_translation_files_do_not_match_the_list`
    (reads `frontend/src/i18n/*.json` in full, so it holds for future keys).
  - Implementation: the agent proposes pt and en entries for each category, each one with a
    justification (which excerpt of RN-808, RN-607 or RN-610 it implements and an example sentence
    it blocks) and checks for false positives in the fixed texts and in the outputs of the synthetic
    cases. Its own PR; the CODEOWNERS of `/data/` asks for the author's review. No term goes in
    without a justification.
  - Done when: the file validates, the test passes and the author approved the PR (the task is
    only ticked after the merge).

- [ ] **07.11 Writing with safeguards** · RN-808, RN-607 (step 5), RN-604, RN-605, RN-904 · Size M · Depends on: 07.7, 07.8, 07.9, stage 5
  - Test first (fake LLM): `test_rn808_text_with_forbidden_term_is_regenerated_once`;
    `test_rn808_second_violation_uses_the_items_neutral_template`;
    `test_rn808_output_outside_the_schema_twice_uses_the_neutral_template`;
    `test_rn607_5_text_with_url_falls_to_the_neutral_template_after_one_regeneration`;
    `test_rn604_number_replaced_with_fill_in_without_regeneration`;
    `test_rn904_counts_of_regeneration_neutral_and_fill_in_without_text`.
  - Implementation: `use_cases/writing.py` with `write_fields(generate, check, neutral)`: schema
    (one retry, as in stage 5) → numbers (replaced with `[preencher]`, without regeneration) →
    violations (one regeneration; after that, the catalog's neutral template, with
    `neutral_text=True`) → counts for the metrics, without text.
  - Done when: `uv run pytest tests/use_cases/test_writing.py -q` passes.

### Writing the items

- [ ] **07.12 Writing the resume adjustments** · RN-604, RN-105, RN-207, RN-210, RN-401, RN-809 · Size M · Depends on: 07.11
  - Test first: `test_rn604_prompt_receives_only_excerpt_and_example` (never the whole resume);
    `test_rn604_suggested_text_only_with_numbers_from_the_excerpt`;
    `test_rn210_writing_prompt_receives_no_dates`;
    `test_rn401_company_type_only_enters_the_writing_prompt`;
    `test_rn207_company_type_goes_through_the_anonymizer_before_the_llm`;
    `test_rn205_anonymizer_failure_on_the_company_type_stops_without_calling_the_llm`;
    `test_rn604_prompt_version_recorded_in_the_plan`.
  - Implementation: versioned prompt `write_resume_adjustment` (input: competency and indicator of
    the expected level from the matrix, excerpt and example, anonymized company type, language;
    output: suggested text with a maximum length in the schema); a function in
    `use_cases/generate_plan.py` that uses `write_fields`. The language is an argument: until
    Q-07-5, the caller passes the plan's language (literal reading of RN-105), and the final choice
    stays in 07.15.
  - Done when: the tests pass with the fake LLM.

- [ ] **07.13 Writing the proofs** · RN-605, RN-602, RN-809 · Size M · Depends on: 07.11, stage 2
  - Test first: `test_rn605_proof_type_outside_the_matrix_gets_a_retry_and_then_neutral`;
    `test_rn605_done_criterion_required`;
    `test_rn605_certification_with_a_proper_name_without_an_accepted_resource_is_a_violation`;
    `test_rn605_new_text_keeps_proof_type_id`.
  - Implementation: versioned prompt `write_proof` (input: competency, indicators of the expected
    level and the matrix's `proof_types`, with id and name in the plan's language; output:
    `proof_type_id`, `text`, `done_criterion`). The code checks the id; the type name shown comes
    from the matrix, not from the LLM. Without an accepted resource (Q-07-3), the prompt asks for "a
    certification recognized in the area".
  - Done when: the tests pass with the fake LLM.

- [ ] **07.14 Writing one study topic** · RN-606, RN-610, RN-809 · Size M · Depends on: 07.11
  - Test first: `test_rn606_done_criterion_how_to_know_i_learned_it_required`;
    `test_rn606_prompt_receives_the_topic_and_the_expected_level_indicators`;
    `test_rn610_topic_text_that_states_learning_time_becomes_neutral`.
  - Implementation: versioned prompt `write_study_topic` (input: competency, topic, expected
    level and indicators; output: `text` and `done_criterion`, "something the person can do or
    show"). Independent of who picks the topic (Q-07-1).
  - Done when: the tests pass with the fake LLM.

- [ ] **07.15 Language of the adjustment text** (Q-07-5 answered in #8: option (b)) · RN-604, RN-105 · Size S · Depends on: 07.12
  - Test first: `test_rn604_adjustment_language_with_resume_in_english_and_interface_in_portuguese`.
  - Implementation: the language choice the answer defines, in `generate_plan`.
  - Done when: the test passes.

- [ ] **07.16 Numbers written out in words in the adjustment** (Q-07-7 answered in #8: option (a); the test is in; the `evaluation.run` count waits for 04.16) · RN-604, RN-904 · Size S · Depends on: 07.8
  - Test first: `test_rn604_number_in_words_outside_the_excerpt` (behavior of the answer).
  - Implementation: extension of `check_numbers` in `domain/safeguards.py`.
  - Done when: the test passes and `evaluation.run` counts the new swaps.

- [ ] **07.17 Origin of the study topics** (Q-07-1 answered in #8: option (c)) · RN-606, RN-601, RN-502, RN-607 (step 1) · Size M · Depends on: 07.3, 07.14
  - Test first: `test_rn606_gap_topics_defined_as_the_answer_says`;
    `test_rn502_same_inputs_same_topics`;
    `test_rn607_1_topic_carries_no_text_of_the_person`.
  - Implementation: the topic source the answer defines (code from the matrix, or LLM with a
    cut at the maximum and a filter for the person's data), handed to `study_items`.
  - Done when: the tests pass and a plan with a COMPETENCY gap has STUDY items.

### Web search

- [x] **07.18 Allowed domains list: structure, validation and matching** · RN-607 (steps 2 and 3), RN-908 · Size M · Depends on: —
  - Test first: `test_rn607_2_valid_list_loads_with_version`;
    `test_rn607_2_every_domain_has_area_and_languages`;
    `test_rn607_2_entry_with_scheme_path_or_port_is_refused`;
    `test_rn607_2_duplicate_domain_is_refused`;
    `test_rn607_2_listed_host_with_the_plans_area_and_language_is_accepted`;
    `test_rn607_2_host_outside_the_list_is_refused`;
    `test_rn607_2_area_or_language_not_listed_are_refused`;
    `test_rn908_list_version_available_for_the_evaluation`. Only reserved names (`example.org`,
    `.test`, `.invalid`) in the tests.
  - Implementation: `data/allowed_domains.yaml` with `version` and `domains: []` (empty until
    07.19); each entry with `domain` (host in lowercase), `areas` (TECHNOLOGY, NURSING, OTHER),
    `languages` (PT, EN), `justification` and `checked_on`. Port `AllowedDomains`; reading and
    validation in `adapters/lists/`, in the same command as 07.9. In `domain/resources.py`,
    `domain_allowed(host, list, *, area, language)`: the strictest provisional reading of Q-07-9
    (identical host), marked in the docstring.
  - Done when: the tests pass and `uv run python -m gradus.adapters.lists` validates both
    files in CI.

- [x] **07.19 Domain list: proposal for TECHNOLOGY** · RN-607 (step 2) · Size S · Depends on: 07.18
  - Test first: `test_rn607_2_technology_area_has_domains_in_pt_and_en`.
  - Implementation: the agent researches with WebSearch and WebFetch and opens each candidate
    domain: checks who maintains it, whether it publishes open study material, in which languages
    (on real pages) and why it is trustworthy; records everything in `justification` and
    `checked_on`. No domain from memory. Its own PR, with the table of justifications in the
    description; the author reviews (CODEOWNERS of `/data/`). NURSING stays for 10.2.
  - Done when: the file validates, the test passes and the author approved the PR (the task is
    only ticked after the merge).

- [x] **07.20 Subdomains and area OTHER** (Q-07-9 answered in #8: (i) option (c), (ii) option (b)) · RN-607 (steps 2 and 3) · Size S · Depends on: 07.18
  - Test first: `test_rn607_2_subdomain_of_a_listed_domain` and
    `test_rn607_2_plan_of_area_other` (behavior of the answer).
  - Implementation: adjustment of `domain_allowed` and, if needed, of the list's schema.
  - Done when: the tests pass.

- [x] **07.21 WebSearch port, fake adapter and choice of provider** · RN-607 · Size S · Depends on: —
  - Test first: `test_rn607_provider_chosen_by_environment_variable`;
    `test_rn607_unknown_provider_fails_at_startup`;
    `test_rn607_1_fake_adapter_records_queries_received`.
  - Implementation: `ports/web_search.py` with `WebSearch.search(query, language, max_results) ->
    list[SearchResult(url, title)]`; `adapters/web_search/fake.py` (fixed results with reserved
    names, including outside the list, to prove the filter); `adapters/web_search/factory.py`
    reads `WEB_SEARCH_PROVIDER` (for now only `fake`); the key only from `WEB_SEARCH_API_KEY`.
  - Done when: the tests pass.

- [ ] **07.22 Search provider adapter** (Q-07-11 answered in #8: the agent compares providers and proposes in an ADR at the start of 07.22) · RN-607, RN-814 · Size M · Depends on: 07.21
  - Test first: `test_rn607_1_request_to_the_provider_only_carries_query_and_language`;
    `test_rn607_provider_error_becomes_a_counted_empty_result`;
    `test_rn814_cost_per_query_comes_from_the_configuration`.
  - Implementation: adapter according to the official documentation of the chosen provider
    (checked, not from memory); price per query in an environment variable filled in by the author;
    response recorded for tests, synthetic and with reserved names.
  - Done when: the tests pass and a real manual search, with the author's key, returns results.

- [x] **07.23 Link checker: HTTP, redirects and extraction** · RN-607 (step 3) · Size M · Depends on: 07.18
  - Test first (fake transport): `test_rn607_3_page_with_error_is_refused`;
    `test_rn607_3_redirect_to_a_domain_not_allowed_is_refused`;
    `test_rn607_3_redirect_within_the_list_is_followed`;
    `test_rn607_3_url_without_https_is_refused`;
    `test_rn607_3_title_and_start_of_text_extracted_from_the_html`;
    `test_rn607_3_without_content_check_no_link_is_accepted`.
  - Implementation: `ports/link_checker.py` (`check(url, *, area, language) -> VerifiedLink |
    Refusal(reason)`); `adapters/web_search/http_checker.py`: only `https`, redirects
    followed one by one and checked with `domain_allowed`, only 2xx at the end, limited reading,
    `<title>` and visible text with `html.parser`; injectable transport; generic User-Agent. Until
    07.24, every link ends in `Refusal(INCOMPLETE_CHECK)`: no link appears without the three
    checks. HTTP client: the one from stage 5, if there is one; otherwise `urllib.request`, with an
    ADR.
  - Done when: the tests pass.

- [ ] **07.24 Check of the page content** (Q-07-2 answered in #8: option (c), new parameter and MIN_LANGUAGE_CONFIDENCE; Q-07-10 answered in #8: option (b)) · RN-607 (steps 3 and 5) · Size S · Depends on: 07.23, stage 4 (`LanguageDetector`)
  - Test first: `test_rn607_3_page_in_another_language_is_refused`;
    `test_rn607_3_without_key_term_in_the_title_or_the_start_is_refused`;
    `test_rn607_3_key_term_at_the_start_of_the_text_is_accepted`;
    `test_rn607_5_title_with_price_duration_or_rating` (behavior of Q-07-10).
  - Implementation: in `domain/resources.py`, `contains_key_term(title, start, terms)` with the
    stage 1 normalization; language with `LanguageDetector`; size of the "start of the text" and
    language threshold according to the answer (new parameters go into section 13 before the code).
    Removes the `INCOMPLETE_CHECK` refusal.
  - Done when: the tests pass.

- [x] **07.25 Resources of a topic** · RN-607 (steps 1, 2, 4, 6 and 7), RN-105 · Size M · Depends on: 07.18, 07.21, 07.23
  - Test first: `test_rn607_1_query_without_resume_or_conversation_text` (canary sentences
    in the evidence; the fake records the queries);
    `test_rn607_2_property_result_outside_the_list_never_becomes_a_resource` (Hypothesis);
    `test_rn607_4_at_most_max_links_per_topic`;
    `test_rn607_4_resource_with_title_domain_and_lookup_date`;
    `test_rn607_6_cache_reused_within_search_cache_days`;
    `test_rn607_6_cache_expires_after_search_cache_days`;
    `test_rn607_7_topic_without_an_accepted_link_shows_no_verified_resource`;
    `test_rn105_resources_in_the_plans_language`.
  - Implementation: `ports/search_cache.py` and `adapters/web_search/memory_cache.py`;
    `use_cases/find_resources.py`: query built only with fields of the `Topic` and of the matrix,
    in the plan's language; filter by the list; checking in the provider's order until
    `MAX_LINKS_PER_TOPIC` are accepted; `accessed_on` through the `Clock` port; cache for
    `SEARCH_CACHE_DAYS`, including an empty result. The provider is asked for
    `DEFAULT_MAX_SEARCH_RESULTS = 10` raw results per query, a technical choice (cost of searches
    and checks), not a section 13 parameter.
  - Done when: the tests pass; `MAX_LINKS_PER_TOPIC` and `SEARCH_CACHE_DAYS` in `config.py`.

- [ ] **07.26 Resources of the proofs** (Q-07-3 answered in #8: option (b)) · RN-605, RN-607 · Size S · Depends on: 07.13, 07.25
  - Test first: `test_rn605_proof_with_accepted_resource` and
    `test_rn605_certification_named_only_with_the_title_of_an_accepted_resource` (according to the
    answer).
  - Implementation: search per PROOF item, if the answer calls for it, and accepted titles passed
    on to 07.8.
  - Done when: the tests pass.

### Generation, review and export

- [ ] **07.27 generate_plan use case** · RN-601, RN-105, RN-208, RN-410, RN-502, RN-512, RN-604, RN-607 (step 5) · Size M · Depends on: 07.4, 07.5, 07.12, 07.13, 07.14, 07.25 (waits for #113 for adjustments of a gap in the overview) · (#102 answered by the author on 2026-12-25: option 1 (A))
  - Test first (fake ports): `test_rn601_complete_plan_has_all_the_sections`;
    `test_rn601_llm_only_fills_in_text_fields` (a fake LLM that returns extra items, hours or
    links: none of that goes in); `test_rn607_5_llm_never_receives_or_writes_a_url`;
    `test_rn105_texts_in_the_interface_language_and_excerpts_in_the_original`;
    `test_rn208_resume_text_discarded_from_the_session_memory_when_generating_the_plan`;
    `test_rn512_evidence_from_steps_2_and_3_becomes_adjustments`;
    `test_rn604_after_rn514_evidence_of_a_competency_no_longer_a_gap_gives_no_adjustment`;
    `test_rn502_two_generations_with_the_same_inputs_have_the_same_structure_hours_and_links`;
    `test_rn908_prompt_versions_recorded_in_the_plan`.
  - Implementation: `use_cases/generate_plan.py`: `assemble_plan` (with `schedule_items` from
    07.4) → writing (07.12 to 07.14) → resources of the topics (07.25) → prompt versions → discard
    of the resume text in the `SessionMemory` → `Plan` (without saving; persistence in 08.13). The
    topics come from an injected function; until 07.17, only the tests' fake exists and the real
    plan comes out without STUDY items, which is why 09.29 requires 07.17. Before
    `adjustment_items`, after a goal change (RN-514), the accepted evidence, under the new map's
    ids, is filtered to the competencies that are gaps in the new map (RN-604, #102); the id
    translation across matrices is 11.10 (Q-11-9).
  - Done when: `uv run pytest tests/use_cases/test_generate_plan.py -q` passes; review by
    `privacy-guardian` with no findings.

- [ ] **07.28 Stage 1 evidence in the adjustments** (Q-07-6 answered in #8: option (b)) · RN-604, RN-512, RN-308, RN-309 · Size S · Depends on: 07.27
  - Test first: `test_rn604_stage_1_conversation_evidence_is_an_adjustment` (behavior of the
    answer).
  - Implementation: include or not, in `generate_plan`, the evidence of origin CONVERSATION created
    in stage 1.
  - Done when: the test passes.

- [ ] **07.29 Review by the person: status and new text** · RN-612, RN-704, RN-604, RN-808 · Size M · Depends on: 07.27
  - Test first: `test_rn612_discarding_does_not_change_gaps`;
    `test_rn612_new_text_changes_only_text_fields` (kind, competency, evidence, hours, weeks,
    resources and `proof_type_id` stay); `test_rn612_new_text_goes_through_the_same_safeguards`;
    `test_rn704_marking_done_does_not_raise_the_level`.
  - Implementation: in `domain/plan.py`, `mark_item(plan, item_id, status)`;
    `use_cases/review_plan.py` with `request_new_text(plan, item_id)`, reusing 07.11 to
    07.14.
  - Done when: the tests pass.

- [ ] **07.30 Redistribution of the hours after the review** (Q-07-4 answered in #8: (b1) and (c1)) · RN-612, RN-610, RN-611 · Size M · Depends on: 07.29, 07.4
  - Test first: `test_rn612_discarding_redistributes_the_hours_by_rn610`;
    `test_rn610_5_property_redistribution_never_exceeds_the_total`; plus the cases the answer
    defines (DONE, return from the overview, version, weeks already past).
  - Implementation: `redistribute(plan, ...)` in `domain/plan.py`, called by `review_plan`.
  - Done when: the tests pass.

- [ ] **07.31 Export to Markdown and HTML** · RN-613, RN-807, RN-407, RN-601, RN-610, RN-607 (steps 4 and 7) · Size M · Depends on: 07.7, 07.27
  - Test first: `test_rn613_markdown_has_date_version_and_matrix_used`;
    `test_rn807_exact_fixed_notice_in_the_markdown_and_in_the_html`;
    `test_rn407_draft_label_in_the_export`;
    `test_rn601_export_follows_the_template_order`;
    `test_rn613_person_text_escaped_in_the_html` (an excerpt with `<script>` comes out escaped);
    `test_rn610_export_shows_spend_x_h_in_weeks_a_to_b`.
  - Implementation: `use_cases/export_plan.py` with `export_markdown(plan)` and
    `export_html(plan)`, only with the standard library (`html.escape`) and the `TextCatalog`, in
    the plan's language; nothing written to disk.
  - Done when: the tests pass.

- [ ] **07.32 Export to PDF** · RN-613, RN-807, RN-407 · Size M · Depends on: 07.31
  - Test first: `test_rn613_pdf_generated_in_memory_without_a_file` (no new file in the
    temporary directory); `test_rn807_exact_fixed_notice_in_the_text_extracted_from_the_pdf` (pypdf;
    spaces normalized before comparing); `test_rn407_draft_label_in_the_pdf`.
  - Implementation: `uv add weasyprint`; port `PdfConverter`;
    `adapters/export/weasyprint_pdf.py` (HTML from 07.31 → bytes); `export_pdf` in
    `export_plan.py`; in the Backend job of `ci.yml`, the system dependencies that the official
    WeasyPrint installation documentation lists (checked there, not from memory).
  - Done when: the tests pass in CI.

### Evaluation and other generated texts

- [ ] **07.33 Plan evaluation: links and `[preencher]`** · RN-904, RN-905, RN-908 · Size M · Depends on: 07.27, stage 6
  - Test first: `test_rn904_link_outside_the_list_counts_in_the_zero_target_metric` (independent
    check, reading the YAML, without using the pipeline);
    `test_rn904_run_exits_with_code_1_with_a_link_outside_the_list`;
    `test_rn904_broken_links_not_measured_without_a_real_provider`;
    `test_rn908_report_records_version_of_the_domain_list_and_of_the_plan_prompts`.
  - Implementation: the runner generates the plan at the end of each case; `evaluation/run.py` adds
    links outside the list (target 0), broken links (only with a real provider; otherwise "not
    measured"), numbers replaced with `[preencher]` and texts that fell to the neutral template
    (informational); fake search by default. `evaluation.yml` gains the paths
    `backend/src/gradus/adapters/web_search/**`, `backend/src/gradus/adapters/lists/**`,
    `data/allowed_domains.yaml` and `data/forbidden_terms.yaml`.
  - Done when: `uv run python -m evaluation.run` writes the report with the new metrics and
    no target-0 metric above 0.

- [ ] **07.34 RN-808 on the questions and generated messages of stages 1 and 3** · RN-808, RN-507, RN-308 · Size S · Depends on: 07.11, stage 6
  - Test first: `test_rn808_interview_question_with_forbidden_term_is_regenerated`;
    `test_rn808_question_falls_to_the_neutral_template_on_the_second_violation`;
    `test_rn808_generated_message_of_stage_1_goes_through_the_filter`.
  - Implementation: `write_fields` on the texts the LLM writes in stages 1 and 3; key
    `interview.neutral_question`. If stage 6 already applies RN-808, the task only adds the tests.
  - Done when: the tests pass and `evaluation.run` does not get worse.

## Technical decisions

- **Structure first, text after.** The domain assembles the whole `Plan` (items, order, hours,
  sections) without any port; the use case only fills in text fields and resources. The LLM never
  receives a URL, never picks an item, never sees hours.
- **Extensions of the minimum contract of section 4** (named in section 4 by the answer to #93,
  option A with four fields): `Plan.language` (language it was generated in; see Q-07-8),
  `Plan.prompt_versions` (convention "the version is recorded in the result"),
  `PlanItem.proof_type_id` (so the code can check the choice and keep it in the review) and
  `PlanItem.neutral_text` (metric). None of this keeps text of the person. There is no
  `Plan.items_outside_horizon`: by #77 (01.29), a gap that does not fit leaves whole to
  `Plan.overview`, so a separate list would repeat it.
- **Backend fixed texts** (export, neutral templates, stage 8 emails) come from the same source
  as the interface, `frontend/src/i18n/{pt-BR,en}.json`, read through the `TextCatalog` port. A
  single source avoids two diverging RN-807 texts; the cost is that the backend deployment carries
  those files. Becomes an ADR in 07.7.
- **Order of the safeguards** (07.11): schema → numbers (local replacement with `[preencher]`) →
  URL, price, duration, rating, learning time, certification name and forbidden terms (one
  regeneration; after that, neutral template). The pattern lists live in
  `data/forbidden_terms.yaml`, reviewed by the author.
- **Numbers (RN-604):** digits compared as a normalized literal token; when in doubt, replace with
  `[preencher]`, never let through a number that is not in the excerpt.
- **Adjustments:** tie-break between evidence of the same priority by the RN-505 order and then by
  the order in which the evidence was created.
- **Proof types** always come from `matrix.proof_types`; for the draft, stage 11 fills in that
  list from `data/default_proof_types.yaml` (11.5), with no special rule in the plan.
- **Company type** goes through the stage 4 anonymizer at writing time (RN-207); an anonymizer
  failure stops the generation (RN-205).
- **Search:** only `https`; redirects followed by hand, with each hop checked against the list;
  technical limits (time, bytes, hops) in `config.py`, outside section 13 because they are not
  business rules; generic User-Agent, without data about the person. The cache keeps the final
  result (accepted links with `accessed_on`, or empty) per normalized query, language and area; in
  memory in this stage and in PostgreSQL in 08.13.
- **No link without the three checks:** until 07.24, the checker refuses every link
  (`INCOMPLETE_CHECK`), and the topics appear as "no verified resource".
- **Tests without real domains:** test URLs only with reserved names (`example.com`, `example.org`,
  `example.net`, `.test`, `.invalid`).
- **Export:** HTML and Markdown with the standard library, without a new template engine; PDF
  through WeasyPrint from that HTML; bytes in memory, never on disk.
- **Evaluation:** fake search by default in CI (no cost and deterministic); "broken links" is only
  measured with a real provider and, without one, appears as "not measured", never as 0.

## Risks

- **Critical path tied to stage 1 questions.** The hours depend on 01.20 and 01.21 (Q-01-8 and
  Q-01-9). Mitigation: `assemble_plan` receives the scheduling as a function (07.5) and everything
  else moves on; these questions should be answered first.
- **Empty track while Q-07-1 has no answer.** Mitigation: 07.27 works with injected topics; the
  public demo does not go out without 07.17 (09.29).
- **The LLM invents a number, certification, URL or deadline.** Mitigation: safeguards in code,
  neutral template and the 07.33 metrics.
- **An empty or small domain list** leaves almost everything as "no verified resource". That is
  the honest behavior of RN-607; 07.19 and 10.2 widen the list with the author's review.
- **Pages that only build their content with JavaScript** have no title or text in the HTML and
  are refused. Accepted; it reduces resources, it does not break a rule.
- **A request to an internal address** from a search result. Mitigation: only domains from the
  list, only `https`, redirect checked at every hop.
- **Cost and latency** (one LLM call per item, plus search and checking). Mitigation: search
  cache, asynchronous generation in stage 9 and a cost limit (RN-814, stage 9).
- **WeasyPrint system dependencies** in CI and in hosting. Mitigation: 07.32 checked against the
  official documentation and the 09.29 checklist.
- **Overlap with stage 6** in `data/forbidden_terms.yaml` and in the question filter.
  Mitigation: 07.9 and 07.34 only adjust what already exists.

## Open questions about the rules

> Author's answers in issue #8 (one `duvida-rn` issue per stage, with these questions as a checklist).

Questions already open in other stages and used here: **Q-01-6** (does evidence with accepted
level 0 generate an adjustment?; the provisional reading of stage 1 holds in 07.3), **Q-01-8**
(which item leaves and what the overview keeps; blocks 07.6 and, through 01.20, 07.4), **Q-01-9**
(how the hours become "spend X h per week, in weeks A to B"; blocks 07.4 through 01.21),
**Q-01-10** (order of strengths, "to confirm" and overview; blocks 07.6) and **Q-11-11** (en text
of the RN-407 label and of the RN-408 notice).

- **Q-07-1** (answered in #8: option (c)) (RN-606, RN-601, RN-610 step 1, RN-502): who defines the study topics of a COMPETENCY
  gap, and how many are there? RN-606 says "up to `MAX_TOPICS_PER_GAP` topics" without saying who
  picks the number and the content; RN-601 says that which items exist is the code's decision; by
  RN-610, step 1, the number of items of the gap changes the hours of each item, and RN-502 forbids
  the LLM from deciding hours. Options: (a) the code always creates `MAX_TOPICS_PER_GAP` items per
  gap and the LLM only writes the content of each one; (b) the LLM proposes from 1 to
  `MAX_TOPICS_PER_GAP` topics and the code cuts at the maximum (the number of items and the hours
  per item come to depend on the LLM, in friction with RN-502 and RN-601, and the topic text can
  carry the person's data into the RN-607 query, step 1); (c) the code derives the topics from the
  matrix indicators between the current level + 1 and the expected one, up to the maximum, in the
  matrix order, and the LLM only writes the text and the done criterion (deterministic and without
  the person's data). Blocked tasks: 07.17 (and, until it, the real plan has no STUDY items).

- **Q-07-2** (answered in #8: option (c), new parameter and MIN_LANGUAGE_CONFIDENCE) (RN-607 steps 1 and 3): (i) what is a "key term of the topic"? (ii) From which fields does
  the query "from the topic" come? (iii) How much is "the start of the text"? (iv) What minimum
  confidence holds to say the page "is in the plan's language"? Options for (i) and (ii): (a) words
  of the competency's name in the matrix, in the plan's language, without stop words; (b) terms the
  LLM proposes for the topic, accepted only if they appear in the competency's name, description or
  indicators; (c) words of the indicator the topic came from (if Q-07-1 is (c)). For (iii): a new
  parameter in section 13 (for example, the number of characters of the visible text) or a fixed
  value from the author. For (iv): reuse `MIN_LANGUAGE_CONFIDENCE` (RN-203) or create a parameter of
  its own. Blocked tasks: 07.24 (and, until it, no link appears).

- **Q-07-3** (answered in #8: option (b)) (RN-605, RN-607): do PROOF items receive resources from the search? RN-607 says that "study
  and proof resources come only from web search", but RN-605 does not say to search and only cites
  an accepted resource to allow the name of a certification. If yes, what is the "topic" of a
  proof's query and how many links? Options: (a) no: PROOF never has resources and the text never
  names a certification ("a certification recognized in the area"); (b) yes: one search per PROOF
  item, with query = name of the proof type + name of the competency, up to `MAX_LINKS_PER_TOPIC`,
  and the certification name only appears if it is the title of an accepted resource of the item;
  (c) only when the chosen proof type is a certification. Blocked tasks: 07.26.

- **Q-07-4** (answered in #8: (b1) and (c1)) (RN-612, RN-610, RN-611; related to Q-12-3): the review by the person says that, on
  discarding, "the hours are redistributed by RN-610". Still missing: (a) does a DONE item keep its
  hours, leave the allocation or keep only the weeks already past? (b) In the redistribution, do
  items that were in the overview come back to the track if they now fit? (c) Does the review
  generate a new version of the plan, like the check-in (RN-706), or change the current version?
  (d) Does the redistribution start over at week 1 or reschedule only from the current week
  (counted from `created_at`)? Options for (b): (b1) yes, recompute with all the items not
  discarded; (b2) no, only the items that were in the track. For (c): (c1) new version; (c2) same
  version, changed. Blocked tasks: 07.30.

- **Q-07-5** (answered in #8: option (b)) (RN-604, RN-105): in which language does the suggested text of a resume adjustment come out? RN-105
  says the plan comes out in the interface language, but the adjustment is text to paste into the
  resume, which can be in another language (a mandatory case of RN-902: resume in English with the
  interface in Portuguese). Options: (a) interface language (literal reading); (b) resume language,
  with the explanation around it in the interface language; (c) both. Blocked tasks: 07.15.

- **Q-07-6** (answered in #8: option (b)) (RN-604, RN-512, RN-308, RN-309): do conversation evidences accepted in stage 1 (what the
  person tells with a concrete example in the self-perception, RN-308, or to level up, RN-309) also
  generate a resume adjustment? RN-604 says "one item per conversation evidence (RN-512)", and
  RN-512 only cites steps 2 and 3 of RN-510. Options: (a) only those from RN-510 (literal reading);
  (b) every evidence of origin CONVERSATION tied to a competency of the target matrix. Blocked
  tasks: 07.28.

- **Q-07-7** (answered in #8: option (a)) (RN-604, RN-904): what is a "number" in the check of the suggested text? Only digits
  ("30%", "1.200") or also numbers written out in words ("três", "ten")? And is "appear in the
  excerpt" the same token or the same value ("1.000" and "1000")? Options: (a) only digits, literal
  token (implemented in 07.8); (b) digits and numbers in words in pt and en, compared by value; (c)
  (a), and a number in words is a violation (regeneration and then neutral template). Blocked
  tasks: 07.16.

- **Q-07-8** (answered in #8: option (a)) (RN-105, section 4): does the plan keep the language it was generated in? If the person changes the
  interface language later, what happens to a plan already generated? Options: (a) the whole plan
  (titles and generated texts) stays in the language it was generated in, with an indication; (b)
  titles in the new language and generated texts in the original; (c) the change offers to generate
  a new version in the new language (LLM and search cost, resources in another language). It also
  applies to the export. Blocked tasks: the language part of 09.24 and of 07.31 (until the answer,
  both use `Plan.language`, which this stage records under any option).

- **Q-07-9** (answered in #8: (i) option (c), (ii) option (b)) (RN-607 steps 2 and 3): (i) "only results from domains listed are accepted": does a listed
  `example.org` accept `docs.example.org` and `www.example.org`? Stage 4 decided to accept a
  subdomain in the classification of proof links (RN-206), but there is no risk of showing a page
  there; here there is. (ii) For a matrix of area OTHER (draft, stage 11), which domains hold?
  Options for (i): (a) only the identical host (subdomains listed one by one; provisional reading of
  07.18); (b) identical host or any subdomain; (c) each entry says whether it accepts subdomains.
  For (ii): (a) only domains marked OTHER; (b) a value that holds for any area; (c) none (the draft
  always stays "no verified resource"). Blocked tasks: 07.20.

- **Q-07-10** (answered in #8: option (b)) (RN-607 step 5): does the title of an accepted page count as "text in the plan"? A title
  like "Aprenda X em 10 horas" or "Curso Y por R$ 99" would state a duration or a price inside the
  plan. Options: (a) the title is content quoted from the source and appears as it is; (b) a link
  with a title that matches a price, duration or rating pattern is refused; (c) the link stays and
  the part of the title that matches is left out. Blocked tasks: 07.24.

- **Q-07-11** (answered in #8: the agent compares providers and proposes in an ADR at the start of 07.22) (RN-607, RN-814; the author's decision, not an RN ambiguity): which web search
  provider? The adapter needs: a text search API with language, terms of use that allow automated
  queries and display of the title and the link, a price per query (for the RN-814 cap) and a key
  in `WEB_SEARCH_API_KEY`. The plan does not suggest names. Blocked tasks: 07.22 (and the
  measurement of broken links in 07.33).

- **Q-07-12** (answered in #8: translate the marker, with the translation approved in the PR) (RN-604, RN-605, RN-607 step 7, RN-609, RN-610, RN-812; complements Q-11-11): several
  fixed texts of the plan appear in the RN only in Portuguese: "[preencher]", "certificação
  reconhecida na área", "sem recurso verificado", "a confirmar" and "dedique X h por semana, nas
  semanas A a B". (a) In the plan in English, is the "[preencher]" marker translated (and does the
  RN-904 metric count both)? (b) Are the English versions a translation proposed by the agent and
  approved in the PR, or does the author write the exact text in the RN, as done in RN-807? Blocked
  tasks: none in full (07.7 records the en proposal marked for review; another answer changes only
  the JSON files and the 07.33 count).
