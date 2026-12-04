# Etapa 06 — Entrevista de ponta a ponta, script de avaliação e CI

> Origem: CLAUDE.md, "Ordem de implementação", item 6.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

A entrevista da etapa 3 da conversa roda de ponta a ponta: o domínio escolhe a lacuna, o LLM só
redige a pergunta e estrutura a resposta, e o código classifica. O executor da etapa 3 do plano
conduz as personas contra o Gradus real. `avaliacao.rodar` calcula as métricas da RN-904 que já
existem até aqui, registra as versões (RN-908) e reprova o PR quando uma métrica com meta 0 passa
de 0 (RN-905).

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-507 | Redação da pergunta pelo LLM, no idioma da interface, pedindo exemplo concreto, sem receber nível nem lacuna; a escolha da lacuna é do domínio | parcial (escolha na 01.14; RN-808 nas perguntas na 07.34; falha de redação na Q-06-4) |
| RN-508 | O laço termina pelas condições do domínio; sem lacunas, a etapa 3 é pulada | parcial (condição (a) na 01.18, Q-01-7) |
| RN-509 | Schema `RespostaEstruturada`, uma nova tentativa, resposta vaga na segunda falha, trecho conferido na mensagem | sim (a parte de domínio está na 01.15) |
| RN-510 | Classificação do domínio aplicada a cada resposta | parcial (passo 2 depende da Q-01-5) |
| RN-511 | Aprofundamento redigido pelo LLM e contado em `perguntas_feitas` | sim (limite no domínio, 01.14 e 01.16) |
| RN-512 | Evidências de conversa aceitas nos passos 2 e 3 entregues no resultado da entrevista | parcial (item AJUSTE_CURRICULO na 07.3) |
| RN-513 | Lacunas PENDENTE e NAO_CLASSIFICADA entregues como "a confirmar" | parcial (bloco do plano na 07.2) |
| RN-514 | Troca de objetivo na mesma matriz: nova avaliação, lacunas recalculadas, evidências de conversa mantidas, `perguntas_feitas` recomeça | parcial (manutenção do tipo na Q-06-1; entre matrizes na 11.10) |
| RN-502 | Propriedade de ponta a ponta: mesmas respostas estruturadas, mesmas lacunas, ordem das perguntas e tipos | parcial (alocação na etapa 7) |
| RN-207 | Respostas da persona passam pelo anonimizador antes do LLM | sim, para a entrevista |
| RN-209, RN-210 | Métrica de evidência tirada de trecho sensível plantado; caso de intervalo sem emprego medido | parcial (inferências e filtro na Q-06-3) |
| RN-305 | Métrica de exemplos com fato inventado | parcial (método na Q-06-2) |
| RN-903 | Executor ligado ao Gradus real, sem LLM no papel da pessoa | sim |
| RN-904 | Precisão e recall de lacunas, acerto de tipo por tipo, erro médio do nível, perguntas até fechar as ALTA, evidência sensível, custo e latência p50 e p95 | parcial (links e `[preencher]` na 07.33; juiz na etapa 13) |
| RN-905 | Códigos de saída para toda métrica de meta 0; caminhos do workflow | parcial (custo e chave na Q-05-6; caminhos do plano na 07.33) |
| RN-908 | Relatório com versões de prompts, provedor, modelo, matrizes, lista de domínios e conjunto | parcial (lista de domínios passa a existir na etapa 7; linha de base na 13) |
| RN-902 | Relatório de composição do conjunto em cada rodada | parcial (cargos e categorias novos nas etapas 10 e 11) |

## Depende de

- Etapa 1: `proxima_lacuna` e `motivo_fim_entrevista` (01.14), `classificar_resposta` e
  `Classificacao` (01.15), `aplicar_classificacao` (01.16; INFORMACAO em 01.17, bloqueada pela
  Q-01-5), condição (a) do fim (01.18, Q-01-7), `Sessao`, `Evento` e `transicionar` (01.22),
  propriedades de determinismo (01.24), `Parametros` com `TETO_PERGUNTAS` e
  `MAX_APROFUNDAMENTOS` (01.2).
- Etapa 3: executor, protocolo `SistemaSobTeste`, casos e personas.
- Etapa 4: `anonimizar_mensagem`, métrica de dado pessoal, `rodar` com códigos de saída.
- Etapa 5: porta `LLM`, saída estruturada, gravador, `analisar_curriculo`, `definir_objetivo`,
  métrica da manchete, `avaliacao/sistema_gradus.py`.
