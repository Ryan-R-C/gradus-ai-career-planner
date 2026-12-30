# Gradus

![Gradus flow in four stages: resume and profile, target, gaps and interview, then a 90-day plan with resume adjustments, proofs to build and a study track](docs/assets/cover.png)

[Português](README.pt-BR.md)

AI career planning in which **no competency is assigned without evidence**.
The person uploads their resume, says how they see themselves, sets where they want to get to
and receives a 90-day plan. Every assigned competency points to the excerpt of the resume or of
the conversation that supports it, and every gap becomes an action: a resume adjustment, a proof
to build or a study track.

![How each gap becomes an action in the plan: the code asks whether the person skipped, whether there is a valid example, whether the accepted level reaches the expected one and whether they claim to know it, and classifies the gap as PENDING (to confirm), INFORMATION (resume adjustment), COMPETENCY (study track) or EVIDENCE (proof to build), as in RN-510](docs/assets/gap-classification.png)

> Work in progress. The portfolio README, with the evaluation numbers against an LLM alone,
> comes in stage 14 of the plan.

## Where things are

| | |
| --- | --- |
| Specification (`RN-xxx` rules) | [`docs/business-rules.md`](docs/business-rules.md) (the source) and [`docs/regras-de-negocio.md`](docs/regras-de-negocio.md) (Portuguese translation) |
| Rule names in the code | [`docs/glossary.md`](docs/glossary.md) |
| Development plan | [`docs/plan/`](docs/plan/README.md) |
| Architecture decisions | [`docs/adr/`](docs/adr/) |
| Guide for agents (and people) | [`CLAUDE.md`](CLAUDE.md) and its short version [`AGENTS.md`](AGENTS.md) |

## How development works

The code is written mostly by Claude Code, following the plan and the golden rules in
`CLAUDE.md`. Each task becomes a PR with tests that cite the rule they implement; CI checks the
tests, lint, types and the Clean Architecture contracts; questions about the rules become
`duvida-rn` issues for the author to decide. Details in
[`docs/adr/0002-agent-driven-development.md`](docs/adr/0002-agent-driven-development.md).

![Backend layers and the import-linter contracts CI checks: domain imports no other layer, ports only import the domain, use cases and adapters only import domain and ports; the api and use_cases layers are still being built](docs/assets/layers.png)

The code is written in English. The rules have their source in English, with the code's names,
and a Portuguese translation, whose names the [glossary](docs/glossary.md) links to the code's.
README, ADRs, glossary and rules exist in both languages.

## Run locally

```bash
docker compose up -d db
cd backend && uv sync && uv run pytest
```

## License

[MIT](LICENSE). The data in `data/` keeps the license of its source; see
[`docs/adr/0003-esco-and-cbo-sources.md`](docs/adr/0003-esco-and-cbo-sources.md).
