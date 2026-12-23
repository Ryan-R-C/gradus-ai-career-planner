# Stage 09 — API and frontend for the whole flow, in pt-BR and en

> Origin: CLAUDE.md, "Implementation order", item 9.
> Status: PENDING <!-- PENDING | IN_PROGRESS | DONE -->

## Goal

At the end of the stage, a person can, in the browser, sign in by magic link, accept the privacy
notice, upload the resume, review the profile, set the goal, go through the interview, receive the
plan, review it, export it and manage the account (language, download data, delete), all in pt-BR
and en and in WCAG 2.2 AA. The API exposes the use cases of stages 4 to 8 with a versioned contract,
demo limits and no text from the person in logs, errors or browser storage. The public demo only
goes live when the hosting and cost questions have an answer.

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-101 | Public demo with open accounts | partial (09.29, blocked by Q-09-1, Q-09-2 and providers) |
| RN-104 | Transition type shown only as text | partial (derivation in stage 1) |
| RN-105 | Interface in pt-BR and en, as chosen; plan in the interface language; excerpts in the original language, marked with `lang` | yes (language change with a finished plan in Q-07-8) |
| RN-106 | Web only: no other channel | yes |
| RN-201, RN-202, RN-203, RN-205 | Refusal and anonymizer failure messages in the interface, by code | partial (rules in stage 4) |
| RN-204, RN-207 | End-to-end canary: the fake LLM receives only anonymized text | partial (anonymizer in stage 4) |
| RN-206, RN-307 | Confirmation of links as public proof and of the competencies | partial (09.20, blocked by Q-09-4) |
| RN-208 | File read from the request body in memory, without a temporary file; nothing in browser storage | partial (session memory in 08.14) |
| RN-308, RN-309, RN-310 | Routes and screens for self-perception, profile editing and current role | partial (rules in stages 1 and 5) |
| RN-401 | Goal form, without judging feasibility | partial (validation in stage 1) |
| RN-402 | Only curated roles in this stage | partial (free text in stage 11, 11.11) |
| RN-501 | Goal route triggers the assessment against the matrix | partial (stage 5) |
| RN-506 | Strengths marked in the map and in the plan | partial (stage 1) |
| RN-507, RN-508, RN-509, RN-510, RN-511 | Interview routes and screen: question, answer, skip, end, resume | partial (stages 1 and 6) |
| RN-514 | Back to the goal from the interview and from the plan | partial (stages 1 and 6) |
| RN-601, RN-602, RN-603, RN-607, RN-608, RN-609, RN-610, RN-611, RN-612, RN-613 | Plan routes and screen: sections in order, origin of the items, hours, resources, "sem recurso verificado", requirements, review, export | partial (generation in stage 7) |
| RN-801, RN-802, RN-805, RN-806 | Screens for sign-in, privacy notice, delete account and download data | partial (backend in stage 8) |
| RN-803, RN-804 | End-to-end canary through the API | partial (stage 8) |
| RN-807 | Exact fixed notice next to the plan | partial (export in stage 7) |
| RN-808 | No fixed interface text matches the list of forbidden terms | partial (list in stage 7) |
| RN-809 | Same tone in the fixed texts for underestimation, strengths and gaps | partial (prompts in stages 5 to 7) |
| RN-810 | Evidence visible on hover, on tap and on focus | yes |
| RN-811 | Gap map with current and expected level side by side, priority and kind; color never alone | yes |
| RN-812 | Every fixed text in the translation files; automatic guards | yes |
| RN-813 | WCAG 2.2 AA: components, automatic check and manual audit | yes |
| RN-814 | Limit of analyses per account and day and pause for cost | yes, after Q-09-1 |

## Depends on

- Stage 8: FastAPI application, sign-in, session cookie, consent (`require_consent`),
  persistence, deletion, "download my data", log policy.
- Stage 7: `generate_plan`, `review_plan`, `export_plan`, `TextCatalog` and the keys `plan.*` in
  the translation files.
- Stages 4 to 6: `prepare_resume` and `SessionMemory`, `analyze_resume`, assessment against the
  matrix and cost per call, `conduct_interview`.
- Stage 2: `MatrixRepository` (list of curated roles read from the matrices).
- Stage 1: session state machine (01.22 and 01.23, the latter blocked by Q-01-11).
- Stage 3: synthetic data for the frontend's simulated responses and the canary.