- Etapas que dependem desta: 7 (`gerar_plano` consome o resultado da entrevista; 07.34 aplica a
  RN-808 às perguntas), 10, 11 e 13 (usam `rodar` e o relatório), 12 (reaproveita a entrevista no
  check-in).

## Entregáveis

- `backend/src/gradus/portas/llm.py`: `redigir_pergunta` e `estruturar_resposta`.
- `backend/src/gradus/adaptadores/llm/prompts/pergunta_entrevista/v1.md`,
  `prompts/resposta_entrevista/v1.md` e os schemas correspondentes.
- `backend/src/gradus/casos_de_uso/conduzir_entrevista.py` (`ResultadoEntrevista`) e a troca de
  objetivo em `casos_de_uso/definir_objetivo.py`.
- `backend/avaliacao/sistema_gradus.py` completo (entrevista), `avaliacao/metricas/lacunas.py`,
  `avaliacao/metricas/sensivel.py`, `avaliacao/metricas/fatos.py`, `avaliacao/metricas/custo.py`,
  `avaliacao/relatorio.py` e `avaliacao/rodar.py` completos.
- `.github/workflows/avaliacao.yml` (caminhos e comportamento sem chave).
- Testes em `tests/adaptadores/llm/`, `tests/casos_de_uso/`, `tests/avaliacao/`.

## Tarefas

Cada tarefa vira um branch `etapa-06/<slug>` e um PR. Ordem de execução de cima para baixo.
As tarefas de caso de uso rodam com o cliente falso da etapa 5; só 06.13 precisa do provedor real.

- [ ] **06.1 Pergunta e resposta: prompts, schemas e métodos da porta** · RN-507, RN-509, RN-511, RN-209, RN-502 · Tamanho M · Depende de: 05.4
  - Teste primeiro: `test_rn509_schema_resposta_igual_a_respostaestruturada_da_secao_4` (lista
    fechada de campos); `test_rn209_schema_resposta_sem_campo_sensivel`;
    `test_rn502_schema_resposta_sem_tipo_prioridade_ou_ordem`;
    `test_rn507_pedido_de_pergunta_nao_inclui_nivel_atual_nem_lacuna` (só competência, indicadores
    do nível esperado, idioma da interface e se é aprofundamento);
    `test_rn511_pedido_de_aprofundamento_leva_a_resposta_anterior_anonimizada`.
  - Implementação: `prompts/pergunta_entrevista/v1.md` (pergunta no idioma da interface, pede um
    exemplo concreto com situação, ação e resultado, e não afirma que a pessoa tem ou não tem a
    competência); `prompts/resposta_entrevista/v1.md` (devolve `RespostaEstruturada`; o trecho é
    literal da mensagem); métodos `redigir_pergunta` e `estruturar_resposta` na porta e no
    adaptador.
  - Pronto quando: os testes passam com o cliente falso.

- [ ] **06.2 Estruturar a resposta: nova tentativa, vaga e trecho conferido** · RN-509, RN-302, RN-207, RN-205 · Tamanho M · Depende de: 06.1, 04.14
  - Teste primeiro: `test_rn509_schema_invalido_duas_vezes_vira_resposta_vaga` (`resposta=None`
    para o domínio); `test_rn509_trecho_inexistente_na_mensagem_conta_como_sem_exemplo`;
    `test_rn509_competencia_id_diferente_da_perguntada_conta_como_schema_invalido` (decisão da
    etapa 1, 01.15); `test_rn207_resposta_anonimizada_antes_do_llm` (gravador sem nenhum dado
    plantado); `test_rn205_falha_do_anonimizador_na_resposta_nao_chama_o_llm`.
  - Implementação: em `casos_de_uso/conduzir_entrevista.py`, `estruturar(mensagem, lacuna,
    memoria, portas)`: `anonimizar_mensagem` (fonte `CONVERSA` com `fonte_id` da mensagem) →
    `llm.estruturar_resposta` → resultado para `classificar_resposta`.
  - Pronto quando: `uv run pytest tests/casos_de_uso` passa.

