# Gradus

![Fluxo do Gradus em quatro etapas: currículo e perfil, objetivo, lacunas e entrevista, e o plano de 90 dias com ajustes no currículo, provas a construir e trilha de estudo](docs/assets/cover.png)

[English](README.md)

Plano de carreira com IA em que **nenhuma competência é atribuída sem evidência**.
A pessoa envia o currículo, conta como se vê, define aonde quer chegar e recebe um plano de
90 dias. Cada competência atribuída aponta o trecho do currículo ou da conversa que a sustenta,
e cada lacuna vira uma ação: ajuste no currículo, prova a construir ou trilha de estudo.

> Em construção. O README de portfólio, com os números da avaliação contra um LLM sozinho,
> chega na etapa 14 do plano.

## Onde está cada coisa

| | |
| --- | --- |
| Especificação (regras `RN-xxx`) | [`docs/business-rules.md`](docs/business-rules.md) (fonte, em inglês) e [`docs/regras-de-negocio.md`](docs/regras-de-negocio.md) (tradução em português) |
| Nomes das regras no código | [`docs/glossary.pt-BR.md`](docs/glossary.pt-BR.md) |
| Plano de desenvolvimento (etapas ainda em português) | [`docs/plano/`](docs/plano/) |
| Decisões de arquitetura | [`docs/adr/`](docs/adr/) |
| Guia para agentes (e pessoas), em inglês | [`CLAUDE.md`](CLAUDE.md) e a versão curta [`AGENTS.md`](AGENTS.md) |

## Como o desenvolvimento funciona

O código é escrito principalmente pelo Claude Code, seguindo o plano e as regras de ouro do
`CLAUDE.md`. Cada tarefa vira um PR com testes que citam a regra implementada; o CI confere
testes, lint, tipos e os contratos da Clean Architecture; dúvidas sobre as regras viram issues
`duvida-rn` para o autor decidir. Detalhes em
[`docs/adr/0002-agent-driven-development.pt-BR.md`](docs/adr/0002-agent-driven-development.pt-BR.md).

O código é escrito em inglês. As regras têm a fonte em inglês, com os nomes do código, e uma
tradução em português, cujos nomes o [glossário](docs/glossary.pt-BR.md) liga aos do código.
README, ADRs, glossário e regras existem nas duas línguas.

## Rodar localmente

```bash
docker compose up -d db
cd backend && uv sync && uv run pytest
```

## Licença

[MIT](LICENSE). Os dados em `data/` mantêm a licença da fonte; veja
[`docs/adr/0003-esco-and-cbo-sources.pt-BR.md`](docs/adr/0003-esco-and-cbo-sources.pt-BR.md).