Stages of other batches that depend on this one: 10 (the roles route lists the six roles without
changing code, 10.15), 11 (screens for a free-text role and the draft label, 11.11 and 11.12; every
response with a matrix reports its `source`), 12 (check-in and history screens, 12.13 and 12.14) and
14 (address of the demo, if the author publishes it).

## Deliverables

- `backend/src/gradus/api/`: `schemas/`, `routes/sessions.py`, `routes/matrices.py`,
  `routes/plans.py`, `limits.py`, `openapi.py` (generates the contract).
- `backend/src/gradus/domain/limits.py` (new, RN-814) and the usage and cost tables.
- `backend/tests/api/`: routes, limits and end-to-end canary.
- `frontend/`: `package.json`, `package-lock.json`, `vite.config.ts`, `tsconfig.json`, `index.html`,
  linter configuration, `src/main.tsx`, `src/App.tsx`, `src/i18n/` (`index.ts`, `pt-BR.json`,
  `en.json`), `src/api/` (`client.ts`, `types.ts`, `openapi.json`), `src/navigation/`,
  `src/components/`, `src/screens/`, `src/tests/`.
- ADR: frontend tools (test runner, linter, automatic accessibility check, navigation between
  screens).
- `.env.example`: variables for limits and price per call (no invented values).

## Tasks

Each task becomes a `stage-09/<id>-<slug>` branch and a PR. Execution order from top to bottom.
The frontend tests use the same name format (`test_rnXXX_...`) in the test case title, for
traceability.

### Flow API

- [ ] **09.1 API contract: schemas, error codes and versioned OpenAPI** · RN-812, RN-804 · Size M · Depends on: 08.7
  - Test first: `test_rn812_api_errors_are_codes_without_text`;
    `test_rn804_error_response_does_not_echo_text_from_the_person`;
    `test_versioned_openapi_up_to_date` (the file in `frontend/src/api/openapi.json` is equal to the
    generated one).
  - Implementation: `api/schemas/` with Pydantic input and output models (no domain object
    exposed directly; every response with a matrix carries `source`, as stage 11 asks); enum of
    error codes (`CURRICULO_SEM_TEXTO`, `CURRICULO_GRANDE_DEMAIS`, `IDIOMA_NAO_SUPORTADO`,
    `ANONIMIZACAO_FALHOU`, `CONSENTIMENTO_PENDENTE`, `ETAPA_INVALIDA`, `LIMITE_ANALISES_DIA`,
    `PAUSA_POR_CUSTO` and the others the routes need); `uv run python -m gradus.api.openapi`
    writes the contract.
  - Done when: the tests pass.

- [ ] **09.2 Stage 1 in the API: resume upload** · RN-201, RN-202, RN-203, RN-204, RN-205, RN-208, RN-802 · Size M · Depends on: 09.1, 08.9, 08.12, stages 4 and 5
  - Test first: `test_rn208_upload_does_not_create_temporary_file` (temporary directory the same
    before and after; temporary file functions replaced by one that fails);
    `test_rn201_pdf_without_text_refused_with_code`;
    `test_rn202_above_the_limit_refused_with_code`;
    `test_rn203_unsupported_language_refused_with_code`;
    `test_rn205_anonymizer_failure_answers_error_without_calling_the_llm`;
    `test_rn802_upload_without_consent_refused`;
    `test_rn208_body_above_technical_limit_refused_without_reading`.
  - Implementation: `POST /api/sessions` (new session in RESUME; with another session open, see
    09.3) and `POST /api/sessions/{id}/resume` with the file in the raw body (`Content-Type` of
    PDF, of DOCX or `text/plain` for pasted text), read in memory with a technical byte ceiling,
    without multipart; calls `analyze_resume`; answers with the proposed profile (experiences,
    observed competencies with evidence, origin and language of each excerpt) or the refusal code.
  - Done when: the tests pass; `privacy-guardian` review without findings.

- [ ] **09.3 Session in progress and new analysis** (blocked by Q-09-3) · RN-208, RN-814, RN-803 · Size S · Depends on: 09.2
  - Test first: `test_rn803_new_resume_with_open_session` (behavior from the answer).
  - Implementation: the rule from the answer in `POST /api/sessions`. Until then, the route refuses
    to open a new session with another one open (`SESSAO_EM_ANDAMENTO`) and the interface offers to
    resume.
  - Done when: the test passes.

