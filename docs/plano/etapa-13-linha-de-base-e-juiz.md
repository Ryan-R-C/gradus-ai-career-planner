# Etapa 13 — Linha de base e LLM juiz validado

> Origem: CLAUDE.md, "Ordem de implementação", item 13.
> Status: PENDENTE

## Objetivo

Toda rodada completa compara o Gradus com um LLM sozinho nos mesmos casos, conferindo pela RN-302 as
evidências da linha de base, e o relatório passa a trazer a nota de um LLM juiz para os planos dos
dois sistemas, mas só depois de o autor ter dado nota a `AMOSTRA_VALIDACAO_JUIZ` planos e a
concordância ter chegado a `CONCORDANCIA_MIN_JUIZ`.

**Esta etapa depende do autor.** A rubrica do juiz (13.4) precisa da aprovação dele, e a rotulação da
amostra (13.8) é trabalho humano que nenhum agente faz. Sem a 13.8, a linha de base funciona, mas o
juiz fica "não validado" e fora de todo relatório (RN-907); a etapa só é concluída depois da 13.8.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-906 | Linha de base com currículo anonimizado e objetivo num único prompt, pedido de citar evidências, conferência pela RN-302, mesmos casos | sim |
| RN-907 | Juiz com notas de 1 a 5 nos cinco critérios, rotulação do autor, concordância, juiz não validado fora do relatório, sem efeito colateral, julgando também a linha de base | sim (depende da 13.8, do autor) |
| RN-904 | Nota do juiz quando validado; métricas da linha de base ao lado das do Gradus | parcial (etapas 4, 6, 10 e 11) |
| RN-905 | Workflow da rodada completa | parcial (portão de PR na etapa 6) |
| RN-908 | Versões dos prompts e modelos da linha de base e do juiz no relatório | parcial (etapa 6) |
| RN-302 | Mesma conferência de trecho aplicada à linha de base | parcial (etapa 1) |
| RN-204 | Linha de base e juiz recebem só texto anonimizado e entram na métrica de dado pessoal | parcial (etapas 4 e 5) |
| RN-901 | Amostra de validação e rotulação só com casos sintéticos | parcial (etapa 3) |

## Depende de

- Etapa 4: métrica "dados pessoais que chegaram ao LLM" (04.15), medida em toda chamada.
- Etapa 5: adaptador de LLM (único ponto de acesso), schemas, nova tentativa e versão de prompt.
- Etapa 6: `avaliacao.rodar`, formato do relatório, registro de versões (RN-908) e portão de CI.
- Etapa 7: planos completos, que o juiz avalia.
- Etapas 10 e 11: conjunto completo de casos, de onde sai a amostra de validação (13.6).

## Entregáveis

- `backend/avaliacao/linha_de_base.py` (RN-906).
- `backend/avaliacao/prompts/`: `linha_de_base` e `juiz`, versionados.
- `backend/avaliacao/juiz/`: `rubrica.yaml`, `julgar.py`, `amostra.py`, `rotular.py`,
  `concordancia.py`, `validar.py`; dados `amostra.jsonl`, `rotulos_autor.jsonl` e `validacao.json`.
- `backend/avaliacao/rodar.py`: opção `--linha-de-base` e seção do juiz.
- `backend/src/gradus/config.py`: `AMOSTRA_VALIDACAO_JUIZ` e `CONCORDANCIA_MIN_JUIZ`.
- `.env.example`: variáveis de modelo da linha de base e do juiz, conforme a Q-13-1.
- `.github/workflows/`: rodada completa sob demanda, conforme a Q-13-4.
- Testes em `backend/tests/avaliacao/` e `backend/tests/arquitetura/`.

## Tarefas

Cada tarefa vira um branch `etapa-13/<slug>` e um PR. Ordem de execução de cima para baixo.

