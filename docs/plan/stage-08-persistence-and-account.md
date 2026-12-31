# Stage 08 — Persistence, magic link sign-in, consent, deletion and "download my data"

> Origin: CLAUDE.md, "Implementation order", item 8.
> Status: PENDING <!-- PENDING | IN_PROGRESS | DONE -->

## Goal

At the end of the stage, the account really exists: PostgreSQL with Alembic migrations, passwordless
sign-in by magic link (token stored only as a hash), acceptance of the privacy notice before the
first analysis, persistence of only what RN-803 allows (profiles, evidence, goals, assessments, gaps,
session state and plans, in versions), "delete my account" at once, deletion for inactivity with a
notice, "download my data" as JSON and logs with only IDs and metrics. The FastAPI application is
born here, with the sign-in and account routes; the flow routes and all the screens belong to stage 9.

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-101 | Account open to anyone with the privacy rules fully in force (sign-in, consent, deletion, logs) | partial (deployment in 09.29) |
| RN-206 | Only confirmed public proofs go to the database; the `n → url` map never does | partial (confirmation in 09.20; memory in 08.14) |
| RN-208 | Nothing from the resume file or full text in the database; the session memory is discarded | partial (crossing between requests in Q-08-1) |
| RN-302 | Stored evidence is the literal excerpt already checked, without the source text | partial (check in stage 1) |
| RN-307 | Confirmed public proofs stay in the account, linked to the competencies | partial (link in Q-09-4) |
| RN-309 | `edited_by_person` flag persisted | partial (editing in stages 5 and 9) |
| RN-410 | `matrix_id` and `matrix_version` stored with assessments, gaps and plans; an old plan does not change | partial (check-in in stage 12) |
| RN-501 | Assessment result stored by (`profile_version`, `matrix_id`, `matrix_version`, prompt version) | partial (assessment in stage 5) |
| RN-514 | Saved state restarts `questions_asked` when the goal changes | partial (rule in stage 1, route in 9) |
| RN-607 | Search cache in PostgreSQL for `SEARCH_CACHE_DAYS` (step 6), with no data about the person | partial (search in stage 7) |
| RN-706 | Profile and plan versions are never overwritten | partial (check-in in stage 12) |
| RN-801 | Single-use magic link, valid for `MAGIC_LINK_VALIDITY_MINUTES`, no password, token only as a hash; sign-in session by cookie | yes (screens in stage 9) |
| RN-802 | Acceptance with a date in `consented_at`; no analysis without acceptance; notice keys with the four items | partial (screen in stage 9; Q-08-4) |
| RN-803 | Schema with only what may be stored, guarded by a test and a privacy canary | yes |
| RN-804 | Global log policy: only IDs, stages, states, types, counts, times and costs | yes (checked end to end in 09.9) |
| RN-805 | Immediate deletion of everything in the account; deletion for inactivity with prior notice | partial (production scheduling in 09.29; Q-08-2) |
| RN-806 | JSON with all the account's data | partial (button in stage 9) |
| RN-812 | Texts of the emails and of the privacy notice in the translation catalog | partial (frontend in stage 9) |

## Depends on

- Stage 1: entities, `Session` and the state machine, `Parameters` in `config.py`, `Clock` port.
- Stage 3: synthetic data generator and cases (canary resume, 08.18).
- Stage 4: `SessionMemory` and the anonymizer context (decision 11 of stage 4 leaves the crossing
  between requests to this stage); anonymizer.
- Stage 5: `analyze_resume`, assessment against the matrix (RN-501) and cost per call.
- Stage 6: `conduct_interview` and the interview state.
- Stage 7: plan entities (07.1), `TextCatalog` (07.7), `SearchCache` port (07.25) and
  `generate_plan` (07.27).

Stages 5 to 7 use in-memory repositories; this stage implements the same ports with SQLAlchemy
(the CLAUDE.md convention is the `AccountRepository` port, split into smaller protocols in the same
module if it grows). Stages of other batches that depend on this one: 9 (API and screens), 11
(draft in the account, 11.6), 12 (account, `EmailSender`, periodic tasks; the fields
`email_reminder` and `checkin_interval_weeks` come in 12.10).

