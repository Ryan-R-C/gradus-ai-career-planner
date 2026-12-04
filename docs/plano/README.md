# Plano de desenvolvimento do Gradus

Versão de 02/12/2026, gerada por `/planejar`: quatro subagentes `planejador-etapa` trabalharam em
paralelo numa worktree, um por lote (etapas 1–2, 3–6, 7–9 e 10–14), e o coordenador consolidou.
Cobre as 14 etapas da "Ordem de implementação" do `CLAUDE.md` e as 94 regras da especificação
(`python3 scripts/rn_traceability.py` sai com código 0).

**231 tarefas · 92 questões abertas em 13 issues `duvida-rn`.**

## Como o plano é executado

1. Uma sessão do Claude Code roda `/proxima-tarefa`. A skill pega a primeira tarefa `- [ ]` da
   etapa em andamento cujas dependências estão feitas, que não está bloqueada por questão aberta e
   que não tem PR aberto.
2. A tarefa vira um branch `etapa-NN/<id>-<slug>`. O Claude escreve os testes primeiro
   (`test_rnXXX_...`), implementa, roda `/verificar` e pede revisão aos subagentes `revisor-rn` e,
   quando cabe, `guardiao-privacidade`.
3. O PR marca a tarefa como `- [x]` no arquivo da etapa. O autor revisa e faz o merge.
4. Uma dúvida nova sobre uma regra vira issue `duvida-rn`, e a tarefa fica `(bloqueada por #N)`.
   O agente segue com outra tarefa independente.
5. Quando uma etapa termina, o status dela muda para `CONCLUIDA` e o "Estado atual" do
   `CLAUDE.md` é atualizado.

Para replanejar (depois de muitas respostas às dúvidas ou de mudança nas RN), rode
`/planejar <etapas>`.

## Nomes no código

O código é em inglês (`CLAUDE.md`, "Convenções"). O plano continua em português e usa os nomes das
regras, como `Lacuna.tipo`, `NAO_CLASSIFICADA` e `TETO_PERGUNTAS`; o
[glossário](../glossary.pt-BR.md) dá o nome de cada um no código (`Gap.kind`, `UNCLASSIFIED`,
`MAX_QUESTIONS`). Caminhos e nomes do que já existe no código foram atualizados para o inglês.
Arquivos, funções e testes futuros que o plano ainda cita em português (por exemplo
`domain/recursos.py` ou `test_rn901_carregar_recusa_caso_sem_sintetico_true`) descrevem a
intenção: ao implementar, use o nome equivalente em inglês e mantenha o prefixo `test_rnXXX_`.

## Etapas

| Etapa | Arquivo | Tarefas | Questões | Depende de | Status |
| --- | --- | ---: | ---: | --- | --- |
| 01 Domínio puro e testes | [etapa-01](etapa-01-dominio-puro.md) | 27 | 11 · #2 | — | PENDENTE |
| 02 Matrizes e referências | [etapa-02](etapa-02-matrizes-e-referencias.md) | 11 | 5 · #3 | 01 (01.1, 01.2, 01.4) | PENDENTE |
| 03 Conjunto de teste, personas e executor | [etapa-03](etapa-03-conjunto-de-teste.md) | 9 | 3 · #4 | 01, 02 | PENDENTE |
| 04 Leitura do currículo e anonimização | [etapa-04](etapa-04-leitura-e-anonimizacao.md) | 16 | 6 · #5 | 01, 03 | PENDENTE |
| 05 Adaptador de LLM | [etapa-05](etapa-05-adaptador-llm.md) | 15 | 6 · #6 | 01 a 04 | PENDENTE |
| 06 Entrevista, avaliação e CI | [etapa-06](etapa-06-entrevista-e-avaliacao.md) | 13 | 4 · #7 | 01, 03 a 05 | PENDENTE |
| 07 Plano e busca na web | [etapa-07](etapa-07-plano.md) | 34 | 12 · #8 | 01 a 06 | PENDENTE |
| 08 Persistência e conta | [etapa-08](etapa-08-persistencia-e-conta.md) | 19 | 6 · #9 | 01, 03 a 07 | PENDENTE |
| 09 API e frontend | [etapa-09](etapa-09-api-e-frontend.md) | 29 | 4 · #10 | 01 a 04, 07, 08 | PENDENTE |
| 10 Outras cinco matrizes curadas | [etapa-10](etapa-10-matrizes-curadas.md) | 16 | 9 · #11 | 02 a 04, 06, 07, 09 | PENDENTE |
| 11 Matriz rascunho e mudança de área | [etapa-11](etapa-11-matriz-rascunho.md) | 15 | 12 · #12 | 02, 04 a 10 | PENDENTE |
| 12 Check-ins e lembrete | [etapa-12](etapa-12-checkins.md) | 14 | 7 · #13 | 01, 04, 06 a 09, 11 | PENDENTE |
| 13 Linha de base e juiz | [etapa-13](etapa-13-linha-de-base-e-juiz.md) | 11 | 7 · #14 | 04 a 07, 10, 11 | PENDENTE |
| 14 README de portfólio | [etapa-14](etapa-14-readme-portfolio.md) | 5 | herda #14 | 06, 07, 10, 11, 13 | PENDENTE |

