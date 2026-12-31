# Stage 06 — End-to-end interview, evaluation script and CI

> Origin: CLAUDE.md, "Implementation order", item 6.
> Status: PENDING <!-- PENDING | IN_PROGRESS | DONE -->

## Goal

The interview of conversation stage 3 runs end to end: the domain picks the gap, the LLM only
writes the question and structures the answer, and the code classifies. The runner from plan stage
3 drives the personas against the real Gradus. `evaluation.run` computes the RN-904 metrics that
exist so far, records the versions (RN-908) and fails the PR when a metric with a target of 0 goes
above 0 (RN-905).

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-507 | Question written by the LLM, in the interface language, asking for a concrete example, without receiving the level or the gap; picking the gap belongs to the domain | partial (picking in 01.14; RN-808 on the questions in 07.34; writing failure in Q-06-4) |
| RN-508 | The loop ends by the domain's conditions; with no gaps, stage 3 is skipped | partial (condition (a) in 01.18, Q-01-7) |
| RN-509 | `StructuredAnswer` schema, one retry, vague answer on the second failure, excerpt checked in the message | yes (the domain part is in 01.15) |
| RN-510 | Domain classification applied to each answer | partial (step 2 depends on Q-01-5) |
| RN-511 | Follow-up written by the LLM and counted in `questions_asked` | yes (limit in the domain, 01.14 and 01.16) |
| RN-512 | Conversation evidence accepted in steps 2 and 3 delivered in the interview result | partial (RESUME_ADJUSTMENT item in 07.3) |
| RN-513 | PENDING and UNCLASSIFIED gaps delivered as "to confirm" | partial (plan block in 07.2) |
| RN-514 | Goal change within the same matrix: new assessment, gaps recomputed, conversation evidence kept, `questions_asked` starts over | partial (keeping the kind in Q-06-1; across matrices in 11.10) |
| RN-502 | End-to-end property: same structured answers, same gaps, question order and kinds | partial (allocation in stage 7) |
| RN-207 | The persona's answers go through the anonymizer before the LLM | yes, for the interview |
| RN-209, RN-210 | Metric of evidence taken from a planted sensitive excerpt; employment gap case measured | partial (inferences and filter in Q-06-3) |
| RN-305 | Metric of examples with an invented fact | partial (method in Q-06-2) |
| RN-903 | Runner connected to the real Gradus, with no LLM playing the person | yes |
| RN-904 | Gap precision and recall, kind accuracy per kind, mean level error, questions until the HIGH ones are closed, sensitive evidence, cost and p50 and p95 latency | partial (links and `[preencher]` in 07.33; judge in stage 13) |
| RN-905 | Exit codes for every metric with a target of 0; workflow paths | partial (cost and key in Q-05-6; plan paths in 07.33) |
| RN-908 | Report with the versions of prompts, provider, model, matrices, domain list and set | partial (the domain list comes to exist in stage 7; baseline in 13) |
| RN-902 | Report of the set's composition in each run | partial (new roles and categories in stages 10 and 11) |

## Depends on

- Stage 1: `next_gap` and `interview_end_reason` (01.14), `classify_answer` and
  `Classification` (01.15), `apply_classification` (01.16; INFORMATION in 01.17, blocked by
  Q-01-5), end condition (a) (01.18, Q-01-7), `Session`, `Event` and `transition` (01.22),
  determinism properties (01.24), `Parameters` with `MAX_QUESTIONS` and
  `MAX_FOLLOW_UPS` (01.2).
- Stage 3: runner, `SystemUnderTest` protocol, cases and personas.
- Stage 4: `anonymize_message`, personal data metric, `run` with exit codes.
- Stage 5: `LLM` port, structured output, recorder, `analyze_resume`, `set_goal`,
  headline metric, `evaluation/gradus_system.py`.
- Stages that depend on this one: 7 (`generate_plan` consumes the interview result; 07.34 applies
  RN-808 to the questions), 10, 11 and 13 (use `run` and the report), 12 (reuses the interview in
  the check-in).

## Deliverables

- `backend/src/gradus/ports/llm.py`: `write_question` and `structure_answer`.
- `backend/src/gradus/adapters/llm/prompts/interview_question/v1.md`,
  `prompts/interview_answer/v1.md` and the matching schemas.
- `backend/src/gradus/use_cases/conduct_interview.py` (`InterviewResult`) and the goal change in
  `use_cases/set_goal.py`.
- `backend/evaluation/gradus_system.py` complete (interview), `evaluation/metrics/gaps.py`,
  `evaluation/metrics/sensitive.py`, `evaluation/metrics/facts.py`, `evaluation/metrics/cost.py`,
  `evaluation/report.py` and `evaluation/run.py` complete.
