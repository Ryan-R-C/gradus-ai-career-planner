# Estado do Gradus

Atualizado em 18/12/2026. Até 30 linhas; o status de cada tarefa fica em `docs/plano/`.

## Na main (`445866b`)

- Etapa 01 (domínio puro): 17 de 27 tarefas feitas. Faltam 01.15, 01.16, 01.17, 01.18, 01.20, 01.21, 01.23, 01.24, 01.26 e 01.27.
- Etapa 02 (matrizes e referências): 02.1 a 02.5 feitas. 02.7 está bloqueada pela liberação de rede dos domínios oficiais (#18).
- Etapas 03 a 14: não começaram. Ainda não há API, persistência, avaliação nem frontend além de `frontend/src/i18n/`.

## PRs abertos (revisar antes de começar outra tarefa)

- #62: condição (a) do fim da entrevista (tarefa 01.18). A 01.18 foi feita mais de uma vez em branches diferentes; fique com um só PR.
- #59 (01.23) e #58 (01.20): as dependências já estão na `main`.
- #56 (01.17) e #60 (01.24): saíram fora de ordem, porque dependem da 01.15 e da 01.16, que ainda não existem.

## Próximo passo

1. Revisar e fazer o merge de #59, #58 e de um único PR da 01.18; fechar os duplicados.
2. Implementar 01.15 e depois 01.16, cada uma num PR a partir da `main`.
3. Só então retomar #56 e #60, atualizados com a `main`.

## Bloqueios

- 02.7 depende da liberação de rede (#18); 02.11 depende da 02.7.

## Trama

- Adotada em 18/12 (PR do plugin `trama-agent`). Depois do merge dos PRs #29 e #30 do trama, o dono aprova a spec com `/trama-agent:approve spec docs/spec/02-rules.md`.
