# Stage 05 — LLM adapter: stage 1 extraction and assessment against the matrix

> Origin: CLAUDE.md, "Implementation order", item 5.
> Status: PENDING <!-- PENDING | IN_PROGRESS | DONE -->

## Goal

The `LLM` port exists, with a real adapter (provider and model by environment variable), a fake
client and a recorder of everything that is sent. The stage 1 extraction (RN-306) and the
assessment against the matrix (RN-501) run with output validated by a Pydantic schema, one retry
and a safe path, and the code only accepts what passes RN-302 to RN-305. `evaluation.run` makes the
first measurement of the headline ("competencies assigned without valid evidence") on the stage 3
cases, with personal data measured over the full text of each call.

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-306 | Extraction by schema (experiences, each with an optional curated role suggestion, and observed competencies with `GEN_n`); each item validated by the domain functions and discarded if it does not pass. Positions: Q-01-1 answered (A) in #2 on 2026-12-03, the LLM gives only the excerpt and the code locates it | partial (items pending in #121) |
| RN-301, RN-302, RN-303, RN-304, RN-305 | Every LLM proposal (extraction, assessment, RN-309 example) goes through `accept_generic_level` or `accept_level_in_matrix` (stage 1); discards counted by reason | partial (rules in the domain, stage 1; interview answers in stage 6) |
| RN-501 | Assessment of each competency of the target matrix, temperature 0, cache key (`profile_version`, `matrix_id`, `matrix_version`, prompt version); without a resume in the session, only evidence from the account | partial (persisted cache in stage 8) |
| RN-502 | Schemas without a decision field (accepted level, gap, priority, order, type, hours); gaps computed by the domain | partial (interview in stage 6; plan in stage 7) |
| RN-308 | Self-perception computed after the extraction, with the evidence to cite chosen by code | partial (assistant texts in stage 9) |
| RN-309 | Remove and lower freely; add or raise only with an example; `edited_by_person`; profile confirmation | partial (add and raise depend on Q-05-2; screen in stage 9) |
| RN-310 | Current role suggestion checked against the matrix repository; confirmation or correction by the person | partial (choice of the experience and dates in Q-05-3; screen in stage 9) |
| RN-206 | Only confirmed links become `PublicProof`; the rest of the map stays in the session memory | partial (what stays in the account, stage 8) |
| RN-307 | A public proof never assigns or raises a level; the link's content is not read | partial (link to the competencies in Q-05-1) |
| RN-204, RN-207 | The `LLM` port only accepts `AnonymizedText` for the person's text; prompt rendering rejects raw text | yes, for this stage's calls |
| RN-205 | Anonymizer failure: zero calls to the LLM, checked by the recorder | yes |
| RN-209, RN-210 | Output schemas with a closed list of fields, with no sensitive, age or length-of-experience field | partial (sensitive evidence metric in stage 6) |
| RN-208 | Resume text only in `SessionMemory`; assessment without a resume accepts only evidence from the account | partial (discarding when generating the plan in stage 7) |
| RN-401, RN-104, RN-410 | `set_goal` uses the domain's validation, transition type derivation and `GapMap`; the assessment records `matrix_id` and `matrix_version` | partial (rules in the domain, stage 1; screen in stage 9) |
| RN-904 | Headline (first measurement), discards by reason, personal data over the full text of the calls | partial (other metrics in stage 6) |
| RN-905 | `run` exits with 1 if the headline or the personal data goes above 0, and with 2 if it cannot measure | partial (full gate and workflow in stage 6) |
| RN-908 | Prompt version in every result; versions of prompts, provider, model, matrix and set in the report | partial (domain list in stage 7) |
| RN-901 | Prompts do not contain excerpts from the test cases | yes |

## Depends on

- Stage 1: `normalize_text`, `verify_excerpt`, `locate_excerpt` and `literal_excerpt` (01.5,
  01.6), `accept_generic_level` and `accept_level_in_matrix` with `AcceptedLevel` and `DiscardReason`
  (01.9), `assess_self_perception` (01.10), `validate_goal` and `build_goal` (01.11),
  `derive_transition_type` (01.12), `compute_gaps` and `GapMap` (01.13), `Session` and
  `transition` (01.22), `Parameters` (01.2).
- Stage 2: TEC_DEV matrix, `MatrixRepository` port and the YAML reader (02.2); `pydantic` already
  added in 02.2.
