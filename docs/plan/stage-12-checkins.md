# Stage 12 — Check-ins and email reminder

> Origin: CLAUDE.md, "Implementation order", item 12.
> Status: PENDING

## Goal

The person comes back whenever they want (with a date suggested by the chosen interval), records
the status of the items and new evidence, answers questions about gaps to confirm and receives a
new version of the profile and of the plan when something changed, without marking DONE raising a
level. Whoever opts in receives an email reminder with only the link to sign in.

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-107 | Check-ins in the MVP | yes |
| RN-701 | Interval among `CHECKIN_INTERVALS_WEEKS`, default `DEFAULT_CHECKIN_INTERVAL`, suggested date, early check-in | yes |
| RN-702 | Opt-in reminder, can be turned off, email with only the link | yes (production scheduler depends on the author) |
| RN-703 | Recording of status and new evidence (example or public proof link) | yes |
| RN-704 | Marking DONE never raises a level; request for an example after DONE in PROOF or STUDY | yes |
| RN-705 | Questions about PENDING or UNCLASSIFIED gaps up to `MAX_CHECKIN_QUESTIONS` | yes |
| RN-706 | New version of the profile and of the plan; history that can be consulted | yes |
| RN-707 | No penalty for delay; no guilt or urgency messages | yes |
| RN-708 | Goal change in the check-in, by RN-514 | yes (RN-514 in stages 6 and 11) |
| RN-206, RN-307 | Public proof link in the check-in, without raising a level | partial (stages 4 and 6) |
| RN-207 | Check-in messages anonymized before the LLM | partial (stage 4) |
| RN-305 | New evidence from the check-in only supports a level with a valid example | partial (stage 1) |
| RN-407 | Draft label on the check-in screens | partial (stage 11) |
| RN-410 | Check-in uses the new version of the matrix and warns the person | partial (stages 2, 6 and 11) |
| RN-502 | The same check-in input generates the same new version | partial (stage 1) |
| RN-514 | Reused by RN-708 | partial (stages 6 and 11) |
| RN-603, RN-610, RN-612 | Horizon, hours and discarded items in the new version | partial (stage 7) |
| RN-801 | Relation between the reminder link and the magic link (Q-12-2) | partial (stage 8) |
| RN-803, RN-804, RN-805, RN-806 | Check-ins stored without the conversation, logs with only IDs, deleted with the account and included in "download my data" | partial (stage 8) |
| RN-808 | Texts generated in the check-in and in the email go through the terms list | partial (stage 7) |
| RN-812, RN-813 | Check-in texts in pt-BR and en; screens in WCAG 2.2 AA | partial (stage 9) |
| RN-814 | Check-in respects the cost pause and does not count as an analysis | partial (stage 8 or 9) |

## Depends on

- Stage 1: state machine with the CHECKIN stage; accepted level; classification.
- Stage 4: message anonymizer and link map (RN-206).
- Stage 6: stage 3 questions and classification, reused by RN-705; RN-514.
- Stage 7: plan generation, allocation (RN-610), review by the person (RN-612), RN-808 filter.
- Stage 8: persisted account (the `checkin_interval_weeks` and `email_reminder` fields come in
  12.10, not in stage 8); `EmailSender` port and adapter;
  magic link; the RN-805 periodic task mechanism (notice and deletion for inactivity), if stage 8
  has already defined it.
- Stage 9: frontend, i18n and accessibility check.
- Stage 11: RN-514 across matrices (11.10, for 12.8) and draft label component (11.12, for 12.13).

## Deliverables

- `backend/src/gradus/domain/checkin.py` (new): suggested date, status, check-in changes, new
  version decision.
- `backend/src/gradus/use_cases/do_checkin.py`; `backend/src/gradus/use_cases/send_reminders.py` (new).
- `backend/src/gradus/adapters/persistence/`: check-in and history tables, Alembic migration.
- `backend/src/gradus/adapters/email/`: reminder template in pt-BR and en.
- `backend/src/gradus/api/`: check-in, history and preferences routes; command that triggers the reminders.
- `backend/src/gradus/config.py`: `CHECKIN_INTERVALS_WEEKS`, `DEFAULT_CHECKIN_INTERVAL`, `MAX_CHECKIN_QUESTIONS`.
- `data/forbidden_terms.yaml`: section of guilt and urgency terms (pt and en).
- `docs/adr/0003-periodic-tasks.md` (proposal, if stage 8 does not have an equivalent ADR yet).
- `frontend/src/`: check-in, history and preferences screens; pt-BR and en keys.