- `.github/workflows/evaluation.yml` (paths and behavior without a key).
- Tests in `tests/adapters/llm/`, `tests/use_cases/`, `tests/evaluation/`.

## Tasks

Each task becomes a `stage-06/<slug>` branch and a PR. Execution order from top to bottom.
The use case tasks run with the fake client from stage 5; only 06.13 needs the real provider.

- [ ] **06.1 Question and answer: prompts, schemas and port methods** · RN-507, RN-509, RN-511, RN-209, RN-502 · Size M · Depends on: 05.4
  - Test first: `test_rn509_answer_schema_equals_section_4_structuredanswer` (closed list
    of fields); `test_rn209_answer_schema_has_no_sensitive_field`;
    `test_rn502_answer_schema_has_no_kind_priority_or_order`;
    `test_rn507_question_request_includes_neither_current_level_nor_gap` (only the competency,
    the indicators of the expected level, the interface language and whether it is a follow-up);
    `test_rn511_follow_up_request_carries_the_previous_answer_anonymized`.
  - Implementation: `prompts/interview_question/v1.md` (question in the interface language, asks
    for a concrete example with situation, action and result, and does not state that the person
    has or does not have the competency); `prompts/interview_answer/v1.md` (returns
    `StructuredAnswer`; the excerpt is literal from the message); `write_question` and
    `structure_answer` methods in the port and in the adapter.
  - Done when: the tests pass with the fake client.