- [ ] **13.1 Linha de base: prompt e chamada** · RN-906, RN-204, RN-904 · Tamanho M · Depende de: etapas 5 e 6
  - Teste primeiro: `test_rn906_linha_de_base_recebe_so_curriculo_anonimizado_e_objetivo_num_unico_prompt`
    (LLM falso registra as chamadas: uma por caso, sem conversa da entrevista);
    `test_rn906_prompt_pede_para_citar_evidencias`;
    `test_rn904_chamadas_da_linha_de_base_entram_na_metrica_de_dado_pessoal`.
  - Implementação: `avaliacao/linha_de_base.py`; prompt `avaliacao/prompts/linha_de_base_v1` com
    saída pedida em JSON (competências, nível, trechos citados e plano), validada por schema Pydantic;
    a chamada passa pelo cliente de `gradus.adaptadores.llm`, com temperatura 0.
  - Bloqueio: Q-13-1 (modelo) e Q-13-2 (o que entra no prompt e o formato da saída).
  - Pronto quando: os testes passam com LLM falso.

- [ ] **13.2 Conferência da linha de base pela RN-302** · RN-906, RN-302 · Tamanho M · Depende de: 13.1
  - Teste primeiro: `test_rn906_competencia_com_trecho_inexistente_conta_como_sem_evidencia`;
    `test_rn906_competencia_sem_trecho_conta_como_sem_evidencia`;
    `test_rn906_usa_a_mesma_normalizacao_da_rn302` (chama `gradus.dominio.evidencia`, sem cópia da
    regra); `test_rn906_posicoes_do_trecho_conferidas_como_no_gradus`.
  - Implementação: `linha_de_base.conferir(saida, texto_anonimizado)`, que devolve as contagens da
    manchete para a linha de base, sem texto.
  - Bloqueio: Q-13-3 (exigir ou não as posições do trecho).
  - Pronto quando: os testes passam.

- [ ] **13.3 Rodada com linha de base e comparação** · RN-906, RN-904, RN-908 · Tamanho M · Depende de: 13.2
  - Teste primeiro: `test_rn906_linha_de_base_roda_nos_mesmos_casos_da_rodada`;
    `test_rn904_relatorio_mostra_gradus_e_linha_de_base_lado_a_lado`;
    `test_rn908_relatorio_registra_versao_do_prompt_e_modelo_da_linha_de_base`.
  - Implementação: `avaliacao/rodar.py --linha-de-base`; custo e latência p50 e p95 também para a
    linha de base.
  - Bloqueio: Q-13-2 (quais métricas são comparáveis e em que unidade).
  - Pronto quando: `uv run python -m avaliacao.rodar --linha-de-base` grava o relatório com as duas
    colunas, a mesma lista de casos e as versões.

- [ ] **13.4 Rubrica do juiz** · RN-907 · Tamanho P · Depende de: —
  - Teste primeiro: `test_rn907_rubrica_tem_os_cinco_criterios_e_notas_de_1_a_5`.
  - Implementação: `avaliacao/juiz/rubrica.yaml` com os cinco critérios da RN-907 (rastreabilidade,
    especificidade, adequação ao objetivo, coerência com as horas, tom), em pt, e as âncoras de cada
    nota conforme a Q-13-7. A mesma rubrica vai para o prompt do juiz e para a tela de rotulação.
  - Bloqueio: Q-13-7 (âncoras das notas).
  - Pronto quando: o teste passa e o autor aprovou a rubrica no merge.

- [ ] **13.5 Juiz: prompt, schema e execução sem efeito colateral** · RN-907, RN-204, RN-904 · Tamanho M · Depende de: 13.3, 13.4
  - Teste primeiro: `test_rn907_nota_fora_de_1_a_5_e_rejeitada`;
    `test_rn907_saida_invalida_duas_vezes_fica_sem_nota` (e conta como falha no relatório);
    `test_rn907_juiz_nao_altera_plano_nem_estado` (objetos congelados e comparação antes e depois);
    `test_rn907_juiz_julga_tambem_os_planos_da_linha_de_base`;
    `test_rn907_juiz_nao_recebe_identificacao_do_sistema`;
    `test_rn907_pacote_gradus_nao_importa_o_juiz` (teste de arquitetura).
  - Implementação: `avaliacao/juiz/julgar.py`; prompt `avaliacao/prompts/juiz_v1`; entrada = plano
    renderizado em Markdown neutro, objetivo, lacunas e evidências, no mesmo formato para os dois
    sistemas; chamada pelo cliente de `gradus.adaptadores.llm`, com temperatura 0.
  - Bloqueio: Q-13-1 (modelo do juiz).
  - Pronto quando: os testes passam com LLM falso.

