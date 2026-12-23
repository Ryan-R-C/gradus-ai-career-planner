# Stage 13 — Baseline and validated LLM judge

> Origin: CLAUDE.md, "Implementation order", item 13.
> Status: PENDING

## Goal

Every full run compares Gradus with an LLM on its own on the same cases, checking the baseline's
evidence by RN-302, and the report starts to carry the score of an LLM judge for the plans of both
systems, but only after the author has scored `JUDGE_VALIDATION_SAMPLE` plans and the agreement has
reached `MIN_JUDGE_AGREEMENT`.

**This stage depends on the author.** The judge's rubric (13.4) needs the author's approval, and
labeling the sample (13.8) is human work that no agent does. Without 13.8, the baseline works, but
the judge stays "not validated" and out of every report (RN-907); the stage is only done after
13.8.

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-906 | Baseline with the anonymized resume and the goal in a single prompt, request to cite evidence, check by RN-302, same cases | yes |
| RN-907 | Judge with scores from 1 to 5 on the five criteria, labeling by the author, agreement, non-validated judge out of the report, no side effects, also judging the baseline | yes (depends on 13.8, by the author) |
| RN-904 | Judge's score when validated; baseline metrics beside Gradus's | partial (stages 4, 6, 10 and 11) |
| RN-905 | Full run workflow | partial (PR gate in stage 6) |
| RN-908 | Versions of the baseline and judge prompts and models in the report | partial (stage 6) |
| RN-302 | The same excerpt check applied to the baseline | partial (stage 1) |
| RN-204 | Baseline and judge receive only anonymized text and enter the personal data metric | partial (stages 4 and 5) |
| RN-901 | Validation sample and labeling only with synthetic cases | partial (stage 3) |

## Depends on

- Stage 4: "personal data that reached the LLM" metric (04.15), measured on every call.
- Stage 5: LLM adapter (single access point), schemas, new attempt and prompt version.
- Stage 6: `evaluation.run`, report format, version recording (RN-908) and CI gate.
- Stage 7: complete plans, which the judge evaluates.
- Stages 10 and 11: complete set of cases, from which the validation sample comes (13.6).

## Deliverables

- `backend/evaluation/baseline.py` (RN-906).
- `backend/evaluation/prompts/`: `baseline` and `judge`, versioned.
- `backend/evaluation/judge/`: `rubric.yaml`, `run_judge.py`, `sample.py`, `label.py`,
  `agreement.py`, `validate.py`; data `sample.jsonl`, `author_labels.jsonl` and `validation.json`.
- `backend/evaluation/run.py`: `--baseline` option and judge section.
- `backend/src/gradus/config.py`: `JUDGE_VALIDATION_SAMPLE` and `MIN_JUDGE_AGREEMENT`.
- `.env.example`: baseline and judge model variables, according to Q-13-1.
- `.github/workflows/`: on-demand full run, according to Q-13-4.
- Tests in `backend/tests/evaluation/` and `backend/tests/architecture/`.

## Tasks

Each task becomes a `stage-13/<slug>` branch and a PR. Execution order from top to bottom.

- [ ] **13.1 Baseline: prompt and call** · RN-906, RN-204, RN-904 · Size M · Depends on: stages 5 and 6
  - Test first: `test_rn906_baseline_receives_only_anonymized_resume_and_goal_in_a_single_prompt`
    (fake LLM records the calls: one per case, without the interview conversation);
    `test_rn906_prompt_asks_to_cite_evidence`;
    `test_rn904_baseline_calls_enter_personal_data_metric`.
  - Implementation: `evaluation/baseline.py`; prompt `evaluation/prompts/baseline_v1` with output
    requested in JSON (competencies, level, cited excerpts and plan), validated by a Pydantic schema;
    the call goes through the `gradus.adapters.llm` client, with temperature 0.
  - Blocked by: Q-13-1 (model) and Q-13-2 (what goes into the prompt and the output format).
  - Done when: the tests pass with a fake LLM.

