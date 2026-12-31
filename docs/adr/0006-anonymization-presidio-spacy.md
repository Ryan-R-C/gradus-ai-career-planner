# ADR 0006 — Anonymization with Presidio and spaCy

[Português](0006-anonymization-presidio-spacy.pt-BR.md)

- Status: proposed. It takes effect when this ADR is merged.
- Date: 2026-12-31
- Task: 04.7 (`docs/plan/stage-04-reading-and-anonymization.md`)

## Context

RN-204 says no resume text reaches the LLM without going through an anonymizer that runs in the
code, with patterns and entity recognition and without an LLM. RN-205 says that if it fails,
nothing is sent. ADR 0001 picked Presidio with spaCy (pt and en) and custom recognizers. Stage 4,
decisions 6 to 9, add: one engine for each detected language, URL and email replaced first, the
longer span wins on overlap, a final check of the output by regular expression, and the same
input always gives the same output. This ADR records how task 04.7 installs and uses them. The
risk section of the stage says the spaCy models do not come from PyPI, so their installation has
to be locked like any other dependency.

## Decision

### Packages

- `presidio-analyzer` 2.2.366 and `spacy` 3.8.21, from PyPI, locked in `backend/uv.lock`.
- `presidio-anonymizer` was approved and is **not** installed: the replacement is about fifteen
  lines in the adapter, and its conflict resolution keeps the span with the highest score, while
  decision 7 keeps the longer one. Without it, `cryptography`, `cffi` and `pycparser` stay out
  of the lock.
- Transitive dependencies of note: `numpy`, `thinc`, `blis`, `srsly`, `weasel` (with `httpx2`,
  `typer`, `smart-open` and `cloudpathlib`), `requests`, `jinja2`, `setuptools`; from Presidio,
  `phonenumbers`, `regex` and `tldextract`. None of them is used directly.

### Models

| Language | Model | Version | Download size | Pipeline | Person label |
| --- | --- | --- | --- | --- | --- |
| pt | `pt_core_news_sm` | 3.8.0 | 12 MB (wheel of 12,985,007 bytes) | tok2vec, morphologizer, parser, lemmatizer, attribute_ruler, ner; no word vectors | `PER` (labels LOC, MISC, ORG, PER) |
| en | `en_core_web_sm` | 3.8.0 | 12 MB (wheel of 12,806,118 bytes) | tok2vec, tagger, parser, attribute_ruler, lemmatizer, ner; no word vectors | `PERSON` (18 OntoNotes labels) |