## Deliverables

- `backend/pyproject.toml` and `backend/uv.lock`: SQLAlchemy 2, Alembic, the PostgreSQL driver from
  the ADR, FastAPI with the server of the installation given in the FastAPI documentation (for the
  `fastapi dev` in CLAUDE.md).
- `backend/alembic.ini`; `backend/src/gradus/adapters/persistence/`: `database.py`, `tables.py`,
  `rn803_map.py`, repositories and `migrations/`.
- `backend/src/gradus/domain/account.py` (new): link validity and inactivity status.
- `backend/src/gradus/ports/`: `account_repository.py` (`AccountRepository`), `email.py`
  (`EmailSender`).
- `backend/src/gradus/use_cases/`: `sign_in.py`, `give_consent.py`, `delete_account.py`,
  `download_my_data.py`, `delete_inactive_accounts.py`.
- `backend/src/gradus/adapters/email/`: `memory.py` and the provider adapter (08.6).
- `backend/src/gradus/api/`: `main.py`, `composition.py`, `log.py`, `errors.py`, `authentication.py`,
  `routes/sign_in.py`, `routes/account.py`, `inactivity.py` (command).
- `backend/src/gradus/config.py`: `MAGIC_LINK_VALIDITY_MINUTES`, `INACTIVITY_DELETION_DAYS`,
  `DELETION_NOTICE_DAYS` and technical settings (sign-in session duration, display name of the
  LLM provider, environment).
- `frontend/src/i18n/pt-BR.json` and `en.json`: keys `email.*` and `privacy.notice.*`.
- `.github/workflows/ci.yml`: `postgres:16` service in the Backend job and `alembic upgrade head`.
- `.env.example`: new variables, with no secret.
- ADR: PostgreSQL driver and synchronous mode; periodic tasks (stage 12 reuses it).
- Tests in `backend/tests/adapters/persistence/`, `backend/tests/use_cases/` and
  `backend/tests/api/`.

## Tasks

Each task becomes a `stage-08/<id>-<slug>` branch and a PR. Execution order from top to bottom.

### Database

- [ ] **08.1 Database, Alembic and PostgreSQL in CI** · RN-803 · Size M · Depends on: —
  - Test first: `test_rn803_migrations_go_up_down_and_up` (upgrade head → downgrade base →
    upgrade head); `test_rn803_every_table_matches_an_item_that_may_be_stored` (every
    table in the `MetaData` is in `rn803_map.py`, linked to an item of the "kept" list of RN-803 or
    to technical data with no content from the person, such as the search cache);
    `test_rn803_no_column_with_a_forbidden_content_name` (guard by name: `resume`,
    `file`, `message`, `conversation`, `marker_map` and similar).
  - Implementation: ADR "PostgreSQL driver and synchronous SQLAlchemy" (driver chosen among the ones
    the SQLAlchemy 2 documentation lists for PostgreSQL, checked there); `uv add` of the
    dependencies; `adapters/persistence/database.py` (engine and session factory from
    `DATABASE_URL`, `echo` off); `backend/alembic.ini` and `migrations/` reading the `MetaData` of
    `tables.py`; `db` fixture in `tests/conftest.py` (migration once, transaction rolled back per
    test); `db` marker registered in `pyproject.toml`; in `ci.yml`, `postgres:16` service,
    `DATABASE_URL`, `EXIGIR_BANCO=1` (without a database, the test fails instead of skipping) and
    `uv run alembic upgrade head`.
  - Done when: `docker compose up -d db && uv run alembic upgrade head` works and
    `uv run pytest -m db -q` passes locally and in CI.

### Account and sign-in