- [ ] **09.4 Stage 1 in the API: self-perception, editing, current role and confirmation** · RN-308, RN-309, RN-310, RN-207, RN-104 · Size M · Depends on: 09.2
  - Test first: `test_rn308_self_perception_computed_by_the_code`;
    `test_rn309_remove_and_lower_level_without_example`;
    `test_rn309_raising_level_without_valid_example_is_refused`;
    `test_rn309_change_sets_edited_by_person`;
    `test_rn310_curated_current_role_with_rung_or_text_with_area`;
    `test_rn207_free_text_goes_through_the_anonymizer`;
    `test_rn309_confirming_profile_leads_to_goal`.
  - Implementation: in `api/routes/sessions.py`: `POST …/self-perception` (level 1 to 4 and
    optional free text), `PATCH …/profile` (remove, lower level), `POST …/profile/examples`
    (example to add a competency or raise a level), `PUT …/current-role`,
    `POST …/profile/confirm`. Unconfirmed links do not go to the account (confirmation in 09.20).
  - Done when: the tests pass.

- [ ] **09.5 Stage 2 in the API: roles, goal, assessment and gap map** · RN-401, RN-402, RN-104, RN-501, RN-506, RN-514, RN-811, RN-410 · Size M · Depends on: 09.4, 08.12, stage 2
  - Test first: `test_rn401_deadline_and_hours_outside_the_limits_refused`;
    `test_rn401_any_target_rung_accepted`; `test_rn104_transition_type_derived_by_the_code`;
    `test_rn811_map_has_one_row_per_competency_of_the_target_matrix`;
    `test_rn514_back_to_goal_recomputes_gaps_and_restarts_questions`;
    `test_rn501_without_resume_text_uses_account_evidence`;
    `test_rn402_role_list_comes_from_the_matrix_repository`.
  - Implementation: `GET /api/matrices` (curated roles with rungs, in the interface language, read
    from the repository); `PUT …/goal` (validates through stage 1, derives the transition type,
    triggers the assessment against the matrix and returns the gap map and the strengths), also
    accepted in GAPS and PLAN (RN-514). The source of the assessment is the resume text when 08.14
    keeps it; until then, only the account evidence.
  - Done when: the tests pass.

- [ ] **09.6 Stage 3 in the API: interview** · RN-507, RN-508, RN-509, RN-510, RN-511, RN-207, RN-803 · Size M · Depends on: 09.5, stage 6
  - Test first: `test_rn508_ending_on_request_goes_to_the_plan`;
    `test_rn508_max_questions_ends`; `test_rn508_skip_marks_pending`;
    `test_rn508_without_gaps_skips_the_interview`; `test_rn207_answer_goes_through_the_anonymizer`;
    `test_rn803_resuming_after_api_restart_uses_saved_state`.
  - Implementation: `GET …/question` (current question, written in the interface language),
    `POST …/answers`, `POST …/skip`, `POST …/end`; state saved at each step; response with the
    updated gap map.
  - Done when: the tests pass.

- [ ] **09.7 Stage 4 in the API: plan** · RN-601, RN-602, RN-608, RN-612, RN-613, RN-807, RN-105 · Size M · Depends on: 09.6, 07.27, 07.29, 07.31, 07.32, 08.13
  - Test first: `test_rn601_background_generation_returns_complete_plan`;
    `test_rn602_item_with_competency_and_origin_of_the_evidence`;
    `test_rn608_mark_requirement_through_the_api`;
    `test_rn612_discarding_through_the_api_does_not_change_gaps`;
    `test_rn612_new_text_through_the_api_changes_only_the_text`;
    `test_rn613_md_and_pdf_export_with_fixed_notice`; `test_rn105_plan_in_the_interface_language`.
  - Implementation: in `api/routes/plans.py`: `POST …/plan` (202; background generation in the
    process; state GENERATING, READY or ERROR), `GET …/plan`, `GET /api/plans` (versions),
    `GET /api/plans/{version}`, `PUT /api/plans/{version}/requirements/{id}`,
    `PATCH /api/plans/{version}/items/{id}` (DONE or DISCARDED),
    `POST /api/plans/{version}/items/{id}/new-text`,
    `GET /api/plans/{version}/export?format=md|pdf` (generated in memory). Each generation creates
    a new version.
  - Done when: the tests pass.