- [ ] **13.6 Amostra de validação** · RN-907, RN-901 · Tamanho P · Depende de: 13.5, 10.16, 11.15
  - Teste primeiro: `test_rn907_amostra_tem_amostra_validacao_juiz_planos`;
    `test_rn907_amostra_e_deterministica` (mesma rodada, mesma amostra);
    `test_rn901_amostra_so_tem_casos_sinteticos`.
  - Implementação: `avaliacao/juiz/amostra.py` grava `avaliacao/juiz/amostra.jsonl` (planos
    renderizados, ID do caso, hash do plano e versões); seleção pela ordem de um hash estável do ID
    do caso, sem aleatoriedade.
  - Bloqueio: Q-13-6 (composição da amostra).
  - Pronto quando: os testes passam e a amostra existe para a rodada completa mais recente.

- [ ] **13.7 Ferramenta de rotulação do autor** · RN-907 · Tamanho M · Depende de: 13.4, 13.6
  - Teste primeiro: `test_rn907_rotulacao_aceita_so_notas_inteiras_de_1_a_5`;
    `test_rn907_rotulacao_nao_mostra_nota_do_juiz`;
    `test_rn907_rotulacao_retoma_de_onde_parou`;
    `test_rn907_rotulo_guarda_hash_do_plano_rotulado`.
  - Implementação: `uv run python -m avaliacao.juiz.rotular` no terminal: mostra um plano por vez e a
    rubrica, pede as cinco notas e grava em `avaliacao/juiz/rotulos_autor.jsonl`.
  - Pronto quando: os testes passam com entrada simulada; o comando roda sobre a amostra da 13.6.

- [ ] **13.8 Rotulação da amostra (tarefa do autor; `/proxima-tarefa` não pega esta tarefa)** · RN-907 · Tamanho M · Depende de: 13.7
  - Teste primeiro: não se aplica (trabalho humano). A conferência é a 13.9.
  - Implementação: o autor roda `uv run python -m avaliacao.juiz.rotular` e dá as cinco notas a cada
    um dos `AMOSTRA_VALIDACAO_JUIZ` planos, sem ver as notas do juiz.
  - Pronto quando: `avaliacao/juiz/rotulos_autor.jsonl` tem as cinco notas de todos os planos da
    amostra e está commitado pelo autor.

- [ ] **13.9 Concordância e registro da validação** · RN-907 · Tamanho P · Depende de: 13.5, 13.7
  - Teste primeiro: `test_rn907_concordancia_conta_diferenca_de_ate_1_ponto` (4 e 5 concordam; 2 e 4
    não); `test_rn907_concordancia_entre_0_e_1` e `test_rn907_notas_iguais_tem_concordancia_1`
    (Hypothesis); `test_rn907_menos_que_amostra_validacao_juiz_planos_nao_valida`;
    `test_rn907_concordancia_abaixo_do_minimo_nao_valida`.
  - Implementação: `avaliacao/juiz/concordancia.py` (pura) e `uv run python -m avaliacao.juiz.validar`,
    que roda o juiz na amostra e grava `avaliacao/juiz/validacao.json` (versão do prompt e modelo do
    juiz, data, n, concordância e resultado); parâmetros em `config.py`.
  - Bloqueio: Q-13-5 (concordância geral ou por critério).
  - Pronto quando: os testes passam com rótulos sintéticos; depois da 13.8, o comando grava
    `validacao.json` com os rótulos do autor.