## Tasks

Each task becomes a `stage-12/<slug>` branch and a PR. Execution order from top to bottom.

- [ ] **12.1 Interval and suggested date** · RN-701 · Size S · Depends on: stage 8
  - Test first: `test_rn701_interval_outside_checkin_intervals_weeks_is_refused`;
    `test_rn701_without_choice_default_checkin_interval_applies`;
    `test_rn701_suggested_date_is_base_plus_interval` (Hypothesis: for any base date and allowed
    interval, the difference is exactly the interval in weeks);
    `test_rn701_checkin_before_suggested_date_is_accepted`.
  - Implementation: `domain/checkin.py`: `validate_interval(interval, allowed)` and
    `suggested_date(base, interval_weeks)`; parameters in `config.py`.
  - Blocked by: Q-12-1 (only which date is the base, chosen in the use case).
  - Done when: `uv run pytest -k rn701` passes; `uv run mypy src` passes.

- [ ] **12.2 Item status and level only with evidence** · RN-703, RN-704, RN-707 · Size M · Depends on: stages 1 and 7
  - Test first: `test_rn703_accepted_statuses_are_the_four_in_the_specification`;
    `test_rn704_marking_done_never_raises_level` (Hypothesis: any sequence of status changes in any
    plan leaves all levels the same);
    `test_rn704_level_only_rises_with_evidence_accepted_by_rn302_to_rn305`;
    `test_rn707_checkin_delay_does_not_change_levels_gaps_or_items` (Hypothesis on the check-in
    date after the suggested date; horizon and weeks stay out until Q-12-4).
  - Implementation: `domain/checkin.py`: `apply_status(...)` and `apply_new_evidence(...)`, which
    delegates to `domain/evidence.py`.
  - Done when: the tests pass.

- [ ] **12.3 When the check-in generates a new version** · RN-706 · Size S · Depends on: 12.2
  - Test first: `test_rn706_no_change_does_not_generate_version` (the check-in is recorded with an
    empty `generated_plan_id`); `test_rn706_status_change_generates_new_plan_version`;
    `test_rn706_level_change_generates_new_profile_and_plan_version`;
    `test_rn706_matrix_change_generates_new_version`;
    `test_rn706_status_only_change_and_profile_version`.
  - Implementation: `domain/checkin.py`: `checkin_changes(...)` and `versions_to_generate(changes)`.
  - Blocked by: Q-12-3 (only `test_rn706_status_only_change_and_profile_version`).
  - Done when: the tests pass.