- **Where the numbers come from.** The pages <https://spacy.io/models/pt> and
  <https://spacy.io/models/en> list the `sm`, `md` and `lg` pipelines for both languages (and
  `trf` for English) but did not load their details on 2026-12-31 ("Unable to load model details
  from GitHub"). They point to the releases of `explosion/spacy-models`, so the version, size,
  labels, pipeline, scores and license above come from the files the page reads:
  `compatibility.json` (spaCy 3.8 → models 3.8.0) and `meta/<model>-3.8.0.json` in that
  repository. pt: CC BY-SA 4.0, trained on UD Portuguese Bosque v2.8 and WikiNER, entity F 0.881.
  en: MIT, trained on OntoNotes 5, entity F 0.843 (PERSON 0.880).
- **Why `sm`.** The plan asks for the small models unless something says otherwise, and the
  measurement in this task did not show `md` to be better. `md` has 40 MB (pt) and 31 MB (en),
  word vectors, and in a local run took about 250 MiB more memory per language than `sm`. On
  100 synthetic resumes per language (the layout of the tests; generator of task 03.1): with
  `sm`, a part of the name was left in 2 pt resumes and in 15 en resumes, and no company, city,
  role or date was lost; with `md`, 0 pt and 9 en, but one of the pieces that must stay was lost
  in all 100 pt resumes. `lg` (541 MB for pt) was not considered. The name learned from the
  resume (task 04.12) and the metric with a gate (tasks 04.15 and 04.16) are the mitigations
  stage 4 already plans; the choice can be revisited with the metric, in a new ADR.
- **Installation.** Each model is a dependency of `backend/pyproject.toml` pinned at `==3.8.0`
  with a `[tool.uv.sources]` URL to its wheel in the GitHub releases of `explosion/spacy-models`
  (`.../releases/download/<model>-3.8.0/<model>-3.8.0-py3-none-any.whl`). `uv.lock` records the
  URL and the sha256, so `uv sync --locked` installs the same bytes, from scratch, on any machine
  and in CI. The models declare `spacy>=3.8.0,<3.9.0`, which keeps spaCy on 3.8. Updating a
  model is a change of URL and pin, then `uv lock`.
- **Never at runtime.** Presidio's spaCy engine downloads a model that is missing. The adapter
  replaces that loader with one that only calls `spacy.load` on an installed package; a missing
  model is an `AnonymizationFailure` (RN-205), with no network or disk access.

### Use (`backend/src/gradus/adapters/anonymization/presidio_anonymizer.py`)

- **Engine by language.** One Presidio `AnalyzerEngine` for each spaCy model, built on the first
  text of that language, once per process, behind a lock; a failed load is not cached. Measured
  on the development container: importing Presidio and spaCy takes about 1 s and 100 MiB; building
  the pt engine takes about 0.26 s and 63 MiB more, and the en engine about 0.30 s and 37 MiB more
  (about 213 MiB of resident memory with both, lingua not included); then about 30 ms per resume
  of 450 characters.
- **Two passes.** First URL and email, by regular expression, whole (decision 7): a URL with a
  scheme or starting with `www.` becomes `[LINK_n]` with the session's numbering (the URL the
  context already has keeps its number), an email becomes `[EMAIL]`; on overlap the longer span
  wins. Then the person entities of spaCy, through Presidio, on the text of the first pass, line
  by line: on the whole text the model joins a line with the next one ("name, line break, city")
  into one person, which turned the city into `[NOME]` in 62 of 100 synthetic pt resumes. Each
  entity is cut at the markers of the first pass and becomes `[NOME]`; every other label
  (organization, place, date, and so on) is ignored, because RN-204 keeps them.
- **Final check** (decision 8): independent regular expressions for email, URL (scheme or
  `www.`), CPF and phone number (at least nine digits, so that a period such as "2019-2022" does
  not match) run on the output; any match is an `AnonymizationFailure`. Until task 04.8 replaces
  phone numbers and documents, a text with one of them fails, on the safe side.
- **No logs, no disk.** Presidio's context enhancer, which logs the words around an entity at
  DEBUG, is replaced by one that changes nothing; Presidio's email recognizer, which uses
  `tldextract` (which may fetch a suffix list from the network and cache it on disk), is not
  used; the decision tracer stays off. Tests with caplog at DEBUG and with a guard on `open`
  check it.
- **Determinism** (decision 9): spaCy on the CPU gives the same entities for the same text and
  the replacements follow a fixed order.

### Left to later tasks

URLs without a scheme, the link kind and `data/proof_domains.yaml` (04.10); phone numbers and
documents (04.8); address and birth date (04.9); the name learned from the resume and its parts in
the context (04.12). They plug into the registry of recognizers and into the first pass.

## Consequences

- The backend's environment grows by about 220 MiB installed (numpy, blis, spaCy, thinc,
  setuptools and the two models are most of it) and the process by about 200 MiB once both
  engines are loaded.
- CI and any machine need access to `github.com` (the release assets) on the first `uv sync`; the
  hash in `uv.lock` guarantees the bytes.
- Known limit, question for the author: `pt_core_news_sm` tags some title-cased job titles on
  their own line as a person ("Desenvolvedora Pleno" in the tests, marked `xfail` strict), so the
  title becomes `[NOME]`, against RN-204 ("job titles stay"). Option (b) of Q-04-1 (replace every
  recognized person's name) already accepts losing some context; whether this loss is accepted
  too, or needs a filter, is for the author to decide.
- Known limit: `en_core_web_sm` misses some names alone on a line (15 of 100 synthetic en
  resumes kept a part of the name). Task 04.12 learns the name from the header and replaces it
  everywhere, and the metric of tasks 04.15 and 04.16 counts what is left.