- [ ] **13.10 Juiz no relatório só quando validado** · RN-907, RN-904, RN-908 · Tamanho P · Depende de: 13.9
  - Teste primeiro: `test_rn907_juiz_nao_validado_nao_entra_no_relatorio`;
    `test_rn907_validacao_de_outra_versao_do_juiz_nao_vale`;
    `test_rn908_relatorio_registra_versao_do_juiz`.
  - Implementação: `avaliacao/rodar.py` inclui as notas (média por critério, Gradus e linha de base)
    só se `validacao.json` aprovar a versão atual do prompt e do modelo do juiz; senão escreve "juiz
    não validado", sem nota.
  - Pronto quando: os testes passam.

- [ ] **13.11 Workflow da rodada completa** · RN-905, RN-906 · Tamanho P · Depende de: 13.3, 13.10
  - Teste primeiro: `test_rn906_rodar_sem_opcao_nao_chama_linha_de_base` (o portão de PR continua igual).
  - Implementação: workflow sob demanda (e, se a Q-13-4 pedir, agendado) que roda
    `avaliacao.rodar --linha-de-base` com o juiz e publica o relatório no resumo da execução.
  - Bloqueio: Q-13-4 (o que é "rodada completa" e se ela roda em PR).
  - Pronto quando: o teste passa; o workflow aparece no repositório e roda manualmente.

## Decisões técnicas

- **Prompts da avaliação em `backend/avaliacao/prompts/`**, fora do pacote `gradus`, mas toda chamada
  passa pelo cliente de `gradus.adaptadores.llm`: é o único ponto de acesso a LLM e é onde a métrica
  de dado pessoal mede o texto enviado.
- **O juiz só existe na avaliação.** Nunca roda sobre planos de contas reais; teste de arquitetura
  impede `gradus` de importar `avaliacao`.
- **Juiz cego ao sistema:** os dois planos vão no mesmo formato, sem nome do sistema. O conteúdo
  próprio do plano (como o aviso fixo da RN-807) não é removido.
- **Validação presa à versão do juiz.** `validacao.json` vale só para o par (versão do prompt, modelo)
  que foi validado; qualquer troca exige nova validação. É a leitura conservadora da RN-907.
- **Temperatura 0** na linha de base e no juiz, para reduzir variação entre rodadas.
- **Rótulos do autor versionados** em `avaliacao/juiz/`. São notas sobre planos de casos sintéticos,
  sem dado pessoal.
- **Amostra sem aleatoriedade**, pela ordem de um hash estável do ID do caso, enquanto a Q-13-6 não
  definir a composição.

## Riscos

- **Linha de base fraca por construção**, que infla a manchete. Mitigação: Q-13-2 e Q-13-3, prompt da
  linha de base publicado no README (etapa 14).
- **Juiz com viés** a favor do estilo do próprio modelo. Mitigação: Q-13-1, juiz cego e validação
  contra o autor.
- **Autor sem tempo para rotular.** Mitigação: ferramenta que retoma de onde parou; a etapa entrega a
  linha de base sem o juiz.
- **Custo** da rodada completa (Gradus, linha de base e juiz). Mitigação: Q-13-4; rodada completa sob
  demanda.
- **Envio de texto ao provedor pelo juiz.** Mitigação: só casos sintéticos, e as chamadas do juiz
  entram na métrica de dado pessoal.

## Questões abertas sobre as regras

> Respostas do autor na issue #14 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

- **Q-13-1** (RN-906, RN-907, RN-908): que modelo é o "LLM sozinho" da linha de base e que modelo é o
  juiz? Opções para a linha de base: (a) o mesmo provedor e modelo do Gradus (`LLM_MODELO`), o que
  isola o efeito do método; (b) modelo próprio em variável de ambiente, com o do Gradus como padrão;
  (c) o modelo mais capaz disponível. Opções para o juiz: (i) o mesmo do Gradus; (ii) modelo de outro
  provedor, para reduzir a preferência pelo próprio estilo; (iii) modelo próprio em variável de
  ambiente. Tarefas bloqueadas: 13.1 e 13.5 (só a configuração do modelo).
