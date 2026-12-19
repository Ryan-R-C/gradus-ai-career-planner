# Estado do Gradus

Atualizado em 18/12/2026. Até 30 linhas; o status de cada tarefa fica em `docs/plano/`.

## Na main

- Etapa 01 (domínio puro): em andamento. Quais tarefas faltam fica marcado em `docs/plano/etapa-01-dominio-puro.md` (o `- [x]` entra com o PR de cada tarefa), não aqui.
- Etapa 02 (matrizes e referências): 02.1 a 02.5 feitas. 02.7 está bloqueada pela liberação de rede dos domínios oficiais (#18).
- Etapas 03 a 14: não começaram. Ainda não há API, persistência, avaliação nem frontend além de `frontend/src/i18n/`.

## Próximo passo: a ordem de merge da revisão de 18/12

1. #64: 01.15 e 01.16 (classificação pela matriz-alvo). Entra primeiro.
2. #62: 01.18. Fique só com ele; as outras versões da 01.18 saem.
3. #59 (01.23), depois de corrigido conforme a revisão.
4. #56 (01.17), refeito em cima do #64.
5. 01.20 e 01.21 refeitas a partir da `main`; depois, a 01.24 refeita.

A revisão recomenda fechar o #58 (carrega a 01.18 do #57) e o #60 (saiu fora de ordem). Não comece outra tarefa da etapa 01 antes desses itens. Os PRs abertos mudam a cada merge: confira no GitHub antes de começar.

## Bloqueios

- 02.7 depende da liberação de rede (#18); 02.11 depende da 02.7.

## Trama

- Adotada em 18/12 (PR do plugin `trama-agent`). Depois do merge dos PRs #29 e #30 do trama, o dono aprova a spec com `/trama-agent:approve spec docs/spec/02-rules.md`.