- [ ] **12.4 do_checkin use case: status and new evidence** · RN-703, RN-704, RN-305, RN-206, RN-307, RN-207, RN-814 · Size M · Depends on: 12.3, stages 4 and 6
  - Test first: `test_rn703_checkin_records_status_of_each_item`;
    `test_rn207_checkin_message_goes_through_anonymizer`;
    `test_rn305_course_example_in_checkin_does_not_support_level`;
    `test_rn307_public_proof_link_in_checkin_does_not_raise_level`;
    `test_rn704_example_request_only_for_done_proof_or_study_item`;
    `test_rn814_checkin_pauses_at_cost_ceiling_and_does_not_count_as_analysis`.
  - Implementation: `use_cases/do_checkin.py` with fake ports; session in CHECKIN until COMPLETED;
    a link confirmed by the person becomes a public proof only as reinforcement.
  - Note (from the 04.14 review, Q-04-3 (a), answered in #5): a check-in has no resume in the
    session, so its messages cannot use `anonymize_message` (which needs a `SessionMemory`);
    they need another entry point that runs the anonymizer with entity recognition only (no
    name parts and no name learned from the message, links numbered from 1 in the check-in),
    plus the metric of Q-04-3 (c).
  - Blocked by: Q-12-6 (only the gap reclassification and the RESUME_ADJUSTMENT from new evidence).
  - Done when: the tests pass; review by `privacy-guardian` with no findings.

- [ ] **12.5 Questions about gaps to confirm** · RN-705, RN-507, RN-509, RN-510, RN-511 · Size M · Depends on: 12.4, stage 6
  - Test first: `test_rn705_checkin_asks_at_most_max_checkin_questions` (Hypothesis on the answers);
    `test_rn705_only_asks_about_pending_or_unclassified_gaps`;
    `test_rn705_follow_up_counts_toward_ceiling`; `test_rn705_person_can_skip_or_end`.
  - Implementation: reuse `domain/interview.py` with the ceiling and the set of eligible gaps as
    parameters. `next_gap` (01.14) looks only at UNCLASSIFIED, as in stage 3; in the check-in, the
    PENDING ones are also eligible.
  - Blocked by: Q-12-5 (order between PENDING and UNCLASSIFIED and follow-ups already used).
  - Done when: the tests pass.

- [ ] **12.6 New version of the profile and of the plan** · RN-706, RN-603, RN-610, RN-612, RN-502 · Size M · Depends on: 12.3, 12.5, stage 7
  - Test first: `test_rn706_done_and_discarded_items_stay_in_history`;
    `test_rn706_previous_version_can_still_be_consulted`;
    `test_rn610_5_new_version_never_exceeds_available_total` (Hypothesis);
    `test_rn502_same_checkin_generates_same_version`; `test_rn603_horizon_of_new_version`.
  - Implementation: assembly of the new version in `domain/plan.py` and `use_cases/do_checkin.py`;
    the LLM only writes the text of new items, as in stage 7.
  - Blocked by: Q-12-3 (what carries over from one version to the next) and Q-12-4 (horizon and
    weeks).
  - Done when: the tests pass.

- [ ] **12.7 Matrix with a new version in the check-in** · RN-410, RN-706, RN-501 · Size M · Depends on: 12.6
  - Test first: `test_rn410_changing_curated_matrix_does_not_change_existing_plan`;
    `test_rn410_next_checkin_uses_new_version_and_warns`;
    `test_rn501_reassessment_without_resume_uses_only_account_evidence`.
  - Implementation: at the start of the check-in, compare the plan's `matrix_version` with the
    loaded version; notice through a translation key.
  - Blocked by: Q-12-7.
  - Done when: the tests pass.

- [ ] **12.8 Goal in the check-in** · RN-708, RN-514 · Size S · Depends on: 12.4, 11.10
  - Test first: `test_rn708_changing_goal_in_checkin_recalculates_gaps_by_rn514`.
  - Implementation: the check-in calls the same goal change as 11.10.
  - Blocked by: Q-11-9 (inherited from RN-514).
  - Done when: the test passes.

- [ ] **12.9 Check-in persistence and history** · RN-706, RN-803, RN-804, RN-805, RN-806 · Size M · Depends on: 12.6, stage 8
  - Test first: `test_rn706_history_lists_all_plan_versions`;
    `test_rn803_checkin_does_not_store_conversation_messages`; `test_rn805_deleting_account_deletes_checkins`;
    `test_rn806_download_my_data_includes_checkins`; `test_rn804_checkin_log_only_with_ids_and_counts`.
  - Implementation: check-in and version tables; Alembic migration; history queries.
  - Done when: `uv run alembic upgrade head` applies; the tests pass; review by `privacy-guardian`.

- [ ] **12.10 Interval and reminder preferences** · RN-701, RN-702 · Size S · Depends on: 12.1, stage 8
  - Test first: `test_rn702_reminder_starts_off`; `test_rn702_person_turns_off_reminder_at_any_time`;
    `test_rn701_api_only_accepts_allowed_intervals`.
  - Implementation: preferences routes in `api/`; `email_reminder` and `checkin_interval_weeks` in
    the account.
  - Done when: the tests pass.

- [ ] **12.11 Sending the reminders** · RN-702, RN-707, RN-801, RN-804 · Size M · Depends on: 12.10
  - Test first: `test_rn702_without_opt_in_does_not_send`;
    `test_rn702_email_contains_nothing_from_profile_or_plan` (Hypothesis: random texts in the
    profile and in the plan never appear in the subject or the body; the function that assembles the
    email does not receive the profile or the plan); `test_rn702_email_has_only_the_sign_in_link`;
    `test_rn702_sending_is_idempotent_in_the_same_cycle`;
    `test_rn707_reminder_text_without_guilt_or_urgency_terms`; `test_rn804_reminder_log_without_email`.
  - Implementation: `use_cases/send_reminders.py` (`Clock`, `AccountRepository` and `EmailSender`
    ports); email template in `adapters/email/`, assembled with only the language and the link;
    record of the last reminded cycle so as not to repeat.
  - Blocked by: Q-12-1 (when and how many times to send) and Q-12-2 (which link and whether there is
    an unsubscribe link).
  - Done when: the tests pass; review by `privacy-guardian` with no findings.

- [ ] **12.12 Periodic triggering of the reminders** · RN-702 · Size S · Depends on: 12.11
  - Test first: `test_rn702_reminders_command_runs_once_and_exits` (with fake ports; the second run
    in the same cycle sends nothing).
  - Implementation: command `uv run python -m gradus.api.reminders` (the composition stays in
    `api/`); ADR `0003-periodic-tasks.md` with the scheduling options, reusing the RN-805 mechanism if
    stage 8 already has one; variable `LEMBRETES_ATIVOS` (off by default) that hides the opt-in while
    no scheduler is configured.
  - Done when: the command exists, is idempotent and the test passes; the ADR is in the PR. The
    choice of the production scheduler is the author's.

- [ ] **12.13 Frontend: check-in flow** · RN-701, RN-703, RN-704, RN-705, RN-707, RN-407, RN-812, RN-813 · Size M · Depends on: 12.4, 12.5, 11.12, stage 9
  - Test first: `test_rn701_api_returns_suggested_date_of_next_checkin` (FastAPI);
    `test_rn707_checkin_texts_without_guilt_or_urgency_terms` (reads `pt-BR.json` and `en.json` and
    applies the new section of `data/forbidden_terms.yaml`); component tests "RN-407: draft label in
    the check-in" and "RN-704: example request after DONE in PROOF or STUDY".
  - Implementation: status, new evidence, questions and closing screens; pt-BR and en keys.
  - Done when: the frontend tests, lint and build pass; the accessibility check passes.

- [ ] **12.14 Frontend: version history and preferences** · RN-706, RN-701, RN-702, RN-410 · Size M · Depends on: 12.9, 12.10, 12.13
  - Test first: `test_rn706_api_lists_previous_plan_versions`; component tests
    "RN-702: opt-in off by default and can be turned off" and "RN-410: new matrix notice".
  - Implementation: history screen (previous versions read-only) and preferences screen.
  - Done when: the frontend tests, lint and build pass; the accessibility check passes.

## Technical decisions

- **New module `domain/checkin.py`** for the suggested date, status and new version decision; the
  check-in interview reuses `domain/interview.py` with parameters.
- **Email assembled with only the language and the link.** The function does not receive the
  profile, the plan or the name: the RN-702 guarantee is structural, and the property test checks
  it.
- **Reminder idempotency** through a record of the last reminded cycle in the account. It is one
  field beyond the minimum contract of section 4, with no content from the person; it goes through
  `privacy-guardian`.
- **Scheduler:** sending is an idempotent use case called by a command. Since the project has not
  defined hosting yet, 12.12 proposes the ADR with the options and activates nothing in production;
  the opt-in stays hidden (`LEMBRETES_ATIVOS`) until the author configures the scheduler, so the
  interface does not promise a reminder that never goes out.
- **Guilt and urgency terms** in their own section of `data/forbidden_terms.yaml` (pt and en), in
  their own PR with review by the author; applied by a test to the fixed texts of the check-in and
  the email, and by the RN-808 filter to the texts generated during the check-in.
- **Email texts** in the same place stage 8 chose for the magic link email.

## Risks

- **Leak in the email** (subject, preview, name). Mitigation: a function that only receives the
  language and the link, a property test and `privacy-guardian`.
- **Duplicate sending** if the command runs twice. Mitigation: idempotency per cycle and a test.
- **Reminder turning into pressure** (RN-707). Mitigation: Q-12-1 and the list of guilt and urgency
  terms.
- **No scheduler in production.** Mitigation: opt-in hidden until the author configures it.
- **Reclassification in the check-in raising a level without evidence.** Mitigation: RN-704 property
  in 12.2.
- **Too many plan versions.** Mitigation: there is a new version only with a change (12.3).

## Open questions about the rules

> Author's answers in issue #13 (one `duvida-rn` issue per stage, with these questions as a
> checklist).