- [ ] **13.2 Baseline check by RN-302** · RN-906, RN-302 · Size M · Depends on: 13.1
  - Test first: `test_rn906_competency_with_nonexistent_excerpt_counts_as_without_evidence`;
    `test_rn906_competency_without_excerpt_counts_as_without_evidence`;
    `test_rn906_uses_the_same_normalization_as_rn302` (calls `gradus.domain.evidence`, without
    copying the rule); `test_rn906_excerpt_positions_checked_as_in_gradus`.
  - Implementation: `baseline.check(output, anonymized_text)`, which returns the headline counts
    for the baseline, without text.
  - Blocked by: Q-13-3 (whether to require the excerpt positions).
  - Done when: the tests pass.

- [ ] **13.3 Run with baseline and comparison** · RN-906, RN-904, RN-908 · Size M · Depends on: 13.2
  - Test first: `test_rn906_baseline_runs_on_the_same_cases_as_the_run`;
    `test_rn904_report_shows_gradus_and_baseline_side_by_side`;
    `test_rn908_report_records_baseline_prompt_version_and_model`.
  - Implementation: `evaluation/run.py --baseline`; cost and p50 and p95 latency also for the
    baseline.
  - Blocked by: Q-13-2 (which metrics are comparable and in what unit).
  - Done when: `uv run python -m evaluation.run --baseline` writes the report with the two
    columns, the same list of cases and the versions.

- [ ] **13.4 Judge's rubric** · RN-907 · Size S · Depends on: —
  - Test first: `test_rn907_rubric_has_the_five_criteria_and_scores_from_1_to_5`.
  - Implementation: `evaluation/judge/rubric.yaml` with the five RN-907 criteria (traceability,
    specificity, fit to the goal, consistency with the hours, tone), in pt, and the anchors of each
    score according to Q-13-7. The same rubric goes into the judge's prompt and into the labeling
    screen.
  - Blocked by: Q-13-7 (score anchors).
  - Done when: the test passes and the author approved the rubric in the merge.

- [ ] **13.5 Judge: prompt, schema and execution without side effects** · RN-907, RN-204, RN-904 · Size M · Depends on: 13.3, 13.4
  - Test first: `test_rn907_score_outside_1_to_5_is_rejected`;
    `test_rn907_invalid_output_twice_stays_without_score` (and counts as a failure in the report);
    `test_rn907_judge_does_not_change_plan_or_state` (frozen objects and comparison before and
    after); `test_rn907_judge_also_judges_baseline_plans`;
    `test_rn907_judge_does_not_receive_system_identification`;
    `test_rn907_gradus_package_does_not_import_judge` (architecture test).
  - Implementation: `evaluation/judge/run_judge.py`; prompt `evaluation/prompts/judge_v1`; input =
    plan rendered in neutral Markdown, goal, gaps and evidence, in the same format for both systems;
    call through the `gradus.adapters.llm` client, with temperature 0.
  - Blocked by: Q-13-1 (judge model).
  - Done when: the tests pass with a fake LLM.

- [ ] **13.6 Validation sample** · RN-907, RN-901 · Size S · Depends on: 13.5, 10.16, 11.15
  - Test first: `test_rn907_sample_has_judge_validation_sample_plans`;
    `test_rn907_sample_is_deterministic` (same run, same sample);
    `test_rn901_sample_has_only_synthetic_cases`.
  - Implementation: `evaluation/judge/sample.py` writes `evaluation/judge/sample.jsonl` (rendered
    plans, case ID, plan hash and versions); selection by the order of a stable hash of the case
    ID, without randomness.
  - Blocked by: Q-13-6 (sample composition).
  - Done when: the tests pass and the sample exists for the most recent full run.

- [ ] **13.7 Author's labeling tool** · RN-907 · Size M · Depends on: 13.4, 13.6
  - Test first: `test_rn907_labeling_only_accepts_integer_scores_from_1_to_5`;
    `test_rn907_labeling_does_not_show_judge_score`;
    `test_rn907_labeling_resumes_where_it_stopped`;
    `test_rn907_label_stores_hash_of_labeled_plan`.
  - Implementation: `uv run python -m evaluation.judge.label` in the terminal: shows one plan at a
    time and the rubric, asks for the five scores and writes them to
    `evaluation/judge/author_labels.jsonl`.
  - Done when: the tests pass with simulated input; the command runs over the 13.6 sample.