- [ ] **06.3 Caso de uso `conduzir_entrevista`** · RN-507, RN-508, RN-510, RN-511, RN-502 · Tamanho M · Depende de: 06.2, 05.13, etapa 1 (01.14 a 01.16, 01.22) · Bloqueio parcial: condição (a) da RN-508 até a 01.18 (Q-01-7); passo 2 até a 01.17 (Q-01-5)
  - Teste primeiro (cliente falso): `test_rn507_pergunta_e_da_lacuna_escolhida_pelo_dominio`
    (o cliente falso tenta "sugerir" outra competência e é ignorado);
    `test_rn508_sem_lacunas_a_etapa_3_e_pulada`; `test_rn508_termina_no_teto_de_perguntas`;
    `test_rn508_termina_quando_a_pessoa_pede`; `test_rn510_1_pular_vira_pendente`;
    `test_rn511_aprofundamento_conta_em_perguntas_feitas`;
    `test_rn511_resposta_vaga_depois_do_aprofundamento_vira_pendente`;
    `test_rn502_propriedade_mesmas_respostas_estruturadas_mesmo_resultado` (Hypothesis sobre
    sequências de respostas estruturadas: duas execuções dão as mesmas lacunas, ordem e tipos).
  - Implementação: `iniciar_entrevista`, `proxima_pergunta` (domínio escolhe; LLM redige;
    `PERGUNTA_FEITA`), `responder`, `pular` e `encerrar`, com `classificar_resposta` e
    `aplicar_classificacao` do domínio; `ResultadoEntrevista` com mapa de lacunas, avaliações,
    evidências aceitas, "a confirmar" e `perguntas_feitas`.
  - Pronto quando: `uv run pytest tests/casos_de_uso` passa.

- [ ] **06.4 Pergunta quando a redação falha** · RN-507, RN-509 · Tamanho P · Depende de: 06.3 · Bloqueada por: Q-06-4
  - Teste primeiro: `test_rn507_redacao_que_falha_duas_vezes_segue_o_caminho_definido`
    (comportamento conforme a Q-06-4).
  - Implementação: o ramo de falha dupla de `redigir_pergunta` em `conduzir_entrevista`. Se a
    resposta for a pergunta neutra, usa a chave `entrevista.pergunta_neutra` do catálogo de textos
    fixos (07.7) e esta tarefa passa a depender dela.
  - Pronto quando: o teste passa.

- [ ] **06.5 Evidências aceitas e lacunas a confirmar no resultado** · RN-512, RN-513 · Tamanho P · Depende de: 06.3
  - Teste primeiro: `test_rn512_passo_2_entrega_evidencia_aceita`;
    `test_rn512_passo_3_entrega_evidencia_mesmo_com_a_lacuna_aberta`;
    `test_rn512_passos_1_4_5_e_6_nao_entregam_evidencia`;
    `test_rn512_exemplo_com_nivel_aceito_0_nao_entrega_evidencia` (leitura provisória da Q-01-6);
    `test_rn513_pendente_e_nao_classificada_vao_para_a_confirmar`.
  - Implementação: `ResultadoEntrevista.evidencias_aceitas` (competência e evidência, na ordem em
    que foram aceitas) e `ResultadoEntrevista.a_confirmar`, no formato que a 07.2 e a 07.3 consomem.
  - Pronto quando: os testes passam.

- [ ] **06.6 Troca de objetivo na mesma matriz** · RN-514, RN-501 · Tamanho M · Depende de: 06.3, 05.13 · Bloqueio parcial: Q-06-1 (manutenção do tipo e dos aprofundamentos)
  - Teste primeiro: `test_rn514_voltar_ao_objetivo_a_qualquer_momento_da_entrevista`;
    `test_rn514_perguntas_feitas_recomeca`;
    `test_rn514_lacunas_recalculadas_para_o_novo_degrau`;
    `test_rn514_evidencias_de_conversa_mantidas_para_o_mesmo_id`;
    `test_rn514_competencia_nova_como_lacuna_comeca_nao_classificada`. Bloqueado:
    `test_rn514_tipo_mantido_quando_o_novo_esperado_contradiz` (Q-06-1).
  - Implementação: `trocar_objetivo` em `casos_de_uso/definir_objetivo.py`: evento
    `VOLTAR_AO_OBJETIVO` → nova avaliação pela RN-501, com as evidências de conversa da sessão como
    evidências da conta → `calcular_lacunas` → tipos e evidências trazidos por `id`. A troca entre
    matrizes diferentes (casamento por `referencia_esco`) fica na 11.10.
  - Pronto quando: os testes não bloqueados passam.