- Stage 3: cases, synthetic generator and list of planted data.
- Stage 4: `AnonymizedText`, `prepare_resume`, `anonymize_message`, `SessionMemory`,
  personal data metric, `evaluation.run` and the guards of 04.2.

## Deliverables

- `backend/src/gradus/domain/models.py`: `Profile`, `Experience` and `PublicProof` (section 4), which
  stage 1 left for "the stages that use them".
- `backend/src/gradus/ports/llm.py` (port and proposals) and `ports/account_repository.py` (only
  saving and fetching an assessment by the RN-501 key; stage 8 extends it).
- `backend/src/gradus/adapters/llm/`: `client.py`, `recorder.py`, `fake.py`,
  `structured.py`, `prompts.py`, `schemas.py`, `adapter.py` (implements the port),
  `providers/<provider>.py`, `prompts/profile_extraction/v1.md`, `prompts/matrix_assessment/v1.md`,
  `prompts/profile_example/v1.md` and `prompts/versions.json`.
- `backend/src/gradus/adapters/persistence/in_memory.py` (in-memory repository until stage 8).
- `backend/src/gradus/use_cases/analyze_resume.py` (extraction, self-perception, proofs,
  editing, current role, confirmation) and `use_cases/set_goal.py` (RN-501 and gaps).
- `backend/src/gradus/config.py`: reading of `LLM_PROVIDER`, `LLM_MODEL` and `LLM_API_KEY` from the
  environment (they are not section 13 parameters).
- `backend/evaluation/metrics/headline.py`, `backend/evaluation/gradus_system.py` (stages 1 and 2
  of the conversation; the interview comes in stage 6) and an extended `backend/evaluation/run.py`.
- `docs/adr/NNNN-llm-provider.md` (next free number), after the answer to Q-05-4.
- `backend/pyproject.toml`: `llm_integration` marker registered (pytest runs with
  `--strict-markers`) and the dependency on the client chosen in Q-05-4.
- Tests in `tests/adapters/llm/`, `tests/use_cases/`, `tests/evaluation/` and
  `tests/architecture/test_privacy.py` (extended).

## Tasks

Each task becomes a `stage-05/<slug>` branch and a PR. Execution order from top to bottom.
Until the answer to Q-05-4, everything runs with the fake client; only 05.5 and 05.15 need the
provider.