- [ ] **08.2 Account and magic link: domain and use cases** · RN-801, RN-804 · Size M · Depends on: stage 1
  - Test first (fake ports): `test_rn801_token_stored_only_as_hash` (the fake repository
    never receives the plain token); `test_rn801_link_valid_for_magic_link_validity_minutes` (before
    and exactly at the limit); `test_rn801_single_use_link`;
    `test_rn801_expired_or_used_link_does_not_open_a_session`;
    `test_rn801_request_answers_the_same_with_and_without_an_account`;
    `test_rn801_first_sign_in_creates_account_without_consent`;
    `test_rn801_sign_in_session_also_stored_only_as_hash`;
    `test_rn804_no_log_with_email_or_token` (caplog).
  - Implementation: `domain/account.py` with `Account` (section 4, without the check-in fields, which
    come in 12.10) and `link_is_valid(link, *, now)`; `ports/account_repository.py` and
    `ports/email.py`; `use_cases/sign_in.py` with `request_magic_link(email, language)` (normalized
    email, high-entropy random token, SHA-256 stored, validity of `MAGIC_LINK_VALIDITY_MINUTES`,
    email with `URL_BASE_APP/sign-in#token=…`), `sign_in_with_link(token)` (consumes the link,
    creates the account the first time, opens a sign-in session with its own token stored as a
    hash, updates `last_access_at`) and `sign_out(session_token)`.
  - Done when: `uv run pytest tests/use_cases/test_sign_in.py -q` passes;
    `MAGIC_LINK_VALIDITY_MINUTES` in `config.py` with the initial value of section 13.

- [ ] **08.3 Persistence of accounts, links and sign-in sessions** · RN-801, RN-803 · Size M · Depends on: 08.1, 08.2
  - Test first (database): `test_rn801_atomic_single_use_with_two_simultaneous_confirmations` (two
    connections consume the same link; only one succeeds);
    `test_rn801_database_never_has_plain_token` (scans every text column);
    `test_rn801_expired_links_are_deleted`; `test_rn803_unique_email_per_account`.
  - Implementation: tables `account` (id, email, interface_language, consented_at, created_at,
    last_access_at, deletion_notice_sent_at), `magic_link` (hash, email, language, created_at,
    expires_at, used_at) and `sign_in_session` (hash, account_id with `ON DELETE CASCADE`,
    created_at, expires_at); consumption with `UPDATE … WHERE used_at IS NULL AND expires_at > now
    RETURNING`; SQLAlchemy repository for the accounts part of `AccountRepository`; migration.
  - Done when: `uv run pytest -m db -q` passes.

- [ ] **08.4 Sign-in email: port, in-memory adapter and text** · RN-801, RN-812, RN-804 · Size S · Depends on: 08.2, 07.7
  - Test first: `test_rn801_sign_in_email_has_only_the_link_and_fixed_text` (the function that
    builds the email receives only the language and the link);
    `test_rn812_email_texts_come_from_the_catalog_in_both_languages`;
    `test_rn804_sending_does_not_log_email_or_link`.
  - Implementation: `adapters/email/memory.py` (in-memory outbox, for tests and development;
    nothing in logs or on disk); building the email with the `TextCatalog`; keys
    `email.sign_in.*` in pt-BR and en. The language is the one sent in the request (common to the
    options of Q-08-3 for a new account).
  - Done when: the tests pass.

- [ ] **08.5 Language of the emails** (blocked by Q-08-3) · RN-801, RN-805, RN-105 · Size S · Depends on: 08.4
  - Test first: `test_rn801_email_language_for_existing_account` and
    `test_rn805_inactivity_notice_language` (behavior from the answer).
  - Implementation: `email_language(account, request_language)` used by 08.2 and 08.17.
  - Done when: the tests pass.

- [ ] **08.6 Email provider adapter** (blocked by Q-08-6) · RN-801, RN-804 · Size M · Depends on: 08.4
  - Test first: `test_rn801_request_to_provider_carries_only_recipient_subject_and_body`;
    `test_rn801_click_tracking_off` (the link in the body sent is exactly the one generated);
    `test_rn804_provider_error_does_not_leak_email_into_log`.
  - Implementation: adapter according to the official documentation of the chosen provider
    (checked, not from memory); choice by `EMAIL_PROVEDOR` in `api/composition.py`; key and sender
    only from the environment.
  - Done when: the tests pass and a manual send, with the author's key, arrives.

### API

