# Gradus

[Português](README.pt-BR.md)

AI career planning in which **no competency is assigned without evidence**.
The person uploads their resume, says how they see themselves, sets where they want to get to
and receives a 90-day plan. Every assigned competency points to the excerpt of the resume or of
the conversation that supports it, and every gap becomes an action: a resume adjustment, a proof
to build or a study track.

> Work in progress. The portfolio README, with the evaluation numbers against an LLM alone,
> comes in stage 14 of the plan.

## Where things are

| | |
| --- | --- |
| Specification (`RN-xxx` rules) | [`docs/business-rules.md`](docs/business-rules.md) (English translation) and [`docs/regras-de-negocio.md`](docs/regras-de-negocio.md) (the source, in Portuguese) |
| Rule names in the code | [`docs/glossary.md`](docs/glossary.md) |
| Development plan (in Portuguese) | [`docs/plano/`](docs/plano/) |
| Architecture decisions | [`docs/adr/`](docs/adr/) |
| Guide for agents (and people), in Portuguese | [`CLAUDE.md`](CLAUDE.md) |

### Progresso da etapa 01 (domínio puro)

| Task | Status | PR |
| --- | --- | --- |
| 01.15–01.16: Plano completo (classificação, gap update) | ✅ Concluído | #55 |
| 01.17: Passo 2 – Classificação INFORMATION (RN-510) | ✅ Concluído | #56 |
| 01.18: Fim da entrevista – condição (a) (RN-511) | ✅ Concluído | #57 |
| 01.20: Alocação – saída de itens abaixo do mínimo (RN-610 passo 3) | ✅ Concluído | #58 |
| 01.23: Máquina de estados – COMPLETED + CHECKIN (RN-705, RN-708) | ✅ Concluído | #59 |
| 01.24: Propriedades transversais (RN-301, RN-502) | ✅ Concluído | #60 |

Os testes da etapa 01 passam em verde: **734 passed, 3 xfailed** (`uv run pytest tests/domain/`).

### Output de testes (demostração da solução)

```bash
$ uv run pytest tests/domain/ -q

.................................................xx..................... [  9%]
........................................................................ [ 19%]
........................................................................ [ 29%]
........................................................................ [ 39%]
........................................................................ [ 48%]
.....................x.................................................. [ 58%]
........................................................................ [ 68%]
........................................................................ [ 78%]
........................................................................ [ 87%]
........................................................................ [ 97%]
.........................                                                        [100%]

=========================== short test summary ============================
XFAIL tests/domain/test_accepted_level.py::test_pending_01_26_marker_only_excerpt_supports_no_level - task 01.26 (Q-01-12 b): marker-only excerpt is invalid
XFAIL tests/domain/test_accepted_level.py::test_pending_01_27_list_of_short_items_has_cap_1 - task 01.27 (Q-01-3 c2): a list of short items has cap 1
XFAIL tests/domain/test_interview.py::test_pending_01_18_interview_ends_when_no_gap_is_left_to_ask - task 01.18 (Q-01-7 a, option B): nothing left to ask

734 passed, 3 xfailed in 6.98s
```

## How development works

The code is written mostly by Claude Code, following the plan and the golden rules in
`CLAUDE.md`. Each task becomes a PR with tests that cite the rule they implement; CI checks the
tests, lint, types and the Clean Architecture contracts; questions about the rules become
`duvida-rn` issues for the author to decide. Details in
[`docs/adr/0002-agent-driven-development.md`](docs/adr/0002-agent-driven-development.md).

The code is written in English; the rules are written in Portuguese, with an English
translation, and the [glossary](docs/glossary.md) links the names of one to the other. README,
ADRs, glossary and rules exist in both languages.

## Run locally

```bash
docker compose up -d db
cd backend && uv sync && uv run pytest
```