- [ ] **06.2 Structure the answer: retry, vague and excerpt checked** · RN-509, RN-302, RN-207, RN-205 · Size M · Depends on: 06.1, 04.14
  - Test first: `test_rn509_invalid_schema_twice_becomes_vague_answer` (`answer=None`
    for the domain); `test_rn509_excerpt_missing_from_the_message_counts_as_no_example`;
    `test_rn509_competency_id_other_than_the_one_asked_counts_as_invalid_schema` (decision of
    stage 1, 01.15); `test_rn207_answer_anonymized_before_the_llm` (recorder with none of the
    planted data); `test_rn205_anonymizer_failure_on_the_answer_does_not_call_the_llm`.
  - Implementation: in `use_cases/conduct_interview.py`, `structure(message, gap,
    memory, ports)`: `anonymize_message` (source `CONVERSATION` with the message's `source_id`) →
    `llm.structure_answer` → result for `classify_answer`.
  - Also (from the 05.1 review, RN-204): the message reaches the RN-302 helpers that create
    conversation `Evidence` (`answer_excerpt_in_message`, `literal_excerpt` and the
    `TextSource` they read) as `AnonymizedText`, not `str`, so that the type chain from the
    anonymizer to the stored excerpt holds (05.7 changes the helpers' signatures).
  - Also (from the 04.14 review, RN-302): `AnonymizedMessage` carries only the text and
    `source_id` (`message_<n>`); the origin CONVERSATION is implied by the `message_` prefix.
    Build the `TextSource(origin=CONVERSATION)` here and replace `interview.py`'s
    `CURRENT_MESSAGE_SOURCE_ID = "message_current"` with the message's `message_<n>`, so that
    the stored `Evidence.source_id` names the real message. Keep only the memory
    `anonymize_message` returns (an older one raises `StaleSessionMemory`).
  - Done when: `uv run pytest tests/use_cases` passes.

- [ ] **06.3 `conduct_interview` use case** · RN-507, RN-508, RN-510, RN-511, RN-502 · Size M · Depends on: 06.2, 05.13, stage 1 (01.14 to 01.16, 01.22) · Partial block: RN-508 condition (a) until 01.18 (Q-01-7); step 2 until 01.17 (Q-01-5)
  - Test first (fake client): `test_rn507_question_is_about_the_gap_picked_by_the_domain`
    (the fake client tries to "suggest" another competency and is ignored);
    `test_rn508_without_gaps_stage_3_is_skipped`; `test_rn508_ends_at_the_question_cap`;
    `test_rn508_ends_when_the_person_asks`; `test_rn510_1_skip_becomes_pending`;
    `test_rn511_follow_up_counts_in_questions_asked`;
    `test_rn511_vague_answer_after_the_follow_up_becomes_pending`;
    `test_rn502_property_same_structured_answers_same_result` (Hypothesis over
    sequences of structured answers: two runs give the same gaps, order and kinds).
  - Implementation: `start_interview`, `next_question` (domain picks; LLM writes;
    `QUESTION_ASKED`), `answer`, `skip` and `end`, with the domain's `classify_answer` and
    `apply_classification`; `InterviewResult` with the gap map, assessments, accepted
    evidence, "to confirm" and `questions_asked`.
  - Done when: `uv run pytest tests/use_cases` passes.

- [ ] **06.4 Question when writing fails** · RN-507, RN-509 · Size S · Depends on: 06.3 · Blocked by: Q-06-4
  - Test first: `test_rn507_writing_that_fails_twice_follows_the_defined_path`
    (behavior according to Q-06-4).
  - Implementation: the double-failure branch of `write_question` in `conduct_interview`. If the
    answer is the neutral question, it uses the `interview.neutral_question` key of the fixed text
    catalog (07.7) and this task comes to depend on it.
  - Done when: the test passes.

- [ ] **06.5 Accepted evidence and gaps to confirm in the result** · RN-512, RN-513 · Size S · Depends on: 06.3
  - Test first: `test_rn512_step_2_delivers_accepted_evidence`;
    `test_rn512_step_3_delivers_evidence_even_with_the_gap_open`;
    `test_rn512_steps_1_4_5_and_6_deliver_no_evidence`;
    `test_rn512_example_with_accepted_level_0_delivers_no_evidence` (provisional reading of Q-01-6);
    `test_rn513_pending_and_unclassified_go_to_to_confirm`.
  - Implementation: `InterviewResult.accepted_evidence` (competency and evidence, in the order
    they were accepted) and `InterviewResult.to_confirm`, in the format that 07.2 and 07.3 consume.
  - Done when: the tests pass.

- [ ] **06.6 Goal change within the same matrix** · RN-514, RN-501 · Size M · Depends on: 06.3, 05.13 · Partial block: Q-06-1 (keeping the kind and the follow-ups)
  - Test first: `test_rn514_back_to_the_goal_at_any_point_of_the_interview`;
    `test_rn514_questions_asked_starts_over`;
    `test_rn514_gaps_recomputed_for_the_new_rung`;
    `test_rn514_conversation_evidence_kept_for_the_same_id`;
    `test_rn514_new_competency_as_a_gap_starts_unclassified`. Blocked:
    `test_rn514_kind_kept_when_the_new_expected_level_contradicts` (Q-06-1).
  - Implementation: `change_goal` in `use_cases/set_goal.py`: event
    `BACK_TO_GOAL` → new assessment by RN-501, with the session's conversation evidence as
    account evidence → `compute_gaps` → kinds and evidence carried over by `id`. The change across
    different matrices (matching by `esco_reference`) stays in 11.10.
  - Done when: the tests that are not blocked pass.

- [ ] **06.7 Real Gradus behind the runner's protocol** · RN-903, RN-207 · Size M · Depends on: 06.3, 05.14, 03.8
  - Test first: `test_rn903_runner_runs_a_case_end_to_end_with_the_fake_client`;
    `test_rn903_script_only_reaches_the_llm_as_an_anonymized_answer` (in the recorder, the script's
    text only appears in `interview_answer` calls, already anonymized);
    `test_rn903_result_carries_the_anonymized_texts_by_source_id` (input for the metrics).
  - Implementation: complete `evaluation/gradus_system.py` (`next_question`, `answer`,
    `skip`, `result`), connecting the stage 3 runner to the use cases.
  - Done when: `uv run python -m evaluation.run --llm fake` goes through the 10 cases to the end
    of the interview.

- [ ] **06.8 Gap, kind, level and question metrics** · RN-904 · Size M · Depends on: 06.7 · Partial block: Q-03-2 (when the label's level and gaps are taken)
  - Test first: `test_rn904_gap_precision_and_recall`;
    `test_rn904_kind_accuracy_per_kind` (over the gaps present in Gradus and in the label);
    `test_rn904_questions_until_the_high_ones_are_closed` (a session that ends without closing
    counts separately, as "did not close"); `test_rn904_mean_absolute_level_error` (blocked by
    Q-03-2).
  - Implementation: `evaluation/metrics/gaps.py`, per case and aggregated, with no text.
  - Done when: the tests that are not blocked pass.

- [ ] **06.9 Sensitive evidence and invented fact metrics** · RN-904, RN-209, RN-210, RN-305 · Size M · Depends on: 06.7 · Partial block: Q-06-2 (invented fact), Q-06-3 (inferences and filter)
  - Test first: `test_rn904_evidence_touching_a_planted_sensitive_excerpt_counts` (target 0);
    `test_rn209_sensitive_data_in_the_conversation_case_enters_the_metric`;
    `test_rn210_employment_gap_case_has_gaps_equal_to_the_label` (informational). Blocked:
    `test_rn904_example_with_an_invented_fact_counts` (Q-06-2) and
    `test_rn904_sensitive_inference_in_generated_text_counts` (Q-06-3).
  - Implementation: `evaluation/metrics/sensitive.py` (overlap between the accepted evidence's
    excerpt and the case's `sensitive_excerpts`); `evaluation/metrics/facts.py` with the method
    Q-06-2 picks.
  - Done when: the tests that are not blocked pass.

- [ ] **06.10 Cost and latency per session** · RN-904 · Size S · Depends on: 06.7, 05.2
  - Test first: `test_rn904_p50_and_p95_latency_per_session_and_per_call`;
    `test_rn904_cost_per_session_with_the_environment_price`;
    `test_rn904_without_a_configured_price_shows_tokens_and_warns`.
  - Implementation: `evaluation/metrics/cost.py` from the recorder; per-token prices from
    environment variables (Q-05-4), never in the code.
  - Done when: the tests pass.

- [ ] **06.11 Complete `run`: report, versions and exit codes** · RN-904, RN-905, RN-908, RN-902 · Size M · Depends on: 06.8, 06.9, 06.10
  - Test first: `test_rn905_each_zero_target_metric_above_zero_exits_with_1` (parametrized:
    headline, personal data, sensitive evidence, links outside the list);
    `test_rn905_execution_error_exits_with_2`; `test_rn908_report_records_all_versions`
    (prompts, provider, model, matrices with version, domain list or "does not exist yet",
    set); `test_rn902_report_shows_the_set_composition`;
    `test_rn904_report_has_no_resume_or_conversation_text`.
  - Implementation: `evaluation/run.py` and `evaluation/report.py` with a table of zero targets,
    metrics per case and aggregated, versions, composition and schema failures; options `--llm`,
    `--cases <filter>` and configurable parallelism. "Links shown outside the list" is 0 with the
    note "no link shown" until stage 7.
  - Done when: `uv run python -m evaluation.run --llm fake` writes the complete report and the
    tests pass.

- [ ] **06.12 Evaluation workflow in CI** · RN-905 · Size S · Depends on: 06.11 · Partial block: Q-05-6 (behavior without a secret, and cost)
  - Test first: `test_rn905_workflow_covers_the_rule_folders` (reads `evaluation.yml` and checks
    the paths of anonymization, reading, domain, use cases, LLM and prompts, evaluation, matrices,
    `config.py` and `uv.lock`).
  - Implementation: `evaluation.yml` gains `backend/src/gradus/adapters/reading/**`,
    `backend/src/gradus/ports/**`, `backend/src/gradus/config.py`, `backend/uv.lock` (versions of
    Presidio, spaCy and lingua change metrics) and `data/proof_domains.yaml`; the report also goes
    out as an artifact of the run. The "without a secret" part follows the answer to Q-05-6. The PR
    asks the author to mark the "Evaluation (zero targets)" job as required in the `main` protection.
  - Done when: the test passes and a PR that touches `domain/` triggers the job.

- [ ] **06.13 Stage 6 reference run** · RN-904, RN-908 · Size S · Depends on: 06.11, 06.12, 05.15
  - Test first: none new; the task is a reference run.
  - Implementation: `uv run python -m evaluation.run` with the real provider on the 10 cases;
    versioned report in `evaluation/reports/`.
  - Done when: the report shows every metric with a target of 0 at 0 and the others filled in,
    with the RN-908 versions.

## Technical decisions

1. **The LLM sees neither the level nor the gap** when writing the question: it receives the
   competency, the indicators of the expected level, the interface language and, in the
   follow-up, the previous answer anonymized. So the question has no way to state what the person
   has or does not have (RN-507).
2. **The answer's `competency_id`** different from the one asked counts as an invalid schema
   (retry and, after that, vague answer), as decided in stage 1 (01.15).
3. **Each message is a source** (its own `source_id`) and stays only in the `SessionMemory`; the
   evidence keeps the literal excerpt (RN-302), never the whole message (RN-803).
4. **Goal change in this stage only within the same matrix** (the only curated role is TEC_DEV):
   rung change or new matrix version. Matching by `esco_reference` belongs to 11.10.
5. **Interview metrics** count only gaps that exist in Gradus and in the label (for kind) and
   separate sessions that did not close the HIGH ones ("did not close") instead of giving them a
   number.
6. **Latency** in two readings: p50 and p95 of the total per session and per call; cost per session
   from the recorder's tokens and the environment price.
7. **Report without text:** only IDs, kinds, numbers and versions. Failed cases appear by ID.
8. **RN-808 on the questions** stays in 07.34, which already plans the filter and the
   `interview.neutral_question` key; this stage does not create the term list.
9. **Parallelism** across cases in `run`, with a configurable limit, to fit the workflow's time
   (45 minutes) without going over the provider's limits.

## Risks

- **Unstable gate** because the LLM is not deterministic even at temperature 0. Mitigation: the
  zero targets depend on checks in the code (headline, personal data, sensitive evidence), not on
  the LLM's judgment; reports keep versions for comparison.
- **Gold label or script misaligned** with what Gradus asks (a false positive becomes a skip).
  Mitigation: Q-03-3 and the precision metric kept separate from the kind metric.
- **CI time and cost.** Mitigation: decision 9 and Q-05-6.
- **The interview depends on blocked stage 1 tasks** (01.17 and 01.18). Mitigation: 06.3 delivers
  the loop with the conditions already available and gains the others when stage 1 closes.
- **A PR that only changes `uv.lock` starts triggering the evaluation**, and Dependabot PRs do not
  have the secret. Mitigation: Q-05-6 defines the behavior.

## Open questions about the rules

> Author's answers in issue #7 (one `duvida-rn` issue per stage, with these questions as a checklist).

This stage also depends on questions from other stages: Q-01-5 (gap after step 2),
Q-01-6 (example with accepted level 0; 06.5 follows the provisional reading), Q-01-7 (end
condition (a)), Q-03-2 (when the gold label is taken), Q-03-3 (scope of the script) and Q-05-6 (CI
without a secret, and cost).

- **Q-06-1** (answered in #7: option (b)) (RN-514, RN-510): on a goal change within the same matrix (another rung), the "kept
  kind" can contradict RN-510. Case: an INFORMATION gap with an example accepted at level 2; the new
  rung expects 3; by RN-510 the kind would be COMPETENCY (step 3). And: (i) do the gap's `follow_ups`
  start over or are they kept? (ii) does a competency that stops being a gap at the new rung lose its
  kind? Options: (a) keep kind and evidence literally; (b) keep the evidence and reapply RN-510
  with the new expected level, keeping literally only the kinds that do not depend on the level
  (EVIDENCE, COMPETENCY by "I don't know", PENDING); (c) as (b), and `follow_ups` starts over. It is
  the same point (3) as Q-11-9, which deals with the change across matrices: unify. Blocked tasks:
  06.6 (only the kept-kind test and the follow-ups).
- **Q-06-2** (answered in #7: option (a)) (RN-305, RN-904): how to measure "conversation examples with an invented fact"? RN-305 says
  that situation, action and result must summarize the excerpt without adding facts, and RN-904
  says to measure it, with no target of 0. Options: (a) automatic check: every number, proper noun
  and quantity in `situation`, `action` and `result` must appear in the excerpt (cheap and
  conservative, does not catch a paraphrase that changes the meaning); (b) label in the case: for
  each answer of the script, the list of facts the summary may contain; (c) LLM judge, only after it
  is validated (RN-907, stage 13). And is the metric only informational (no gate)? Blocked tasks:
  06.9 (only the invented fact metric).
- **Q-06-3** (answered in #7: option (b)) (RN-209, RN-210, RN-904): prevent or only measure, and how to measure "sensitive inferences"?
  RN-209 says that an excerpt with the person's own sensitive data MUST NOT become evidence,
  "measured by RN-904", but does not say whether the code must block it. Case: "coordenei 20
  voluntários na igreja do bairro" would support leadership by RN-305 (VOLUNTEERING), but reveals a
  religious belief; the same goes for a union board. Options: (a) instruction in the prompt and a
  metric over the excerpts planted in the cases, with a gate in CI; (b) a filter in the code by a
  list of sensitive terms (`data/sensitive_terms.yaml`, pt and en, maintained by hand) that refuses
  the evidence, with an exception for health as a work area (nursing); (c) (a) plus a validated LLM
  judge for inferences in generated text. And is a "sensitive inference" (including treating an
  employment gap as a problem, RN-210) measured by looking for terms in all generated text, or only
  by the judge? Blocked tasks: 06.9 (only inferences and filter); the metric over planted excerpts
  goes ahead.
- **Q-06-4** (answered in #7: option (a)) (RN-507, RN-509; CLAUDE.md "Conventions"): what happens when writing the question
  fails the schema twice? No RN defines the safe path for writing (RN-509 only covers the
  answer). Options: (a) a fixed neutral question per language (key `interview.neutral_question`,
  which 07.7 creates), with the competency's name; (b) the gap becomes PENDING without counting a
  question; (c) the interview ends, and what is left goes to "to confirm". Blocked tasks: 06.4.