- [ ] **08.7 API: application, composition, errors and logs** · RN-804, RN-101 · Size M · Depends on: —
  - Test first: `test_rn804_log_only_with_allowed_fields` (a field outside the list disappears from
    the output); `test_rn804_exception_with_text_does_not_leak_into_log_or_response` (test route
    that raises an exception with a canary sentence);
    `test_rn804_validation_error_does_not_echo_the_received_value`;
    `test_rn804_access_log_without_query_string`; `test_rn804_database_error_logs_only_the_type`.
  - Implementation: `api/main.py` (application and `GET /api/health`); `api/composition.py`
    (assembles the adapters according to `config.py`); `api/log.py` (global configuration:
    structured output with only the allowed fields, such as `event`, `*_id`, `stage`, `state`,
    `kind`, `count`, `duration_ms`, `cost_usd`; message arguments discarded; access log without
    query string; `account_id` left off the list by the provisional reading of Q-08-2; it never
    names `pypdf` or `pypdf.*`, whose logger the PDF reader of task 04.5 keeps above CRITICAL
    because pypdf's warnings quote the document, and it does not use `dictConfig` options that
    reset existing loggers);
    `api/errors.py` (responses with a `code`, without received text; log with only the exception
    type and the request id, never `str(exc)`).
  - Also (RN-804, from the 04.13 review): error reporting never captures frame locals (no
    `locals` in tracebacks, no `capture_locals`/`include_locals` in a reporter or in the log
    formatter). An error from the `ResumeReader` or the `LanguageDetector` propagates out of
    `prepare_resume` (it is not turned into an outcome), and its frames hold the resume text in
    local variables.
  - Done when: `uv run fastapi dev src/gradus/api/main.py` starts, `/api/health` answers 200 and
    the tests pass.

- [ ] **08.8 Sign-in API: link, confirmation, cookie session and sign-out** · RN-801, RN-804 · Size M · Depends on: 08.3, 08.4, 08.7
  - Test first: `test_rn801_request_and_confirm_opens_session`;
    `test_rn801_token_never_in_a_server_url` (the link uses `#token`; no route receives a token in
    the query string); `test_rn801_confirming_twice_fails_the_second_time`;
    `test_rn801_cookie_httponly_secure_and_samesite`;
    `test_rn801_post_from_another_origin_is_refused`; `test_rn801_sign_out_deletes_sign_in_session`;
    `test_rn804_sign_in_flow_without_email_in_log`.
  - Implementation: `api/routes/sign_in.py` with `POST /api/sign-in/link` ({email, language}; 202
    always), `POST /api/sign-in/confirm` ({token}; sets the cookie), `POST /api/sign-in/sign-out`;
    `GET /api/account` (email, language, whether the notice was already accepted);
    `api/authentication.py` with the `current_account` dependency (401 without a session; updates
    `last_access_at` at most once an hour) and the `Origin` check on methods that change state;
    outbox route only with `AMBIENTE=desenvolvimento`.
  - Done when: the tests pass; the flow works with the development frontend of 09.14.

- [ ] **08.9 Consent: acceptance and gate** · RN-802, RN-812 · Size M · Depends on: 08.8, 07.7
  - Test first: `test_rn802_analysis_without_consent_is_refused` (`require_consent`
    dependency on a test route; code `CONSENTIMENTO_PENDENTE`);
    `test_rn802_acceptance_stores_consented_at_from_the_clock`;
    `test_rn802_notice_has_the_four_items_in_both_languages` (keys for: what is stored, sending of
    the anonymized text to the provider `{provedor}` with possible processing outside Brazil,
    retention period, how to delete); `test_rn802_provider_name_comes_from_configuration`.
  - Implementation: `use_cases/give_consent.py`; `POST /api/account/consent`;
    `GET /api/account/privacy-notice` (display name of the LLM provider, from configuration, and
    the periods `INACTIVITY_DELETION_DAYS` and `DELETION_NOTICE_DAYS`); `require_consent`
    dependency, which stage 9 puts on every route that analyzes; keys `privacy.notice.*` in pt-BR
    and en, with the text proposed in the PR for the author to review.
  - Done when: the tests pass and the author approved the notice text in the PR.

