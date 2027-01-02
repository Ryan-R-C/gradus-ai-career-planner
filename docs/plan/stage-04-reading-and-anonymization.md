# Stage 04 — Resume reading and anonymization

> Origin: CLAUDE.md, "Implementation order", item 4.
> Status: PENDING <!-- PENDING | IN_PROGRESS | DONE -->

## Goal

The resume (PDF with text, DOCX or pasted text) is read in memory, rejected when it falls outside
the format, the size or the language, and anonymized without an LLM with the markers of RN-204;
links become `[LINK_n]` with the map only in the session; messages go through the same anonymizer.
At the end of the stage, `uv run python -m evaluation.run` measures, on the stage 3 cases, the
personal data that would reach the LLM port (target 0) and exits with a non-zero code if any does.

## Rules covered

| RN | What this stage delivers | Complete? |
| --- | --- | --- |
| RN-201 | Reading of PDF with text (pypdf), DOCX (python-docx) and pasted text, in memory; format by content; PDF without text rejected with its own reason | partial (message in the interface in stage 9; threshold for a partially scanned PDF in Q-04-5) |
| RN-202 | Limits on pages and on characters of the extracted text, parameters in `config.py` | partial (pages of DOCX and of pasted text in Q-04-4) |
| RN-203 | Detection with lingua; pt and en go on; another language or confidence below `MIN_LANGUAGE_CONFIDENCE` rejects | yes (message in the interface in stage 9) |
| RN-204 | Anonymizer with Presidio, spaCy (pt and en) and custom recognizers; exact markers of the table; companies, institutions, roles, cities and dates stay; images discarded | partial (Q-04-1 and Q-04-2 answered in #5, done in 04.12; a person's name inside an organization's name in 04.18) |
| RN-205 | Anonymizer failure becomes an error without text; `AnonymizedText` is only created in the anonymizer; final check of the output | partial (proof of "zero calls to the LLM" in stage 5, when the LLM port exists) |
| RN-206 | URL becomes a numbered `[LINK_n]`; map `n → url` only in the session context, in memory; kind by domain with `data/proof_domains.yaml` | partial (confirmation by the person in stage 5; what stays in the account in stage 8) |
| RN-207 | Messages through the same anonymizer, with the session context (name learned from the resume, link numbering) | partial (use in the interview in stage 6; messages outside the resume session in Q-04-3) |
| RN-208 | File read in memory; nothing written to disk (architecture and runtime test) | partial (discarding the anonymized text when generating the plan in stages 7 and 8) |
| RN-803 | Marker map and name parts only in memory, never in a persistable object | partial (persistence in stage 8) |
| RN-804 | Reading and anonymization without logs; `repr` of the types with text does not show content | partial (application logs in stage 8) |
| RN-904 | Metric "personal data that reached the LLM" over the data planted in the cases | partial (over the full text of the calls from stage 5 on) |
| RN-905 | `evaluation.run` exists and exits with a non-zero code when the metric goes above 0 | partial (full gate in stage 6) |
| RN-908 | Report records the test set version | partial (prompts and model in stage 5) |
| RN-901 | The stage's tests use only data from the stage 3 generator | yes, for this stage |

## Depends on

- Stage 3 (synthetic data generator, cases and list of planted data: the base of the property
  tests and of the metric).
- Stage 1 (conventions of `domain/models.py` and the `Parameters`/`load_parameters()` pattern of
  `config.py`, task 01.2: the domain receives parameters as keyword arguments). The
  `ContentLanguage` and `InterfaceLanguage` enums come from task 03.2; the section 4 enum of the
  public proof kind is not in stage 1 and comes in 04.10.
- Stage 2 (adopted YAML library, used to read `data/proof_domains.yaml`).

## Deliverables

- `backend/src/gradus/ports/resume_reader.py`, `ports/language_detector.py`,
  `ports/anonymizer.py` (`AnonymizedText`, `AnonymizationContext`, `AnonymizationFailure`).
- `backend/src/gradus/domain/resume.py` (RN-201 to RN-203: rejection reasons and pure decisions).
- `backend/src/gradus/domain/proofs.py` (classification of the link by domain, RN-206).
- `backend/src/gradus/adapters/reading/` (`text_reader.py`, `docx_reader.py`,
  `pdf_reader.py`, dispatch by format).
- `backend/src/gradus/adapters/language/` (detector with lingua).
- `backend/src/gradus/adapters/anonymization/` (Presidio, custom recognizers, name, links).
- `backend/src/gradus/use_cases/analyze_resume.py` (`prepare_resume`) and
  `use_cases/session_memory.py` (`SessionMemory`, `anonymize_message`).
- `backend/src/gradus/config.py`: `MAX_RESUME_PAGES`, `MAX_RESUME_CHARACTERS`,
  `MIN_LANGUAGE_CONFIDENCE`.
- `data/proof_domains.yaml` (schema in this stage; content with human review in 04.11).
- `backend/evaluation/metrics/personal_data.py`, `backend/evaluation/run.py`,
  `backend/evaluation/report.py`.
- `backend/tests/architecture/test_privacy.py`, `backend/tests/domain/test_resume.py`,
  `backend/tests/adapters/reading/`, `tests/adapters/anonymization/`,
  `tests/use_cases/`, `tests/evaluation/`.
- `docs/adr/0006-anonymization-presidio-spacy.md` (and its pt-BR version).
- `pyproject.toml`/`uv.lock`: `pypdf`, `python-docx`, `lingua-language-detector`,
  `presidio-analyzer`, `spacy` and the spaCy pt and en models. `presidio-anonymizer` was left
  out in task 04.7: its conflict resolution keeps the highest score, not the longer span of
  decision 7, and the replacement is a few lines in the adapter (ADR 0006).

## Tasks

Each task becomes a `stage-04/<slug>` branch and a PR. Execution order from top to bottom.
After 04.1, the reading track (04.3 to 04.6) and the anonymization track (04.7 to 04.12) can move
in parallel.

- [x] **04.1 Ports and types for reading, language and anonymization** · RN-201, RN-203, RN-204, RN-205, RN-804 · Size S · Depends on: stage 1
  - Test first: `test_rn804_anonymized_text_repr_does_not_show_content`;
    `test_rn804_context_repr_does_not_show_name_or_url`;
    `test_rn204_marker_types_are_the_ones_in_the_table` (`MarkerType` NAME, EMAIL, PHONE,
    ADDRESS, DOCUMENT, BIRTH, LINK, whose markers are the table's `[NOME]`, `[EMAIL]`,
    `[TELEFONE]`, `[ENDERECO]`, `[DOCUMENTO]`, `[NASCIMENTO]`, `[LINK_n]`).
  - Implementation: `ResumeReader.read(input: ResumeInput) -> ExtractedText` (text and
    number of pages, `None` when the format has no pages); `LanguageDetector.detect(text)
    -> LanguageDetection` (language code and confidence); `Anonymizer.anonymize(text, context, *,
    language: ContentLanguage) -> AnonymizationResult` (`AnonymizedText`, new
    `AnonymizationContext`, count per marker type; the accepted language picks the engine, by
    decision 6, and messages reuse the resume's language); `AnonymizationFailure`, raised outside
    any `except` block (helper `fail_without_text`; `reject_without_text` for `ResumeRejected`)
    so that no library error that may quote the text travels in `__context__`; the context and
    the reading types refuse pickling and `copy` (RN-803, RN-208). Enum `RejectionReason` in `domain/resume.py`
    (`FORMAT_NOT_ACCEPTED`, `PDF_WITHOUT_TEXT`, `TOO_MANY_PAGES`, `TOO_MANY_CHARACTERS`,
    `LANGUAGE_NOT_ACCEPTED`, `LANGUAGE_UNCERTAIN`).
  - Done when: `uv run pytest`, `uv run mypy src` (strict in ports and domain) and
    `uv run lint-imports` pass.

- [x] **04.2 Privacy architecture guards** · RN-205, RN-208, RN-804 · Size S · Depends on: 04.1
  - Test first: `test_rn208_reading_anonymization_and_use_cases_do_not_write_to_disk` (AST: no
    `open` in write mode, `tempfile`, `write_text`, `write_bytes`, `shutil`, `pickle.dump` in
    `adapters/reading`, `adapters/anonymization`, `adapters/language` and `use_cases`);
    `test_rn804_reading_and_anonymization_do_not_use_logging_or_print`;
    `test_rn205_anonymized_text_is_only_built_in_the_anonymizer` (AST: calls to
    `AnonymizedText(`, alias imports of `AnonymizedText`, `dataclasses.replace`/`copy.replace`
    on it and `object.__setattr__` on it only in `adapters/anonymization`);
    `test_rn803_context_and_result_stay_out_of_llm_and_persistence` (AST: no
    `AnonymizationContext` or `AnonymizationResult` in `adapters/llm` or `adapters/persistence`).
  - Implementation: `tests/architecture/test_privacy.py`. The tests pass empty now and
    protect the following tasks; stage 5 extends the list of folders to `adapters/llm`.
  - Done when: `uv run pytest tests/architecture` passes.

- [x] **04.3 Rejection rules in the domain and parameters** · RN-201, RN-202, RN-203 · Size S · Depends on: 04.1
  - Test first: `test_rn202_exactly_max_pages_accepts`;
    `test_rn202_one_page_above_rejects`; `test_rn202_characters_above_maximum_rejects`;
    `test_rn202_property_rejects_if_and_only_if_a_limit_is_exceeded` (Hypothesis);
    `test_rn203_language_outside_pt_and_en_rejects`; `test_rn203_confidence_below_minimum_rejects`;
    `test_rn203_confidence_equal_to_minimum_accepts`; `test_rn201_text_without_visible_character_rejects`.
  - Implementation: in `domain/resume.py`, `check_extractable_text(text)`,
    `check_size(pages, characters, max_pages, max_characters)` (pages `None` is not
    checked until Q-04-4) and `decide_language(detection, *, min_confidence) -> ContentLanguage |
    RejectionReason`; parameters `MAX_RESUME_PAGES` (6), `MAX_RESUME_CHARACTERS` (30,000) and
    `MIN_LANGUAGE_CONFIDENCE` (0.8) in `Parameters` (`config.py`), following the pattern of task
    01.2, with override by environment variable.
  - Done when: `uv run pytest tests/domain/test_resume.py` and `uv run mypy src` pass.

- [x] **04.4 Reading pasted text and DOCX in memory** · RN-201, RN-202, RN-204, RN-208 · Size M · Depends on: 04.1, 04.3 · Partial block: Q-04-4 (pages of DOCX and text)
  - Test first: `test_rn201_pasted_text_accepted`; `test_rn201_docx_read_in_memory` (DOCX
    built in the test with python-docx from a synthetic case: paragraphs, tables,
    header and footer in document order); `test_rn204_docx_discards_images` (minimal PNG image
    generated in the test); `test_rn201_format_not_accepted_rejects` (bytes that are neither PDF
    nor DOCX); `test_rn208_docx_reader_does_not_touch_the_disk` (monkeypatch of `open` and
    `tempfile` that fails if called during reading).
  - Implementation: `uv add python-docx`; `adapters/reading/text_reader.py`,
    `docx_reader.py` and `__init__.py` with `DefaultResumeReader`, which identifies the format by
    the content's signature (not by the extension) and only receives bytes or text, never a file
    path.
  - Done when: `uv run pytest tests/adapters/reading` passes.

- [x] **04.5 Reading PDF with a text layer** · RN-201, RN-202, RN-208 · Size M · Depends on: 04.4 · (per-page threshold waits for #129)
  - Test first: `test_rn201_pdf_with_text_extracts_the_text`;
    `test_rn201_pdf_without_text_rejects_asking_for_docx_or_text` (blank page generated with
    pypdf in the test); `test_rn202_pdf_reports_number_of_pages`;
    `test_rn201_protected_or_corrupted_pdf_rejects`; `test_rn208_pdf_reader_does_not_touch_the_disk`.
  - Implementation: `uv add pypdf`; `adapters/reading/pdf_reader.py`. PDF with text for the
    tests built by a helper using only the standard library
    (`tests/adapters/reading/synthetic_pdf.py`), from text of the synthetic cases.
    The characters-per-page count of Q-04-5 (b) reuses the visible-character test of
    `check_extractable_text` (`_is_visible` in `domain/resume.py`), so the two checks cannot
    disagree.
  - Done when: `uv run pytest tests/adapters/reading` passes.

- [ ] **04.6 Language detector with lingua** · RN-203 · Size S · Depends on: 04.3 · Partial block: the three tests over the set and the MIN_LANGUAGE_CONFIDENCE calibration wait for 03.3–03.5
  - Test first: `test_rn203_pt_resumes_in_the_set_detected_as_pt`;
    `test_rn203_en_resumes_in_the_set_detected_as_en`;
    `test_rn203_all_cases_pass_the_confidence_threshold` (calibration of
    `MIN_LANGUAGE_CONFIDENCE` on the set, as section 13 asks);
    `test_rn203_other_language_rejected` (synthetic Spanish text written in the test).
  - Implementation: `uv add lingua-language-detector`; `adapters/language/lingua_detector.py`,
    built with a set of languages larger than pt and en (so that "another language" is
    detectable), recorded in the docstring; loaded once per process.
  - Done when: the tests pass and the load time and memory are noted in the PR.

- [x] **04.7 Anonymizer base: Presidio, spaCy pt and en, email and final check** · RN-204, RN-205, RN-901 · Size M · Depends on: 04.1
  - Test first: `test_rn204_email_becomes_marker`;
    `test_rn204_company_institution_role_city_and_dates_stay` (pieces of the synthetic cases);
    `test_rn204_same_input_same_output` (determinism, base of the RN-501 cache);
    `test_rn205_missing_spacy_model_becomes_anonymization_failure`;
    `test_rn205_unexpected_presidio_error_becomes_anonymization_failure`;
    `test_rn205_leftover_email_or_url_in_output_becomes_failure` (final check).
  - Implementation: ADR "Anonymization with Presidio and spaCy" (pt and en models, name and size
    checked in the spaCy documentation, installation through uv with the version locked in
    `uv.lock`); `uv add presidio-analyzer spacy` and the models (`presidio-anonymizer` left out,
    see ADR 0006);
    `adapters/anonymization/presidio_anonymizer.py` with the engine by detected language,
    replacement order and overlap resolution (decision 7) and final check by regular
    expression (decision 8).
  - Also (RN-205, from the 04.2 review): decide here a runtime guard on `AnonymizedText` that
    refuses validation from anything but an existing instance (pydantic can build it from a
    raw dict or JSON; `ports/` may not import pydantic, so the guard must not depend on it).
    The AST guard of 04.2 only flags pydantic models and `TypedDict`s that name it.
  - Also (RN-804, from the 04.2 review): `test_rn804_no_planted_data_in_logs_at_debug`, with
    caplog at DEBUG over the stage 3 cases used in this task: no planted datum appears in any
    log record (Presidio and spaCy log internally, which the AST guard of 04.2 cannot see).
  - Done when: `uv sync --locked` installs the models from scratch (as in CI) and
    `uv run pytest tests/adapters/anonymization` passes.

- [x] **04.8 Phone number and documents** · RN-204 · Size M · Depends on: 04.7
  - Test first: `test_rn204_phone_in_several_formats_becomes_marker`;
    `test_rn204_cpf_with_and_without_punctuation_becomes_document`;
    `test_rn204_rg_cnh_passport_and_professional_registration_become_document`;
    `test_rn204_experience_numbers_stay` (periods, versions, team size);
    `test_rn204_property_generated_phone_and_document_never_survive` (Hypothesis: data from the
    stage 3 generator, with random seeds and positions, inside texts of the cases; comparison
    by digits only).
  - Implementation: custom recognizers for CPF, RG and phone number (stack) and patterns with a
    context word for CNH, passport and professional registration number, in
    `adapters/anonymization/recognizers.py`.
  - Also (RN-804, from the 04.2 review): `test_rn804_no_planted_data_in_logs_at_debug`, with
    caplog at DEBUG over the stage 3 cases used in this task: no planted datum appears in any
    log record (Presidio and spaCy log internally, which the AST guard of 04.2 cannot see).
  - Done when: the tests pass, including the property with Hypothesis's default number of
    examples.

- [x] **04.9 Address, CEP, birth date and age** · RN-204, RN-210 · Size M · Depends on: 04.7
  - Test first: `test_rn204_street_number_and_cep_become_address_and_city_stays`;
    `test_rn204_english_address_becomes_marker`; `test_rn204_birth_date_becomes_marker`;
    `test_rn204_age_becomes_marker`; `test_rn204_years_of_experience_are_not_age`
    (e.g.: "5 anos de experiência" stays); `test_rn204_education_dates_stay`.
  - Implementation: custom CEP recognizer and patterns for street (pt and en), for birth date
    and for age by context word, in `recognizers.py`.
  - Also (RN-804, from the 04.2 review): `test_rn804_no_planted_data_in_logs_at_debug`, with
    caplog at DEBUG over the stage 3 cases used in this task: no planted datum appears in any
    log record (Presidio and spaCy log internally, which the AST guard of 04.2 cannot see).
  - Done when: the tests pass.

- [x] **04.10 Links: `[LINK_n]`, session map and kind by domain** · RN-206, RN-204, RN-803 · Size M · Depends on: 04.7
  - Test first: `test_rn206_each_url_becomes_link_numbered_in_order_of_appearance`;
    `test_rn206_same_url_same_number`; `test_rn206_url_without_scheme_also_becomes_link`
    (`www.` and `domain.tld/path`); `test_rn204_name_inside_link_disappears_with_the_link`;
    `test_rn206_map_stays_only_in_the_session_context` (no field of `AnonymizedText` or of
    the use case result has the URL); `test_rn206_kind_by_domain_per_table`;
    `test_rn206_subdomain_of_listed_domain_inherits_the_kind`;
    `test_rn206_domain_outside_the_table_is_other`; `test_rn206_proof_domains_validates_schema`.
  - Implementation: `adapters/anonymization/links.py`; pure function
    `classify_link(host, table) -> PublicProofKind` in `domain/proofs.py`, with the enum
    `PublicProofKind` (REPOSITORY, PUBLICATION, ACADEMIC_CV, PORTFOLIO, OTHER, section 4)
    imported from `domain/models.py`, where task 05.1 created it; reading of
    `data/proof_domains.yaml` (schema: version and list of `{domain, kind, source, checked_on}`)
    in the adapter, created with an empty list in this task.
  - Also (RN-804, from the 04.2 review): `test_rn804_no_planted_data_in_logs_at_debug`, with
    caplog at DEBUG over the stage 3 cases used in this task: no planted datum appears in any
    log record (Presidio and spaCy log internally, which the AST guard of 04.2 cannot see).
  - Note (from 04.7): the `[LINK_n]` numbering already exists in
    `adapters/anonymization/presidio_anonymizer.py` (`_link_number`, in order of appearance,
    continuing the context's links, same URL same number). This task reuses it, moves it to
    `links.py` and normalizes what counts as the same URL (host case, trailing slash); the final
    check already refuses a `host.tld/path` URL left in the output.
  - Note (from the 04.10 review): a URL without a scheme is `host.tld` followed by a path, a
    query, a fragment or a port, with accents and `_` allowed in the labels, in both pass 1 and
    the final check. A bare domain with nothing after the TLD (`name.example.com.br`) waits for
    rule question #133. The use-case half of `test_rn206_map_stays_only_in_the_session_context`
    (no field of the use case result has the URL) moves to 04.13, where `prepare_resume` exists.
  - Done when: the tests pass.

- [ ] **04.11 Initial content of `data/proof_domains.yaml`** · RN-206 · Size S · Depends on: 04.10
  - Test first: `test_rn206_proof_domains_validates_schema` (already exists) and
    `test_rn206_proof_link_case_classified_outside_other` (the stage 3 `LINK_PROVA_PUBLICA`
    case starts using a host from the table).
  - Implementation: data-only PR. Each domain goes in with its kind, its source (a page of the
    service itself that shows what it hosts) and the date it was checked; no domain from memory.
    Updates the stage 3 generator to use a repository host from the table in the proof links.
  - Done when: the tests pass and the author approves the PR (human review required).

- [x] **04.12 The person's name anywhere in the text** · RN-204, RN-803 · Size M · Depends on: 04.7, 04.10 · Partial block: Q-04-1 (third-party names), Q-04-2 (isolated parts, homonyms, initials and handles)
  - Test first: `test_rn204_name_in_header_becomes_marker`;
    `test_rn204_name_in_uppercase_or_without_accents_becomes_marker`;
    `test_rn204_full_name_repeated_in_body_becomes_marker`;
    `test_rn204_first_name_alone_in_body_becomes_marker`;
    `test_rn204_resume_without_name_does_not_fail`;
    `test_rn204_name_parts_stay_only_in_the_session_context`;
    `test_rn204_property_generated_name_never_survives` (Hypothesis, full name and first
    name). Blocked: `test_rn204_surname_homonymous_with_city` (Q-04-2) and
    `test_rn204_third_party_name` (Q-04-1).
  - Implementation: `adapters/anonymization/name.py`: identifies the person's name at the start of
    the resume (spaCy PERSON entity before the first section, confirmed by the email when there
    is one), generates variants (uppercase, without accents, English possessive) and replaces the
    occurrences in the whole text; keeps the name parts only in the `AnonymizationContext`.
  - Also (RN-804, from the 04.2 review): `test_rn804_no_planted_data_in_logs_at_debug`, with
    caplog at DEBUG over the stage 3 cases used in this task: no planted datum appears in any
    log record (Presidio and spaCy log internally, which the AST guard of 04.2 cannot see).
  - Done when: the unblocked tests pass and the blocked ones are marked `skip` with the
    question ID.
  - Note: Q-04-1 and Q-04-2 were answered in #5 before the task, so the two blocked tests were
    written per the answers instead of skipped; a third party's name inside an institution's name
    is a known limit (`xfail` strict, ADR 0006).

- [ ] **04.13 Use case `prepare_resume`, with no path to the original text** · RN-201, RN-202, RN-203, RN-205, RN-208 · Size M · Depends on: 04.3 to 04.10 (waits for #117 for empty DOCX or pasted text)
  - Test first (fake ports): `test_rn201_rejection_stops_before_anonymizing`;
    `test_rn203_language_detected_in_the_extracted_text`;
    `test_rn205_anonymizer_failure_becomes_error_without_text` (the result only has the error
    code); `test_rn205_any_anonymizer_exception_becomes_failure` (Hypothesis over exception
    types); `test_rn208_result_does_not_keep_the_original_text`;
    `test_rn204_prepared_resume_only_has_anonymized_text`;
    `test_rn206_prepared_resume_has_no_url_outside_the_session_memory` (from 04.10: no field of
    the result but the `SessionMemory` context has a URL of the resume).
  - Implementation: `use_cases/analyze_resume.py` with `prepare_resume(input,
    ports) -> PreparedResume | Rejection | AnonymizationError` (read → extractable text → size →
    language → anonymize); `use_cases/session_memory.py` with `SessionMemory` (anonymized text
    of the resume with its `source_id`, anonymization context), only in memory.
  - Also (RN-803, from the 04.2 review): add `SessionMemory` to `CONTEXT_TYPES` in
    `tests/architecture/test_privacy.py`, and ban `dataclasses.asdict`/`astuple` in
    `adapters/persistence` there.
  - Done when: `uv run pytest tests/use_cases` and `uv run lint-imports` pass.
  - Note (partial, waits for #117): everything above is implemented and passes; the limits are
    keyword arguments named like the section 13 parameters, and `SessionMemory` also keeps the
    accepted language (`resume_language`), which the messages reuse (04.14). Order: read → size
    → extractable text → language → anonymize. RN-201 and RN-202 fix no order; the PDF reader
    already decides a completely read PDF, so the use case's visible-text re-check only matters
    for a PDF the reader cut short at its ceilings, which the size check refuses first. The
    visible-text check runs only on PDF text (the only format with pages, Q-04-4 (a)), as 04.3
    defines; an empty DOCX or blank pasted text gets no new reason and goes on to the language
    check (with lingua it ends as `LANGUAGE_UNCERTAIN`, which is not a decision).
    `test_rn201_empty_docx_or_pasted_text_rejects` is marked `skip` with #117, so the task stays
    open until the answer.

- [x] **04.14 Messages through the same anonymizer** · RN-207, RN-205, RN-206, RN-302 · Size S · Depends on: 04.12, 04.13
  - Test first: `test_rn207_message_with_name_learned_from_resume_becomes_marker`;
    `test_rn207_message_with_email_and_phone_becomes_marker`;
    `test_rn207_link_in_message_continues_the_session_numbering`;
    `test_rn207_failure_in_message_does_not_return_text`.
  - Implementation: `anonymize_message(text, memory) -> AnonymizedMessage | AnonymizationError`
    in `use_cases/session_memory.py`; each message gets a `source_id` (evidence source with
    origin CONVERSATION, RN-302).
  - Note (from the 04.12 privacy review): messages always pass the resume's context; a message
    result's `name_parts` are never adopted into `SessionMemory` (the anonymizer learns a name
    only when the context has none, so a name at the start of a message must not replace the
    person's).
  - Done when: the tests pass.
  - As built: `anonymize_message(text, memory, anonymizer) -> PreparedMessage |
    AnonymizationFailed` (the 04.13 name; `AnonymizationFailed` moved to `session_memory.py`
    and `analyze_resume.py` re-exports it). The memory is immutable, so `PreparedMessage` holds
    the `AnonymizedMessage` (anonymized text and `source_id` only), the new `SessionMemory`
    (resume's name parts, links continued, `message_count` + 1) and the marker counts. The
    engine uses the memory's `resume_language` (decision 6).
  - `source_id`: `message_<n>`, from the memory's `message_count` (no clock, no randomness); the
    resume's `source_id` cannot take that form. The origin CONVERSATION is implied by the
    `message_` prefix and is not stored in `AnonymizedMessage`; stages 5 and 6 build the
    `TextSource(origin=CONVERSATION)` (note in 06.2). The ids are unique per session only (note
    in 08.11).
  - Stale memory: every memory derived from the same resume shares a private lineage; a memory
    that already produced a newer one raises `StaleSessionMemory` (no text) before the
    anonymizer runs, since reusing it would repeat a `source_id` and give one `[LINK_n]` two
    URLs. Callers must keep only the returned memory; concurrent calls in one session must be
    serialized (stage 8, note in 08.14). A failed message leaves the memory current.
  - Result guards (RN-205, RN-206): `AnonymizationFailed` when the result is not an
    `AnonymizationResult` with an `AnonymizedText` and an `AnonymizationContext`, when its links
    do not start with the session's, when a new link is not a URL-shaped literal piece of the
    message, or when the new links are not exactly the new `[LINK_n]` numbers in the output.
  - `test_privacy.py` bans `AnonymizedText`, `AnonymizedMessage` and `PreparedMessage` in
    `adapters/persistence` (RN-803: messages are never stored; an evidence excerpt is stored
    as the plain `str` of `Evidence.excerpt`).
  - Open questions, behaviour unchanged until answered: #140 (message language: the resume's or
    the message's; today the resume's, decision 6) and #141 (resume without a name: adopt a
    name given in a message? today never, per the 04.12 note).

- [ ] **04.15 Metric of personal data that reaches the LLM** · RN-904, RN-901, RN-804 · Size M · Depends on: 03.2, 04.13, 04.14 · Partial block: Q-04-1, Q-04-2 (counting third-party names and isolated parts of the name)
  - Test first: `test_rn904_cpf_without_punctuation_counts_as_leak`;
    `test_rn904_phone_with_other_separators_counts`;
    `test_rn904_name_in_uppercase_without_accents_counts`; `test_rn904_planted_url_counts`;
    `test_rn904_marker_does_not_count`;
    `test_rn904_result_only_has_ids_types_and_counts` (no planted value in the result).
  - Implementation: `evaluation/metrics/personal_data.py` with `count_leaks(sent_texts,
    planted) -> PersonalDataResult` (per case and per marker type), independent of where the
    texts come from: in this stage, every `AnonymizedText` handed to the LLM port; from stage 5
    on, the full text of each call, through the recorder.
  - Note (from the 04.7 privacy review, ADR 0006): spaCy's `StringStore` keeps every token it
    has seen, names included, for the life of the engine. Follow-up: rebuild the anonymizer
    engine every N texts or after some time, with N or the time to be chosen with the 04.16
    measurements (load time against memory).
  - Done when: the tests pass.

- [ ] **04.16 Minimal `evaluation.run`: privacy metric and exit code** · RN-904, RN-905, RN-908 · Size M · Depends on: 04.15
  - Test first: `test_rn905_run_exits_with_1_when_zero_target_goes_above_zero` (fake
    anonymizer that lets a CPF through); `test_rn905_run_exits_with_0_when_zero_targets_are_met`;
    `test_rn905_run_exits_with_2_when_the_set_is_invalid`;
    `test_rn904_report_records_personal_data_by_type`;
    `test_rn908_report_records_set_version`;
    `test_rn904_report_without_resume_or_conversation_text`.
  - Implementation: `evaluation/run.py` (`python -m evaluation.run`): loads the cases, runs
    `prepare_resume` with the real adapters (text, lingua, Presidio) and
    `anonymize_message` on every answer of the script, measures the metric and writes
    `evaluation/reports/YYYY-MM-DD.md` through `evaluation/report.py` (set version, versions
    of the anonymizer's components, table of zero targets, only IDs, types and numbers). It does
    not need an LLM key in this stage.
  - Note: counting sensitive data of the header (marital status, children, nationality...) in
    the metric waits for the rule change of Q-04-6 (b) in #116 and the task 04.17.
  - Done when: `cd backend && uv run python -m evaluation.run` exits with 0 and the report shows
    "personal data that reached the LLM: 0" on the 10 cases; the "Evaluation (zero targets)" job
    of the `evaluation.yml` workflow runs green on the PR.

- [ ] **04.17 RN-204 sensitive-data marker (Q-04-6 (b))** · RN-204, RN-209, RN-904 · Size M · Depends on: 04.7, 04.15 (blocked by #116)
  - Scope: once #116 updates RN-204 (both language versions) with the new marker, add its
    `MarkerType` member, its recognizer and its counting in the metric. Tests and names come
    from the updated rule; nothing is written before it.

- [ ] **04.18 A person's name inside an organization's name** · RN-204, RN-904 · Size M · Depends on: 04.12, 04.15, 04.16
  - Scope (from the 04.12 privacy review): Q-04-1, option (b) (#5) replaces every recognized
    person's name, including inside an institution's name ("Escola Estadual" followed by a
    name), but `pt_core_news_sm` tags the whole institution as a place, so 04.12 leaves it
    (`test_rn204_third_party_name_inside_institution`, `xfail` strict). Find person names inside
    organization and place entities, measured with the metric of 04.15 and 04.16 (names left
    against companies, cities and institutions lost).
  - Done when: the 04.12 `xfail` passes and the "stay" tests still pass.

## Technical decisions

1. **Format by content.** PDF and DOCX are identified by the signature of the bytes, not by the
   extension; the reader receives bytes or text, never a file path.
2. **pypdf** (the stack allows pypdf or pdfplumber; only one stays). A password-protected or
   corrupted PDF is rejected with the same reason as a PDF without text (the message already asks
   for DOCX or text).
3. **DOCX:** body, tables, headers and footers, in document order. Text boxes may be left out
   (see risks).
4. **Fixtures generated in the test.** DOCX with python-docx; PDF with text through a helper using
   only the standard library; PDF without text with a blank page from pypdf. None of this is
   versioned, although `.gitignore` allows it.
5. **Language on the extracted text**, before anonymization (it is code, without an LLM), with a
   set of languages larger than pt and en in the detector.
6. **Anonymizer:** Presidio with spaCy pt and en, engine chosen by the detected language;
   custom recognizers for CPF, RG, phone number and CEP (stack) and patterns with a context word
   for CNH, passport, professional registration, street, birth date and age. spaCy models and
   installation in an ADR.
7. **Order and overlap:** URL and email are replaced whole first (a name inside them disappears
   with them); then documents, phone numbers, address, birth date and name. On overlap, the
   longer span wins.
8. **Final check:** regular expressions for email, URL, CPF and phone number run on the output; if
   anything matches, `AnonymizationFailure` and nothing goes on (RN-205).
9. **Determinism:** the same input and the same context give the same output (the RN-501 cache
   depends on it).
10. **`[LINK_n]`:** numbering per session, in order of appearance, continuing in the messages;
    same URL, same number. Kind: host equal to or a subdomain of a domain in the table; outside
    it, OTHER. The classification is a pure function in the domain; reading the YAML stays in the
    anonymization adapter, with no new port. When listed domains overlap, the longest (most
    specific) one decides; OTHER is not listable, because it means "outside the table".
11. **Session memory** (`SessionMemory`, `AnonymizationContext`) only in memory, with a `repr` that
    hides the content. How it crosses requests without being "stored" (RN-803) is a decision of
    stage 8.
12. **Metric:** each planted datum is searched for with normalization (lowercase, without
    accents); numbers are compared by their digits, with any separators between them.
13. **Report and exit of `run`:** `evaluation/reports/YYYY-MM-DD.md` (a run on the same day
    overwrites it); code 0 (zero targets met), 1 (some zero target above 0), 2 (execution
    error, invalid set or incomplete evaluation).
14. **ZIP expansion ceilings for DOCX** (technical; the author may revise). Before python-docx
    parses a DOCX, the reader sums the declared uncompressed size of the ZIP's members and counts
    them; above 50 MiB in total or above 10,000 members, the file is refused with
    FORMAT_NOT_ACCEPTED, without the library's error attached. Like the byte ceiling of the
    upload in task 09.2, these are technical safety constants (module-level in
    `adapters/reading/docx_reader.py`), not RN parameters: they are not in section 13 nor in
    `config.py`.
    The PDF reader has ceilings of the same kind (technical; the author may revise; module-level
    in `adapters/reading/pdf_reader.py`, not RN parameters): text is extracted from at most 100
    pages (`MAX_PAGES_EXTRACTED`) and up to 1,000,000 characters (`MAX_EXTRACTED_CHARACTERS`,
    counted while pypdf extracts, inside a page); pypdf decodes at most 10,000,000 bytes per
    stream filter (`MAX_DECODED_STREAM_BYTES`, for its `*_maximum_output_length` fields, instead
    of 75 MB) and draws at most 500 form XObjects per page (`MAX_FORM_INVOCATIONS_PER_PAGE`, for
    `xform_maximum_invocations_per_extraction`, instead of 5,000). All of them stay above
    `MAX_RESUME_PAGES` and `MAX_RESUME_CHARACTERS`, so a PDF read only in part is refused by the
    size check (RN-202).

## Risks

- **Name not recognized** by spaCy leaks to the LLM. Mitigation: the name is learned from the
  header and searched for in the whole text; property with generated names; metric with a gate in
  CI.
- **Name inside an organization's name** (Q-04-1 (b)) is not recognized by the small spaCy
  models, which tag the whole institution as a place, so a third party's name in "Escola Estadual
  ..." reaches the LLM. Mitigation: task 04.18, measured by the metric of 04.15 and 04.16.
- **Header name learned too broadly**: without an email that confirms it and without a person
  entity, every name-shaped header line is learned (04.12 privacy review), so a title-case city
  line without a comma ("Belo Horizonte") can become part of the name. Mitigation: the "stay"
  tests and the metric; the email confirmation and the job-title list keep it rare.
- **False positive** (company, city or role becomes a marker) removes context from the
  competencies. Mitigation: "stay" tests with texts from the cases; questions Q-04-1 and Q-04-2
  decide the limit.
- **Dotted name with a slash becomes a link** ("Node.js/React", "ASP.NET/C#"): it has the shape
  `host.tld/path`, so pass 1 replaces it with `[LINK_n]` rather than let the final check fail the
  whole text (test `test_rn206_known_false_positive_dotted_name_with_slash_becomes_link`). The
  technology disappears from what the LLM sees, and in 05.8 the person would be asked to confirm
  it as a proof. Filtering link candidates (for example by a known TLD) would be a new rule, so it
  waits for the author.
- **spaCy models in CI** do not come from PyPI. Mitigation: installation locked in `uv.lock` and
  described in the ADR; 04.7 only closes if `uv sync --locked` works from scratch.
- **Load time and memory** of Presidio, spaCy and lingua. Mitigation: load once per process;
  numbers noted in the PRs.
- **PDF helper without accents** may not cover every character. Mitigation: accents tested in
  DOCX and text; the PDF tests extraction and pages.
- **DOCX text boxes, footnotes and endnotes** may be lost (content, not privacy). Mitigation:
  recorded as a limitation; future test case if it shows up. Comments are left out on purpose:
  they are reviewers' notes, not the resume, and may name third parties.
- **The evaluation workflow starts running from 04.16 on** (`evaluation.yml` runs when
  `evaluation/run.py` exists), before stage 6, including on PRs that only touch `domain/`.
  Mitigation: in this stage `run` does not need an LLM key and only measures personal data; the
  behavior without a key from stage 5 on depends on Q-05-6.

## Open questions about the rules

> Author's answers in issue #5 (one `duvida-rn` issue per stage, with these questions as a
> checklist).

- **Q-04-1** (answered in #5: option (b)) (RN-204, RN-904): only the person's name or every person's name? The table says "The person's
  name", but resumes carry third-party names (references with contact details, managers,
  advisor) and institutions with a person's name (e.g.: "Escola Estadual Fulano de Tal"), which by
  RN-204 stay. Options: (a) replace only the name of the person who owns the resume; third parties
  and institutions stay, and the LLM receives third-party names; (b) replace every recognized
  person's name, including inside an institution's name (loses context and contradicts "educational
  institutions stay"); (c) replace a person's name outside an organization or institution name
  (depends on organization recognition, which is fragile). And: does a third-party name count in
  the metric "personal data that reached the LLM"? Blocked tasks: 04.12 (third parties only) and
  04.15 (only the counting of third parties).
- **Q-04-2** (answered in #5: option (c)) (RN-204): how far does "anywhere in the text" go? Concrete cases: a surname that is
  also a city or company (surname "Santos" and the city of Santos, which by RN-204 stays);
  a first name that is a city ("Vitória"); parts that are common words ("Rosa", "Paz");
  initials ("F. de Tal"); a handle without a link ("@fulanodetal"); a joined-up name. Options:
  (a) replace every occurrence of each part of the name, accepting the loss of the homonymous city
  or company; (b) replace the full name, the first name and sequences of parts; an isolated part
  only when entity recognition marks a person; (c) option (b) plus handles and joined-up forms
  derived from the name. And does the metric count an isolated part of the name as a leak? Blocked
  tasks: 04.12 (isolated parts, homonyms, initials and handles) and 04.15 (counting of isolated
  parts).
- **Q-04-3** (answered in #5: options (a) and (c)) (RN-207, RN-803): how to recognize the person's name in messages when the resume
  is no longer in the session (interview resumed later, check-in)? The anonymizer learns the name
  from the resume, and the marker map cannot be stored. Options: (a) outside the resume session,
  only entity recognition (a first name alone may slip through); (b) store in the account a
  non-reversible form of the name parts (e.g.: salted hash) to recognize them, which requires
  changing RN-803; (c) a notice for the person not to write their own name, plus the metric.
  Blocked tasks: none in stages 4 to 6 (everything happens in one session); affects stages 8
  and 12.
- **Q-04-4** (answered in #5: option (a)) (RN-202): how to count pages of DOCX and of pasted text? DOCX has no reliable
  pagination without rendering, and pasted text has no pages. Options: (a) page limit only for
  PDF; DOCX and text only by the character limit; (b) estimate pages from the characters; (c) use
  the number of pages recorded in the DOCX metadata (may be missing or out of date). Blocked
  tasks: 04.4 (only the page check of DOCX and text).
- **Q-04-5** (answered in #5: option (b)) (RN-201): what is a "PDF without extractable text"? Options: (a) no visible
  character in the document; (b) fewer than N characters per page (new parameter in section 13);
  (c) any page without text already rejects (partial scanning). Blocked tasks: 04.5 (only the
  threshold; a PDF without any character is rejected under any reading).
- **Q-04-6** (answered in #5: option (b)) (RN-204, RN-209): marital status, children, nationality, gender, disability and
  religion often appear in the header of resumes (e.g.: "brasileira, casada, 2
  filhos"), are not in the RN-204 table and would reach the LLM. RN-209 forbids asking about or
  inferring this data, but does not say whether the text should reach the LLM. Options: (a) the
  table is closed: they stay in the text, and the protection is only through schemas without such
  fields and through the prompt; (b) a new marker for this data (a change in RN-204); (c) discard
  the personal data block of the header. Does this data count in the metric? Blocked tasks: none
  (the plan follows the current table); options (b) and (c) become a new task.
