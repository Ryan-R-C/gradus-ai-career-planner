# Gradus

Plano de carreira com IA em que **nenhuma competência é atribuída sem evidência**.
A pessoa envia o currículo, conta como se vê, define aonde quer chegar e recebe um plano de
90 dias. Cada competência atribuída aponta o trecho do currículo ou da conversa que a sustenta,
e cada lacuna vira uma ação: ajuste no currículo, prova a construir ou trilha de estudo.

> Em construção. O README de portfólio, com os números da avaliação contra um LLM sozinho,
> chega na etapa 14 do plano.

## Onde está cada coisa

| | |
| --- | --- |
| Especificação (regras `RN-xxx`) | [`docs/regras-de-negocio.md`](docs/regras-de-negocio.md) |
| Plano de desenvolvimento | [`docs/plano/`](docs/plano/) |
| Decisões de arquitetura | [`docs/adr/`](docs/adr/) |
| Guia para agentes (e pessoas) | [`CLAUDE.md`](CLAUDE.md) |

## Como o desenvolvimento funciona

O código é escrito principalmente pelo Claude Code, seguindo o plano e as regras de ouro do
`CLAUDE.md`. Cada tarefa vira um PR com testes que citam a regra implementada; o CI confere
testes, lint, tipos e os contratos da Clean Architecture; dúvidas sobre as regras viram issues
`duvida-rn` para o autor decidir. Detalhes em
[`docs/adr/0002-desenvolvimento-por-agentes.md`](docs/adr/0002-desenvolvimento-por-agentes.md).

## Rodar localmente

```bash
docker compose up -d db
cd backend && uv sync && uv run pytest
```