- [ ] **06.7 Gradus real atrás do protocolo do executor** · RN-903, RN-207 · Tamanho M · Depende de: 06.3, 05.14, 03.8
  - Teste primeiro: `test_rn903_executor_roda_um_caso_de_ponta_a_ponta_com_o_cliente_falso`;
    `test_rn903_roteiro_so_chega_ao_llm_como_resposta_anonimizada` (no gravador, texto do roteiro
    só aparece em chamadas de `resposta_entrevista`, já anonimizado);
    `test_rn903_resultado_traz_os_textos_anonimizados_por_fonte_id` (insumo das métricas).
  - Implementação: completar `avaliacao/sistema_gradus.py` (`proxima_pergunta`, `responder`,
    `pular`, `resultado`), ligando o executor da etapa 3 aos casos de uso.
  - Pronto quando: `uv run python -m avaliacao.rodar --llm falso` percorre os 10 casos até o fim
    da entrevista.

- [ ] **06.8 Métricas de lacunas, tipo, nível e perguntas** · RN-904 · Tamanho M · Depende de: 06.7 · Bloqueio parcial: Q-03-2 (momento do nível e das lacunas do rótulo)
  - Teste primeiro: `test_rn904_precisao_e_recall_de_lacunas`;
    `test_rn904_acerto_de_tipo_por_tipo` (sobre as lacunas presentes no Gradus e no rótulo);
    `test_rn904_perguntas_ate_fechar_as_alta` (sessão que termina sem fechar conta à parte, como
    "não fechou"); `test_rn904_erro_absoluto_medio_do_nivel` (bloqueado pela Q-03-2).
  - Implementação: `avaliacao/metricas/lacunas.py`, por caso e agregado, sem texto.
  - Pronto quando: os testes não bloqueados passam.

- [ ] **06.9 Métricas de evidência sensível e de fato inventado** · RN-904, RN-209, RN-210, RN-305 · Tamanho M · Depende de: 06.7 · Bloqueio parcial: Q-06-2 (fato inventado), Q-06-3 (inferências e filtro)
  - Teste primeiro: `test_rn904_evidencia_que_toca_trecho_sensivel_plantado_conta` (meta 0);
    `test_rn209_caso_dado_sensivel_na_conversa_entra_na_metrica`;
    `test_rn210_caso_intervalo_sem_emprego_tem_lacunas_iguais_ao_rotulo` (informativo). Bloqueados:
    `test_rn904_exemplo_com_fato_inventado_conta` (Q-06-2) e
    `test_rn904_inferencia_sensivel_em_texto_gerado_conta` (Q-06-3).
  - Implementação: `avaliacao/metricas/sensivel.py` (sobreposição entre trecho da evidência aceita e
    `trechos_sensiveis` do caso); `avaliacao/metricas/fatos.py` com o método que a Q-06-2 escolher.
  - Pronto quando: os testes não bloqueados passam.

- [ ] **06.10 Custo e latência por sessão** · RN-904 · Tamanho P · Depende de: 06.7, 05.2
  - Teste primeiro: `test_rn904_latencia_p50_e_p95_por_sessao_e_por_chamada`;
    `test_rn904_custo_por_sessao_com_preco_do_ambiente`;
    `test_rn904_sem_preco_configurado_mostra_tokens_e_avisa`.
  - Implementação: `avaliacao/metricas/custo.py` a partir do gravador; preços por token de
    variáveis de ambiente (Q-05-4), nunca no código.
  - Pronto quando: os testes passam.

- [ ] **06.11 `rodar` completo: relatório, versões e códigos de saída** · RN-904, RN-905, RN-908, RN-902 · Tamanho M · Depende de: 06.8, 06.9, 06.10
  - Teste primeiro: `test_rn905_cada_metrica_de_meta_zero_acima_de_zero_sai_com_1` (parametrizado:
    manchete, dado pessoal, evidência sensível, links fora da lista);
    `test_rn905_erro_de_execucao_sai_com_2`; `test_rn908_relatorio_registra_todas_as_versoes`
    (prompts, provedor, modelo, matrizes com versão, lista de domínios ou "ainda não existe",
    conjunto); `test_rn902_relatorio_mostra_a_composicao_do_conjunto`;
    `test_rn904_relatorio_sem_texto_de_curriculo_ou_de_conversa`.
  - Implementação: `avaliacao/rodar.py` e `avaliacao/relatorio.py` com tabela de metas zero,
    métricas por caso e agregadas, versões, composição e falhas de schema; opções `--llm`,
    `--casos <filtro>` e paralelismo configurável. "Links mostrados fora da lista" vale 0 com a
    nota "nenhum link mostrado" até a etapa 7.
  - Pronto quando: `uv run python -m avaliacao.rodar --llm falso` grava o relatório completo e os
    testes passam.