- [ ] **13.8 Labeling the sample (the author's task; `/next-task` does not take this task)** · RN-907 · Size M · Depends on: 13.7
  - Test first: does not apply (human work). The check is 13.9.
  - Implementation: the author runs `uv run python -m evaluation.judge.label` and gives the five
    scores to each of the `JUDGE_VALIDATION_SAMPLE` plans, without seeing the judge's scores.
  - Done when: `evaluation/judge/author_labels.jsonl` has the five scores of every plan in the
    sample and is committed by the author.

- [ ] **13.9 Agreement and validation record** · RN-907 · Size S · Depends on: 13.5, 13.7
  - Test first: `test_rn907_agreement_counts_difference_of_up_to_1_point` (4 and 5 agree; 2 and 4
    do not); `test_rn907_agreement_between_0_and_1` and `test_rn907_equal_scores_have_agreement_1`
    (Hypothesis); `test_rn907_fewer_than_judge_validation_sample_plans_does_not_validate`;
    `test_rn907_agreement_below_minimum_does_not_validate`.
  - Implementation: `evaluation/judge/agreement.py` (pure) and `uv run python -m evaluation.judge.validate`,
    which runs the judge on the sample and writes `evaluation/judge/validation.json` (judge prompt
    version and model, date, n, agreement and result); parameters in `config.py`.
  - Blocked by: Q-13-5 (overall or per-criterion agreement).
  - Done when: the tests pass with synthetic labels; after 13.8, the command writes
    `validation.json` with the author's labels.

- [ ] **13.10 Judge in the report only when validated** · RN-907, RN-904, RN-908 · Size S · Depends on: 13.9
  - Test first: `test_rn907_non_validated_judge_does_not_enter_report`;
    `test_rn907_validation_of_another_judge_version_does_not_count`;
    `test_rn908_report_records_judge_version`.
  - Implementation: `evaluation/run.py` includes the scores (average per criterion, Gradus and
    baseline) only if `validation.json` approves the current version of the judge's prompt and
    model; otherwise it writes "judge not validated", with no score.
  - Done when: the tests pass.

- [ ] **13.11 Full run workflow** · RN-905, RN-906 · Size S · Depends on: 13.3, 13.10
  - Test first: `test_rn906_running_without_option_does_not_call_baseline` (the PR gate stays the
    same).
  - Implementation: on-demand workflow (and, if Q-13-4 asks for it, scheduled) that runs
    `evaluation.run --baseline` with the judge and publishes the report in the run summary.
  - Blocked by: Q-13-4 (what a "full run" is and whether it runs on PRs).
  - Done when: the test passes; the workflow appears in the repository and runs manually.

## Technical decisions

- **Evaluation prompts in `backend/evaluation/prompts/`**, outside the `gradus` package, but every
  call goes through the `gradus.adapters.llm` client: it is the only access point to an LLM and it
  is where the personal data metric measures the text sent.
- **The judge exists only in the evaluation.** It never runs on plans of real accounts; an
  architecture test prevents `gradus` from importing `evaluation`.
- **Judge blind to the system:** both plans go in the same format, without the system's name. The
  plan's own content (such as the fixed RN-807 notice) is not removed.
- **Validation tied to the judge's version.** `validation.json` is valid only for the (prompt
  version, model) pair that was validated; any change requires a new validation. This is the
  conservative reading of RN-907.
- **Temperature 0** in the baseline and in the judge, to reduce variation between runs.
- **Author's labels versioned** in `evaluation/judge/`. They are scores on plans of synthetic cases,
  with no personal data.
- **Sample without randomness**, by the order of a stable hash of the case ID, while Q-13-6 does not
  define the composition.

## Risks

- **Baseline weak by construction**, which inflates the headline. Mitigation: Q-13-2 and Q-13-3,
  baseline prompt published in the README (stage 14).
- **Judge biased** toward its own model's style. Mitigation: Q-13-1, blind judge and validation
  against the author.
- **Author without time to label.** Mitigation: a tool that resumes where it stopped; the stage
  delivers the baseline without the judge.
