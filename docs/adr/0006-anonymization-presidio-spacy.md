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
- **Two passes.** First URL and email, by regular expression, whole (decision 7): a URL (with a
  scheme, starting with `www.`, or shaped like `host.tld` followed by `/`, a port, `?` or `#`; see
  `links.py`) becomes `[LINK_n]` with the session's numbering (the URL the
  context already has keeps its number), an email becomes `[EMAIL]`; on overlap the longer span
  wins. Then the person entities of spaCy, through Presidio, on the text of the first pass, line
  by line: on the whole text the model joins a line with the next one ("name, line break, city")
  into one person, which turned the city into `[NOME]` in 62 of 100 synthetic pt resumes. Each
  entity is cut at the markers of the first pass and becomes `[NOME]`; every other label
  (organization, place, date, and so on) is ignored, because RN-204 keeps them.
- **Final check** (decision 8): on the output, independently of the passes, and broader than
  them: any `@` or fullwidth `＠` between two non-space characters (so `name@localhost` and
  `name@[192.168.0.1]` fail too); a URL with a scheme, starting with `www.` or written as
  `host.tld/path` (`github.com/name`, which pass 1 replaces from task 04.10); and any run of digits
  with spaces, dots, parentheses, plus signs or hyphens between them, on one line, with nine
  digits or more (a CPF has 11, a phone number with country and area code 9 to 13; a longer run
  may hide one). Periods, dates and versions ("2019-2022", "01/2020 a 03/2023", "Python 3.12.1")
  have fewer digits in a run, and words with dots ("Node.js", "ASP.NET") do not match. Any match
  is an `AnonymizationFailure`. From task 04.8 on, phone numbers and documents are replaced
  before the check (below), so the check only fails on one the recognizers missed. Not caught
  here: an 8-digit local number without area code ("9876-5432", replaced by task 04.8 only after
  a phone word) and an email spelled out ("name (at) domain").
  False positives on the safe side: a technology name followed by a slash ("Node.js/React"), a
  handle in parentheses ("(@name)") and long identifiers such as an ORCID.
- **Documents and phone numbers** (task 04.8; `recognizers.py`). Between the URL and email pass
  and the name pass (decision 7), Gradus's own recognizers, kept in the engine's registry next
  to spaCy's and called directly (they need no spaCy pass): CPF, RG and phone by layout, and
  CNH, passport and professional registration only after a word that names them. A word before
  a CPF, RG or phone only raises the score, which decides between two recognizers on the same
  span; the CPF check digits only raise the score of 11 bare digits (a mistyped CPF is still
  personal data). The professional registration has no list of councils (RN-204 names none):
  it is recognized after a registration word (a bare "registro" or "registration" included) or
  after an "ACRONYM-UF", "ACRONYM/UF", "ACRONYM UF" or "ACRONYM NN/" token, and only the number
  becomes `[DOCUMENTO]`; a lone year or a year range after them is not a registration. A context
  word may be on the line before its number, with only whitespace between them; "mobile" and
  "cell" count only with a colon or a number sign after them, because they are also technology
  words. Periods (two years with any separator), an area code followed by a year range and
  8-digit numbers without a phone word are left alone, so experience numbers stay.