- [ ] **08.10 Notice version and new acceptance** (blocked by Q-08-4) · RN-802 · Size S · Depends on: 08.9
  - Test first: `test_rn802_new_notice_asks_for_new_acceptance` and
    `test_rn802_notice_names_the_email_provider` (according to the answer).
  - Implementation: accepted notice version (if the answer asks for it) and new keys.
  - Done when: the tests pass.

### Account data

- [ ] **08.11 Persistence of the profile, evidence and public proofs** · RN-803, RN-206, RN-307, RN-309, RN-302, RN-706 · Size M · Depends on: 08.1
  - Test first (database): `test_rn803_profile_saved_and_read_by_version`;
    `test_rn706_new_analysis_creates_new_version_without_deleting_the_previous_one`;
    `test_rn302_stored_evidence_is_the_literal_excerpt_without_the_source_text`;
    `test_rn206_only_confirmed_public_proofs_reach_the_repository`;
    `test_rn309_edited_by_person_persisted`.
  - Implementation: tables `evidence` (account_id, id, origin, excerpt, source_id, start, end,
    example in JSONB, created_at) and `profile` (account_id, version, resume_language, self-reported
    and evidenced level, self-perception, and current role, experiences, observed competencies and
    public proofs in JSONB); repository for the ports that stage 5 uses in memory; migration;
    `rn803_map.py` updated.
  - Note (from the 04.14 review, RN-302): a message's `source_id` (`message_<n>`) is unique only
    within one session; a later session or check-in starts again at `message_1`. Stored
    conversation evidence needs its `source_id` qualified (by session or profile version) so
    that two sessions' ids do not collide.
  - Done when: `uv run pytest -m db -q` passes.

- [ ] **08.12 Persistence of goal, assessments, gaps and session state** · RN-803, RN-501, RN-410, RN-514 · Size M · Depends on: 08.11
  - Test first (database): `test_rn501_result_reused_for_the_same_key`;
    `test_rn501_another_prompt_or_matrix_version_is_not_reused`;
    `test_rn803_resuming_uses_saved_state_without_conversation` (after a "restart", the next
    question is the same one that would come without a restart);
    `test_rn410_assessments_and_gaps_record_matrix_and_version`;
    `test_rn514_changing_goal_restarts_questions_asked_in_saved_state`.
  - Implementation: tables `goal`, `assessment` (key of RN-501), `gap_state` (map of gaps with
    kinds and follow-ups, in JSONB) and `session` (id, account_id, stage, questions_asked,
    created_at, updated_at); repositories for the ports of stages 5 and 6; migration.
  - Done when: `uv run pytest -m db -q` passes.

- [ ] **08.13 Persistence of the plans and of the search cache** · RN-803, RN-607 (step 6), RN-410, RN-706 · Size M · Depends on: 08.12, 07.25, 07.27
  - Test first (database): `test_rn706_new_generation_creates_version_without_overwriting`;
    `test_rn410_old_plan_keeps_matrix_version`;
    `test_rn607_6_database_cache_expires_after_search_cache_days`;
    `test_rn607_1_search_cache_has_no_account_column`.
  - Implementation: tables `plan` (account_id, version, created_at, matrix_id, matrix_version,
    profile_version, language, content in JSONB) and `search_cache` (key = hash of the normalized
    query, language and area; resources in JSONB; `accessed_on`); plan repository and PostgreSQL
    adapter of the `SearchCache` port; migration.
  - Done when: `uv run pytest -m db -q` passes.

- [ ] **08.14 Session memory between requests** (blocked by Q-08-1) · RN-208, RN-206, RN-501, RN-803 · Size M · Depends on: 08.12, stage 4 (`SessionMemory`)
  - Test first: `test_rn208_text_available_until_the_plan_and_discarded_after`;
    `test_rn208_text_never_on_disk` (and "never in the database", depending on the option);
    `test_rn206_link_map_goes_away_with_the_session`;
    `test_rn501_without_resume_text_uses_only_account_evidence`;
    `test_rn803_marker_map_never_persisted`.
  - Implementation: the option from the answer for keeping the `SessionMemory` between requests,
    with discarding when the plan is generated (07.27), on expiry and when the account is deleted
    (08.15).
  - Note (from the 04.14 review, RN-206, RN-302): `anonymize_message` returns a new
    `SessionMemory` and the old one becomes stale (`StaleSessionMemory`); keep only the newest,
    and serialize the message requests of one session (the stale check and the advance are not
    atomic across threads).
  - Done when: the tests pass and the `privacy-guardian` review has no findings.

