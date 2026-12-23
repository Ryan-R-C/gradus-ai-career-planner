# ADR 0004 — Backend fixed texts

[Português](0004-backend-fixed-texts.pt-BR.md)

- Status: proposed. It takes effect when this ADR is merged.
- Date: 2026-12-23
- Task: 07.7 (`docs/plano/etapa-07-plano.md`)

## Context

RN-812 says every fixed text comes from translation files, in pt-BR and en. RN-807 requires the
fixed notice exactly as written, next to the plan and in the exports (RN-613). The frontend
(stage 09) reads its texts with react-i18next from `frontend/src/i18n/pt-BR.json` and
`frontend/src/i18n/en.json` (ADR 0001). The backend also writes fixed texts that do not go
through the frontend: the Markdown, HTML and PDF exports (tasks 07.31 and 07.32), the neutral
templates that replace a generated text after a second violation (RN-808, task 07.11), the notes
and markers inside the plan (RN-604, RN-605, RN-607 step 7, RN-610) and, later, the emails of
stage 08.

A second copy of these texts in the backend could drift from the frontend's, and RN-807 allows
no difference at all between the notice on the screen and the one in the export.

## Decision

- **One source.** The backend reads the frontend's translation files through the `TextCatalog`
  port (`backend/src/gradus/ports/text_catalog.py`): `text(key, language, **params) -> str`, with
  the languages `pt-BR` and `en`, named like the files.
- **Adapter.** `JsonTextCatalog` (`backend/src/gradus/adapters/texts/json_catalog.py`), with the
  standard library's `json` only. The format is react-i18next's default: nested objects whose
  names join with `.` into the key, and `{{name}}` placeholders. A backend text uses nothing
  else (no plurals, formatters or nesting); one that does fails when it is asked for. The
  parameters must match the placeholders exactly: a missing or unknown one is an error. The text
  is returned as it is, not escaped; the HTML export escapes it.
- **Keys** are in English: `plan.*` (section titles, notes, markers and the notices of RN-407,
  RN-408 and RN-807), `plan.neutral_item.<item type>.*` and `export.*`.
- **Quoted texts.** Every text a rule quotes is copied from the rules document of its language
  (`docs/regras-de-negocio.md` for pt-BR, `docs/business-rules.md` for en, as both documents say
  at the top), and the tests compare them character by character. To change one, the rule
  changes first, in both documents.
- **Directory.** The default is the repository's `frontend/src/i18n/`, found from the adapter's
  own file. It is not in `config.py`, which holds only the section 13 parameters, each with its
  row in the glossary (`backend/tests/test_glossary.py`): the directory is a deployment detail,
  and whoever composes the application may pass another one.
- **Texts the rules do not give**, proposed in the task's PR for the author's review:
  - `plan.fill_in` in English, `[fill in]`: Q-07-12 (issue #8) decided that the `[preencher]`
    marker is translated in an English plan, with the translation approved in the PR;
  - the section titles (RN-601) and the export labels (RN-613) are the rules' own words with a
    capital first letter, `To confirm` included (RN-609 quotes "to confirm");
  - the neutral templates (`plan.neutral_item.*`) are new texts in both languages. They state no
    number, URL, certification name, duration or promise.

## Consequences

- The backend's deployment has to carry `frontend/src/i18n/`, or pass the directory where the
  files are.
- The frontend and the backend share the keys: renaming a key the backend reads breaks the
  backend. `backend/tests/adapters/texts/test_json_catalog.py` lists those keys, checks that they
  exist in both languages and that both files have the same keys.
- Task 07.10 checks the translation files against the forbidden terms list (RN-808).
- The RN-904 count of numbers replaced with `[preencher]` (task 07.33) also counts the English
  marker, as Q-07-12 decided.