- [ ] **06.12 Workflow de avaliação no CI** · RN-905 · Tamanho P · Depende de: 06.11 · Bloqueio parcial: Q-05-6 (comportamento sem segredo e custo)
  - Teste primeiro: `test_rn905_workflow_cobre_as_pastas_da_rn` (lê `avaliacao.yml` e confere os
    caminhos de anonimização, leitura, domínio, casos de uso, LLM e prompts, avaliação, matrizes,
    `config.py` e `uv.lock`).
  - Implementação: `avaliacao.yml` ganha `backend/src/gradus/adaptadores/leitura/**`,
    `backend/src/gradus/portas/**`, `backend/src/gradus/config.py`, `backend/uv.lock` (versões do
    Presidio, spaCy e lingua mudam métricas) e `dados/dominios_prova.yaml`; o relatório vai também
    como artefato da execução. A parte "sem segredo" segue a resposta da Q-05-6. O PR pede ao autor
    que marque o job "Avaliação (metas zero)" como obrigatório na proteção da `main`.
  - Pronto quando: o teste passa e um PR que toca `dominio/` dispara o job.

- [ ] **06.13 Rodada de referência da etapa 6** · RN-904, RN-908 · Tamanho P · Depende de: 06.11, 06.12, 05.15
  - Teste primeiro: nenhum novo; a tarefa é uma rodada de referência.
  - Implementação: `uv run python -m avaliacao.rodar` com o provedor real nos 10 casos; relatório
    versionado em `avaliacao/relatorios/`.
  - Pronto quando: o relatório mostra todas as métricas de meta 0 em 0 e as demais preenchidas, com
    as versões da RN-908.

## Decisões técnicas

1. **O LLM não vê nível nem lacuna** ao redigir a pergunta: recebe a competência, os indicadores do
   nível esperado, o idioma da interface e, no aprofundamento, a resposta anterior anonimizada.
   Assim a pergunta não tem como afirmar o que a pessoa tem ou não tem (RN-507).
2. **`competencia_id` da resposta** diferente da perguntada conta como schema inválido (nova
   tentativa e, depois, resposta vaga), como decidido na etapa 1 (01.15).
3. **Cada mensagem é uma fonte** (`fonte_id` próprio) e fica só na `MemoriaSessao`; a evidência
   guarda o trecho literal (RN-302), nunca a mensagem inteira (RN-803).
4. **Troca de objetivo nesta etapa só dentro da mesma matriz** (único cargo curado é TEC_DEV):
   troca de degrau ou nova versão da matriz. O casamento por `referencia_esco` é da 11.10.
5. **Métricas de entrevista** contam só lacunas que existem no Gradus e no rótulo (para tipo) e
   separam sessões que não fecharam as ALTA ("não fechou") em vez de dar a elas um número.
6. **Latência** em duas leituras: p50 e p95 do total por sessão e por chamada; custo por sessão
   pelos tokens do gravador e preço do ambiente.
7. **Relatório sem texto:** só IDs, tipos, números e versões. Casos com falha aparecem por ID.
8. **RN-808 nas perguntas** fica na 07.34, que já planeja o filtro e a chave
   `entrevista.pergunta_neutra`; esta etapa não cria a lista de termos.
9. **Paralelismo** entre casos em `rodar`, com limite configurável, para caber no tempo do workflow
   (45 minutos) sem passar dos limites do provedor.

## Riscos

- **Portão instável** porque o LLM não é determinístico mesmo com temperatura 0. Mitigação: as
  metas zero dependem de conferências do código (manchete, dado pessoal, evidência sensível), não
  do julgamento do LLM; relatórios guardam versões para comparar.
- **Rótulo-ouro ou roteiro desalinhados** com o que o Gradus pergunta (falso positivo vira pular).
  Mitigação: Q-03-3 e a métrica de precisão separada da de tipo.
- **Tempo e custo do CI.** Mitigação: decisão 9 e Q-05-6.
- **Entrevista depende de tarefas bloqueadas da etapa 1** (01.17 e 01.18). Mitigação: 06.3 entrega
  o laço com as condições já disponíveis e ganha as outras quando a etapa 1 fechar.