- [ ] **09.8 Demo limits** (blocked by Q-09-1) · RN-814 · Size M · Depends on: 09.2, 09.7
  - Test first: `test_rn814_analysis_above_the_daily_limit_refused`;
    `test_rn814_ceiling_reached_pauses_llm_and_search`;
    `test_rn814_with_ceiling_reached_plan_export_and_deletion_work`;
    `test_rn814_account_count_goes_away_with_the_account`.
  - Implementation: `domain/limits.py` (pure decisions with count, limit, sum and ceiling);
    tables of usage per account and day and of cost per month (the latter without account);
    dependency on the routes that call an LLM or search; accumulated cost from the cost per call of
    stage 5 and the price per search query (environment variables filled in by the author);
    `MAX_ANALYSES_PER_ACCOUNT_DAY` and `MAX_MONTHLY_COST_USD` in `config.py`.
  - Done when: the tests pass.

- [ ] **09.9 End-to-end canary through the API** · RN-803, RN-804, RN-208, RN-204, RN-207, RN-607 (step 1) · Size M · Depends on: 09.7
  - Test first (database): `test_rn803_full_flow_without_resume_or_conversation_in_the_database`;
    `test_rn804_full_flow_without_text_or_email_in_the_log`;
    `test_rn204_fake_llm_received_only_anonymized_text` (synthetic personal data from stage 3);
    `test_rn607_1_fake_search_received_only_queries_without_data_about_the_person`;
    `test_rn208_full_flow_without_temporary_file`.
  - Implementation: only the test (the whole flow through the API, with fake LLM, search and email
    and a real database), plus the fixes it reveals.
  - Done when: the tests pass and the `privacy-guardian` review has no findings.

### Frontend base

- [ ] **09.10 Frontend skeleton** · RN-105, RN-812, RN-813, RN-106 · Size M · Depends on: —
  - Test first: `test_rn105_language_switch_changes_texts_and_html_lang`;
    `test_rn813_skip_to_content_link`.
  - Implementation: ADR "Frontend tools": test runner, linter, automatic accessibility check and
    navigation between screens, chosen from the official Vite and React documentation and approved
    by the author in the PR; no other dependency without a new ADR. Vite project with React and
    TypeScript (official template); scripts `dev`, `build`, `lint`, `typecheck` (`tsc --noEmit`)
    and `test` (runs once and exits); `package-lock.json` versioned; `/api` proxy to FastAPI in
    development; react-i18next with `src/i18n/pt-BR.json` and `en.json`, keeping the keys of stages
    7 and 8; language selector; `<html lang>` in sync; shell with a link to the content and
    `<main>`.
  - Done when: `npm ci && npm run lint && npm run typecheck && npm test && npm run build`
    pass and the CI Frontend job runs and passes.

- [ ] **09.11 Fixed text guards** · RN-812, RN-807, RN-808 · Size S · Depends on: 09.10
  - Test first: `test_rn812_pt_br_and_en_have_the_same_keys`;
    `test_rn812_same_interpolations_in_both_languages`;
    `test_rn812_components_without_literal_text` (TypeScript compiler API over `src/**/*.tsx`:
    no JSX text with letters and no literal in `aria-label`, `title`, `placeholder` and `alt`);
    `test_rn807_exact_fixed_notice_in_both_languages`.
  - Implementation: only tests; the RN-808 test over the translation files already exists (07.10)
    and starts covering the new keys.
  - Done when: `npm test` passes.

- [ ] **09.12 Accessibility base and components** · RN-813, RN-811 · Size M · Depends on: 09.10
  - Test first: `test_rn813_components_without_violations_in_the_automatic_check`;
    `test_rn813_theme_color_contrast_meets_aa` (contrast calculation of the theme variables:
    4.5:1 for text, 3:1 for components);
    `test_rn813_focus_goes_to_the_title_when_changing_screen`;
    `test_rn813_field_error_announced_and_linked_to_the_field`;
    `test_rn813_dialog_traps_and_returns_focus`.
  - Implementation: `src/components/`: `Button`, `Field` (label, description and error linked by
    `aria-describedby`), `StatusMessage` (`aria-live`), `Dialog`, `Loading`, `Stages` (current
    stage with text, never only color); touch targets of at least 24 × 24 px (2.5.8), visible focus
    (2.4.7) and not obscured (2.4.11), content that reflows at 320 px width (1.4.10).
  - Done when: the tests pass.