- [ ] **08.15 Delete my account** · RN-805, RN-803 · Size M · Depends on: 08.11, 08.12, 08.13
  - Test first (database): `test_rn805_deletion_removes_every_row_of_every_table_with_account_id`
    (walks the `MetaData`, covering future tables, such as the ones of stage 12);
    `test_rn805_deletion_is_immediate_and_ends_sign_in_sessions`;
    `test_rn805_email_goes_away_from_the_database`;
    `test_rn805_session_memory_discarded_on_deletion`;
    `test_rn805_search_cache_without_personal_data_remains`.
  - Implementation: `ON DELETE CASCADE` on every table with `account_id`;
    `use_cases/delete_account.py`; `DELETE /api/account` with an explicit confirmation body
    (204 and cookie deleted); discarding of the account's `SessionMemory`.
  - Done when: the tests pass.

- [ ] **08.16 Download my data** · RN-806, RN-803 · Size M · Depends on: 08.11, 08.12, 08.13
  - Test first (database): `test_rn806_export_covers_every_table_with_account_id` (walks the
    `MetaData`; only the authentication secret tables stay in an exception list, with a
    justification); `test_rn806_only_data_of_the_own_account`;
    `test_rn806_without_token_or_session_hash`; `test_rn806_json_generated_in_memory_without_file`.
  - Implementation: `use_cases/download_my_data.py` (account without secrets, profiles, evidence,
    public proofs, goals, assessments, gaps, sessions and plans, with `format_version`);
    `GET /api/account/data` with a download `Content-Disposition`.
  - Done when: the tests pass.

- [ ] **08.17 Deletion for inactivity and periodic tasks** · RN-805, RN-804 · Size M · Depends on: 08.15, 08.4
  - Test first: `test_rn805_notice_deletion_notice_days_before_deletion`;
    `test_rn805_account_deleted_after_inactivity_deletion_days`;
    `test_rn805_access_after_the_notice_cancels_the_deletion`;
    `test_rn805_without_notice_sent_does_not_delete`;
    `test_rn805_property_never_deletes_without_notice_in_advance` (Hypothesis over dates);
    `test_rn805_running_twice_on_the_same_day_does_not_resend_notice`;
    `test_rn805_notice_email_without_profile_or_plan_data`;
    `test_rn804_command_logs_only_counts`.
  - Implementation: in `domain/account.py`, `inactivity_status(last_access_at,
    notice_sent_at, *, now, inactivity_deletion_days, deletion_notice_days)` → NOTHING, NOTIFY or
    DELETE; `use_cases/delete_inactive_accounts.py`; command
    `uv run python -m gradus.api.inactivity`, idempotent; notice language by an injected function
    (08.5); ADR "Periodic tasks" (idempotent command called by a scheduler of the hosting service,
    to be chosen in 09.29; stage 12 reuses it for the reminders).
  - Done when: the tests pass and the ADR is in the PR; `INACTIVITY_DELETION_DAYS` and
    `DELETION_NOTICE_DAYS` in `config.py`.

- [ ] **08.18 Privacy canary in persistence** · RN-803, RN-804, RN-208, RN-206 · Size M · Depends on: 08.11, 08.12, 08.13, 07.27
  - Test first (database): `test_rn803_database_without_resume_conversation_map_or_unconfirmed_link`
    (use cases of stages 5 to 7 with fake LLM and search and real repositories; synthetic resume
    with canary sentences that do not become evidence, an unconfirmed link and messages with a
    canary; after the plan, every column of every table, converted to text, without a canary,
    without the unconfirmed URL and without markers with their values);
    `test_rn804_flow_logs_without_text_or_email`.
  - Implementation: only the test, plus the fixes it reveals.
  - Done when: the tests pass and the `privacy-guardian` review has no findings.