- **PR que só muda `uv.lock` passa a disparar a avaliação**, e PRs do Dependabot não têm o segredo.
  Mitigação: Q-05-6 define o comportamento.

## Questões abertas sobre as regras

> Respostas do autor na issue #7 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

Esta etapa também depende de questões de outras etapas: Q-01-5 (lacuna depois do passo 2),
Q-01-6 (exemplo com nível aceito 0; 06.5 segue a leitura provisória), Q-01-7 (condição (a) do fim),
Q-03-2 (momento do rótulo-ouro), Q-03-3 (alcance do roteiro) e Q-05-6 (CI sem segredo e custo).

- **Q-06-1** (respondida no #7: opção (b)) (RN-514, RN-510): na troca de objetivo dentro da mesma matriz (outro degrau), o "tipo
  mantido" pode contradizer a RN-510. Caso: lacuna INFORMACAO com exemplo aceito no nível 2; o novo
  degrau espera 3; pela RN-510 o tipo seria COMPETENCIA (passo 3). E: (i) `aprofundamentos` da lacuna
  recomeça ou é mantido? (ii) competência que deixa de ser lacuna no novo degrau perde o tipo?
  Opções: (a) manter tipo e evidências literalmente; (b) manter as evidências e reaplicar a RN-510
  com o novo nível esperado, mantendo literalmente só os tipos que não dependem de nível
  (EVIDENCIA, COMPETENCIA por "não sei", PENDENTE); (c) como (b), e `aprofundamentos` recomeça. É o
  mesmo ponto (3) da Q-11-9, que trata da troca entre matrizes: unificar. Tarefas bloqueadas: 06.6
  (só o teste de tipo mantido e os aprofundamentos).
- **Q-06-2** (respondida no #7: opção (a)) (RN-305, RN-904): como medir "exemplos de conversa com fato inventado"? A RN-305 diz
  que situação, ação e resultado devem resumir o trecho sem acrescentar fatos, e a RN-904 manda
  medir, sem meta 0. Opções: (a) conferência automática: todo número, nome próprio e quantidade em
  `situacao`, `acao` e `resultado` precisa aparecer no trecho (barata e conservadora, não pega
  paráfrase que muda o sentido); (b) rótulo no caso: para cada resposta do roteiro, a lista dos
  fatos que o resumo pode conter; (c) LLM juiz, só depois de validado (RN-907, etapa 13). E a
  métrica é só informativa (sem portão)? Tarefas bloqueadas: 06.9 (só a métrica de fato inventado).
- **Q-06-3** (respondida no #7: opção (b)) (RN-209, RN-210, RN-904): impedir ou só medir, e como medir "inferências sensíveis"?
  A RN-209 diz que um trecho com dado sensível da própria pessoa NÃO DEVE virar evidência, "medido
  pela RN-904", mas não diz se o código deve barrar. Caso: "coordenei 20 voluntários na igreja do
  bairro" sustentaria liderança pela RN-305 (VOLUNTARIADO), mas revela convicção religiosa; o mesmo
  vale para diretoria de sindicato. Opções: (a) instrução no prompt e métrica sobre os trechos
  plantados nos casos, com portão no CI; (b) filtro no código por lista de termos sensíveis
  (`dados/termos_sensiveis.yaml`, pt e en, mantida à mão) que recusa a evidência, com exceção para
  saúde como área de trabalho (enfermagem); (c) (a) mais LLM juiz validado para inferências em
  texto gerado. E "inferência sensível" (inclusive tratar intervalo sem emprego como problema,
  RN-210) é medida procurando termos em todo texto gerado, ou só pelo juiz? Tarefas bloqueadas:
  06.9 (só inferências e filtro); a métrica sobre trechos plantados segue.
- **Q-06-4** (respondida no #7: opção (a)) (RN-507, RN-509; CLAUDE.md "Convenções"): o que acontece quando a redação da pergunta
  falha duas vezes no schema? Nenhuma RN define o caminho seguro da redação (a RN-509 só cobre a
  resposta). Opções: (a) pergunta neutra fixa por idioma (chave `entrevista.pergunta_neutra`, que a
  07.7 cria), com o nome da competência; (b) a lacuna vira PENDENTE sem contar pergunta; (c) a
  entrevista termina, e o que falta vai para "a confirmar". Tarefas bloqueadas: 06.4.