- [ ] **09.13 Typed API client** · RN-812 · Size S · Depends on: 09.1, 09.10
  - Test first: `test_rn812_every_api_error_code_has_a_translation` (reads the codes from
    `openapi.json`; key `errors.<code>` in both languages); `test_client_uses_only_openapi_routes`.
  - Implementation: `src/api/client.ts` (fetch with same-origin credentials, JSON, translated
    error codes), `src/api/types.ts` (written by hand from `openapi.json`).
  - Done when: `npm test` and `npm run typecheck` pass.

### Screens

- [ ] **09.14 Sign-in screens** · RN-801, RN-813 · Size M · Depends on: 09.12, 09.13, 08.8
  - Test first: `test_rn801_token_read_from_fragment_and_removed_from_url`;
    `test_rn801_same_message_for_any_email`;
    `test_rn801_expired_or_used_link_offers_a_new_request`;
    `test_rn813_sign_in_without_password_or_cognitive_test` (3.3.8) and without automatic
    violations.
  - Implementation: `src/screens/SignIn.tsx`, `ConfirmSignIn.tsx` (reads `#token`, clears the
    fragment with `history.replaceState`, makes the `POST`), sign-out in the account menu.
  - Done when: the tests pass and the flow works with the local backend.

- [ ] **09.15 Privacy notice** · RN-802, RN-813 · Size S · Depends on: 09.14, 08.9
  - Test first: `test_rn802_without_acceptance_does_not_reach_resume_upload`;
    `test_rn802_notice_shows_provider_and_periods_from_configuration`.
  - Implementation: `src/screens/PrivacyNotice.tsx` with the keys of 08.9, interpolating the
    provider and the periods from the API; accept button; without acceptance, the analysis screens
    lead here.
  - Done when: the tests pass.

- [ ] **09.16 Resume upload** · RN-201, RN-202, RN-203, RN-205, RN-208, RN-813 · Size M · Depends on: 09.15, 09.2
  - Test first: `test_rn201_pdf_without_text_shows_request_for_docx_or_pasted_text`;
    `test_rn202_size_message`; `test_rn203_language_message`;
    `test_rn205_failure_message_without_text_from_the_person`;
    `test_rn208_resume_does_not_go_to_browser_storage` (spies on `localStorage`,
    `sessionStorage` and `indexedDB`); `test_rn813_upload_by_keyboard_without_dragging` (2.5.7).
  - Implementation: `src/screens/Resume.tsx` with a file field (PDF, DOCX) and a pasted text
    area; dragging is optional, never the only means; upload of the raw body; messages by code;
    in-progress state announced.
  - Done when: the tests pass.

- [ ] **09.17 Visible evidence** · RN-810, RN-105, RN-813 · Size M · Depends on: 09.12
  - Test first: `test_rn810_excerpt_and_origin_on_hover_on_tap_and_on_focus`;
    `test_rn810_with_public_proof_when_there_is_one`;
    `test_rn105_excerpt_marked_with_the_original_language` (3.1.2);
    `test_rn813_hover_content_dismissable_with_esc_and_persistent` (1.4.13).
  - Implementation: `src/components/Evidence.tsx`: button that opens the excerpt, the origin label
    ("Documentada" or "Declarada na conversa", from the translations) and "with public proof", when
    there is one.
  - Done when: the tests pass.

- [ ] **09.18 Profile: competencies, experiences, editing and confirmation** · RN-309, RN-301, RN-810, RN-811 · Size M · Depends on: 09.17, 09.4
  - Test first: `test_rn309_remove_and_lower_level_without_example`;
    `test_rn309_raising_level_or_adding_competency_asks_for_example`;
    `test_rn309_change_shows_edited_flag`;
    `test_rn301_level_shown_with_number_and_scale_name` (never only color).
  - Implementation: `src/screens/Profile.tsx` (experiences, observed competencies with level, name
    of the section 2.1 scale coming from the translations and evidence), editing and confirmation
    actions.
  - Done when: the tests pass.

- [ ] **09.19 Self-perception and current role** · RN-308, RN-809, RN-310, RN-104 · Size M · Depends on: 09.18
  - Test first: `test_rn308_no_evidence_of_stated_level_does_not_speak_of_overestimation`
    (no pt or en key uses "superestim" or "overestim");
    `test_rn308_underestimation_cites_the_highest_level_evidence`;
    `test_rn809_messages_of_the_three_situations_with_the_same_structure` (same interpolations; the
    tone is reviewed by the author in the PR); `test_rn310_curated_role_with_rung_or_text_with_area`.
  - Implementation: `src/screens/SelfPerception.tsx` (levels 1 to 4 with the descriptions of
    section 2.1 and optional free text) and `src/screens/CurrentRole.tsx`.
  - Done when: the tests pass.