- [ ] **08.19 Limit on link requests** (blocked by Q-08-5) · RN-801, RN-101 · Size S · Depends on: 08.8
  - Test first: `test_rn801_requests_above_the_limit_do_not_send_email` (according to the answer,
    with the same 202 response so as not to reveal accounts).
  - Implementation: the limit the answer defines (a new parameter goes into section 13 first).
  - Done when: the test passes.

## Technical decisions

- **Synchronous SQLAlchemy** with synchronous FastAPI routes (they run in the thread pool); simpler
  to test and enough for the demo. The driver comes from the SQLAlchemy 2 documentation; ADR in 08.1.
- **Relational keys and documents in JSONB.** Account, evidence, versions and cache keys are
  columns; the content of the profile, the gap map and the plan goes in JSONB, serialized by
  Pydantic schemas in the adapter (the domain stays without Pydantic).
- **Versions are only appended.** Profile and plan are never overwritten (RN-706, RN-410).
- **Deletion and export driven by the `MetaData`:** every table with `account_id` has
  `ON DELETE CASCADE` and goes into the JSON of RN-806, and the tests walk the `MetaData`, so a
  new table (stages 11 and 12) is covered without changing the test. Only the authentication
  secrets (link and session hashes) stay out of the JSON, because they are credentials, not the
  person's data.
- **Magic link token:** high-entropy random, SHA-256 in the database (a fast hash is enough for a
  long random token), single use by an atomic `UPDATE`. The link carries the token in the fragment
  (`/sign-in#token=…`): the fragment does not go to the server, to access logs or to the Referer
  header, and automatic link readers in the email, which do not run the JavaScript that makes the
  `POST`, do not consume the token.
- **Sign-in session** by an `HttpOnly`, `Secure` (outside development) and `SameSite=Lax` cookie,
  with its own token stored as a hash; `Origin` check on methods that change state. The duration
  is a technical setting outside section 13, with an initial value proposed in the PR of 08.8 for
  the author to approve. The name `SignInSession` avoids confusion with the domain's `Session`.
- **Same response** for any email in the link request, so as not to reveal who has an account.
- **Global log policy** (`api/log.py`): applies to every module, libraries included; no message
  with arguments, no `str(exc)`, SQL without parameters.
- **The account is born at the first sign-in**; acceptance is separate and mandatory before the
  first analysis.
- **`last_access_at`** changes on any authenticated request (at most one write per hour).
- **Inactivity:** notice sent once; deletion only if the notice went out at least
  `DELETION_NOTICE_DAYS` days ago and there was no access after it; any access resets the process.
- **Check-in fields** (`email_reminder`, `checkin_interval_weeks`) come with stage 12 (12.10), with
  their opt-in rule.
- **Tests with a database** marked `db`; in CI, a missing database is a failure, not a skip.

## Risks

- **Q-08-1 without an answer** leaves the resume text only in the upload request. Mitigation:
  RN-501 already defines the path without the text (only account evidence); assessment quality
  drops, but nothing is assigned without evidence.
- **Leaks through exceptions, SQL or the access log.** Mitigation: global policy of 08.7 and
  canaries (08.7, 08.18, 09.9).
- **Hosting backups and logs keeping a deleted account.** Mitigation: Q-08-2 and the checklist of
  09.29.
- **Link consumed by automatic email readers.** Mitigation: token in the fragment, `POST` made by
  the frontend.
- **Use of the link request to send mass email.** Mitigation: Q-08-5 and the same response for
  everyone.
- **Deletion for inactivity stalled** while there is no scheduler. Mitigation: idempotent command
  ready; 09.29 does not publish the demo without a scheduler.
- **Schema growing without a guard.** Mitigation: `rn803_map.py` and the test of 08.1 block a table
  without a justification.

## Open questions about the rules

> Author's answers in issue #9 (one `duvida-rn` issue per stage, with these questions as a checklist).

Question from another stage used here: **Q-04-3** (how to recognize the person's name in messages
when the resume has already left the session; the choice in Q-08-1 weighs on it).