O modelo de cada arquivo está em [`_modelo.md`](_modelo.md).

## Caminho crítico e paralelismo

- **Fatia vertical (caminho crítico):** 01 → 02 → 03 → 04 → 05 → 06 → 07 → 08 → 09. Ao fim da
  09, o fluxo completo roda com TEC_DEV, em pt-BR e en.
- **Pode andar em paralelo**, se houver mais de uma sessão: 02.3, 02.4 e 02.8 a 02.10 junto com a
  etapa 01 (sem depender de código dela).
- **Depois da fatia:** 10 → 11; a partir daí, 12 e 13 podem andar em paralelo (12 depende de 11;
  13 depende de 10 e 11); 14 fecha tudo.
- A etapa 04 já cria `evaluation/run.py` (04.16), que passa a rodar no workflow de avaliação sem
  chave de LLM. A medição com o provedor real começa na etapa 05.

## Trabalho que depende do autor

O agente prepara, mas não decide nem aprova:

- **Respostas às 92 questões** (issues #2 a #14). Responda primeiro a #2 (etapa 01): 7 das 11
  questões travam tarefas da etapa que abre o projeto.
- **Escolhas de fornecedor:** provedor e SDK de LLM (Q-05-4), provedor de busca (Q-07-11),
  provedor de e-mail e remetente (Q-08-6), hospedagem da demo e região dos dados (Q-09-2),
  `TETO_CUSTO_MENSAL_USD` (Q-09-1).
- **Revisão de conteúdo curado:** matriz TEC_DEV (etapa 02), as outras cinco matrizes (etapa 10),
  as listas `dominios_permitidos.yaml` (07.19) e `termos_proibidos.yaml` (07.10). Cada item vem
  com fonte registrada, em PR próprio.
- **Validação do juiz** (etapa 13): o autor dá nota a `AMOSTRA_VALIDACAO_JUIZ` planos (RN-907).

## Questões que travam mais trabalho

| Questão | Issue | Por quê |
| --- | --- | --- |
| Q-01-4, Q-01-5, Q-01-7, Q-01-11 | #2 | Transição, destino da lacuna INFORMACAO, fim da entrevista e transições da sessão: base de tudo |
| Q-01-8, Q-01-9 | #2 | Visão geral e conversão de horas em "semanas A a B": travam a alocação e o plano |
| Q-07-1 | #8 | Quem define os tópicos de estudo: sem resposta, a trilha sai vazia |
| Q-07-2 | #8 | Termo-chave e idioma do link: sem resposta, nenhum link aparece |
| Q-08-1 | #9 | Onde vive o texto do currículo entre requisições sem ir para o disco |
| Q-05-4, Q-07-11, Q-08-6 | #6, #8, #9 | Fornecedores de LLM, busca e e-mail |
| Q-09-1, Q-09-2 | #10 | Limites e hospedagem da demo pública |

## Questões repetidas entre etapas

Os lotes foram planejados em paralelo, e algumas dúvidas apareceram em mais de uma etapa.
Responda uma vez e cite a outra:

| Questão | Igual a |
| --- | --- |
| Q-03-1 (casos obrigatórios por cargo ou no conjunto) | Q-10-8 |
| Q-05-1 (a que competências se liga a prova pública) | Q-09-4 |
| Q-05-6 (avaliação com o provedor real no CI) | Q-10-9; toca a Q-13-4 |
| Q-06-1 (tipo mantido na troca de objetivo) | item (3) da Q-11-9 |
| Q-07-4 (redistribuição de horas na revisão) | relacionada à Q-12-3 |

## ADRs previstos

As tarefas abaixo criam ADR com o próximo número livre em `docs/adr/`: 07.7 (textos fixos do
backend com fonte única em `frontend/src/i18n`), 07.23 (cliente HTTP, se preciso), 08.1 (driver
PostgreSQL e SQLAlchemy síncrono), 08.17 (tarefas periódicas) e 09.10 (ferramentas do frontend).