- [x] **05.1 Profile entities and the `LLM` port** · RN-204, RN-207, RN-209, RN-306, RN-501, RN-502 · Size M · Depends on: stage 1, 04.1
  - Test first: `test_rn204_llm_port_only_receives_anonymized_text` (through
    `typing.get_type_hints`: every parameter that carries the person's text is `AnonymizedText`);
    `test_rn209_proposals_have_closed_list_of_fields` (the fields of each proposal are exactly
    those of section 4, with no age, gender, health, religion, race, family situation or gap);
    `test_rn502_proposals_without_decision_field` (no field for accepted level, gap, priority,
    order, type or hours); `test_rn301_profile_rejects_competency_with_level_without_evidence`.
  - Implementation: `Profile`, `Experience` and `PublicProof` in `domain/models.py`; in
    `ports/llm.py`, the port with `extract_profile`, `assess_against_matrix` and `structure_example`
    (stage 6 adds `write_question` and `structure_answer`), the proposals as
    dataclasses (`ExtractionProposal`, `AssessmentProposal`, `ExampleProposal`) and
    `LLMResult` (value or failure `LLMFailure.SCHEMA_INVALID`/`LLMFailure.PROVIDER_ERROR`, always
    with prompt version and model).
  - Done when: `uv run pytest`, `uv run mypy src` (strict in ports and domain) and
    `uv run lint-imports` pass.

- [x] **05.2 Provider client, recorder and fake client** · RN-904, RN-908, RN-205, RN-804 · Size M · Depends on: 05.1
  - Test first: `test_rn904_recorder_records_all_text_sent` (instructions, matrix, anonymized
    text and retry); `test_rn904_recorder_records_tokens_and_latency_per_call`;
    `test_rn908_recorder_records_prompt_version_and_model`;
    `test_rn804_recorder_repr_does_not_show_text`;
    `test_rn208_llm_adapters_do_not_write_to_disk` (the 04.2 guard starts covering
    `adapters/llm`).
  - Implementation: `adapters/llm/client.py` (internal protocol `LLMClient.complete(request)
    -> ClientResponse`, with messages, temperature and token usage); `recorder.py`
    (`RecordingClient` wraps any client and keeps in memory the text, prompt, version, tokens and
    latency of each call); `fake.py` (`FakeClient` with answers scripted by prompt name, for
    tests and for `run --llm fake`; never selectable through `LLM_PROVIDER`).
  - Done when: `uv run pytest tests/adapters/llm tests/architecture` passes.

- [x] **05.3 Versioned prompts and version registry** · RN-908, RN-501, RN-901, RN-204 · Size S · Depends on: 05.1
  - Test first: `test_rn908_prompt_changed_without_new_version_fails` (file hash different
    from the one recorded in `versions.json`); `test_rn908_every_registered_version_has_a_file`;
    `test_rn901_prompts_do_not_contain_excerpts_from_the_cases` (no sequence of 8 words from the
    stage 3 cases appears in `prompts/`); `test_rn204_render_rejects_person_text_not_anonymized`
    (variables declared as "of the person" in the prompt header only accept `AnonymizedText`).
  - Implementation: `adapters/llm/prompts.py` with `load_prompt(name) -> Prompt(name, version,
    text, person_variables)` and `render(prompt, variables)`; one file per version in
    `prompts/<name>/v<N>.md`; `prompts/versions.json` with the hash of each version. The recorded
    version is `name@vN`.
  - Done when: the tests pass.

- [x] **05.4 Structured output: Pydantic schema, one retry and safe path** · RN-306, RN-501, RN-509, RN-204 · Size M · Depends on: 05.2, 05.3
  - Test first: `test_rn306_invalid_schema_gets_one_retry` (exactly 2 calls);
    `test_rn306_second_failure_returns_failure_without_value` (nothing to assign);
    `test_rn306_output_valid_on_first_try_does_not_repeat`;
    `test_rn306_provider_error_follows_the_same_rule` (one retry, then failure
    `PROVIDER_ERROR`); `test_rn204_retry_does_not_add_person_text` (the second request
    has the same person content as the first, plus a fixed instruction);
    `test_rn204_client_requests_built_only_by_render_and_structured` (AST guard in
    `tests/architecture`: `Message` and `ClientRequest` are built only in
    `adapters/llm/prompts.py` and `adapters/llm/structured.py`, and `.complete` is called only in
    `structured.py`, so the `AnonymizedText` boundary of `render` holds; from the 05.2 privacy
    review).
  - Implementation: `adapters/llm/structured.py` with `call_with_schema(client, prompt,
    variables, schema) -> LLMResult`, validating with `model_validate_json`; schemas in
    `adapters/llm/schemas.py` with `extra="forbid"`.
  - Also (from the 05.3 review, RN-501 and RN-908): the prompt's `fingerprint`
    (`name@vN#<sha256 prefix>`, from `Prompt`/`RenderedPrompt`), not only `name@vN`, goes into
    the RN-501 cache key and into the `LLMResult` and recorder records, so that an in-place edit
    of a registered prompt cannot hide behind an unchanged version.
    Done in 05.4 for `ClientRequest`, `CallRecord` and `LLMResult` (`prompt_fingerprint`). No
    RN-501 cache exists yet: 05.13 keys it by the fingerprint, which the use case must know
    before the call (the lookup comes first), so 05.13 exposes it through the port.
    `call_with_schema` takes a keyword `model`, the model name from configuration (RN-908),
    never from the person. From the 05.4 privacy review: `render` accepts only a `Prompt` issued
    by `load_prompt` and unchanged; `Message` and `ClientRequest` need the client's private
    `_REQUEST_KEY` and refuse a second `__init__`; every nested schema model is a `SchemaModel`.
  - Done when: the tests pass.

- [ ] **05.5 Real provider adapter** · RN-501, RN-908 · Size M · Depends on: 05.4 · Blocked by: Q-05-4
  - Test first: `test_rn908_provider_and_model_come_from_the_environment`;
    `test_rn908_unknown_provider_fails_at_composition`;
    `test_rn501_request_temperature_reaches_the_provider` (HTTP client simulated in the test);
    `test_rn904_token_usage_from_the_response_goes_to_the_recorder`;
    `test_rn804_provider_maps_every_exception_to_client_error_from_none` (every `Exception` of
    the provider's client becomes `ClientError` raised `from None`, with no inner error in
    `__cause__` or in the formatted traceback); an integration test marked
    `llm_integration`, skipped without `LLM_API_KEY`.
  - Note from 05.4: the retry is the first request plus a second USER message with the fixed
    instruction, so the provider client must accept (or merge) two consecutive USER messages;
    test it with the simulated HTTP client.
  - Implementation: ADR "LLM provider and client" with the choice from Q-05-4; `uv add` of the
    client; `adapters/llm/providers/<provider>.py`; selection by `LLM_PROVIDER` and `LLM_MODEL` at
    the composition point, through a literal dict of providers (no `import_module` or
    `__import__` on a non-literal name; the 05.2 static check in `tests/adapters/llm/test_fake.py`
    already refuses it in `src/`, so the fake can never be selected).
  - Done when: the tests pass and `uv run pytest -m llm_integration` passes with the key in `.env`.

- [ ] **05.6 Stage 1 extraction: prompt and schema** · RN-306, RN-209, RN-210, RN-310 · Size M · Depends on: 05.4
  - Test first: `test_rn209_extraction_schema_has_closed_list_of_fields`;
    `test_rn210_extraction_schema_without_length_of_experience_age_or_gap`;
    `test_rn306_extraction_indicator_only_accepts_gen_1_to_gen_4_or_null`;
    `test_rn306_extraction_prompt_carries_the_section_2_1_scale` (compares with the table in
    `docs/business-rules.md`); `test_rn306_adapter_converts_schema_into_proposal`.
  - Implementation: `prompts/profile_extraction/v1.md` (receives only the anonymized resume and
    the section 2.1 scale; asks for experiences, observed competencies with proposed level,
    excerpts and `GEN_n`, and, on each experience, the suggested curated role, rung and area);
    `ExtractionSchema` with a required excerpt and no positions (Q-01-1 (A), #2: the code locates
    the excerpt); conversion into `ExtractionProposal` in `adapter.py`, whose
    `ProposedExperience` carries `suggested_matrix_id`, `suggested_rung_id` and `suggested_area`
    (05.1; Q-05-3 (a), #6).
  - Done when: the tests pass with the fake client.

- [ ] **05.7 Use case: analyze the resume with validated extraction** · RN-306, RN-301, RN-302, RN-303, RN-304, RN-205, RN-308 · Size M · Depends on: 05.6, 04.13 · Partial block: Q-05-5 (double failure branch); items waiting for #121 (`Profile.current_role` before RN-310 confirmation, `Experience.organization` empty)
  - Test first (fake client; the code locates each excerpt, the first occurrence when repeated,
    by Q-01-1 (A), #2): `test_rn306_item_with_nonexistent_excerpt_is_discarded`;
    `test_rn306_experience_without_valid_evidence_is_discarded`;
    `test_rn304_proposed_level_above_gen_n_is_lowered`;
    `test_rn303_short_excerpt_caps_at_1_in_extraction`;
    `test_rn301_competency_without_valid_evidence_stays_at_level_0`;
    `test_rn304_discards_counted_by_reason_without_text`;
    `test_rn302_stored_evidence_is_the_literal_from_the_source`;
    `test_rn205_anonymizer_failure_does_not_call_the_llm` (recorder with zero calls);
    `test_rn308_self_perception_and_evidence_to_cite_after_extraction`.
  - Implementation: in `use_cases/analyze_resume.py`, `analyze_resume(input,
    self_reported_level, ports, memory)`: `prepare_resume` → `llm.extract_profile` →
    `accept_generic_level` per item, with the `source_id` of the session's resume → `Profile` →
    `assess_self_perception`; the evidence cited on UNDERESTIMATION is the first valid evidence of
    the first competency of `highest_level_competencies` (decision 6).
  - Also (from the 05.1 review, RN-204): the RN-302 helpers that create `Evidence`
    (`literal_excerpt`, `locate_excerpt`, `verify_excerpt` and the `TextSource` they read)
    take `AnonymizedText` instead of `str`, so that the type chain from the anonymizer to the
    excerpt stored in `Evidence` holds (the `LLM` port receives `Evidence` as account evidence).
  - Also (RN-210, decision 12): the guard that `domain/` and `use_cases/` never compute an
    interval between `Experience` dates.
  - Done when: `uv run pytest tests/use_cases` passes.

- [ ] **05.8 Confirmed links as public proof** · RN-206, RN-307 · Size S · Depends on: 05.7 · Blocked by: #121 (observed competencies have no `id` in section 4 for `PublicProof.competency_ids` to point to; Q-05-1 (a) in #6)
  - Test first: `test_rn206_only_confirmed_links_become_public_proof`;
    `test_rn206_proof_kind_comes_from_classification_by_domain`;
    `test_rn307_property_public_proof_never_changes_level` (Hypothesis: any set of
    confirmations leaves all levels equal);
    `test_rn307_confirming_proof_does_not_call_llm_or_open_the_link` (recorder with zero calls; no
    network port used).
  - Implementation: `confirm_proofs(profile, memory, confirmations)` in
    `use_cases/analyze_resume.py`; the URL comes from the `SessionMemory` map, never from the LLM.
  - Note (from 04.10): the composition root loads the table
    (`adapters/anonymization/proof_domains.py`, `load_proof_domains`) and hands the
    `ProofDomainTable` to the use case; the kind is computed with `domain.proofs.classify_url`.
  - Done when: the tests pass.

- [ ] **05.9 Free editing and profile confirmation** · RN-309 · Size S · Depends on: 05.7
  - Test first: `test_rn309_removing_experience_competency_or_evidence_marks_edited`;
    `test_rn309_lowering_level_without_example_marks_edited`;
    `test_rn309_raising_level_or_adding_without_example_is_rejected`;
    `test_rn309_removing_the_last_evidence_takes_the_level_to_0` (RN-301);
    `test_rn309_confirming_profile_takes_the_session_to_goal` (event `PROFILE_CONFIRMED`, 01.22).
  - Implementation: `edit_profile(profile, edit)` and `confirm_profile(session, profile)` in
    `use_cases/analyze_resume.py`.
  - Done when: the tests pass.

- [ ] **05.10 Add a competency or raise a level with an example** · RN-309, RN-305, RN-207 · Size M · Depends on: 05.9, 04.14 · Blocked by: Q-05-2 (answered (a) in #6); items waiting for #121 (who gives the label of an added competency)
  - Test first: `test_rn309_valid_example_adds_competency_marked_edited`;
    `test_rn309_course_or_other_example_does_not_support`; `test_rn207_example_anonymized_before_the_llm`;
    `test_rn309_accepted_level_lower_than_requested` (behavior according to Q-05-2).
  - Implementation: `prompts/profile_example/v1.md`; `structure_example` in the port; message
    through `anonymize_message` → LLM → `accept_generic_level` with origin CONVERSATION (RN-305).
  - Done when: the tests pass with the fake client.

- [ ] **05.11 Current role suggested and confirmed** · RN-310, RN-104 · Size S · Depends on: 05.7 · Q-05-3 answered (a) in #6; items waiting for #121 (`Profile.current_role` before confirmation)
  - Test first: `test_rn310_suggestion_with_nonexistent_matrix_or_rung_becomes_free_text`;
    `test_rn310_person_corrects_by_choosing_curated_role_and_rung`;
    `test_rn310_written_role_requires_area`.
  - Implementation: `confirm_current_role(profile, choice, matrix_repository)`; the code picks
    the most recent experience (no end date = current, then the latest start, ties by resume
    order; Q-05-3 (a)) and shows that experience's `suggested_matrix_id`, `suggested_rung_id`
    and `suggested_area` (05.1); the value that stays is the one the person confirms.
  - Done when: the tests pass.

- [ ] **05.12 Assessment against the matrix: prompt and schema** · RN-501, RN-209, RN-502 · Size M · Depends on: 05.4, stage 2
  - Test first: `test_rn502_assessment_schema_without_decision_field`;
    `test_rn209_assessment_schema_has_closed_list_of_fields`;
    `test_rn501_assessment_request_uses_temperature_0`;
    `test_rn501_evidence_cites_resume_excerpt_or_account_evidence_id`.
  - Note from 05.4: `call_with_schema` uses the prompt header's temperature, or 0 when it has
    none (stage 5 decision 4). So the assessment prompt's header must say `temperature: 0` or
    nothing (RN-501); `test_rn501_assessment_request_uses_temperature_0` also loads
    `matrix_assessment` and checks its `temperature` is 0 or None.
  - Implementation: `prompts/matrix_assessment/v1.md` (competencies, indicators with IDs and
    level, anonymized resume when it exists and account evidence with IDs); schema per
    competency: `competency_id`, `proposed_level`, evidence (resume excerpt or `evidence_id`) and
    `indicator_id`.
  - Done when: the tests pass with the fake client.

- [ ] **05.13 Use case: set the goal and assess against the matrix** · RN-501, RN-301, RN-304, RN-208, RN-410, RN-401, RN-104, RN-502 · Size M · Depends on: 05.12, 05.7 · Partial block: Q-05-5 (double failure branch), Q-05-1 (only `has_public_proof`; waits for #121)
  - Test first: `test_rn501_indicator_from_another_competency_becomes_level_0`;
    `test_rn501_competency_missing_from_the_response_stays_at_level_0`;
    `test_rn501_competency_outside_the_matrix_is_discarded_and_counted`;
    `test_rn501_without_resume_in_session_only_accepts_account_evidence`;
    `test_rn501_result_stored_by_key_does_not_call_the_llm_again`;
    `test_rn501_key_changes_with_the_prompt_version`;
    `test_rn410_assessment_records_matrix_and_version`;
    `test_rn502_gaps_computed_by_the_domain_and_not_by_the_llm` (fake client that returns extra
    gap fields: the schema rejects them).
  - Implementation: `use_cases/set_goal.py`: `validate_goal` → `derive_transition_type`
    (when 01.12 is ready) → `build_goal` → lookup in the repository by the RN-501 key →
    otherwise `llm.assess_against_matrix` → `accept_level_in_matrix` per competency → store by
    the key → `compute_gaps` → event `GOAL_CONFIRMED`. `AccountRepository` port only with
    `get_assessment` and `save_assessment`, and an in-memory adapter.
  - Done when: `uv run pytest tests/use_cases` passes.

- [ ] **05.14 `run`: headline, discards, versions and personal data over the calls** · RN-904, RN-905, RN-908, RN-301 · Size M · Depends on: 05.7, 05.13, 04.16 · Partial block: Q-05-6 (behavior in CI without a key; until the answer, decision 9 applies)
  - Test first: `test_rn904_headline_counts_competency_with_level_without_matching_evidence`;
    `test_rn904_headline_counts_indicator_from_another_competency`;
    `test_rn904_independent_checker_agrees_with_the_domain` (corpus of examples with accents,
    quotes, dashes and markers: the two implementations give the same verdict);
    `test_rn904_discards_by_reason_without_text`;
    `test_rn904_personal_data_measured_on_the_full_text_of_the_calls` (recorder);
    `test_rn905_headline_above_zero_exits_with_1`;
    `test_rn905_provider_failure_exits_with_2_and_not_with_false_zero`;
    `test_rn905_without_llm_variables_exits_with_2_and_says_why`;
    `test_rn908_report_records_prompts_provider_model_matrix_and_set`.
  - Implementation: `evaluation/metrics/headline.py` (rechecks, with its own implementation of
    the RN-302 normalization, every observed or assessed competency with level ≥ 1 against the
    anonymized texts kept in the run and against the matrix); `evaluation/gradus_system.py` with
    stages 1 and 2 of the conversation; `run.py` with `--llm real|fake` (fake does not count as
    a measurement of the headline and the report says so).
  - Also (from the 05.3 review, RN-908): the report shows each prompt's `fingerprint`
    (`name@vN#<sha256 prefix>`), not only `name@vN`.
  - Done when: `uv run python -m evaluation.run --llm fake` exits with 0 on the 10 cases and the
    tests pass.

- [ ] **05.15 First measurement of the headline** · RN-904, RN-908 · Size S · Depends on: 05.5, 05.14 · Blocked by: Q-05-4
  - Test first: none new; the task is a reference run.
  - Implementation: `uv run python -m evaluation.run` with the real provider; the report
    `evaluation/reports/YYYY-MM-DD.md` goes into the PR. If the headline goes above 0, the task
    becomes an investigation of the path that assigned a level (never loosen the check); if the
    personal data goes above 0, it goes back to the anonymizer.
  - Done when: the versioned report shows "competencies assigned without valid evidence: 0" and
    "personal data that reached the LLM: 0", with the RN-908 versions.

## Technical decisions

1. **One port per task, not a generic one.** `LLM` has one method per use (extract, assess,
   structure an example; stage 6 adds question and answer) and speaks in domain dataclasses.
   Pydantic stays in the adapter: the port only imports the domain.
2. **Two levels in the adapter.** `adapter.py` (prompts, schemas, conversion) calls an internal
   `LLMClient`; the recorder wraps the client, so it measures exactly the text that leaves the
   process, including instructions and retries.
3. **Retry:** the same request plus a fixed instruction ("answer only in the requested format"),
   without repeating the validation error (which may echo text). A provider error follows the
   same rule: one retry and then failure.
4. **Temperature 0** in all calls of this stage (RN-501 requires it in the assessment; in the
   others, it favors reproducible runs). It lives in the prompt metadata; the test pins 0 in the
   assessment.
5. **Positions** follow the stage 1 decision (code points of the anonymized text, `end`
   exclusive, stored excerpt = literal from the source). Q-01-1 was answered (A) in #2 on
   2026-12-03: the LLM returns only the excerpt, and the code locates it (the first occurrence
   when repeated) and stores the positions, in a single function of the use case. No schema or
   proposal has positions.
6. **Evidence to cite on UNDERESTIMATION** (RN-308): the first valid evidence of the first
   competency of `highest_level_competencies`, in the order returned by stage 1. It is a
   deterministic choice, without an LLM.
7. **RN-501 cache:** minimal `AccountRepository` (`get_assessment`, `save_assessment`) with an
   in-memory adapter; stage 8 implements it in SQL without changing the use case.
8. **Headline by an independent checker.** The metric reimplements the check in
   `evaluation/`, without calling the domain, to catch wiring defects (a level that arrives by a
   path that skipped the domain). A test ensures that the two implementations agree.
9. **Default mode of `run` until Q-05-6:** with `LLM_PROVIDER`, `LLM_MODEL` and `LLM_API_KEY`
   present, it uses the real provider; if any is missing, it exits with 2 and says what is
   missing (it never passes silently). `--llm fake` runs the flow without measuring the headline.
   A provider failure in any call also exits with 2, so as not to produce a false zero. The
   author configures the variables and the repository secret before the merge of 05.14.
10. **Cost:** the recorder keeps tokens; price per token comes from environment variables set
    by the author (Q-05-4). Without them, the report shows tokens and "cost not configured". No
    price in the code.
11. **Prompts without data from the cases:** written after the test set and checked by a test
    (05.3), to avoid overfitting and leakage.
12. **No intervals between dates, no raw proposals stored** (from the 05.1 review). RN-210: an
    AST guard in `tests/architecture` (05.7) checks that `domain/` and `use_cases/` never subtract
    `Experience.start`/`end` or compute any interval from them; the dates only feed the choice of
    the most recent experience (Q-05-3 (a)). RN-502 and RN-208: the proposals of `ports/llm.py`
    (`ExtractionProposal`, `AssessmentProposal`, `ExampleProposal`) are never stored as profile
    data; only what the domain accepted becomes `Profile`, `Evidence` or `CompetencyAssessment`,
    which stage 8 checks in the persistence adapter.

## Risks

- **The LLM paraphrases the excerpt**, and a lot of true evidence is dropped. Mitigation: by
  Q-01-1 (A) the LLM gives no positions; the discards by reason appear in the report.
- **False zero in the headline** (nothing assigned because everything failed). Mitigation:
  decision 9 (provider failure exits with 2) and a count of schema failures in the report.
- **A change of provider changes the results.** Mitigation: provider, model and versions in the
  report (RN-908); a reference run at each change.
- **Cost and time in CI** with the real provider. Mitigation: Q-05-6; configurable parallelism in
  `run`.
- **A prompt that asks for sensitive data or length of experience** by mistake. Mitigation:
  schemas with a closed list of fields (tests) and review by `privacy-guardian` on every prompt
  PR.

## Open questions about the rules

> Author's answers in issue #6 (one `duvida-rn` issue per stage, with these questions as a
> checklist).

The positions of the excerpt (who provides `start` and `end`) were **Q-01-1**, answered (A) in
#2 on 2026-12-03: the LLM gives only the excerpt and the code locates it. The questions raised in
05.1 (current role before confirmation, organization, empty `competency_ids`, link without a
scheme, label of an added competency, `id` of observed competencies) are rule question #121.

- **Q-05-1** (answered in #6: option (a)) (RN-307, RN-206, section 4 `PublicProof` and `CompetencyAssessment.has_public_proof`): what
  do the `competency_ids` of a public proof refer to? The person confirms links in stage 1,
  when only observed competencies exist (free label, no `id`), but `has_public_proof` is a
  field of the assessment against the target matrix, which only exists after stage 2. Options:
  (a) the person ties the link to observed competencies (which get an `id`), and the assessment
  marks `has_public_proof` when the matrix competency uses evidence from a tied observed
  competency; (b) the person ties the links to matrix competencies after choosing the goal;
  (c) the LLM proposes the correspondence between observed label and matrix competency, and the
  person confirms. Blocked tasks: 05.8 (only the link to the competencies) and 05.13 (only
  `has_public_proof`).
- **Q-05-2** (answered in #6: option (a)) (RN-309, RN-304, RN-305): what happens to the profile when the person raises a level or adds
  a competency with an example? (i) If the level accepted from the example is lower than the one
  requested, does the higher of the current and the accepted level apply (as in step 3 of RN-510)
  or is the whole change rejected? (ii) In the added competency, is the indicator `GEN_n`, as in
  the extraction? (iii) Does an added competency with accepted level 0 go into the profile (with
  level 0) or is it discarded? Options: (a) higher of current and accepted, `GEN_n`, level 0
  discarded; (b) change only if the accepted level is equal to or higher than the requested one,
  otherwise nothing changes and the person sees the accepted level; (c) like (a), but level 0 goes
  in marked as edited. Blocked tasks: 05.10.
- **Q-05-3** (answered in #6: option (a)) (RN-310, RN-210, RN-306): the current role comes "from the most recent experience". (i) Who
  chooses that experience: the code, by the dates, or the LLM? And without dates, or with
  simultaneous experiences? (ii) The start and end dates come from the LLM and are not checked
  (RN-302 only checks the excerpt); do they need to appear in the experience's excerpt? Options:
  (a) the code chooses (no end date = current; then, the latest start date; ties by the order in
  the resume), the LLM only suggests the mapping to a curated role and area, and dates that do not
  appear in the excerpt become null; (b) the LLM chooses and suggests everything, and the person's
  confirmation (already required by RN-310) is enough. Blocked tasks: 05.11 (only the choice of
  the experience and the check of the dates).
- **Q-05-4** (answered in #6: Anthropic, official SDK, with a new ADR) (CLAUDE.md "Stack", ADR 0001; an author decision, not an RN ambiguity): which LLM
  provider and which client library? The stack says "API providers, behind the ports; provider and
  model in environment variables", without naming a provider, library or price, and the plan
  cannot invent one. Options: (a) the author chooses the provider and its official SDK (new ADR
  and `uv add`); (b) a generic HTTP client, without an SDK (requires choosing the HTTP library,
  also outside the stack; stage 7 has the same need for search, Q-07-11). Along with it: the
  prices per token for the RN-904 cost metric, in environment variables. Blocked tasks: 05.5 and
  05.15.
- **Q-05-5** (answered in #6: option (c)) (RN-306, RN-501; CLAUDE.md "Conventions"): what is the safe path when the LLM fails
  twice in the extraction or in the assessment? CLAUDE.md says "the rule's safe path applies
  (nothing is assigned)", but neither of the two RNs defines that path. In the assessment, "nothing
  assigned" is level 0 in all competencies: all become gaps, the interview asks about everything
  and the map shows 0 where the resume might prove more. Options: (a) level 0 everywhere and the
  session goes on; (b) the stage stops with an error message, without computing gaps, and the
  person tries again; (c) in the extraction, an empty profile and the person adds through examples
  (RN-309); in the assessment, (b). Blocked tasks: 05.7 and 05.13 (only the double failure
  branch).
- **Q-05-6** (answered in #6: option (b)) (RN-905, RN-904, RN-814): what happens to the evaluation in CI when it starts calling
  the real provider? Today it is ~10 cases × (2 calls + up to 2 per question, with `MAX_QUESTIONS`
  15) per PR that touches domain, LLM, use cases, evaluation or matrices; PRs without access to the
  secret (Dependabot, forks) cannot measure; `MAX_MONTHLY_COST_USD` is "to be defined" and applies
  to the demo, not to CI. Options: (a) the whole set with the real provider on every PR, and a
  missing key fails the PR; (b) cache of the answers by hash of the full request (prompt, version,
  model, input) between CI runs, with a full run without cache, scheduled or manual; (c) a fixed
  subset on the PR and the whole set manual or scheduled; and, without the secret: fail or run
  only the metrics that do not depend on the LLM, with a notice. It is the same question as Q-10-9
  (six roles) and touches Q-13-4 (full run): unify them. Blocked tasks: 06.12; 05.14 goes on with
  decision 9.