- **Q-08-1** (RN-208, RN-206, RN-803, RN-501; golden rule 3; decision 11 of stage 4): how does the
  `SessionMemory` (anonymized resume text, `n → url` map of the links and anonymizer context)
  cross the requests between the resume upload and the plan generation, if each step of the flow is
  a separate HTTP request? RN-208 says to discard the text only after the plan; RN-803 forbids
  storing the text "after the session" and the marker map always; golden rule 3 says nothing from
  the resume goes to disk. Taken literally, RN-803 would allow storing the anonymized text in the
  database during the session, but not the map. Options: (a) memory of the API process, per
  session, with expiry: nothing touches the disk, but it requires a single process, and a restart
  or deployment erases the memory (the person uploads the resume again; without it, the assessment
  uses only the account evidence, as RN-501 provides); (b) database, only the anonymized text (the
  map stays in memory), deleted when the plan is generated and on expiry: survives a restart, but
  goes against the strict reading of golden rule 3 and may end up in backups (Q-08-2); (c) browser:
  the server returns the anonymized text and the link map with a signature (HMAC with a server
  key), the frontend keeps them only in memory and sends them again in the calls that need them;
  the server checks the signature (prevents forging evidence) and stores nothing; reloading the
  page loses the memory; (d) database, encrypted with a key that exists only in memory. Blocked
  tasks: 08.14; in stage 9, the use of the resume text after the upload request (09.5) and the
  confirmation of links (09.20).

- **Q-08-2** (RN-805, RN-804): what may remain after "delete my account" and deletion for
  inactivity? (i) RN-804 allows IDs in logs; a log with `account_id` keeps linking events to a
  deleted account. (ii) Database backups at the hosting service keep the account for a while after
  deletion. (iii) RN-805 says "only aggregate metrics remain, without identification", without
  saying which. Options for (i): (a) logs never carry `account_id`, only random request and session
  IDs (stricter provisional reading, used in 08.7); (b) they carry `account_id`, with a short
  retention set by the author; (c) `account_id` is acceptable, because without the account it
  identifies no one. For (ii): (a) no backup in the demo; (b) backups with a maximum retention
  stated in the RN-802 notice. For (iii): a list of allowed metrics (for example, analyses per day
  and cost per month, without account). Blocked tasks: none in full (08.7 follows (i)(a)); the
  answer changes the list of log fields and the checklist of 09.29.

- **Q-08-3** (RN-801, RN-805, RN-105): in what language do the magic link email and the inactivity
  deletion notice go, and in what language does the link page open? Options: (a) the language of
  the page where the person asked for the link (the frontend sends it); (b) the account's
  `interface_language` when the account exists, and (a) for a new account; (c) bilingual email
  (pt-BR and en in the same email). The inactivity notice has no page of origin, so only (b) or
  (c) work for it. Blocked tasks: 08.5 (until then, 08.4 and 08.8 use the language of the request,
  which (a) and (b) give for a new account, and 08.17 receives the language by an injected
  function).

- **Q-08-4** (RN-802): (i) should the privacy notice also name the email provider, which receives
  the person's address (RN-802 only requires the LLM provider)? And the search provider, which
  only receives queries without personal data? (ii) If the notice changes (for example, a change of
  LLM provider), does the person need to accept again before the next analysis? The model only has
  `consented_at`. Options for (i): (a) only what RN-802 lists; (b) include the email provider. For
  (ii): (a) single acceptance; (b) store the accepted notice version and ask for a new acceptance
  when it changes. Blocked tasks: 08.10.

- **Q-08-5** (RN-801, RN-814, RN-101): the demo is public and the link request sends email to any
  address typed. Without a limit, Gradus can be used to send emails to third parties and use up
  the provider's quota; RN-814 limits analyses, not link requests. Options: (a) no limit; (b) a
  limit per email (for example, N requests per hour), with a new parameter in section 13; (c) a
  limit per email and per request origin, counted only in memory. Blocked tasks: 08.19.

- **Q-08-6** (RN-801, RN-805, RN-702; an author decision, not an RN ambiguity): which email
  provider and which sender address? The adapter needs sending by API, a sender domain configured
  for delivery, and open and click tracking turned off: tracking replaces the link with a redirect
  through the provider, which receives the whole URL, including the fragment with the token, as a
  parameter. The plan does not suggest names. Blocked tasks: 08.6 (and, through it, 09.29).