- [ ] **09.20 Public proof links** (blocked by Q-08-1; Q-09-4 answered by Q-05-1 in #6: option (a)) · RN-206, RN-307, RN-810 · Size M · Depends on: 09.18
  - Test first: `test_rn206_only_confirmed_links_go_to_the_account`;
    `test_rn307_public_proof_does_not_change_level`;
    `test_rn206_link_type_suggested_by_the_domain`.
  - Implementation: route and screen for confirming the links (`[LINK_n]` with a suggested type),
    with the link to the competencies that the answer defines.
  - Done when: the tests pass.

- [ ] **09.21 Goal** · RN-401, RN-402, RN-104, RN-514, RN-813 · Size M · Depends on: 09.12, 09.5
  - Test first: `test_rn401_deadline_and_hours_limits_with_announced_error`;
    `test_rn401_no_message_about_deadline_feasibility`;
    `test_rn514_back_to_goal_available_in_the_interview_and_in_the_plan` (with a notice that the
    gaps will be recomputed).
  - Implementation: `src/screens/Goal.tsx` (curated role and rung, deadline, hours, optional
    company type; limits coming from the API; only curated roles until 11.11).
  - Done when: the tests pass.

- [ ] **09.22 Gap map** · RN-811, RN-506, RN-813 · Size M · Depends on: 09.12, 09.17, 09.5
  - Test first: `test_rn811_one_row_per_competency_with_current_and_expected_side_by_side`;
    `test_rn811_color_never_alone_label_and_number_in_every_cell`;
    `test_rn506_strength_marked_with_text`; `test_rn813_table_with_associated_headers`.
  - Implementation: `src/components/GapMap.tsx` with `<table>` (competency, current level,
    expected level, priority, kind), evidence through 09.17.
  - Done when: the tests pass.

- [ ] **09.23 Interview** · RN-507, RN-508, RN-511, RN-813, RN-208 · Size M · Depends on: 09.22, 09.6
  - Test first: `test_rn508_skip_and_end_always_available`;
    `test_rn508_on_reload_shows_the_current_question`;
    `test_rn813_answer_being_processed_announced` (4.1.3);
    `test_rn208_messages_do_not_go_to_browser_storage`.
  - Implementation: `src/screens/Interview.tsx` (question, answer, skip, end, progress as text,
    map beside or below).
  - Done when: the tests pass.

- [ ] **09.24 Plan: sections and items** · RN-601, RN-602, RN-603, RN-607 (steps 4 and 7), RN-609, RN-610, RN-611, RN-807, RN-407, RN-408, RN-608, RN-105 · Size M · Depends on: 09.17, 09.22, 09.7
  - Test first: `test_rn601_sections_in_template_order`;
    `test_rn602_every_item_shows_its_origin`;
    `test_rn610_dedicate_x_h_per_week_in_weeks_a_to_b` (number in the language's format);
    `test_rn607_4_resource_with_title_domain_and_access_date`;
    `test_rn607_7_topic_without_resource_shows_no_verified_resource`;
    `test_rn609_to_confirm_and_overview_without_hours`;
    `test_rn807_exact_fixed_notice_next_to_the_plan`;
    `test_rn408_draft_shows_notice_in_place_of_the_requirements`.
  - Implementation: `src/screens/Plan.tsx` and section and item components; external links with
    `rel="noopener noreferrer"`; language from `Plan.language` until Q-07-8.
  - Done when: the tests pass.

- [ ] **09.25 Plan: actions** · RN-608, RN-612, RN-613, RN-813 · Size M · Depends on: 09.24
  - Test first: `test_rn608_mark_have_do_not_have_or_in_progress`;
    `test_rn612_discard_asks_for_confirmation_and_request_new_text`;
    `test_rn613_buttons_download_md_and_pdf`;
    `test_rn813_generation_in_progress_announced`.
  - Implementation: generation with state (polling and `aria-live`), requirements, DONE,
    DISCARDED and new text, export, list of versions.
  - Done when: the tests pass.

- [ ] **09.26 Account** · RN-805, RN-806, RN-105, RN-814 · Size M · Depends on: 09.14, 08.15, 08.16
  - Test first: `test_rn806_download_my_data_downloads_json`;
    `test_rn805_delete_account_explains_asks_for_confirmation_and_signs_out`;
    `test_rn105_language_saved_in_the_account`;
    `test_rn814_messages_for_cost_pause_and_daily_limit` (keys and display by error code; the codes
    only come out of the API after 09.8).
  - Implementation: `src/screens/Account.tsx` (language, download my data, delete account with a
    dialog that says it is immediate and cannot be undone); before sign-in, only the language
    preference stays in the browser.
  - Done when: the tests pass.

### Wrap-up

- [ ] **09.27 Full flow in the frontend tests, in pt-BR and en** · RN-105, RN-812, RN-813 · Size M · Depends on: 09.14 to 09.26 (the ones not blocked)
  - Test first: `test_rn105_full_flow_in_pt_br`; `test_rn105_full_flow_in_en`;
    `test_rn812_no_translation_key_missing_in_the_flow`;
    `test_rn813_all_screens_without_automatic_violations`.
  - Implementation: API responses simulated with synthetic data (no real resume), from sign-in to
    export.
  - Done when: `npm test` passes in CI.

- [ ] **09.28 WCAG 2.2 AA audit** · RN-813 · Size M · Depends on: 09.27
  - Test first: one regression test per fixed finding, `test_rn813_<criterion>_<screen>`.
  - Implementation: manual script per screen (keyboard only, screen reader, 200% zoom and 320 px
    width, contrast, targets, focus, hover content, status messages, language of parts,
    accessible authentication); findings fixed or opened as an issue; result recorded in the PR
    description.
  - Done when: no level A or AA finding open without an issue; the author approved the PR.

- [ ] **09.29 Public demo deployment** (blocked by Q-09-1, Q-09-2 and Q-08-6; Q-07-11 answered in #8: the agent compares providers and proposes in an ADR at the start of 07.22) · RN-101, RN-805, RN-814, RN-802, RN-804 · Size M · Depends on: 09.8, 09.27, 08.6, 08.17, 07.17, 07.24
  - Test first: `test_rn101_production_configuration_requires_providers_ceiling_and_secrets` (the
    application does not start in production without the mandatory variables).
  - Implementation: on the chosen hosting service: HTTPS, frontend and API on the same origin,
    environment variables (no secret in git), migrations on deployment, daily scheduling of
    `gradus.api.inactivity`, WeasyPrint system dependencies, log and backup policy according to
    Q-08-2. Checklist in the PR: cost ceiling set, providers configured, notice with the real
    provider name, no blocked task of stages 7 to 9 that affects the flow (07.17, 07.24, 08.14)
    still open.
  - Done when: the demo address serves the whole flow, the scheduling ran once (log with only
    counts) and the author approved the checklist.

## Technical decisions

- **REST API with JSON under `/api`, on the same origin as the frontend** (Vite proxy in
  development; same domain in production), for the `SameSite=Lax` cookie and the `Origin` check of
  stage 8.
- **Errors by code**, translated in the frontend; the API never returns the received text (not even
  in FastAPI's default 422, replaced in 08.7).
- **Resume in the raw request body**, not in multipart: Starlette's `UploadFile` uses a temporary
  file that may go to disk above a certain size (check in the Starlette code and documentation),
  which breaks RN-208. Technical byte ceiling before reading.
- **Plan generation in the background** in the process itself (202 and polling), because the time
  grows with the number of items, LLM calls and link checks. A restart loses the generation in
  progress; the person asks again.
- **Every plan generation creates a new version**; nothing is overwritten (RN-706, RN-410).
- **Flow session with its id in the path** (`/api/sessions/{id}/…`), which serves the options of
  Q-09-3 and Q-01-11.
- **Frontend tools by ADR** (09.10): the stack fixes React, Vite, TypeScript and react-i18next;
  test runner, linter, automatic accessibility check and navigation come from the official Vite and
  React documentation and go through the author's approval. Application state with React itself;
  no extra library without an ADR.
- **Client types written by hand** from the versioned `openapi.json`, with a contract test on both
  sides (09.1 and 09.13), without a new code generator.
- **Nothing from the person in the browser beyond the page memory:** resume, messages and plan
  never go to `localStorage`, `sessionStorage` or `indexedDB`; only the language preference before
  sign-in.
- **Language of each excerpt** reported by the API: RESUME by `resume_language`; CONVERSATION by
  the `LanguageDetector` over the excerpt itself, on reading, without storing. The frontend marks
  `lang` (3.1.2).
- **Only curated roles** on the goal screen until stage 11, which brings free text (RN-402) and the
  draft.

## Risks

- **Large frontend.** Mitigation: one screen per task, base components first (09.10 to 09.13).
- **Slow LLM calls.** Mitigation: announced states (`aria-live`), plan generation in the
  background.
- **Accessibility regression.** Mitigation: automatic check in every screen test (09.12, 09.27)
  and manual audit (09.28).
- **API contract diverging from the client.** Mitigation: versioned OpenAPI and tests on both sides.
- **Text from the person leaking through errors, logs, temporary files or the browser.**
  Mitigation: 09.2, 09.9, 09.16, 09.23 and the `privacy-guardian` review.
- **Incomplete flow because of open questions** (Q-07-1 without study items, Q-07-2 without links,
  Q-08-1 without the resume text after the upload, Q-09-4 without public proofs). Mitigation: each
  part follows the safe path and 09.29 does not publish the demo while they are open.
- **Cost without a ceiling in the public demo.** Mitigation: 09.29 depends on 09.8 and Q-09-1.

## Open questions about the rules

> Author's answers in issue #10 (one `duvida-rn` issue per stage, with these questions as a checklist).

Questions from other stages used here: **Q-01-11** (session transitions, including whether a new
analysis is always a new session), **Q-07-8** (plan language when the person changes the interface
language), **Q-08-1** (resume text and link map between requests), **Q-07-11** and **Q-08-6**
(search and email providers).

- **Q-09-1** (RN-814, section 13): the demo limits have four loose ends. (i)
  `MAX_MONTHLY_COST_USD` is "to be defined": what value, and what does the application do if the
  variable is not set (does not start in production, has no ceiling or a zero ceiling)? (ii) Are
  "monthly" and "per day" a calendar month and day, and in which time zone (UTC or
  America/Sao_Paulo), or rolling windows of 30 days and 24 hours? (iii) What counts as an analysis:
  every new resume upload, or only what goes through reading and anonymization and reaches the LLM
  (does a scanned PDF refused by RN-201 count)? (iv) Is the cost measured with LLM per-token prices
  and per-search-query prices that the author provides in environment variables (the plan cannot
  invent prices)? And a plan generation already in progress when the ceiling is reached: (a) it
  finishes, and the ceiling may be exceeded by one generation; (b) it stops, and the remaining
  topics are left "sem recurso verificado"; (c) it stops, and the plan is not generated? Blocked
  tasks: 09.8 and 09.29.

- **Q-09-2** (RN-101, RN-805, RN-802): where does the public demo run? The hosting of the API needs
  to be decided (one process or several, which weighs on Q-08-1), the managed PostgreSQL (with or
  without backups, see Q-08-2), the frontend files on the same origin as the API, the daily run of
  the deletion for inactivity (08.17), the WeasyPrint system dependencies, the domain with HTTPS and
  the data region: the RN-802 notice only mentions the LLM outside Brazil; if the database is also
  outside Brazil, does the notice need to say so? The author chooses; the plan does not suggest
  names. Blocked tasks: 09.29.

- **Q-09-3** (section 4 `Session`, RN-208, RN-803, RN-814; related to Q-01-11): can an account have
  more than one open session? What happens to the session in progress (for example, in the middle
  of the interview) when the person uploads a new resume? Options: (a) one open session per
  account; a new resume ends the previous one after confirmation, and previous profiles and plans
  remain as versions; (b) several sessions in parallel, each with its own goal; (c) a new resume is
  only accepted after the session in progress reaches the plan or is abandoned by the person.
  Blocked tasks: 09.3 (until the answer, `POST /api/sessions` refuses to open a new session with
  another one open and the interface offers to resume).

- **Q-09-4** (answered by Q-05-1 in #6: option (a)) (RN-206, RN-307, RN-810, section 4): to which
  competencies does the person link a public proof, and when? RN-206 says to confirm the links "and
  of which competencies" during the session (the link map cannot be stored), but in stage 1 there
  are only observed competencies, with a free label and without an `id` (`ObservedCompetency`), and
  the target matrix has not been chosen yet; later, the assessment against the matrix has
  `has_public_proof`, which RN-810 shows. Options: (a) link to the observed competencies, and a
  matrix competency becomes "with public proof" when the assessment uses evidence from the same
  observed competency; (b) the confirmation of the competencies happens after stage 2, against the
  target matrix, still in the same session; (c) in stage 1 the person only confirms which links are
  proof, and links the matrix competencies later, on the gap map screen. Blocked tasks: 09.20.