- **Q-12-1** (RN-701, RN-702, RN-707): from which date is the interval counted for the "suggested
  date of the next check-in", and how many reminders go out per cycle? Options for the base: (a) the
  date of the last check-in or, with none, of the first plan; (b) the date of the most recent plan
  version; (c) last access. Options for sending: (i) a single email on the suggested date, with no
  repetition; (ii) one per interval until there is a check-in; (iii) one on the date and another
  after a period, and no more. Repeating without limit may go against RN-707. Blocked tasks: 12.1
  (only the base in the use case) and 12.11.
- **Q-12-2** (RN-702, RN-801): "The email has only the link to sign in." Is it (a) the address of
  the sign-in page (`APP_BASE_URL`), where the person asks for the magic link; (b) a magic link,
  which by RN-801 is valid for only `MAGIC_LINK_VALIDITY_MINUTES` minutes and would expire before
  being read; (c) a magic link with its own validity, which changes RN-801? And can the email have
  an unsubscribe link (turn off the reminder in one click), or does "only the link to sign in"
  forbid it, leaving turning it off only in the account? Blocked tasks: 12.11.
- **Q-12-3** (RN-706, RN-704, RN-612): how is the new plan version born from the previous one?
  (1) Do NOT_STARTED and IN_PROGRESS items carry over with the same id, text and status, or is the
  plan redone? (2) "DONE and DISCARDED items stay in the history": do they leave the new version?
  (3) Marking DONE does not raise a level (RN-704), so the gap remains: does the new version create
  another item for it, leave the gap without an item, or send it to "to confirm"? (4) Does a status
  only change also generate a new version of the *profile*, which did not change? Options for (3):
  (a) the gap stays without a new item while the DONE is not reviewed; (b) generate a new item (for
  example, a proof of the application); (c) it goes to "to confirm". Blocked tasks: 12.3 (only the
  profile test) and 12.6.
