# Gradus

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
| Especificação (regras `RN-xxx`) | [`docs/regras-de-negocio.md`](docs/regras-de-negocio.md) (fonte, em português) e [`docs/business-rules.md`](docs/business-rules.md) (tradução em inglês) |
| Nomes das regras no código | [`docs/glossary.pt-BR.md`](docs/glossary.pt-BR.md) |
| Plano de desenvolvimento | [`docs/plano/`](docs/plano/) |
| Decisões de arquitetura | [`docs/adr/`](docs/adr/) |
| Guia para agentes (e pessoas) | [`CLAUDE.md`](CLAUDE.md) |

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

## Como o desenvolvimento funciona

O código é escrito principalmente pelo Claude Code, seguindo o plano e as regras de ouro do
`CLAUDE.md`. Cada tarefa vira um PR com testes que citam a regra implementada; o CI confere
testes, lint, tipos e os contratos da Clean Architecture; dúvidas sobre as regras viram issues
`duvida-rn` para o autor decidir. Detalhes em
[`docs/adr/0002-agent-driven-development.pt-BR.md`](docs/adr/0002-agent-driven-development.pt-BR.md).

O código é escrito em inglês; as regras, em português, com tradução em inglês, e o
[glossário](docs/glossary.pt-BR.md) liga os nomes de um ao outro. README, ADRs, glossário e
regras existem nas duas línguas.

## Rodar localmente

```bash
docker compose up -d db
cd backend && uv sync && uv run pytest
```