- **Cost** of the full run (Gradus, baseline and judge). Mitigation: Q-13-4; full run on demand.
- **The judge sending text to the provider.** Mitigation: only synthetic cases, and the judge's
  calls enter the personal data metric.

## Open questions about the rules

> Author's answers in issue #14 (one `duvida-rn` issue per stage, with these questions as a
> checklist).

- **Q-13-1** (RN-906, RN-907, RN-908): which model is the baseline's "LLM on its own" and which
  model is the judge? Options for the baseline: (a) the same provider and model as Gradus
  (`LLM_MODEL`), which isolates the effect of the method; (b) its own model in an environment
  variable, with Gradus's as the default; (c) the most capable model available. Options for the
  judge: (i) the same as Gradus; (ii) a model from another provider, to reduce the preference for
  its own style; (iii) its own model in an environment variable. Blocked tasks: 13.1 and 13.5 (only
  the model configuration).
- **Q-13-2** (RN-906, RN-904, CLAUDE.md "The project"): what goes into the baseline's prompt and
  what is compared? (1) Does it receive the level scale of section 2.1? And the target role's
  matrix, or only the name of the role and the rung? (2) Does it return competencies with level and
  excerpts in a requested format (JSON) and a plan with hours, for the judge? (3) For the baseline,
  is an "assigned competency" every competency with level 1 or more that it lists? (4) Does the
  headline compare the absolute count or the proportion of competencies without valid evidence (the
  baseline may list many more competencies)? (5) Do gap precision and recall apply to the baseline,
  if it does not use the matrix? Options: (a) prompt with the scale and the role name, without the
  matrix; headline comparison in count and in proportion; gaps only for Gradus; (b) prompt with the
  matrix; all metrics for both; (c) only the headline, cost, latency and judge for both. Blocked
  tasks: 13.1, 13.3 and the numbers block of stage 14.
- **Q-13-3** (RN-906, RN-302): RN-302 requires the `start` and `end` positions to match. An LLM on
  its own does not usually return reliable positions. In the baseline check: (a) the code locates
  the excerpt in the anonymized text and computes the positions, the same way it does for Gradus,
  if applicable; (b) require positions coming from the LLM, which fails the baseline for format and
  not for invention; (c) report both counts. Blocked tasks: 13.2.
- **Q-13-4** (RN-906, RN-905): "Every full run compares..." What is a full run? Is the RN-905 PR
  gate a full run (and then the baseline and the judge run on every PR, doubling the cost)?
  Options: (a) a full run is the one with `--baseline`, on demand and before publishing numbers; the
  PR gate stays without a baseline; (b) every run, including the PR one; (c) a scheduled run on
  `main` plus on demand. Blocked tasks: 13.11.
- **Q-13-5** (RN-907): "the judge's scores differ from yours by at most 1 point in at least
  `MIN_JUDGE_AGREEMENT` of the scores". That is 30 plans × 5 criteria = 150 scores. Is the agreement
  (a) overall, over the 150 scores; (b) per criterion, and the judge only counts if every criterion
  passes; (c) per criterion, and only the criteria that pass enter the report? A judge can pass
  overall and fail on one criterion. Blocked tasks: 13.9.
- **Q-13-6** (RN-907): how is the sample of `JUDGE_VALIDATION_SAMPLE` plans composed, and when does
  the validation need to be redone? Since the judge also judges the baseline, a sample with only
  Gradus plans does not validate the judge on the baseline plans. Options: (a) only Gradus plans;
  (b) half Gradus, half baseline; (c) also stratified by role and language. For redoing:
  (i) only when the judge's prompt or model changes; (ii) also when the plan generation changes;
  (iii) at each reference run. Blocked tasks: 13.6 and the validity criterion of 13.10.
- **Q-13-7** (RN-907): RN-907 gives the five criteria, but does not say what each score from 1 to 5
  is worth. Without anchors, the author and the judge may use different scales. Options: (a) the
  agent proposes anchors in 13.4 and the author approves before labeling; (b) the author writes the
  anchors; (c) no anchors, only the RN-907 definitions. Blocked tasks: 13.4, and as a consequence
  13.5, 13.7 and 13.8.
