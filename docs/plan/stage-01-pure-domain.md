# Stage 01 — Pure domain and tests

> Origin: CLAUDE.md, "Implementation order", item 1.
> Status: PENDING <!-- PENDING | IN_PROGRESS | DONE -->

## Goal

The `gradus.domain` package gains the section 4 entities that the calculation rules use and the
pure rules for evidence, accepted level, self-perception, goal, gaps, priority, order,
strengths, classification, end of the interview, hour allocation and the session state machine.
Each rule has tests with the RN ID in their name (with Hypothesis properties where the rule is
numeric), and the section 13 parameters come from `config.py`. There is no I/O, LLM or database:
the following stages call these functions.

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| Section 2.1 | Scale from 0 to 4 and indicators `GEN_1` to `GEN_4` (IDs and levels) | partial (descriptions in the translation files and in the prompts, stages 5 and 9) |
| Section 2.2 | `GapType` with the five types | yes |
| Section 2.3 | `Priority` and the mapping from importance | yes |
| Section 2.4 | `EvidenceOrigin` (RESUME, CONVERSATION) | yes (interface labels in stage 9) |
| Section 4 | Entities used by the rules of this stage (list in 01.3 and 01.4) and `Session` | partial (Account, Profile, Experience, PublicProof, Plan, PlanItem, Resource and CheckIn come in the stages that use them) |
| Section 13 | `config.py` with the parameters of the rules of this stage | partial (each parameter comes with its rule) |
| RN-104 | Derivation of the transition type | yes, after Q-01-4 |
| RN-301 | Invariant "level ≥ 1 only with evidence" in the entities; level acceptance that never assigns a level without valid evidence, with a property | yes in the domain (use in the use cases of stages 5 and 6) |
| RN-302 | Normalization, check of the excerpt with positions and location of the excerpt in the source | yes in the domain; the positions contract with the LLM depends on Q-01-1 (stages 5 and 6) |
| RN-303 | Word count and cap 1 for a short excerpt | yes (provisional reading in Q-01-3) |
| RN-304 | Accepted level by the lowest of the three caps; a nonexistent indicator or one of another competency gives 0; discards counted by reason | yes |
| RN-305 | Concrete example that supports a level | yes (examples with an invented fact are measured in the evaluation, stages 3 and 6) |
| RN-308 | Evidenced level and self-perception | yes (what the assistant says: stage 5) |
| RN-309 | Transition RESUME → GOAL when the person confirms the profile | partial (profile editing stays with the extraction and API stages) |
| RN-401 | Goal validation | yes (form in stage 9) |
| RN-410 | Goal and gap map record `matrix_id` and `matrix_version` | partial (matrix version in stage 2; plans and check-ins in stages 7 and 12) |
| RN-502 | Deterministic functions, with properties: same input, same output, independent of the input order and of `PYTHONHASHSEED` | partial (the absence of an LLM in these decisions is checked in stages 5 to 7) |
| RN-503 | Gaps and distance | yes |
| RN-504 | Priority from importance | yes |
| RN-505 | Order of the gaps | yes |
| RN-506 | Strengths (as a set) | yes; display order in Q-01-10 (stage 7) |
| RN-507 | Choice of the next gap to ask about | partial (wording of the question by the LLM in stage 6) |
| RN-508 | End of the interview by limit, by request and "without gaps" | condition (a) in 01.18 (Q-01-7 answered: (B) and (B1)) |
| RN-509 | An invalid excerpt counts as no example; an answer without a valid schema counts as vague | partial (schema retry in stage 6) |
| RN-510 | Classification, steps 1 to 6, and update of the gap | yes (step 2 by Q-01-5 (A)) |
| RN-511 | Follow-up limit and count in `questions_asked` | yes |
| RN-512 | The classification returns the conversation evidence accepted in steps 2 and 3 | partial (RESUME_ADJUSTMENT item in stage 7) |
| RN-514 | Going back to GOAL resets `questions_asked` | partial (recompute gaps keeping type and evidence: interview stage, 6) |
| RN-603 | Horizon in weeks | yes |
| RN-705, RN-708 | States of the check-in session (starts at CHECKIN; a goal change goes back to GOAL) | partial, after Q-01-11 (questions, limit and use case in stage 12) |
| RN-610 | Steps 1 to 5 (weights, proportional hours, removal of the last gap below the minimum, weekly scheduling by Q-01-9 (B) and by #72 and, by #77, removal of the last gap while some item does not start or falls below the minimum in the horizon, with properties) | partial: the "spend X h" sentence and rounding in stage 7 |
| RN-611 | The scheduling returns the competencies removed by step 3 and by the #77 loop (01.29), in RN-505 order | partial (plan block in stage 7) |

## Depends on

- No stage. It only uses what already exists: `backend/pyproject.toml` (pytest, Hypothesis, mypy
  strict in the domain, import-linter contracts) and `backend/tests/architecture/test_pure_domain.py`.

## Deliverables

- `backend/src/gradus/config.py`: parameters of this stage.
- `backend/src/gradus/domain/`: `models.py`, `evidence.py`, `self_perception.py`,
  `goal.py` (new module, see Decisions), `gaps.py`, `interview.py`, `allocation.py`,
  `plan.py` (only RN-603 in this stage) and `session.py`.
- `backend/tests/test_config.py`.
- `backend/tests/domain/`: `__init__.py`, `conftest.py` (Hypothesis profiles), `factories.py`
  (synthetic matrices, evidence and texts), `strategies.py` (Hypothesis strategies) and one
  `test_<module>.py` per module, plus `test_properties.py`.
- No new runtime dependency.

## Tasks

Each task becomes a `stage-01/<id>-<slug>` branch and a PR. Execution order from top to bottom.
In all of them, "Done when" includes `/verify` passing (pytest, ruff, mypy, lint-imports,
traceability); below is only the specific criterion. The commands run in `backend/`.

- [x] **01.1 Scales, enums and the base of the domain tests** · Section 2, RN-304, RN-305, RN-504 · Size S · Depends on: —
  - Test first: `test_rn504_priority_from_importance` (ESSENTIAL → HIGH, IMPORTANT → MEDIUM,
    DESIRABLE → LOW); `test_rn304_gen_n_is_worth_n` (`GEN_1` to `GEN_4` are worth 1 to 4; `GEN_0`,
    `GEN_5` and `gen_1` are not generic indicators); `test_rn305_contexts_that_support_a_level`
    (WORK, INTERNSHIP, VOLUNTEERING and PERSONAL_PROJECT yes; COURSE and OTHER no);
    `test_section22_gap_types_with_the_specification_names`.
  - Implementation: `domain/models.py` with `StrEnum`s in the exact names of section 4: `Area`,
    `Importance`, `Priority`, `GapType`, `EvidenceOrigin`, `ExampleContext`,
    `KnowledgeClaim`, `SelfPerception`, `TransitionType`, `SessionStage`, `MatrixSource`,
    `ReferenceSystem`, `RequirementType`, `PlanItemType`; limits of the scale (0 to 4);
    `priority_for_importance()`; `generic_indicator_level()`. `tests/domain/__init__.py` and
    `conftest.py` with the Hypothesis `dev` and `ci` profiles (`ci` chosen when the `CI` variable
    exists; `deadline=None` in both, so as not to fail because of a slow runner).
  - Done when: `uv run pytest tests/domain -q` passes and the tests in `tests/architecture`
    cover `models.py`.

- [x] **01.2 Parameters of this stage in `config.py`** · Section 13, RN-303, RN-401, RN-508, RN-511, RN-603, RN-610 · Size S · Depends on: 01.1
  - Test first: `test_section13_config_initial_value_min_words_6`;
    `test_section13_config_initial_values_of_weight_minimum_and_concurrent` (IMPORTANCE_WEIGHT 3, 2 and 1;
    MIN_ITEM_HOURS 4; MAX_CONCURRENT_ITEMS 2); `test_section13_config_overridden_by_environment_variable`
    (`MAX_QUESTIONS=20` in the environment becomes 20); `test_section13_config_invalid_value_fails_with_the_parameter_name`
    (non-numeric text, zero or negative; MAX_FOLLOW_UPS accepts 0);
    `test_section13_initial_values_equal_to_the_document_table` (reads the section 13 table of
    `docs/business-rules.md` and compares it with the initial values of each parameter present in
    `config.py`, so the code does not diverge from the document).
  - Implementation: `config.py` with `Parameters` (frozen dataclass) holding
    MIN_EVIDENCE_WORDS_FOR_LEVEL, MAX_DEADLINE_MONTHS, MAX_WEEKLY_HOURS, MAX_QUESTIONS,
    MAX_FOLLOW_UPS, HORIZON_WEEKS, IMPORTANCE_WEIGHT, MIN_ITEM_HOURS and
    MAX_CONCURRENT_ITEMS, with the initial values of section 13, and
    `load_parameters(environment: Mapping[str, str]) -> Parameters`, which the composition point
    calls with `os.environ`. Format of IMPORTANCE_WEIGHT in the environment:
    `ESSENTIAL=3,IMPORTANT=2,DESIRABLE=1`.
  - Done when: `uv run pytest tests/test_config.py -q` passes and `lint-imports` confirms that the
    domain does not import `gradus.config`.

- [x] **01.3 Evidence and competency entities** · Section 4, RN-301, RN-305 · Size M · Depends on: 01.1
  - Test first: `test_rn301_observed_competency_with_level_and_no_evidence_is_rejected`;
    `test_rn301_assessment_with_level_and_no_evidence_is_rejected`;
    `test_rn301_level_0_without_evidence_is_accepted`; `test_rn305_resume_evidence_has_no_example`;
    `test_rn304_proposed_level_outside_0_to_4_is_rejected`.
  - Implementation: in `models.py`, `Evidence`, `ConcreteExample`, `ObservedCompetency`,
    `CompetencyAssessment` and `StructuredAnswer`, as frozen dataclasses with tuples and
    checks in `__post_init__` (ValueError). The entity guarantees "level ≥ 1 ⇒ at least one
    piece of evidence"; the validity of the evidence is guaranteed by 01.9, which is the only path
    that produces a level. `tests/domain/factories.py` with builders of synthetic evidence and
    sentences (RN-901).
  - Done when: `uv run pytest tests/domain/test_models.py -q` passes.

- [x] **01.4 Matrix, goal and gap entities** · Section 4, RN-304, RN-410, RN-503 · Size M · Depends on: 01.1
  - Test first: `test_rn304_matrix_locates_the_indicator_competency_and_level`;
    `test_rn304_matrix_with_a_repeated_indicator_id_is_rejected`;
    `test_rn503_expected_level_outside_1_to_4_is_rejected`;
    `test_rn410_goal_records_matrix_id_and_version`.
  - Implementation: in `models.py`, `BilingualText`, `Indicator`, `Competency`, `Rung`,
    `FormalRequirement`, `ProofType`, `ExternalReference`, `Curation`, `Matrix` (with
    `competency()`, `rung()` and `locate_indicator()` → competency and level), `CurrentRole`,
    `Goal` and `Gap`. Only local invariants (value ranges, unique competency, indicator and rung
    IDs); the content rules of RN-403 stay in `domain/matrix.py`, in stage 2.
    `factories.py` gains a small synthetic matrix, with visibly fictitious IDs and texts.
  - Done when: `uv run pytest tests/domain/test_models.py -q` passes.

- [x] **01.5 Text normalization with a position map** · RN-302 · Size S · Depends on: —
  - Test first: `test_rn302_normalizes_nfc_lowercase_and_spaces`;
    `test_rn302_unifies_quotes_and_dashes` (provisional table of Q-01-2);
    `test_rn302_property_normalizing_is_idempotent`;
    `test_rn302_property_map_points_to_the_original_text` (Hypothesis with any Unicode text,
    including "İ", which becomes two characters in lowercase, "e" followed by a combining accent,
    which NFC joins, and line breaks: the text of the map is equal to `normalize_text` and each
    position points, in non-decreasing order, to the original).
  - Implementation: in `domain/evidence.py`, `normalize_text(text) -> str` and
    `normalize_with_map(text) -> tuple[str, tuple[int, ...]]`. The table of quotes and dashes
    lives in a single constant. Length changes with NFC and with lowercase, hence the map.
  - Done when: `uv run pytest tests/domain/test_evidence.py -k rn302 -q` passes.

- [x] **01.6 Check and location of the excerpt in the source** · RN-302 · Size M · Depends on: 01.5
  - Test first: `test_rn302_excerpt_at_the_right_positions_is_valid`;
    `test_rn302_difference_only_in_case_spaces_quotes_or_dash_is_still_valid`;
    `test_rn302_excerpt_not_in_the_source_is_invalid`; `test_rn302_positions_that_do_not_match_invalidate`;
    `test_rn302_positions_outside_the_text_invalidate` (negative start, end beyond the text, start ≥ end);
    `test_rn302_excerpt_without_letter_or_digit_is_invalid` (provisional, Q-01-2);
    `test_rn302_locates_every_occurrence_in_order`;
    `test_rn302_stored_excerpt_is_the_source_literal`;
    `test_rn302_property_every_source_piece_with_a_letter_is_valid_at_its_positions`;
    `test_rn302_property_located_positions_always_verify`;
    `test_rn302_property_excerpt_with_a_character_missing_from_the_source_is_never_valid`.
  - Implementation: in `evidence.py`, `verify_excerpt(source_text, excerpt, start, end) -> bool`
    (strict: the normalized excerpt is equal to the normalized `[start, end)` piece of the source),
    `locate_excerpt(source_text, excerpt) -> tuple[tuple[int, int], ...]` and
    `literal_excerpt(source_text, start, end) -> str`. The first two serve any answer
    to Q-01-1.
  - Done when: `uv run pytest tests/domain/test_evidence.py -q` passes and
    `python3 ../scripts/rn_traceability.py --code` shows RN-302 with a test and an implementation.

- [x] **01.7 Cap for a short excerpt** · RN-303 · Size S · Depends on: 01.5
  - Test first: `test_rn303_fewer_than_min_words_caps_at_1`;
    `test_rn303_exactly_min_words_does_not_cap` (6 words with the initial value 6);
    `test_rn303_counts_words_of_the_normalized_text_provisional` (provisional, Q-01-3: anonymizer
    markers and loose punctuation do not count); `test_rn303_several_pieces_of_evidence_the_best_counts_provisional`
    (provisional, Q-01-3); `test_rn303_property_cap_is_1_or_4`.
  - Implementation: in `evidence.py`, `count_words(excerpt) -> int` and
    `short_excerpt_cap(excerpts, *, min_evidence_words_for_level) -> int`.
  - Done when: `uv run pytest tests/domain/test_evidence.py -k rn303 -q` passes.

- [x] **01.8 Concrete example from the conversation** · RN-305, RN-509 · Size S · Depends on: 01.3, 01.6
  - Test first: `test_rn305_complete_work_example_supports_a_level`;
    `test_rn305_each_accepted_context_supports` (parametrized);
    `test_rn305_course_or_other_does_not_support`; `test_rn305_empty_or_only_spaces_field_does_not_support`;
    `test_rn305_conversation_without_an_example_does_not_support`; `test_rn305_resume_needs_no_example`;
    `test_rn509_invalid_excerpt_in_the_message_counts_as_no_example`.
  - Implementation: in `evidence.py`, `DiscardReason`, `example_supports_level(example) ->
    bool`, `TextSource(origin, text)`, `reason_not_to_support(evidence, sources) ->
    DiscardReason | None` (RN-302 and, for CONVERSATION, RN-305; evidence with an origin different
    from the source's is UNKNOWN_SOURCE, because only the source says whether the evidence needs no
    example) and `answer_excerpt_in_message(answer, message) -> (start, end) | None` (RN-509: the
    first occurrence, by Q-01-1 (A); None counts as no example).
  - Done when: `uv run pytest tests/domain/test_evidence.py -k "rn305 or rn509" -q` passes.

- [x] **01.9 Accepted level, in stage 1 and against the matrix** · RN-304, RN-301, RN-303, RN-305 · Size M · Depends on: 01.4, 01.6, 01.7, 01.8
  - Test first: `test_rn304_accepted_level_is_the_lowest_of_the_three` (parametrized: proposed,
    indicator and the RN-303 cap taking turns as the lowest); `test_rn304_nonexistent_or_none_indicator_gives_0`;
    `test_rn304_indicator_of_another_competency_gives_0`; `test_rn304_gen_n_cited_against_the_matrix_is_nonexistent`;
    `test_rn304_matrix_indicator_cited_in_stage_1_is_nonexistent`;
    `test_rn304_invalid_evidence_is_discarded_and_counted_by_reason`;
    `test_rn301_without_valid_evidence_the_level_is_0`;
    `test_rn301_property_positive_accepted_level_has_evidence_that_verifies_in_the_source` (Hypothesis
    with random proposals, evidence and sources, including invented excerpts and unknown
    sources: if the level is ≥ 1, at least one returned piece of evidence passes `verify_excerpt`
    in its source and, if it is from CONVERSATION, `example_supports_level`);
    `test_rn304_property_accepted_level_never_exceeds_proposed_or_indicator`.
  - Implementation: in `evidence.py`, `accept_generic_level(...)` (stage 1, `GEN_n`) and
    `accept_level_in_matrix(matrix, competency_id, ...)`, over a common core that returns
    `AcceptedLevel(level, valid_evidence, discards)`; `discards` counts by `DiscardReason`
    (INVALID_EXCERPT, UNKNOWN_SOURCE, INSUFFICIENT_EXAMPLE, INVALID_INDICATOR), without text.
    `min_evidence_words_for_level` arrives as an argument.
  - Done when: `uv run pytest tests/domain/test_evidence.py tests/domain/test_accepted_level.py -q`
    passes and traceability shows RN-301 and RN-304 with a test and an implementation (the
    accepted level tests ended up in their own file).

- [x] **01.10 Self-perception** · RN-308 · Size S · Depends on: 01.3
  - Test first: `test_rn308_evidenced_higher_than_self_reported_is_underestimation`;
    `test_rn308_evidenced_equal_is_aligned`;
    `test_rn308_evidenced_lower_is_no_evidence_of_stated_level`;
    `test_rn308_without_observed_competencies_the_evidenced_level_is_0`;
    `test_rn308_self_reported_outside_1_to_4_is_rejected`;
    `test_rn308_returns_the_highest_level_competencies_in_the_order_received`;
    `test_rn308_no_identifier_talks_about_overestimation`.
  - Implementation: `domain/self_perception.py` with `assess_self_perception(self_reported_level,
    competencies) -> SelfPerceptionResult(evidenced_level, self_perception,
    highest_level_competencies)`. The choice of which evidence to cite is left to stage 5.
  - Done when: `uv run pytest tests/domain/test_self_perception.py -q` passes.

- [x] **01.11 Goal validation and horizon** · RN-401, RN-603, RN-410 · Size S · Depends on: 01.2, 01.4
  - Test first: `test_rn401_deadline_and_hours_limits_are_accepted` (1 and the maximum);
    `test_rn401_out_of_limits_is_refused` (0 and maximum + 1);
    `test_rn401_rung_not_in_the_matrix_is_refused`;
    `test_rn401_any_rung_is_accepted_even_skipping`; `test_rn401_short_deadline_is_not_judged`;
    `test_rn401_company_type_is_optional`;
    `test_rn603_horizon_is_the_lowest_of_parameter_and_deadline_times_4` (with HORIZON_WEEKS 13:
    deadline 1 → 4, 3 → 12, 4 → 13, 60 → 13); `test_rn410_valid_goal_carries_matrix_id_and_version`.
  - Implementation: `domain/goal.py` with `validate_goal(...) -> tuple[GoalError, ...]`
    (TARGET_ROLE_MISSING, RUNG_NOT_FOUND, DEADLINE_OUT_OF_RANGE, HOURS_OUT_OF_RANGE) and
    `build_goal(...) -> Goal`; `domain/plan.py` with `compute_horizon_weeks(deadline_months, *,
    horizon_weeks)`.
  - Done when: `uv run pytest tests/domain/test_goal.py tests/domain/test_plan.py -q` passes
    (`test_objetivo.py` became `test_goal.py`, with the `goal.py` module).

- [x] **01.12 Transition type** · RN-104 · Size S · Depends on: 01.4 · (Q-01-4 answered in #2: option (B))
  - Test first: `test_rn104_same_curated_role_is_level_up`;
    `test_rn104_different_curated_role_same_area_is_role_change`;
    `test_rn104_different_area_is_area_change`; `test_rn104_current_role_other_area_is_area_change`;
    plus the cases the answer to Q-01-4 defines (typed current role, draft target, current
    role in OTHER with the same role).
  - Implementation: in `goal.py`, `derive_transition_type(current_role, target_matrix) -> TransitionType`.
  - Done when: `uv run pytest tests/domain/test_goal.py -k rn104 -q` passes.

- [x] **01.13 Gaps, priority, order and strengths** · RN-503, RN-504, RN-505, RN-506, RN-410, RN-502 · Size M · Depends on: 01.4
  - Test first: `test_rn503_is_a_gap_when_expected_is_higher_than_current`;
    `test_rn503_current_at_or_above_expected_is_not_a_gap`;
    `test_rn503_competency_without_assessment_counts_as_level_0`;
    `test_rn503_assessment_of_a_competency_outside_the_matrix_is_refused`;
    `test_rn503_new_gap_starts_unclassified_and_without_follow_ups`;
    `test_rn504_gap_priority_from_importance`;
    `test_rn505_order_by_priority_distance_and_position_in_the_matrix` (with a tie in each criterion);
    `test_rn505_order_starts_at_1_and_has_no_holes`;
    `test_rn506_essential_or_important_at_or_above_expected_is_a_strength`;
    `test_rn506_desirable_is_never_a_strength`; `test_rn410_gap_map_records_matrix_id_and_version`;
    `test_rn502_property_gaps_do_not_depend_on_the_order_of_assessments`.
  - Implementation: `domain/gaps.py` with `compute_gaps(matrix, rung_id, assessments) ->
    GapMap(matrix_id, matrix_version, rung_id, gaps)`, `sort_gaps(gaps, matrix)`
    and `strengths(matrix, gap_map, assessments) -> frozenset[str]` (it receives the map, not the
    `rung_id`, to exclude the INFORMATION gaps by Q-01-5 (A); see "Technical decisions").
  - Done when: `uv run pytest tests/domain/test_gaps.py -q` passes.

- [x] **01.14 Next question and end of the interview by limit, request or lack of gaps** · RN-507, RN-508, RN-511 · Size S · Depends on: 01.2, 01.13
  - Test first: `test_rn507_picks_the_first_unclassified_in_order`;
    `test_rn507_without_unclassified_there_is_no_next`;
    `test_rn507_gap_in_follow_up_is_still_the_next`;
    `test_rn508_b_ends_when_questions_asked_reaches_the_limit` (limit − 1 goes on; limit ends);
    `test_rn508_c_ends_when_the_person_asks`; `test_rn508_without_gaps_stage_3_is_skipped`.
  - Implementation: `domain/interview.py` with `next_gap(gap_map) -> Gap | None` and
    `interview_end_reason(gap_map, *, questions_asked, wants_to_stop, max_questions) ->
    InterviewEndReason | None` (NO_GAPS, QUESTION_LIMIT, PERSON_REQUEST). Condition (a) comes in 01.18.
  - Done when: `uv run pytest tests/domain/test_interview.py -k "rn507 or rn508" -q` passes.

- [x] **01.15 Classification of the answer** · RN-510 (steps 1 to 6), RN-509, RN-511, RN-512, RN-304, RN-305 · Size M · Depends on: 01.9, 01.13
  - Test first: `test_rn510_1_skipped_becomes_pending`; `test_rn510_1_skipped_wins_even_with_a_valid_example`;
    `test_rn510_2_valid_example_at_expected_level_becomes_information`;
    `test_rn510_3_valid_example_below_expected_becomes_competency`;
    `test_rn510_4_no_example_and_claims_to_know_becomes_evidence`;
    `test_rn510_5_no_example_and_does_not_know_becomes_competency`;
    `test_rn510_6_vague_with_follow_up_available_asks_for_follow_up`;
    `test_rn510_6_vague_without_follow_up_becomes_pending`;
    `test_rn510_course_example_falls_into_the_steps_without_example`;
    `test_rn509_answer_without_valid_schema_counts_as_vague`;
    `test_rn509_invalid_excerpt_falls_into_the_steps_without_example`;
    `test_rn509_has_example_false_from_the_llm_does_not_become_a_valid_example`;
    `test_rn511_max_follow_ups_0_makes_a_vague_answer_pending`;
    `test_rn512_evidence_accepted_in_steps_2_and_3_is_returned`;
    `test_rn510_3_example_with_accepted_level_0_becomes_competency_without_accepted_evidence` (provisional, Q-01-6);
    `test_rn502_property_classification_is_deterministic`.
  - Implementation: in `interview.py`, `classify_answer(*, gap, matrix, answer,
    evidence, sources, evidence_id, skipped, min_evidence_words_for_level, max_follow_ups) ->
    Classification(kind, follow_up, accepted_level, accepted_evidence, indicator_id)`.
    `evidence_id` comes from the caller (for example, the message id), so the conversation evidence
    does not repeat an id after RN-514. `evidence` is validated and not read (Q-01-1 (A)); stage 6
    decides whether it stays in the signature or goes. `answer=None` represents
    the invalid schema after the retry (RN-509). "Valid example" (RN-510) is the excerpt
    located by `answer_excerpt_in_message` **and** RN-305 (`example_supports_level`);
    a located excerpt with a COURSE or OTHER example is not a valid example. An answer `competency_id` different
    from the gap's is a programming error (ValueError); the stage 6 adapter treats it as an invalid
    schema.
  - Done when: `uv run pytest tests/domain/test_interview.py -k "rn509 or rn510 or rn511 or rn512" -q`
    passes and traceability shows RN-510 with a test and an implementation.

- [x] **01.16 Update of the gap by steps 1, 3, 4, 5 and 6** · RN-510, RN-511, RN-505, RN-301 · Size S · Depends on: 01.15
  - Test first: `test_rn510_3_current_level_becomes_the_highest_of_current_and_accepted`;
    `test_rn510_3_distance_is_recalculated`; `test_rn510_3_accepted_below_current_does_not_lower_the_level`;
    `test_rn301_level_that_rises_from_0_takes_the_accepted_evidence_and_indicator`;
    `test_rn511_follow_up_adds_1_and_keeps_unclassified`;
    `test_rn510_steps_1_4_and_5_only_change_the_kind`;
    `test_rn505_order_is_recalculated_after_the_distance_changes`;
    `test_rn510_2_information_classification_is_refused_until_q_01_5`.
  - Implementation: in `interview.py`, `apply_classification(gap_map, assessments, competency_id,
    classification, matrix) -> tuple[GapMap, assessments]`, which updates the assessment (level and
    evidence) and the gap (level, distance, type, follow-ups) and reorders. An INFORMATION
    classification is refused with ValueError until 01.17.
  - Open point: the `source_id` of the conversation evidence is still the fixed key
    `message_current`; stage 6 defines the message id.
  - Done when: `uv run pytest tests/domain/test_interview.py -q` passes.

- [x] **01.17 Update of the gap by step 2 (INFORMATION)** · RN-510 (step 2), RN-503, RN-506 · Size S · Depends on: 01.16 · (Q-01-5 answered in #2: option (A))
  - Test first: `test_rn510_2_competency_takes_the_evidence_and_the_new_level`;
    `test_rn510_2_distance_after_step_2_is_0`; `test_rn506_no_strength_after_step_2`;
    `test_rn510_2_information_gap_has_distance_0_and_current_at_or_above_expected`.
  - Implementation: `apply_classification` accepts INFORMATION; the refusal test of 01.16 goes.
  - Done when: `uv run pytest tests/domain/test_interview.py -q` passes.

- [x] **01.18 End of the interview by condition (a)** · RN-508, RN-510 (step 6), RN-511 · Size S · Depends on: 01.14 · (Q-01-7 answered in #2: (a) option (B); (b) option (B1))
  - Test first: `test_rn508_a_ends_when_no_gap_is_unclassified` (every gap
    classified, below the limit, ends; an empty map is still NO_GAPS);
    `test_rn508_a_goes_on_to_medium_and_low_after_high` (every HIGH classified and one MEDIUM
    UNCLASSIFIED: it does not end, and `next_gap` returns the MEDIUM one);
    `test_rn511_limit_reached_with_follow_up_pending_stays_unclassified` (B1); review
    `test_rn508_b_limit_ends_even_with_every_gap_classified` with the order of the reasons.
  - Implementation: `interview_end_reason` gains the reason for condition (a) with answer (B):
    it ends when no UNCLASSIFIED gap is left, of any priority; and, by (B1), the
    gap that was waiting for a follow-up when the interview ends stays UNCLASSIFIED.
  - Order of the reasons: NO_GAPS, then condition (a), then (b) and (c). An empty map also
    satisfies "no UNCLASSIFIED", and (a) and (b) can hold together when the last question
    classifies the last gap at the limit.
  - Done when: `uv run pytest tests/domain/test_interview.py -k rn508 -q` passes and
    `test_pending_01_18_interview_ends_when_no_gap_is_left_to_ask` loses the `xfail` and passes. The
    answer (B) changes the text of RN-508 (a) ("no HIGH gap is UNCLASSIFIED" becomes
    "no gap is UNCLASSIFIED"), to be updated in `docs/regras-de-negocio.md` and in
    `docs/business-rules.md` at the author's request.

- [x] **01.19 Allocation: weights and proportional hours** · RN-610 (steps 1, 2 and 5) · Size M · Depends on: 01.2, 01.13
  - Test first: `test_rn610_1_only_proof_and_study_receive_hours`;
    `test_rn610_1_gap_weight_is_importance_weight_times_distance`;
    `test_rn610_1_items_of_the_same_gap_split_the_weight_equally`;
    `test_rn610_2_total_is_weekly_hours_times_horizon`;
    `test_rn610_2_proportional_hours_add_up_to_the_total`; `test_rn610_without_items_nothing_is_allocated`;
    `test_rn610_5_property_sum_of_hours_never_exceeds_the_total` (Hypothesis: 0 to 30 items, the
    three importances, distances from 1 to 4, several gaps with several items, weekly hours from
    1 to MAX_WEEKLY_HOURS, horizon from 1 to HORIZON_WEEKS).
  - Implementation: `domain/allocation.py` with `AllocatableItem(id, kind, competency_id,
    importance, distance, gap_order, position_in_group)` and `distribute_hours(items, *,
    weekly_hours, horizon_weeks, importance_weight) -> Mapping[str, Fraction]`, in exact
    arithmetic.
  - Done when: `uv run pytest tests/domain/test_allocation.py -q` passes.

- [x] **01.20 Allocation: removal of items below the minimum** · RN-610 (steps 3 and 5), RN-611 · Size S · Depends on: 01.19 · (Q-01-8 answered in #2: option (B))
  - Test first: `test_rn610_3_item_below_the_minimum_removes_the_last_gap_by_rn505`;
    `test_rn610_3_item_with_exactly_the_minimum_stays`; `test_rn610_3_redistributes_after_each_removal`;
    `test_rn610_3_resume_adjustment_only_gap_is_never_picked`;
    `test_rn610_3_result_does_not_depend_on_item_order` (and the property
    `test_rn610_3_property_result_does_not_depend_on_item_order`);
    `test_rn610_3_property_every_remaining_item_has_at_least_the_minimum`;
    `test_rn610_5_property_sum_never_exceeds_the_total_after_removals`;
    `test_rn611_removed_gaps_go_to_the_overview_in_rn505_order`;
    `test_rn611_property_every_proof_or_study_item_is_allocated_or_in_the_overview`.
  - Implementation: in `allocation.py`, `allocate_hours(items, *, weekly_hours, horizon_weeks,
    importance_weight, min_item_hours) -> AllocationResult(hours_by_item, overview)`.
    Only the items of `RECEIVES_HOURS` (PROOF and STUDY) enter step 3: a gap with only
    RESUME_ADJUSTMENT (INFORMATION, distance 0) can be the last one by RN-505, and removing it does
    not change the calculation, so the loop would not move. If the gap removed by Q-01-8 (B) takes
    its adjustments with it (by RN-604 they stay in week 1), open a `duvida-rn` when starting the task.
    Open question in #73: `allocate_hours` does not decide, leaves the
    RESUME_ADJUSTMENT items out of the choice and of the result and records the question in the docstring.
  - Done when: `uv run pytest tests/domain/test_allocation.py -q` passes.

- [x] **01.21 Allocation: weekly scheduling** · RN-610 (steps 4 and 5), RN-611, RN-603 · Size M · Depends on: 01.11, 01.20 · (Q-01-9 answered in #2: option (B)) · (#72 answered by the author on 2026-12-22: the leftover hours are not used)
  - Test first: `test_rn610_4_items_are_scheduled_in_rn505_order`;
    `test_rn610_4_at_most_max_concurrent_items_in_every_week` (checks every week);
    `test_rn610_4_weeks_inside_the_horizon`;
    `test_rn610_4_leftover_hours_of_a_finishing_item_are_not_used` (the Q-01-9 case, in exact
    fractions: item 2 ends in week 9, item 3 starts in week 10 and gets 10 h of its 65/6);
    `test_rn610_4_item_alone_gets_all_the_weekly_hours`;
    `test_rn610_4_item_left_alone_gets_all_the_weekly_hours`;
    `test_rn611_items_that_do_not_start_in_the_horizon_are_returned_unscheduled` (11 equal
    items, 20 h per week, 4 weeks: 8 scheduled and 3 in `unscheduled`);
    `test_rn611_overview_holds_only_the_step_3_exits`;
    `test_rn611_later_item_that_does_not_start_is_unscheduled_and_earlier_items_keep_hours`;
    `test_rn604_resume_adjustment_items_stay_in_week_1_without_hours`;
    `test_rn610_4_result_does_not_depend_on_item_order`; `test_rn610_4_hours_stay_exact_fractions`;
    and the properties (Hypothesis: varied gaps, importances, distances and items per gap,
    weekly hours from 1 to MAX_WEEKLY_HOURS, horizon from 1 to HORIZON_WEEKS, minimum hours,
    from 1 to 3 concurrent items) `test_rn610_5_property_scheduled_hours_never_exceed_the_total`
    (sum of `total_hours` ≤ `weekly_hours` × `horizon_weeks`, and X × (B − A + 1) = `total_hours`
    in each item), `test_rn610_4_property_weekly_load_never_exceeds_weekly_hours` (by the real load
    of each week in `weekly_breakdown`),
    `test_rn610_4_property_never_more_than_max_concurrent_items_in_a_week`,
    `test_rn610_4_property_active_items_split_the_week_in_equal_parts`,
    `test_rn611_property_every_proof_or_study_item_is_scheduled_unscheduled_or_in_the_overview`
    (in exactly one place), `test_rn610_4_property_no_week_is_empty_while_an_item_waits`, `test_rn610_4_property_no_item_gets_more_than_its_allocated_hours` and
    `test_rn610_4_property_result_does_not_depend_on_item_order`.
  - Implementation: in `allocation.py`, `schedule(items, *, weekly_hours, horizon_weeks,
    importance_weight, min_item_hours, max_concurrent_items) -> ScheduleResult(entries,
    unscheduled, overview, resume_adjustments)` (`unscheduled` removed by 01.29), with `entries: tuple[ScheduledItem(item_id, weekly_hours,
    start_week, end_week, total_hours, allocated_hours, weekly_breakdown), ...]` sorted by
    `start_week` and then by RN-505, in exact fractions (rounding for display in
    stage 7). By Q-01-9 (B), week by week, the first unfinished items (up to
    `max_concurrent_items`) split `weekly_hours` in equal parts; the item's `weekly_hours` is the
    average between the first and the last week. Only the items of `RECEIVES_HOURS` count towards
    `MAX_CONCURRENT_ITEMS`; the RESUME_ADJUSTMENT items stay in week 1 without hours (RN-604) and all
    come in `resume_adjustments`, without deciding #73.
  - Author's answer to #72 (2026-12-22): when an item reaches its hours in the middle of the week,
    the rest of its share in that week is not used (neither by the other item nor by the next one).
    A single pass: an item that started and does not reach its allocated hours by the end of the
    horizon stays scheduled with what it got (never more than allocated); an item that does not
    start in the horizon comes in `unscheduled` (ids, RN-505 order), and `overview` holds only the
    step 3 exits. Open, for a `duvida-rn`: how the `unscheduled` items appear in the plan (the
    competency would be in the track and in the overview at the same time, the Q-01-8 conflict) and
    whether an item cut by the end of the horizon with fewer than MIN_ITEM_HOURS is acceptable.
  - Superseded by 01.29 (#77 answered on 2026-12-24: options 1 (C) and 2 (B)): `schedule` is
    no longer one pass. While some item does not start or receives fewer than MIN_ITEM_HOURS in
    the horizon, the last gap by RN-505 leaves to the overview and everything is redone;
    `unscheduled` is gone, and `overview` holds the exits of step 3 and of that loop. 01.29
    replaced or renamed these 01.21 tests:
    `test_rn611_items_that_do_not_start_in_the_horizon_are_returned_unscheduled`,
    `test_rn611_overview_holds_only_the_step_3_exits`,
    `test_rn611_later_item_that_does_not_start_is_unscheduled_and_earlier_items_keep_hours`,
    `test_rn611_property_every_proof_or_study_item_is_scheduled_unscheduled_or_in_the_overview`,
    `test_rn610_4_property_no_week_is_empty_while_an_item_waits` and
    `test_rn610_4_property_no_item_gets_more_than_its_allocated_hours` (now
    `test_rn610_4_property_entries_get_the_hours_allocated_to_the_gaps_that_stay`).
  - Done when: `uv run pytest tests/domain/test_allocation.py -q` passes, traceability
    shows RN-610 with a test and an implementation and the docstrings of `allocation.py` lose the
    `(partial)` mark.

- [x] **01.22 State machine: flow of stages 1 to 4** · Section 4 (Session), RN-309, RN-508, RN-511, RN-514 · Size M · Depends on: 01.1
  - Test first: `test_rn309_profile_confirmed_goes_from_resume_to_goal`;
    `test_rn508_goal_confirmed_with_gaps_goes_to_gaps`;
    `test_rn508_goal_confirmed_without_gaps_skips_to_plan`;
    `test_rn508_interview_ended_goes_to_plan`;
    `test_rn514_back_to_goal_resets_questions_asked`;
    `test_rn511_question_asked_adds_1_in_gaps_and_is_refused_outside_gaps_and_checkin`;
    `test_section4_unexpected_transition_is_refused` (e.g. RESUME → PLAN);
    `test_section4_property_any_sequence_of_events_keeps_a_valid_state`
    (Hypothesis `RuleBasedStateMachine`: stage always from the enum, `questions_asked` never
    negative, invalid events always refused).
  - Implementation: `domain/session.py` with `Session` (frozen dataclass: id, account_id, stage,
    questions_asked), `Event` (PROFILE_CONFIRMED, GOAL_CONFIRMED, QUESTION_ASKED,
    INTERVIEW_ENDED, BACK_TO_GOAL), `new_analysis_session()` (starts at RESUME),
    `transition(session, event, *, has_gaps=None) -> Session` and `InvalidTransition`.
  - Done when: `uv run pytest tests/domain/test_session.py -q` passes.

- [x] **01.23 State machine: COMPLETED and the check-in session** · Section 4 (Session), RN-514, RN-705, RN-708 · Size S · Depends on: 01.22 · (Q-01-11 answered in #2: option (A))
  - Test first: `test_section4_plan_goes_to_completed`; `test_section4_completed_is_final`;
    `test_rn514_back_to_goal_from_completed_is_refused`;
    `test_rn705_checkin_session_starts_at_checkin`;
    `test_rn705_question_asked_in_checkin_adds_1_and_stays_in_checkin`;
    `test_section4_checkin_ended_goes_to_plan_keeping_questions`;
    `test_rn708_back_to_goal_in_checkin_goes_to_goal_and_resets_questions`;
    `test_rn705_checkin_without_goal_change_runs_to_completed`;
    `test_rn708_checkin_with_goal_change_runs_through_goal_and_gaps_to_completed`;
    `test_rn708_checkin_with_goal_change_and_no_gaps_skips_to_plan_and_completed`; and review the
    01.22 tests that option (A) changes: `test_rn514_back_to_goal_resets_questions_asked`,
    `test_rn511_question_asked_adds_1_in_gaps_and_is_refused_outside_gaps_and_checkin` and
    `test_rn514_back_to_goal_is_allowed_in_gaps_plan_and_checkin`.
  - Implementation: the missing events and transitions in `session.py` (SESSION_COMPLETED and
    CHECKIN_ENDED), including `new_checkin_session()`. Stage 12 uses these transitions; the
    count against MAX_CHECKIN_QUESTIONS and the check-in use case stay there.
  - Done when: `uv run pytest tests/domain/test_session.py -q` passes.

- [x] **01.24 Cross-cutting properties of the domain** · RN-301, RN-502, RN-610 · Size S · Depends on: 01.9, 01.13, 01.15, 01.19
  - Test first: `test_rn502_same_result_with_different_pythonhashseed` (runs the same
    synthetic scenario in four subprocesses, with `PYTHONHASHSEED` 0, 1, 2 and 3, and compares
    gaps, order, types, assessments and hours; the scenario ends with four ties of priority
    and distance, broken only by the matrix order, and goes through `accept_level_in_matrix`,
    `compute_gaps`, `classify_answer`, `apply_classification` and `distribute_hours`, with every
    step of RN-510, including step 6 that becomes PENDING after the follow-up, checked by
    `test_rn502_scenario_goes_through_every_step_of_the_chain`);
    `test_rn502_property_result_does_not_depend_on_input_order`;
    `test_rn301_property_chain_never_assigns_a_level_without_valid_evidence` (random
    proposals, like those of an LLM that invents levels, indicators, excerpts, `source_id` and
    examples, go through `accept_level_in_matrix`, `compute_gaps`, `classify_answer` and
    `apply_classification`; every assessment with level ≥ 1 has evidence that verifies in the source
    of its own `source_id` and an indicator of the competency at or above the level, checked by a
    checker written from the text of RN-301 to RN-305, without the production functions it
    checks), with `test_rn301_chain_applies_resume_and_conversation_levels_and_checks_them` and
    `test_rn301_checker_catches_a_level_the_chain_did_not_justify`.
  - Implementation: only `tests/domain/test_properties.py`, plus the fixes the tests reveal.
  - Done when: `CI=1 uv run pytest tests/domain/test_properties.py -q` passes in the `ci` profile.

- [x] **01.25 Broad normalization and trimmed ends** · RN-302 · Size S · Depends on: 01.5, 01.6 · (Q-01-2 answered in #2: option (2) and item (d2))
  - Test first: replace the `_provisional` tests of Q-01-2 with
    `test_rn302_unifies_all_quotes_and_dashes` (double quotes “ ” „ « » ″ become `"`; single
    ‘ ’ ‚ ′ become `'`; dashes ‐ ‑ ‒ – — ― − become `-`);
    `test_rn302_invisible_pdf_characters_are_removed` (U+00AD and U+200B);
    `test_rn302_ends_with_spaces_are_trimmed_before_comparing` (`Python` matches the
    `Python\n` piece of the source, and ` Python ` matches `Python`); the properties of the position
    map still hold.
  - Implementation: in `evidence.py`, the broader unification table, the invisible characters
    removed in `normalize_with_map` (the map skips the removed character) and the ends trimmed in
    `verify_excerpt` and in `locate_excerpt`, which returns the position without the spaces at the
    ends. Splitting the quotes into double and single is a reading of option (2), which only says
    "unified".
  - Done when: `uv run pytest tests/domain/test_evidence.py -q` passes without any Q-01-2
    `_provisional` test. The answer changes the text of RN-302 (invisible characters removed, ends
    trimmed, an excerpt without a letter or digit is invalid), to be updated in
    `docs/regras-de-negocio.md` and in `docs/business-rules.md` at the author's request.

- [x] **01.26 Anonymizer marker in the excerpt** · RN-302, RN-303, RN-204 · Size S · Depends on: 01.6, 01.7 · (Q-01-12 answered in #2: option (b), and cutting a marker at the end is refused)
  - Test first: `test_rn302_excerpt_of_only_markers_is_invalid` (`[NOME]`, `[NOME] [EMAIL]`);
    `test_rn302_excerpt_with_a_marker_and_text_of_the_person_is_valid` (`apresentei o projeto a [NOME] e à
    diretoria`); `test_rn302_position_that_cuts_a_marker_is_refused` (`Docker [LINK_1`,
    `ME] Python`), in `verify_excerpt` and in `locate_excerpt`.
  - Implementation: in `evidence.py`, the letter-or-digit lock ignores the text of the markers
    (`ANONYMIZER_MARKERS`); `_valid_positions` refuses a start or end inside a
    marker; `locate_excerpt` does not return an occurrence that cuts a marker. The word count
    of 01.7 already discards markers and pieces of them.
  - Done when: `uv run pytest tests/domain/test_evidence.py -k "rn302" -q` passes and
    `test_pending_01_26_marker_only_excerpt_supports_no_level` (in `test_accepted_level.py`)
    loses the `xfail` and passes. The answer changes the text of RN-302, to be updated in
    `docs/regras-de-negocio.md` at the author's request.

- [ ] **01.27 A list of short items has cap 1** · RN-303 · Size S · Depends on: 01.2, 01.7 · (Q-01-3 answered in #2: (a1), (b1) and (c2), with a "short item" of up to 3 words) · (blocked by the entry of `MAX_PALAVRAS_ITEM_LISTA` in section 13 of the RN)
  - Test first: `test_section13_config_max_palavras_item_lista_is_3`;
    `test_rn303_list_of_short_items_has_cap_1` (`Python, Django, SQL, Docker, AWS, Linux`;
    `1) Python 2) Docker 3) SQL`; `• Python • Docker • SQL`; `Python; SQL; Docker`;
    `Spring Boot, Google Cloud Platform`); `test_rn303_sentence_with_commas_is_not_a_list`
    (`liderei o time, entreguei o projeto no prazo`); `test_rn303_a_single_item_is_not_a_list`.
  - Implementation: `config.py` gains `MAX_PALAVRAS_ITEM_LISTA` (3); in `evidence.py`, an excerpt
    split by comma, semicolon, bullet (•, ·, -) or numbering (`1)`, `1.`, `a)`) into
    2 or more items, all with up to `MAX_PALAVRAS_ITEM_LISTA` words, has cap 1, whatever its
    total size; `short_excerpt_cap` receives the new parameter.
  - Done when: `uv run pytest tests/domain/test_evidence.py -k "rn303" -q` passes and
    `test_pending_01_27_list_of_short_items_has_cap_1` (in `test_accepted_level.py`) loses the
    `xfail` and passes. The new parameter goes into the section 13 table at the author's request
    (golden rule 7).

- [x] **01.28 A level proposal with no valid evidence counts as a discard** · RN-304, RN-904 · Size S · Depends on: 01.9 · (#45 answered: option (B))
  - Test first, in `tests/domain/test_accepted_level.py`:
    `test_rn304_proposal_without_valid_evidence_is_counted_once` (parametrized: no evidence
    cited; every cited piece discarded, each still counted under its own reason);
    `test_rn304_proposal_0_without_evidence_counts_no_valid_evidence_0`;
    `test_rn304_one_valid_evidence_counts_no_valid_evidence_0` (also with a nonexistent
    indicator, which gives level 0 with valid evidence);
    `test_rn304_invalid_indicator_and_no_valid_evidence_count_both`;
    `test_rn304_property_no_valid_evidence_never_changes_the_accepted_level`.
  - Implementation: in `evidence.py`, `DiscardReason.NO_VALID_EVIDENCE`, which discards the level
    proposal (like `INVALID_INDICATOR`), counted once in `_accept` when `proposed_level >= 1` and
    no cited evidence passed the check, whatever the indicator. The `DiscardReason` docstring and
    the 01.9 note under "Technical decisions" name the new reason. The accepted level never changes
    (RN-301). `DiscardReason` is not in `RULE_ENUMS`, so the glossary needs no row.
  - Done when: `uv run pytest tests/domain/test_evidence.py tests/domain/test_accepted_level.py -q`
    passes. The count is the RN-904 headline measured on the LLM inside Gradus, comparable with the
    baseline (RN-906). If the RN-304 text is to name the reason, that waits for the author's
    request (golden rule 7).

- [x] **01.29 Allocation: gaps whose items do not fit the schedule leave to the overview** · RN-610 (step 4), RN-611 · Size S · Depends on: 01.21 · (#77 answered: options 1 (C) and 2 (B))
  - Test first, in `tests/domain/test_allocation.py`:
    `test_rn610_4_gap_whose_item_does_not_start_leaves_and_everything_is_redone` (the first case
    of #77: 10 h per week, 3 weeks, one item at a time; gaps 3 and 2 leave, gap 1 takes the 30 h);
    `test_rn610_4_item_cut_below_the_minimum_moves_the_last_gap_to_the_overview` (the second case
    of #77: 7 h per week, 3 weeks, 2 at a time; gap 3 leaves, gaps 1 and 2 get 9 h and 21/2 h);
    `test_rn610_4_item_with_exactly_the_minimum_in_the_horizon_stays`;
    `test_rn610_4_gaps_whose_items_do_not_start_leave_to_the_overview` (the 11 equal gaps of
    01.21: gaps 11, 10 and 9 leave one by one, 8 items of 10 h stay);
    `test_rn611_overview_holds_step_3_and_loop_exits_in_rn505_order`; and the properties
    `test_rn611_property_every_proof_or_study_item_is_an_entry_or_in_the_overview` (in exactly
    one place; the overview in RN-505 order, with every step 3 exit, and only gaps after every
    scheduled gap), `test_rn610_4_property_every_entry_starts_and_gets_at_least_the_minimum` and
    `test_rn610_4_property_entries_get_the_hours_allocated_to_the_gaps_that_stay` (in place of
    `test_rn610_4_property_no_week_is_empty_while_an_item_waits`, which no longer applies). The
    01.21 tests that read `unscheduled` now read the overview.
  - Implementation: in `allocation.py`, `schedule` loops: steps 1 to 3 (`allocate_hours`) and
    step 4 over the items that stay; while some PROOF or STUDY item gets no week in the horizon
    (1 (C)) or receives fewer than `MIN_ITEM_HOURS` hours in it (2 (B)), the last gap by RN-505
    among those that stay leaves whole, as in step 3, and everything is redone. The loop ends when
    every item that stays starts and receives at least the minimum, or no item is left; each pass
    removes one gap, so it ends. `ScheduleResult.unscheduled` goes away (it would always be
    empty), and `overview` holds the competencies that left by step 3 and by the loop, in RN-505
    order (Q-01-10 (A)), each once: no gap is in the track and in the overview at once (Q-01-8
    (B)). `resume_adjustments` does not change (#73 still open).
  - Done when: `uv run pytest tests/domain/test_allocation.py -q` passes. The RN-610 and RN-611
    texts are updated to the answer to #77 only at the author's request (golden rule 7).

## Technical decisions

- **Strict normalization (RN-302, task 01.5).** Two choices that only tighten the check (the
  third, not trimming the ends, fell with answer (d2) of Q-01-2; see 01.25):
  - lowercase is applied per piece, without the context of the word, so Σ always becomes σ, also
    at the end of the word (where `str.lower()` of the whole text would give ς): "οδος" does not
    match "ΟΔΟΣ";
  - each piece that NFC normalizes together is indivisible: a cut in the middle of it is refused,
    even when it would have a counterpart in the original.
- **Broad normalization (01.25, Q-01-2 (2) and (d2)).**
  - The unification goes beyond the task's list, by the reading of "all the variants" (the question
    cited the characters as examples). It is a decided list, not a Unicode property; #50 asks the
    author to confirm the two sets, without blocking anything. Double
    quotes “ ” „ ‟ « » ″ ＂ become `"`; single ‘ ’ ‚ ‛ ‹ › ′ ＇ become `'`; dashes ‐ ‑ ‒ – — ― −
    ⸺ ⸻ ﹘ ﹣ － become `-`. Lookalikes of another nature stay out: acute and grave accents
    (symbols) and the modifier apostrophe ʼ (a letter, which would change the word).
  - The removed invisible characters are six formatting characters that join or break words
    without showing: U+00AD, U+200B, U+200C, U+200D, U+2060 and U+FEFF. Direction marks and
    invisible math operators stay out (see #50).
  - Removal comes before NFC: "e" + invisible + accent becomes "é", and no position between them
    is a valid cut. Between two pieces, any position in the run of invisible characters that
    separates them is a cut.
  - Trimming the ends (d2) happens in the comparison, not in `normalize_text`, which still only
    collapses spaces. `verify_excerpt` accepts positions that include spaces and invisible
    characters at the ends; `locate_excerpt` returns the position without them. When the positions
    come from `locate_excerpt` (Q-01-1 (A)), the stored excerpt (`literal_excerpt`) neither starts
    nor ends with a space or an invisible character; that is why the use case of stages 5 and 6
    stores the positions from `locate_excerpt`, not the ones it receives.
  - The RN-303 `_provisional` tests (Q-01-3 and Q-01-12) are left to their own tasks.
- **Cost of normalization.** The worst case of `normalize_with_map` is quadratic in a long run of
  combining accents (about 0.3 s for 30 thousand). The resume has at most
  `MAX_RESUME_CHARACTERS` (30 thousand) characters, and prose of that size takes about 50 ms.
  Review if conversation messages with no size limit go through here.
- **Parameters in the domain.** The import-linter contract forbids `gradus.domain` from importing
  `gradus.config`. That is why each domain function receives the parameters it needs as
  keyword arguments, without a default value (no section 13 number stays in the domain). `config.py`
  builds `Parameters` from the environment, with the initial values of section 13, and whoever
  composes the application passes them on. A test checks that the initial values match the
  document's table.
- **Entities.** Frozen dataclasses, collections in tuples, `StrEnum` enums with the names of the
  specification, local invariants in `__post_init__`. Only the entities that the rules of this
  stage use come in; the others come with their stages. Section 4 does not give `Gap` a
  `matrix_id`; RN-410 is met by a `GapMap` container with `matrix_id`, `matrix_version` and
  `rung_id`.
- **Gaps and strengths (01.13).** `strengths` receives the `GapMap`: the rung is the map's, the
  map must come from the same matrix and version (RN-410), and a competency that is in the map is
  not a strength, because by Q-01-5 (A) the INFORMATION gap is still a gap. A repeated assessment
  of the same competency is refused (the stage 5 adapter treats repetition in the LLM output as an
  invalid schema), and a competency without an assessment stays at level 0 (RN-301). For the next
  tasks: 01.16 receives the matrix and checks the map's `matrix_id` and `matrix_version` before
  reordering; and a recomputation of the map with new assessments (RN-514, check-in) must preserve
  the INFORMATION gaps, which `compute_gaps` alone does not recreate.
- **Next question and end of the interview (01.14).** `next_gap` follows the order of the map
  (RN-505, guaranteed by `compute_gaps` and `sort_gaps`); a gap in follow-up is still
  UNCLASSIFIED and so is still the next one; a PENDING gap does not come back. Choices without an
  RN:
  - when more than one condition holds at the same time, the reason follows an order of the plan,
    without an RN (RN-508 lists "without gaps" last): without gaps first, because nothing was
    asked, then condition (a) (01.18), then the limit (b) and the person's request (c);
  - `questions_asked` above the limit also ends by the limit;
  - until 01.18, a map with gaps, all classified, and below the limit has no next
    question and no end reason; the case is in `test_interview.py` as `xfail(strict=True)`.
- **Accepted level (01.9).** `accept_generic_level` and `accept_level_in_matrix` (in
  `evidence.py`, tests in `tests/domain/test_accepted_level.py`) return
  `AcceptedLevel(level, valid_evidence, discards)`. Choices without an RN, neutral for golden
  rule 1 or stricter, none in conflict with the answers in #2 and #3:
  - a nonexistent indicator, `None` or one of another competency counts once as
    `INVALID_INDICATOR`, but only when the LLM proposed level 1 or above (with proposal 0 there is
    no level to justify);
  - since 01.28 (#45, option (B)), a proposal of level 1 or above with no valid evidence (none
    cited, or every piece discarded) also counts once as `NO_VALID_EVIDENCE`, independently of
    the indicator: a nonexistent indicator with no valid evidence counts both reasons. The
    accepted level does not change (0, RN-301);
  - the valid evidence comes back even with level 0 (for example, a nonexistent indicator), in
    the order received (that is why a `set` is refused). By Q-01-6 (A), "accepted" means level ≥ 1:
    with level 0, the caller does not link the evidence to the competency nor generate a
    RESUME_ADJUSTMENT (RN-512). The decision is by `level`, never by `valid_evidence` alone;
  - a repeated evidence ID is an error (`ValueError`), like a repeated assessment in 01.13. The LLM
    citing the same excerpt twice is foreseeable (Q-01-1 (A) locates the first occurrence):
    the stage 5 use case deduplicates identical evidence (same `source_id`, `start` and
    `end`) before the call, and only a repeated ID with different content reaches this point, as an
    invalid schema;
  - `discards` holds every `DiscardReason` (five since 01.28), with zero when nothing was
    discarded, and no text. A proposal ≥ 1 with no valid evidence counts `NO_VALID_EVIDENCE`
    (see the 01.28 bullet above);
  - the evidence comes back as it arrived; replacing the excerpt with the literal piece of the source
    (`literal_excerpt`) is up to whoever creates the evidence, in stage 5.
- **Allocation: weights and hours (01.19).** `distribute_hours` returns the hours by ID, only for
  the PROOF and STUDY items, in the order received, in an immutable mapping. Decisions:
  - a RESUME_ADJUSTMENT item enters the list, but gets no hours (RN-604) and does not count in the
    split of the gap's weight: by step 2, each item gets hours proportional to its weight, so a
    slice of the weight would give hours to the adjustment;
  - distance from 0 to 4 for RESUME_ADJUSTMENT, because the INFORMATION gap is still a gap with
    distance 0 (RN-503 and Q-01-5 (A)); from 1 to 4 for PROOF and STUDY, whose weight must be
    positive. An adjustment of a competency that is not a gap does not enter the allocation: it has
    no `Gap.order` and gets no hours;
  - items of the same gap (same `competency_id`) must carry the same importance,
    distance and `gap_order` (`Gap.order`); two gaps do not share a `gap_order`, and
    `position_in_group` does not repeat within a gap. These positions order steps 3 and 4, and
    any divergence is a `ValueError`. Sparse positions are accepted (DONE and
    DISCARDED items filtered out before, RN-612);
  - the docstring cited `RN-610 (partial)`, by the decision in #38, until 01.21, which completed the
    rule and removed the mark.
- **Matrix integrity (01.4).** Besides the unique IDs, the `Matrix` refuses: a key of
  `Rung.expected_level` that is not a competency of the matrix (the completeness of each rung is
  RN-403's, stage 2); an indicator with ID `GEN_1` to `GEN_4`, reserved by section 2.1; and a
  repeated rung `order` or one below 1 (without an RN: section 4 only says `int`, and the order
  places the rung in the role). `Competency` and `Rung` store mappings in `MappingProxyType`; copy
  and pickle work through `__reduce__`, `dataclasses.asdict` does not (adapters convert field by
  field). 01.13 builds each `Gap` already with its final `order`, and 01.16 changes `current_level`
  and `distance` in the same `dataclasses.replace`, because the entity checks RN-503 on each
  creation.
- **Excerpt positions.** `start` and `end` are counted in characters (code points) of the original
  anonymized text, with `end` exclusive, as in Python slicing. The check compares
  normalized texts; the stored excerpt is always the literal piece of the source (`literal_excerpt`),
  not the copy returned by the LLM, because the glossary defines evidence as a "literal excerpt".
- **Provisional readings.** Q-01-2 (applied in 01.25), Q-01-3 and Q-01-6 do not block tasks: the
  plan adopts the literal reading and, where it does not decide, the strictest one (nothing is
  assigned when in doubt). Each one lives in a single constant or function, with a test marked
  "provisional" in its name or docstring, and the answer changes only that point.
- **Strict readings that need no answer.** A `None` indicator is a "nonexistent indicator"
  (RN-304) and gives 0. Evidence with a `source_id` with no text available is invalid. "Filled in"
  (RN-305) is non-empty after removing spaces. A valid example requires `has_example` true in the
  LLM's answer **and** the check of RN-302 and RN-305 by the code: the LLM can only remove an
  example, never add one.
- **Cases without data.** Without observed competencies, `evidenced_level` is 0, because level 0 of
  section 2.1 is "no valid evidence". A matrix competency without an assessment counts as level 0
  (RN-301). An assessment of a competency that is not in the target matrix is a programming error.
- **Order.** `Gap.order` starts at 1 and is recalculated whenever the distance changes, because
  RN-505 orders by the current state. No sorted output depends on iterating a `set` or `dict` of
  texts (`PYTHONHASHSEED` changes that order between processes); 01.24 checks this.
- **Hours in exact arithmetic.** `fractions.Fraction` throughout the allocation, including the
  scheduling (01.21); rounding for display stays in stage 7. With `float`, the property
  "never exceeds the total" would fail because of rounding error.
- **Allocation decoupled from the plan.** `allocation.py` works with `AllocatableItem` and returns
  hours and weeks by ID; stage 7 converts to `PlanItem` and filters out DONE and DISCARDED items
  (RN-612).
- **`goal.py` module.** RN-104 and RN-401 do not fit in the modules listed in the "Structure" of
  CLAUDE.md; the module (called `objetivo.py` before the code was in English) was added there in 01.11.
- **Goal (01.11).** `validate_goal` returns the errors in a fixed order (`GoalError`:
  TARGET_ROLE_MISSING, RUNG_NOT_FOUND, DEADLINE_OUT_OF_RANGE, HOURS_OUT_OF_RANGE), as codes
  for the translation files; `build_goal` builds the `Goal` with the matrix's `matrix_id` and
  `matrix_version` or raises `InvalidGoal` with those errors. Choices without an RN:
  - without a matrix (role not confirmed), the rung is not checked: only TARGET_ROLE_MISSING comes out;
  - a missing or blank rung is RUNG_NOT_FOUND; the ID is compared without normalizing. The
    stage 9 form picks the rung from a list of the matrix and does not send an empty rung, so
    there is no separate code for "rung not chosen";
  - a blank company type counts as not answered (None);
  - a value of another type (text in the deadline, `bool`, `float`) or missing deadline and hours
    (`None`) are a programming error (`ValueError`), not the person's error: requiring deadline and
    hours belongs to the form schema (required field in Pydantic, 422 response), which delivers
    integers and text. The use case catches `InvalidGoal`, not `ValueError`, so a defect does not
    become an answer to the person;
  - the transition type arrives ready from the caller (01.12).
- **Scale texts outside the domain.** The domain stores only the `GEN_n` IDs and the levels; the
  descriptions of section 2.1 go to the translation files (RN-812) and to the prompts (stage 5).
- **Synthetic test data** (RN-901): matrices with visibly fictitious IDs and names and invented
  sentences, with no names, documents or contacts.
- No decision of this stage requires an ADR: they are all internal to the domain and cheap to change.

## Risks

- **Six tasks blocked by questions** (01.12, 01.17, 01.18, 01.20, 01.21, 01.23). The tasks
  are small and isolated, and the others go on. The questions of this stage should be the first to
  become an issue, because stages 5 to 7 depend on them.
- **Wrong provisional reading.** If the answer to Q-01-3 or Q-01-6 is different, the change
  lives in a constant or a function, but the property tests and the test sets of
  stage 3 may need adjusting.
- **Unicode and positions.** NFC and lowercase change the length of the text ("İ" becomes two
  characters). The position map and the properties of 01.5 and 01.6, with random Unicode text,
  reduce the risk of accepting a wrong excerpt or refusing a right one.
- **Slow or flaky property tests in CI.** Hypothesis profiles with `deadline=None` and
  strategies with a bounded size; a failure found becomes a fixed example (`@example`).
- **Entities changing in the following stages.** Only the entities used here come in, and the
  allocation does not depend on `PlanItem`.
- **The accepted level inherits the gaps of 01.26 and 01.27.** Until those tasks, an excerpt of only
  markers (`[NOME] [EMAIL]`) supports level 1, and a list of short items with six words
  or more (`Python, Django, SQL, Docker, AWS, Linux`) has no cap. 01.26 comes before
  any stage 5 use case calls `accept_*`; the two cases are in
  `test_accepted_level.py` as `xfail(strict=True)` and fail as soon as the task lands, so they
  lose the mark.
- **PRs of this stage trigger the evaluation workflow** (they change `domain/**`); it only starts
  running once `evaluation/run.py` exists (task 04.16), with no LLM key until stage 5.

## Open questions about the rules

> Author's answers in issue #2 (one `duvida-rn` issue per stage, with these questions as a checklist).

- **Q-01-1** (answered in #2: option (A)) (RN-302, RN-306, RN-501, RN-509): who provides the evidence's `start` and `end`, and what
  happens when they do not match? RN-302 requires the excerpt to be in the source "and the `start`
  and `end` positions match", but does not say whether the positions come from the LLM or the code,
  nor what to do when the excerpt exists in the source at another position or appears more than
  once. Case: the LLM cites "migrei o sistema de cobrança para filas" with start 120, and the
  excerpt is at position 118. Options: (A) the LLM returns only the excerpt; the code locates the
  occurrence (the first, if there is more than one) and stores the positions, and the position check
  protects what is stored; (B) the LLM returns the excerpt and positions, and a wrong position
  invalidates the evidence (stricter; LLMs often miscount characters, which should bring down many
  true pieces of evidence); (C) the LLM's positions are a hint: they hold if they match; if not,
  the single occurrence of the excerpt in the source holds, and a repeated excerpt with a wrong
  position is invalid. Blocked tasks: none in this stage (01.6 delivers
  `verify_excerpt`, strict, and `locate_excerpt`, which serve all three options); the answer defines
  the LLM output schema and the use cases of stages 5 and 6.

- **Q-01-2** (answered in #2: option (2) and item (d2)) (RN-302): what is the exact normalization set? (a) Which characters count as
  quotes and as dashes, and to which character is each group unified? Do single and double quotes
  become the same character? Does the common hyphen ("-") join the dashes group? (b) Do "collapsed
  spaces" include line breaks, tabs and the non-breaking space (U+00A0)? Are invisible characters
  common in PDFs, such as the soft hyphen (U+00AD) and the zero-width space (U+200B),
  removed or kept? (c) Is an empty excerpt, one with only spaces or only punctuation (e.g. "—")
  valid evidence? By the text, it is a "contiguous piece" of almost any source and, with RN-303,
  would support level 1. Options: (1) minimal: “ ” become ", ‘ ’ become ', – and — become -, every
  Unicode space becomes one space, invisible characters kept, an excerpt without a letter or digit
  invalid; (2) broad: every variant of quotes (including « » „ ‚ ′ ″) and of dashes (‐ ‑ ‒ – — ― −)
  unified and invisible characters removed. The more characters unified, the more true pieces of
  evidence survive small typing differences by the LLM; the fewer, the stricter the check.
  Provisional: 01.5 and 01.6 implement option (1). Blocked tasks: none.

- **Q-01-3** (answered in #2: (a1), (b1) and (c2)) (RN-303, RN-304): (a) what counts as a word? Do anonymizer markers (`[NOME]`,
  `[LINK_1]`) count? Does loose punctuation ("–", "•") count? Are "full-stack", "Node.js" and "C#"
  one word? (b) With several valid pieces of evidence for the same competency, what is the
  `RN-303_cap` in the RN-304 formula? Case: evidence "Python" (an item in a skills list) and
  "desenvolvi a API de pagamentos em Python com testes automatizados" (9 words), proposed level
  2, level 2 indicator: by the best evidence, 2; by the worst, 1. Options: (a1) a word is a
  sequence without spaces with at least one letter or digit, not counting markers; (a2) any
  sequence without spaces; (b1) the best evidence holds, because RN-303 speaks of what each piece
  of evidence supports; (b2) the worst holds (any short evidence caps at 1; one more piece of
  evidence can lower the level); (b3) the sum of the words of all the evidence. Provisional: (a1),
  the strictest, and (b1), the literal reading. Blocked tasks: none.

- **Q-01-4** (answered in #2: option (B)) (RN-104, RN-310): how to decide "same role", and which row of the table applies first?
  (a) When the current role was typed (empty `matrix_id`) or the target is a draft matrix, what
  makes the roles "the same": the same `matrix_id`, the same ESCO or CBO reference of the
  confirmed occupation (RN-402), or the text? (b) Current role in the OTHER area with the same role
  as the target (e.g. moving up a rung in an occupation without a curated matrix): does LEVEL_UP
  apply (first row) or AREA_CHANGE ("or current role in the OTHER area")? Options: (A) same role
  only with the same non-empty `matrix_id`; a typed role is never the same role; OTHER always gives
  AREA_CHANGE; (B) same role also when the target's confirmed occupation has the same ESCO or CBO
  reference as the current role, and the table is read from top to bottom (LEVEL_UP first); (C) like
  (B), but OTHER always gives AREA_CHANGE. The type only changes texts and metrics, but it must be
  deterministic. Blocked tasks: 01.12.

- **Q-01-5** (answered in #2: option (A)) (RN-510 step 2, RN-503, RN-506, RN-811): what happens to the gap after step 2
  (INFORMATION)? The competency "takes the evidence and the new level", which is ≥ expected; by
  RN-503 it would stop being a gap (distance ≤ 0) and, if ESSENTIAL or IMPORTANT, would become a
  strength by RN-506; at the same time, INFORMATION is a gap type and the RN-811 map shows the type.
  Case: expected 2, current 1, example accepted at level 4. Questions: does the competency stay in
  the list of gaps, with type INFORMATION? Does the distance become 0, negative (−2) or stay the
  original (1)? Does it also count as a strength? Does the current level become 4 or stay at the
  expected? Options: (A) it stays as an INFORMATION gap, current level = accepted, distance 0, not
  a strength; (B) it stays as an INFORMATION gap with the original distance, for the map, and is
  also a strength; (C) it leaves the gaps and becomes a strength, and the resume adjustment comes
  from RN-512. Blocked tasks: 01.17.

- **Q-01-6** (answered in #2: option (A)) (RN-510 steps 2 and 3, RN-512, RN-301): a valid example with accepted level 0 (indicator
  nonexistent or of another competency, or proposed level 0). By the literal reading, since 0 <
  expected, step 3 applies and the type is COMPETENCY. Does that evidence count as "accepted" for
  RN-512 (it generates a RESUME_ADJUSTMENT item) and is it linked to the competency? And, in step 3
  with 0 < accepted ≤ current, is the evidence linked to the competency? Options: (A) step 3
  (COMPETENCY); "accepted" means accepted level ≥ 1, so level 0 evidence generates no adjustment
  and is not linked; (B) step 3; every piece of evidence with a valid example is accepted and
  generates an adjustment; (C) accepted level 0 counts as "no valid example" and follows steps 4 to
  6. Provisional: (A), which follows the letter of step 3 and assigns nothing. Blocked tasks: none
  (01.15 implements (A); another answer changes 01.15 and 01.16).

- **Q-01-7** (answered in #2: (a) option (B); (b) option (B1)) (RN-508, RN-507, RN-510 step 6, RN-511, RN-513): (a) by condition (a), the interview
  ends when no HIGH gap is UNCLASSIFIED. Since RN-507 asks in the order of
  RN-505 (HIGH first), MEDIUM and LOW gaps are never asked about in stage 3, and, if there are
  gaps but no HIGH one, the interview ends without any question, although the RN only says that
  stage 3 is skipped "without gaps". Consequence: MEDIUM and LOW gaps all go to "to confirm",
  without proofs or a track, until a check-in (RN-705). Is that the intent? (b) If `questions_asked`
  reaches MAX_QUESTIONS right after a vague answer that still allowed a follow-up, does the
  gap stay UNCLASSIFIED or become PENDING? (Both go to "to confirm", but the type enters
  the RN-904 accuracy metric.) Options for (a): (A) literal reading; (B) after the HIGH ones, the
  interview goes on to MEDIUM and LOW until the limit or the person's request; (C) literal, but,
  without any HIGH gap, it asks about the MEDIUM ones. Options for (b): (B1) it stays UNCLASSIFIED;
  (B2) it becomes PENDING. Blocked tasks: 01.18.

- **Q-01-8** (answered in #2: option (B)) (RN-610 step 3, RN-611, RN-606, section 4 `Plan.overview`): which item leaves when the
  last gap has several items, and what does the overview hold? RN-505 orders gaps, not items,
  and a COMPETENCY gap can have up to MAX_TOPICS_PER_GAP study items (RN-606). Besides,
  `Plan.overview` is a list of `competency_id`, but RN-611 speaks of items: if only
  part of the items of a gap leaves, the competency is in the track and in the overview at the same
  time. Options: (A) only the last item of the last gap leaves (it requires an order of the items
  within the gap, like the order of the topics), and the overview lists items; (B) the whole last
  gap leaves, with all its items, and the overview still lists competencies; (C) the last item
  leaves, and the competency only goes to the overview when all its items have left. Blocked
  tasks: 01.20 (and, by dependency, 01.21).

- **Q-01-9** (answered in #2: option (B)) (RN-610 steps 2, 4 and 5, RN-603): how do each item's hours become "spend X h per
  week, in weeks A to B"? The rule does not say: (a) whether "splitting `weekly_hours` among them" is
  an equal split or proportional to the weight, and whether an item alone in a week gets all the
  hours; (b) how to handle whole weeks, since the item's hours ÷ the weekly slice rarely gives a
  whole number (rounding up can overshoot the total and violate step 5; rounding down leaves hours
  over); (c) the granularity of X (whole hour, half hour, one decimal place) and whether step 5
  holds over the displayed values; (d) whether the step 2 hours are kept or recomputed by the
  scheduling; (e) what happens to an item that does not fit in the horizon after the scheduling.
  Case: 5 h per week, 13 weeks (total 65 h), three items of weights 3, 2 and 1, with 32.5 h,
  21.67 h and 10.83 h, and two items at a time at 2.5 h each. The first takes weeks 1 to 13. The
  second needs 8.67 weeks; with whole weeks, it ends in week 8 or 9, and the third, in the remaining
  weeks, needs about 2.7 h per week, which takes the weekly load to about 5.2 h, above the
  5 h. Options: (A) fixed lanes: MAX_CONCURRENT_ITEMS lanes of `weekly_hours` ÷
  MAX_CONCURRENT_ITEMS; each item, in RN-505 order, takes the next free lane for whole
  weeks, with X rounded down to the chosen granularity; hours that do not fit are lost,
  and the item that goes past the horizon goes to the overview; (B) week by week: in each week, the
  first unfinished items (up to MAX_CONCURRENT_ITEMS) split `weekly_hours` in equal
  parts, an item alone gets everything, and the plan shows for each item the weekly average between
  the first and the last week; (C) the step 2 hours only become the order and the weeks; X is the
  equal slice of the week, and each item's final hours are X × weeks. Blocked tasks: 01.21.

- **Q-01-10** (answered in #2: option (A)) (RN-506, RN-609, RN-611): in what order do the strengths appear, and how to break ties
  "by priority" in the overview and in "to confirm"? RN-506 does not define an order, and
  `Plan.strengths` is a list; RN-609 and RN-611 only say "by priority". Options: (A)
  overview and "to confirm" in the full RN-505 order (priority, distance, position in the
  matrix); strengths by priority and then position in the matrix; (B) the three lists by
  priority and then position in the matrix; (C) strengths in the matrix order. Blocked tasks:
  none in this stage (01.13 returns the strengths as a set; 01.20 already returns the overview
  in RN-505 order, by option (A)); the answer is used when assembling the plan, in stage 7.

- **Q-01-11** (answered in #2: option (A)) (section 4 `Session`, RN-208, RN-508, RN-514, RN-705, RN-706, RN-708): which transitions
  of the state machine that are not described apply? The RN list the states, but only allow deriving
  RESUME → GOAL (RN-309), GOAL → GAPS or PLAN (RN-508, "without gaps"), GAPS →
  PLAN (RN-508) and GAPS or PLAN → GOAL (RN-514), which 01.22 implements. Missing: (a) what
  takes PLAN to COMPLETED (plan generated? the person confirms? leaves the screen?) and whether
  COMPLETED is final; (b) whether one can go back to GOAL from COMPLETED in the same session ("at
  any time", RN-514) or whether that opens a new session or a check-in; (c) whether the session can
  go back to RESUME or whether a new analysis is always a new session (RN-208: "a new full analysis
  requires sending the resume again"); (d) for the check-in: does the session start at CHECKIN?
  After the RN-705 questions and a goal change (RN-708), through which states does it pass until
  COMPLETED? Does `questions_asked` count the check-in questions against MAX_CHECKIN_QUESTIONS?
  Options: (A) PLAN → COMPLETED when the plan version is generated; COMPLETED is final; a new
  analysis and a check-in are new sessions; the check-in goes from CHECKIN to PLAN (through GOAL
  and GAPS if the goal changes) and ends at COMPLETED, with `questions_asked` counting the check-in
  questions; (B) like (A), but COMPLETED accepts BACK_TO_GOAL in the same session. Blocked
  tasks: 01.23 (and, by dependency, the stage 12 tasks that use the check-in session).

- **Q-01-12** (answered in #2: option (b), and cutting a marker at the end is refused) (RN-302,
  RN-303, RN-204): is an excerpt that is only an anonymizer marker (`[NOME]`, `[LINK_1]`) valid
  evidence? And should the check refuse positions that cut a marker at the end?
  Found in the review of tasks 01.6 and 01.7; the full text is in issue #2. The answer
  changes the text of RN-302 and affects stage 4.