- **Address, birth date and age** (task 04.9; `AddressRecognizer` and `BirthRecognizer` in
  `recognizers.py`, in the same pass and under the same overlap rule as documents and phones).
  Street, number and postal code become `[ENDERECO]`: a street needs its type before the name
  ("Rua", "Av.", "Travessa", "Alameda", "Rodovia", "Estrada", "Praça"... capitalized or
  uppercase, since "rua" is an ordinary word; "R", "Al", "Tv", "Trav" without the dot only
  before a capitalized name) or an English suffix after it ("Street", "Ave", "Road", "Lane",
  "Drive", "Way"...), and a number ("123", "12A", "1.234") or "s/n" followed by a separator or
  the end of the line (so "Av. Brasil, 500 leitos" stays). The name may go on to the next line
  after a connector ("Rua das\nFlores") and the number may be on the next line; "123, Rua das
  Flores" counts at the start of a line or item. After an address label ("Endereço",
  "Residência", "Endereço residencial", "Address", "Home address"), up to the next non-blank
  line, the type may be in any case and without its dot and a dash may separate the number. A
  number shaped like a lone year needs another address signal (label, complement, "nº", state or
  CEP on the line), so "Projeto Rua Segura, 2019" and "Saks Fifth Avenue, 2019" stay. The
  complement after the number ("apto 12", "bloco B", "casa 2", "12º andar", "Apt 4B", "Suite
  210") goes with it. **The neighbourhood stays**, like the city and the state: RN-204 lists only
  street, number and postal code, and replacing more would be a rule of our own. A postal code is
  recognized by its 5-3 layout ("01310-100", "01.310-100"), in any layout after "CEP", "código
  postal", "postal code" or "ZIP", as eight bare digits on a line with a street or a state
  ("Campinas/SP - 01310100", "São Paulo, SP, 01310100"), as a US ZIP after ", XX" (it wins over a
  phone of the same shape by its score) and as "PO Box" or "Caixa Postal" with its number.
  Date of birth and age become `[NASCIMENTO]` only by context: a full date (numeric, with or
  without spaces around the separators, ISO, "12-mar-1990", "12 de março de 1990", "March 12,
  1990") after a birth word ("nascimento", "nascido/a em", "DN", "born", "date of birth", "birth
  year", "DOB"...) on the same line within 40 non-blank characters and with no digit in between,
  or on the previous non-blank line; the first full date of a personal-information block ("Dados
  pessoais", "Informações pessoais", "Personal information", "Personal details") until the next
  section title; a month and year, eight digits ("DN 12031990") or a lone year right after the
  word or after a place ("Born: Campinas, Brazil, 1990"). The age: with its own words ("32 anos
  de idade", "32 years old"); after an age label, but not in a range ("Faixa de idade: 25 a 35
  anos" stays); said of oneself at the end of a sentence or item ("tenho 32 anos."); in
  parentheses after the birth date; as a whole item of a line ("Campinas, 32 anos") from 14 on
  (technical choice: below it the item is a duration, "Rua do Hospital, 2 anos"); and as a bare
  number in a list with a nationality or marital status word ("32, Brazilian, married"). Those
  words are only context and stay (their removal is #116). The labels stay. "5 anos de
  experiência", "há 3 anos", "5 years of experience" and the dates of experience and education
  stay (RN-210: the age is removed, never used). The final check is unchanged (decision 8
  covers email, URL, CPF and phone only), so for address, CEP, birth date and age the
  recognizers are the only layer.
- **Limits of address and birth** (what the recognizers still let through). (1) A street in
  lowercase without an address label ("rua das flores, 12", "123 maple street"), a street with
  a complement but no number ("Rua A, casa 3"), a number written in words ("One Maple Street")
  and a street without type or suffix ("123 Main"). (2) A street whose number is a lone year
  with no other address signal on its line ("Rua das Acácias, 2015"). (3) Eight bare digits with
  no street, state or CEP word on their line. (4) A full date with no birth word outside a
  personal-information block ("12/03/1990" alone in the header). (5) An age written in words
  ("Idade: trinta e dois anos") and an item "N anos" below 14 without a nationality or marital
  status word. On the safe side, a street type or suffix with a name and a number followed by a
  separator is still taken as an address when it is not, and a whole item "N anos" from 14 on
  (a duration of 15 years) is taken as an age.
- **Unicode.** The recognizers and the final check run on a folded copy of the text, one
  character for one character so the offsets hold: Unicode dashes (U+2010 to U+2015, U+2212)
  become "-", Unicode spaces (U+00A0, U+2009, U+202F and the other typographic spaces) become
  " ", fullwidth forms their ASCII character and any other decimal digit its ASCII digit.
- **Limits of documents and phones.** (1) A council acronym followed directly by the number,
  with no state or region ("XXX 123456", "XXX 123.456"), is not recognized: it is rule question
  #134; a test waits for it, skipped. The final check only refuses it from nine digits on.
  (2) Phone numbers without a country code outside the Brazilian layouts, such as US numbers,
  are not recognized: a 10-digit one ("(555) 010-1234") is refused by the final check, a
  7-digit one ("555-0101") goes through. The scope is Brazilian numbers and numbers written with
  "+" and a country code. (3) `pt_core_news_sm` tags a council acronym alone on its line
  ("COREN-SP") as a person, like the job titles of issue #131 (test marked `xfail` strict).
  (4) Commas, slashes and underscores are not separators of a run of digits in the final check,
  so amounts ("R$ 1.200.000,00"), law numbers ("13.709/2018") and standards pass; a separate
  CPF-shaped pattern ("123,456,789-09", "123/456/789-09", "123_456_789_09") still fails. On the
  safe side, an IP address (dots) still fails.
- **No logs, no disk.** Presidio's context enhancer, which logs the words around an entity at
  DEBUG, is replaced by one that changes nothing; Presidio's email recognizer, which uses
  `tldextract` (which may fetch a suffix list from the network and cache it on disk), is not
  used; the decision tracer stays off. Tests with caplog at DEBUG and with a guard on `open`
  check it.
- **Determinism** (decision 9): spaCy on the CPU gives the same entities for the same text and
  the replacements follow a fixed order.

### The person's name anywhere in the text (task 04.12, `name.py`)

- **Learned from the header.** Before passes 1 to 3, the name is learned from the lines before
  the first section title (at most 8 non-blank lines). Each line loses a leading label ("Nome:",
  "Nome completo:", "Name:", "Full name:") and is cut into columns (a tab or three spaces or
  more); two consecutive short lines of name words in the same style, one of them a single word,
  are also read joined ("SÉRGIO" / "GONÇALVES ASSUNÇÃO"). A candidate is a unit shaped like a
  name (two to six capitalized or all-capitals words, no digits) or a spaCy person entity in it
  (words in capitals are also read title-cased, because the small models miss names in
  capitals). A unit with a document title ("Currículo"), a section title or a job-title word
  (a fixed list of stems: "engenheir", "developer"...) is never a candidate. The email breaks
  ties: the first candidate an email's local part confirms (a part of three letters or more
  inside it, ignoring case and accents) is the name. With no confirming email ("contato@..."
  or none), the name is the union of the name-shaped units a person entity covers or, if spaCy
  covers none, of every name-shaped unit (replacing too much is the safe side; the first unit's
  first part stays the first name); failing both, the first person entity of two parts or more.
  A name needs two parts or more, so a lone word spaCy takes for a person ("CPF") is never
  learned. Particles ("de", "da", "dos") are not name parts; a suffix ("Neto", "Filho",
  "Júnior") is one only when it is the only other word ("Caio Neto"). When the context already
  has name parts (a message, RN-207), they are used and nothing is learned.
- **Replaced everywhere** (author's answer to Q-04-2, option (c), issue #5), after pass 2 and
  before spaCy's pass, on a folded copy (NFKD, so fullwidth letters and ligatures; lowercase; no
  accents, decomposed ones included; Unicode spaces, apostrophes and dashes made ASCII): two or
  more parts in a row, with particles between them, also split over two lines (each line's
  piece becomes its own marker, so line breaks stay); the first name alone, and each half of a
  hyphenated first name; the inverted form of citations ("ASSUNÇÃO, S. G.", "Assunção, Sérgio
  Gonçalves") when the initials are those of the parts; handles and joined-up forms derived from
  the parts ("@joaoaraujo", "JoaoDeAraujo", "joao.araujo", "jaraujo", with an optional "@" and
  trailing digits). Another part alone is left to spaCy (a surname that is also a city stays
  unless spaCy marks a person). An English possessive stays after the marker ("[NOME]'s").
  Every person entity spaCy recognizes, a third party's included, becomes `[NOME]` (Q-04-1,
  option (b)); the name parts in the context are only the person's own.
- **Safety net in the final check:** if the learned first name, a sequence of parts, an inverted
  citation or a joined-up form is left in the output (outside the markers), the anonymization
  fails (RN-205). An isolated part does not count (Q-04-2, option (c)).
- **Measured** on 100 synthetic resumes per language (the layout of the tests): no part of the
  name left in pt or en (before: 2 pt and 15 en), and no company, city, role or date lost.
- **Limits.** A first name that is also a common word ("Grace", "Miles") is replaced wherever
  the word appears, as option (c) asks. A header with the first name only is not learned (two
  parts minimum). Initials before a surname ("F. de Tal") are left to spaCy. Without a
  confirming email or a person entity, every name-shaped header line is learned, so a title-case
  city line without a comma ("Belo Horizonte") may become part of the name. A job title spaCy
  tags as a person is still replaced by pass 3 (#131), although it is never learned. A person's
  name inside an institution's name is replaced only if spaCy marks a person there;
  `pt_core_news_sm` tags "Escola Estadual" followed by a name as a place (test marked `xfail`
  strict; follow-up task 04.18). A message anonymized with an empty context can learn a name
  from its first lines, so task 04.14 always passes the resume's context and never adopts a
  message's name parts.

### Left to later tasks

Links are done (task 04.10, `links.py`): a URL with a scheme, starting with `www.` or written as
`host.tld` followed by a path, query, fragment or port (labels with accents and `_` included;
the final check uses the same form; a bare domain waits for #133) becomes `[LINK_n]`, numbered
in order of appearance and continuing the context's links; the same URL keeps its number
ignoring only the case of the scheme and host and one trailing slash. The kind comes from the
host and `data/proof_domains.yaml` (`proof_domains.py`) through the pure
`domain/proofs.classify_url`; the table is filled in task 04.11.
Address, birth date and age are done (task 04.9, above), and so is the name learned from the
resume (task 04.12, above).

## Consequences

- **spaCy keeps every string it has seen.** The vocabulary's `StringStore` of each loaded model
  gains every new token of every text processed (checked here: a synthetic surname is in
  `nlp.vocab.strings` after one text), so the names of every resume and message stay in the
  process's memory for as long as the engine lives. It is never written or logged, but it is
  personal data in memory beyond the session (RN-803). Follow-up: rebuild the engine every N
  texts or after some time, with N or the time to be chosen with the measurements of task 04.16
  (load time against memory); recorded as a note on task 04.15 in the stage 4 plan.
- **Tracebacks hold the text.** The frames of an `AnonymizationFailure` keep the raw text in
  their local variables, although the error itself carries none. Stage 8 error reporting (and
  any error tracker) must not capture traceback locals.
- The backend's environment grows by about 220 MiB installed (numpy, blis, spaCy, thinc,
  setuptools and the two models are most of it) and the process by about 200 MiB once both
  engines are loaded.
- CI and any machine need access to `github.com` (the release assets) on the first `uv sync`; the
  hash in `uv.lock` guarantees the bytes.
- Known limit, question for the author (issue #131): `pt_core_news_sm` tags some title-cased job titles on
  their own line as a person ("Desenvolvedora Pleno" in the tests, marked `xfail` strict), so the
  title becomes `[NOME]`, against RN-204 ("job titles stay"). Option (b) of Q-04-1 (replace every
  recognized person's name) already accepts losing some context; whether this loss is accepted
  too, or needs a filter, is for the author to decide.
- Known limit: `en_core_web_sm` misses some names alone on a line (15 of 100 synthetic en
  resumes kept a part of the name). Task 04.12 learns the name from the header and replaces it
  everywhere (none left in the same 100 resumes), and the metric of tasks 04.15 and 04.16 counts
  what is left.