- **Q-13-2** (RN-906, RN-904, CLAUDE.md "O projeto"): o que entra no prompt da linha de base e o que
  se compara? (1) Ela recebe a escala de nível da seção 2.1? E a matriz do cargo-alvo, ou só o nome
  do cargo e do degrau? (2) Ela devolve competências com nível e trechos num formato pedido (JSON) e
  um plano com horas, para o juiz? (3) Para a linha de base, "competência atribuída" é toda
  competência com nível 1 ou mais que ela listar? (4) A manchete compara contagem absoluta ou
  proporção de competências sem evidência válida (a linha de base pode listar muito mais
  competências)? (5) Precisão e recall de lacunas valem para a linha de base, se ela não usa a
  matriz? Opções: (a) prompt com escala e nome do cargo, sem matriz; comparação da manchete em
  contagem e em proporção; lacunas só para o Gradus; (b) prompt com a matriz; todas as métricas nos
  dois; (c) só a manchete, o custo, a latência e o juiz nos dois. Tarefas bloqueadas: 13.1, 13.3 e o
  bloco de números da etapa 14.
- **Q-13-3** (RN-906, RN-302): a RN-302 exige que as posições `inicio` e `fim` confiram. Um LLM
  sozinho não costuma devolver posições confiáveis. Na conferência da linha de base: (a) o código
  localiza o trecho no texto anonimizado e calcula as posições, do mesmo jeito que faz para o Gradus,
  se for o caso; (b) exige posições vindas do LLM, o que reprova a linha de base por formato e não
  por invenção; (c) informa as duas contagens. Tarefas bloqueadas: 13.2.
- **Q-13-4** (RN-906, RN-905): "Toda rodada completa compara..." O que é rodada completa? O portão de
  PR da RN-905 é rodada completa (e então roda linha de base e juiz em todo PR, dobrando o custo)?
  Opções: (a) rodada completa é a com `--linha-de-base`, sob demanda e antes de publicar números; o
  portão de PR fica sem linha de base; (b) toda rodada, inclusive a de PR; (c) rodada agendada na
  `main` mais sob demanda. Tarefas bloqueadas: 13.11.
- **Q-13-5** (RN-907): "as notas do juiz diferem das suas em no máximo 1 ponto em pelo menos
  `CONCORDANCIA_MIN_JUIZ` das notas". São 30 planos × 5 critérios = 150 notas. A concordância é
  (a) geral, sobre as 150 notas; (b) por critério, e o juiz só vale se todos os critérios passarem;
  (c) por critério, e só os critérios que passarem entram no relatório? Um juiz pode passar no geral
  e falhar num critério. Tarefas bloqueadas: 13.9.
- **Q-13-6** (RN-907): como se compõe a amostra de `AMOSTRA_VALIDACAO_JUIZ` planos e quando a
  validação precisa ser refeita? Como o juiz também julga a linha de base, a amostra só com planos do
  Gradus não valida o juiz nos planos da linha de base. Opções: (a) só planos do Gradus; (b) metade
  Gradus, metade linha de base; (c) estratificada também por cargo e idioma. Para refazer:
  (i) só quando muda o prompt ou o modelo do juiz; (ii) também quando muda a geração do plano;
  (iii) a cada rodada de referência. Tarefas bloqueadas: 13.6 e o critério de validade da 13.10.
- **Q-13-7** (RN-907): a RN-907 dá os cinco critérios, mas não diz o que vale cada nota de 1 a 5.
  Sem âncoras, o autor e o juiz podem usar escalas diferentes. Opções: (a) o agente propõe âncoras
  na 13.4 e o autor aprova antes de rotular; (b) o autor escreve as âncoras; (c) sem âncoras, só as
  definições da RN-907. Tarefas bloqueadas: 13.4, e por consequência 13.5, 13.7 e 13.8.