- **Q-12-4** (RN-603, RN-610, RN-401, RN-707): in the version generated at the check-in, does the
  horizon restart? Options: (a) each version restarts with `min(HORIZON_WEEKS, deadline_months × 4)`
  from the check-in date, with the deadline unchanged; (b) the deadline is reduced by the time
  already passed since the goal, and the horizon shrinks (which can reach zero and make a late
  check-in change the plan, in friction with RN-707); (c) keep the previous version's calendar and
  only redistribute the remaining weeks. Blocked tasks: 12.6 (only
  `test_rn603_horizon_of_new_version`) and the date part of the RN-707 property in 12.2.
- **Q-12-5** (RN-705, RN-507, RN-511): in the check-in, what is the order between PENDING and
  UNCLASSIFIED gaps (RN-507 chooses only UNCLASSIFIED)? And does the `MAX_FOLLOW_UPS` limit apply
  per gap forever or per session (can a gap that stayed PENDING after a follow-up be followed up
  again in the check-in)? Options: (a) RN-505 order over both together, and follow-ups reset at each
  session; (b) UNCLASSIFIED before PENDING, and follow-ups accumulated; (c) only UNCLASSIFIED, and
  PENDING only if the person asks. Blocked tasks: 12.5.
- **Q-12-6** (RN-704, RN-510, RN-512, RN-705): does new evidence accepted in the check-in (an
  example requested after DONE, or given spontaneously) reclassify the gap by RN-510 (for example,
  EVIDENCE to INFORMATION) and generate a RESUME_ADJUSTMENT by RN-512? And does the example request
  after DONE count toward `MAX_CHECKIN_QUESTIONS` and allow a follow-up? Options: (a) apply RN-510
  and RN-512 as in stage 3, and the request counts toward the ceiling; (b) only update the level,
  without changing the type or generating an adjustment, and the request does not count toward the
  ceiling; (c) apply RN-510, but the example request has its own limit. Blocked tasks: 12.4 (only
  the reclassification) and 12.6.
- **Q-12-7** (RN-410, RN-706, RN-501, RN-208, RN-407): in the check-in where the matrix changed
  version, (1) is the switch automatic, or can the person stay on the old version? (2) Is the
  assessment against the matrix (RN-501) redone, now only with the stored evidence (the resume has
  already been discarded)? (3) For renamed, removed or new competencies, do the RN-514 rules apply?
  (4) Does the person's editing of the draft (RN-407) count as a "matrix change" for RN-706?
  (5) Does a matrix only change generate a new version of the profile? Options for (1) and (2):
  (a) automatic switch with a notice and reassessment by RN-501 with the account's evidence; (b) the
  person chooses to switch or keep; (c) automatic switch without reassessment, recalculating only the
  gaps with the levels already accepted. Blocked tasks: 12.7.
