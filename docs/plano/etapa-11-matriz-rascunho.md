# Etapa 11 — Matriz rascunho e mudança de área

> Origem: CLAUDE.md, "Ordem de implementação", item 11.
> Status: PENDENTE

## Objetivo

A pessoa pode escrever qualquer cargo-alvo: o código sugere ocupações das cópias locais, ela confirma
uma, e o sistema usa a matriz curada equivalente ou gera uma matriz rascunho validada, que ela pode
editar e que aparece rotulada em toda tela e exportação. Mudanças de área, inclusive para cargo sem
matriz curada, usam só a matriz do alvo e têm casos de teste próprios no conjunto de avaliação.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-103 | Cargo-alvo sem matriz curada usa matriz rascunho | sim |
| RN-104 | Tipo de transição com alvo rascunho ou cargo atual em texto livre; tipo não muda cálculo | parcial (derivação base na etapa 1) |
| RN-105 | Rascunho com textos em pt e en | parcial (etapas 2, 9 e 10) |
| RN-204 | Texto da pessoa (cargo digitado, nome de competência adicionada) anonimizado antes do LLM | parcial (anonimizador na etapa 4) |
| RN-205 | Falha do anonimizador bloqueia a sugestão de ocupações e a edição do rascunho | parcial (etapa 4) |
| RN-207 | Mensagens da etapa 2 passam pelo anonimizador | parcial (etapa 4) |
| RN-402 | Busca lexical, até `MAX_OCUPACOES_SUGERIDAS`, LLM só reordena, confirmação, equivalência com cargo curado | sim (busca base na 10.1) |
| RN-403 | Limites da RN-403 aplicados ao rascunho conforme a Q-11-8 | parcial (curadas nas etapas 2 e 10) |
| RN-404 | Validação do rascunho, com `referencia_esco` conferida na cópia local | sim (curadas nas etapas 2 e 10) |
| RN-406 | Geração, validação, novas tentativas e erro com sugestão de cargo curado | sim |
| RN-407 | Rótulo em toda tela e exportação, edição pela pessoa, rascunho só na conta | sim |
| RN-408 | Rascunho sem requisitos formais; aviso no lugar do bloco | sim (curadas nas etapas 7 e 10) |
| RN-409 | Avaliação só com a matriz do alvo; evidência de qualquer área conta | sim |
| RN-410 | `matriz_id` e `matriz_versao` do rascunho registrados | parcial (etapas 2, 6 e 12) |
| RN-501 | Avaliação contra matriz rascunho | parcial (etapas 5 e 6) |
| RN-503 | Lacunas recalculadas quando a pessoa edita o rascunho | parcial (etapa 1) |
| RN-514 | Troca de objetivo entre matrizes diferentes, por `id` e por `referencia_esco` | parcial (troca na mesma matriz na etapa 6) |
| RN-601 | Aviso de matriz rascunho no início do plano | parcial (template na etapa 7) |
| RN-605 | Tipos de prova do rascunho vêm de `dados/tipos_prova_padrao.yaml` | parcial (etapa 7) |
| RN-613 | Exportação com o rótulo de rascunho | parcial (etapa 7) |
| RN-803, RN-805, RN-806 | Rascunho guardado na conta, apagado com ela e incluído em "baixar meus dados" | parcial (etapa 8) |
| RN-808 | Explicação das ocupações e textos do rascunho passam pela lista de termos proibidos | parcial (etapa 7) |
| RN-811 | Mapa de lacunas com o rótulo de rascunho | parcial (etapa 9) |
| RN-812, RN-813 | Textos novos em pt-BR e en; telas novas em WCAG 2.2 AA | parcial (etapa 9) |
| RN-814 | Geração e edição do rascunho respeitam a pausa por custo | parcial (etapa 8 ou 9) |
| RN-901, RN-902, RN-903 | `MIN_CASOS_MUDANCA_AREA` e `MIN_CASOS_RASCUNHO` casos sintéticos, com personas | parcial (etapas 3 e 10) |
| RN-904, RN-905, RN-908 | Métricas separadas para mudança de área e rascunho; versão do prompt do rascunho no relatório | parcial (etapas 6, 10 e 13) |

## Depende de

- Etapa 10: busca nas cópias locais (10.1, de que dependem 11.1 a 11.7); as seis matrizes curadas
  (10.15), para os casos de mudança de área (11.13).
- Etapa 2: validador de matriz, porta `References` e cópias locais. A ESCO precisa trazer habilidades
  e a ligação ocupação–habilidade; se não trouxer, a 11.3 estende `download_references.py` (RN-405).
- Etapa 4: anonimizador.
- Etapa 5: adaptador de LLM com schema, nova tentativa e versão de prompt.
- Etapa 5: avaliação contra a matriz (RN-501, tarefa 05.13).
- Etapa 6: máquina de estados na etapa OBJETIVO, RN-514 dentro da mesma matriz (06.6),
  `evaluation.run` completo.
- Etapa 7: template do plano, RN-605, exportação (RN-613), filtro de termos proibidos (RN-808).
- Etapa 8: persistência por conta, exclusão, "baixar meus dados" e limites da demo.
- Etapa 9: telas de objetivo, lacunas, entrevista, plano e exportação; i18n; checagem de acessibilidade.

## Entregáveis

- `backend/src/gradus/use_cases/set_goal.py`: sugestão e confirmação de ocupação.
- `backend/src/gradus/use_cases/gerar_matriz_rascunho.py` e `editar_matriz_rascunho.py` (novos).
- `backend/src/gradus/domain/matrix.py`: regras do rascunho (RN-406, RN-407, RN-408).
- `backend/src/gradus/adapters/llm/prompts/`: `reordenar_ocupacoes`, `matriz_rascunho` e
  `indicadores_competencia_adicionada`, versionados.
- `backend/src/gradus/adapters/persistence/`: tabela do rascunho por conta e migração Alembic.
- `backend/src/gradus/config.py`: `MAX_OCUPACOES_SUGERIDAS`, `MAX_TENTATIVAS_RASCUNHO`,
  `MIN_CASOS_MUDANCA_AREA`, `MIN_CASOS_RASCUNHO` (os que ainda não existirem).
- `dados/tipos_prova_padrao.yaml`.
- `frontend/src/`: telas de cargo em texto livre e de edição do rascunho; chaves em `pt-BR.json` e `en.json`.
- `backend/evaluation/data/`: casos de mudança de área e de rascunho.

## Tarefas

Cada tarefa vira um branch `etapa-11/<slug>` e um PR. Ordem de execução de cima para baixo.

- [ ] **11.1 Sugestão de ocupações para cargo em texto livre** · RN-402, RN-204, RN-205, RN-207, RN-808, RN-814 · Tamanho M · Depende de: 10.1, etapas 4 e 5
  - Teste primeiro: `test_rn402_busca_devolve_no_maximo_max_ocupacoes_sugeridas`;
    `test_rn402_busca_cobre_esco_pt_esco_en_e_cbo`; `test_rn402_llm_so_reordena_resultados_da_busca`
    (LLM falso que devolve código fora da lista, ou omite um: o código descarta a reordenação e mantém
    a ordem lexical); `test_rn207_cargo_digitado_passa_pelo_anonimizador_antes_do_llm`;
    `test_rn205_falha_do_anonimizador_nao_chama_llm_na_sugestao`.
  - Implementação: `set_goal.sugerir_ocupacoes(texto, idioma)`, com a busca da 10.1;
    `MAX_OCUPACOES_SUGERIDAS` em `config.py`; prompt `reordenar_ocupacoes` que recebe só o texto
    anonimizado e os resultados e devolve, por schema, a ordem dos códigos e uma explicação curta,
    filtrada pela RN-808.
  - Pronto quando: `uv run pytest -k "rn402 or rn207 or rn205"` passa; `uv run lint-imports` passa.

- [ ] **11.2 Confirmação da ocupação e matriz curada equivalente** · RN-402, RN-103 · Tamanho M · Depende de: 11.1, etapa 6
  - Teste primeiro: `test_rn402_etapa_so_avanca_com_ocupacao_confirmada` (sessão continua em
    OBJETIVO); `test_rn402_ocupacao_fora_das_sugestoes_e_recusada`;
    `test_rn402_ocupacao_com_mesmas_referencias_usa_matriz_curada`;
    `test_rn103_ocupacao_sem_cargo_curado_segue_para_rascunho`.
  - Implementação: `set_goal.confirmar_ocupacao(codigo)`; as sugestões mostradas ficam no
    estado da sessão; a resolução para matriz curada usa as `referencias` das matrizes de `dados/matrizes/`.
  - Bloqueio: Q-11-1 (só a regra de equivalência e o teste correspondente).
  - Pronto quando: os testes passam com portas falsas.

- [ ] **11.3 Geração do rascunho pelo LLM** · RN-406, RN-105, RN-204, RN-408, RN-814 · Tamanho M · Depende de: 11.2, etapa 5
  - Teste primeiro: `test_rn406_entrada_do_llm_tem_so_ocupacao_dimensoes_e_escala` (o prompt montado
    não contém texto da pessoa: nem o cargo digitado, nem currículo, nem mensagens);
    `test_rn406_ocupacao_confirmada_traz_descricao_e_habilidades_da_copia_local`;
    `test_rn105_rascunho_tem_textos_em_pt_e_en`; `test_rn408_schema_do_rascunho_nao_tem_requisitos_formais`.
  - Implementação: prompt `matriz_rascunho` versionado; schema Pydantic da saída (competências com
    nome e descrição pt/en, importância, indicadores 1 a 4, `referencia_esco` ou marca transversal,
    degraus e nível esperado), sem campo de requisitos formais; temperatura 0. Se a cópia local não
    tiver habilidades e ligação ocupação–habilidade, estender `backend/scripts/download_references.py`
    e rodá-lo (nunca editar `dados/referencias/` à mão).
  - Bloqueio: Q-11-2 (ocupação só da CBO), Q-11-6 (degraus do rascunho).
  - Pronto quando: os testes passam com LLM falso.

- [ ] **11.4 Validação do rascunho, novas tentativas e erro** · RN-404, RN-406, RN-408, RN-403 · Tamanho M · Depende de: 11.3
  - Teste primeiro: `test_rn406_referencia_esco_inexistente_reprova_rascunho`;
    `test_rn406_competencia_transversal_sem_referencia_e_aceita`;
    `test_rn406_tenta_de_novo_ate_max_tentativas_rascunho`;
    `test_rn406_apos_ultima_falha_mostra_erro_e_sugere_cargo_curado`;
    `test_rn408_rascunho_sempre_sem_requisitos_formais`;
    `test_rn404_rascunho_valido_tem_fonte_rascunho_e_curadoria_vazia`.
  - Implementação: `domain/matriz.validar_rascunho(matriz, codigos_esco_existentes)`, pura (o caso de
    uso passa o conjunto de códigos lido da porta `References`); laço de tentativas em
    `gerar_matriz_rascunho`; o código monta `requisitos_formais = []`, `curadoria = None` e
    `fonte = RASCUNHO`. Descartes contados nas métricas, sem texto.
  - Bloqueio: Q-11-3 (marca de dimensão transversal e ligação com a ocupação), Q-11-4 (contagem das
    tentativas), Q-11-5 (cargo curado mais próximo).
  - Pronto quando: os testes passam; `uv run mypy src` passa.

- [ ] **11.5 Tipos de prova padrão para rascunho** · RN-605 · Tamanho P · Depende de: etapa 7
  - Teste primeiro: `test_rn605_rascunho_usa_tipos_de_prova_padrao`;
    `test_rn605_tipos_prova_padrao_tem_nome_e_descricao_em_pt_e_en`.
  - Implementação: `dados/tipos_prova_padrao.yaml` com tipos genéricos, independentes de área, em PR
    próprio e com revisão do autor (se a etapa 7 já criou o arquivo, a tarefa só acrescenta o teste do
    rascunho). O código preenche `tipos_prova` do rascunho com esse arquivo; o LLM não escolhe.
  - Pronto quando: os testes passam; autor fez o merge.

- [ ] **11.6 Rascunho guardado só na conta da pessoa** · RN-407, RN-410, RN-803, RN-805, RN-806 · Tamanho M · Depende de: 11.4, etapa 8
  - Teste primeiro: `test_rn407_rascunho_so_e_lido_pela_conta_dona`;
    `test_rn407_nenhum_caminho_grava_rascunho_em_dados_matrizes` (teste de arquitetura: o adaptador de
    matrizes curadas não tem método de escrita); `test_rn410_plano_com_rascunho_registra_matriz_id_e_versao`;
    `test_rn805_excluir_conta_apaga_rascunhos`; `test_rn806_baixar_meus_dados_inclui_rascunhos`.
  - Implementação: tabela do rascunho por conta e migração Alembic; `MatrixRepository` devolve a
    curada do YAML e o rascunho do banco, sempre filtrando pela conta.
  - Pronto quando: `uv run alembic upgrade head` aplica a migração; os testes passam.

- [ ] **11.7 Edição do rascunho pela pessoa** · RN-407, RN-503, RN-204, RN-205, RN-207 · Tamanho M · Depende de: 11.6
  - Teste primeiro: `test_rn407_competencia_adicionada_fica_marcada_e_sem_referencia_esco`;
    `test_rn407_indicadores_invalidos_duas_vezes_nao_adicionam_competencia`;
    `test_rn207_nome_da_competencia_adicionada_passa_pelo_anonimizador`;
    `test_rn407_remover_competencia_e_mudar_importancia_e_nivel_esperado`;
    `test_rn503_editar_nivel_esperado_recalcula_lacunas`;
    `test_rn407_edicao_respeita_limites_de_competencias`.
  - Implementação: `use_cases/editar_matriz_rascunho.py`; prompt `indicadores_competencia_adicionada`
    (recebe o nome e a descrição anonimizados); o código valida o schema e revalida o rascunho.
  - Bloqueio: Q-11-8 (limites após edição e versão do rascunho).
  - Pronto quando: os testes passam.

- [ ] **11.8 Plano e exportação com matriz rascunho** · RN-407, RN-408, RN-601, RN-613, RN-812 · Tamanho M · Depende de: 11.6, etapa 7
  - Teste primeiro: `test_rn601_plano_de_rascunho_comeca_pelo_aviso_de_rascunho`;
    `test_rn408_plano_de_rascunho_mostra_aviso_no_lugar_dos_requisitos` (texto pt-BR exato da RN-408);
    `test_rn613_exportacao_pdf_e_markdown_de_rascunho_traz_rotulo`;
    `test_rn407_plano_de_rascunho_registra_matriz_rascunho_verdadeiro`.
  - Implementação: template do plano e exportação da etapa 7; rótulo da RN-407 e aviso da RN-408 como
    chaves de tradução.
  - Bloqueio: Q-11-11 (só os textos em inglês).
  - Pronto quando: os testes passam; o PDF e o Markdown de um plano de rascunho sintético mostram o rótulo.

- [ ] **11.9 Mudança de área** · RN-409, RN-104, RN-501 · Tamanho M · Depende de: 11.4, etapa 6
  - Teste primeiro: `test_rn409_avaliacao_envia_ao_llm_so_a_matriz_do_alvo`;
    `test_rn409_evidencia_de_outra_area_sustenta_indicador_do_alvo` (matrizes de teste em `tests/`;
    LLM falso cita indicador da matriz-alvo com evidência de outra área; nível aceito pela RN-304);
    `test_rn409_evidencia_que_nao_sustenta_indicador_do_alvo_nao_conta`;
    `test_rn104_alvo_rascunho_deriva_tipo_de_transicao`;
    `test_rn104_tipo_de_transicao_nao_muda_lacunas_nem_horas` (Hypothesis: mesmas entradas com tipos
    diferentes dão as mesmas lacunas, prioridades e horas).
  - Implementação: sobretudo testes; área do rascunho e derivação do tipo conforme a Q-11-7.
  - Bloqueio: Q-11-7 (só a derivação com alvo rascunho ou cargo atual em texto livre).
  - Pronto quando: os testes passam.

- [ ] **11.10 Mudança de objetivo entre matrizes diferentes** · RN-514 · Tamanho M · Depende de: 11.6, etapa 6
  - Teste primeiro: `test_rn514_tipo_e_evidencia_mantidos_por_mesmo_id_entre_matrizes`;
    `test_rn514_tipo_e_evidencia_mantidos_por_mesma_referencia_esco` (curada → rascunho e volta);
    `test_rn514_referencia_esco_vazia_nao_casa`; `test_rn514_perguntas_feitas_recomeca`.
  - Implementação: estender a troca de objetivo da etapa 6 para matrizes diferentes.
  - Bloqueio: Q-11-9 (semântica do casamento por `referencia_esco`) e Q-10-7 (IDs entre matrizes).
  - Pronto quando: os testes passam.

- [ ] **11.11 Frontend: cargo em texto livre, sugestões e confirmação** · RN-402, RN-406, RN-812, RN-813 · Tamanho M · Depende de: 11.2, 11.4, etapa 9
  - Teste primeiro: `test_rn402_api_sugere_ocupacoes_e_aceita_so_confirmacao_entre_elas` (FastAPI);
    testes de componente "RN-402: mostra só as ocupações devolvidas pela API" e "RN-406: erro do
    rascunho mostra a sugestão de cargo curado".
  - Implementação: rotas na `api/`; tela de objetivo com campo de texto livre, lista de sugestões,
    confirmação e erro; chaves pt-BR e en.
  - Pronto quando: `uv run pytest -k rn402` e os testes, o lint e o build do frontend passam; a
    checagem de acessibilidade da etapa 9 passa nas telas novas.

- [ ] **11.12 Frontend: rótulo em toda tela e edição do rascunho** · RN-407, RN-811, RN-812, RN-813 · Tamanho M · Depende de: 11.7, 11.8, 11.11
  - Teste primeiro: `test_rn407_api_marca_fonte_rascunho_em_toda_resposta_com_a_matriz`; teste de
    componente "RN-407: rótulo aparece em objetivo, lacunas, entrevista, plano e exportação".
  - Implementação: componente único de rótulo usado em todas as telas que recebem matriz; tela de
    edição (remover e adicionar competência, mudar importância e nível esperado).
  - Pronto quando: os testes, o lint e o build do frontend passam; checagem de acessibilidade passa.

- [ ] **11.13 Casos de mudança de área** · RN-901, RN-902, RN-903, RN-409, RN-104 · Tamanho G (a RN-902 exige `MIN_CASOS_MUDANCA_AREA` casos de uma vez; conjunto parcial reprova o teste de composição) · Depende de: 11.9, 10.15, etapa 3
  - Teste primeiro: `test_rn902_conjunto_tem_min_casos_mudanca_area`;
    `test_rn104_caso_de_mudanca_de_area_tem_tipo_mudanca_area_no_rotulo`.
  - Implementação: casos sintéticos com cargo atual em outra área (TECNOLOGIA ↔ ENFERMAGEM e OUTRA →
    curado), alvo curado, metade pt e metade en; ao menos um com evidência de outra área que sustenta
    indicador do alvo e um em que não sustenta; rótulo-ouro e persona como no protocolo da etapa 10;
    revisão do autor.
  - Bloqueio: Q-11-12 (só a contagem, se casos puderem valer em mais de uma categoria).
  - Pronto quando: `uv run pytest -k rn902` passa; `uv run python -m evaluation.run` sem meta 0
    acima de 0; autor fez o merge.

- [ ] **11.14 Casos com cargo-alvo sem matriz curada** · RN-901, RN-902, RN-903, RN-406 · Tamanho G (mesmo motivo da 11.13, com `MIN_CASOS_RASCUNHO`) · Depende de: 11.4, 11.6, etapa 3
  - Teste primeiro: `test_rn902_conjunto_tem_min_casos_rascunho`;
    `test_rn902_caso_rascunho_aponta_ocupacao_existente_na_copia_local`.
  - Implementação: ocupações-alvo escolhidas com `consultar_referencias.py` (códigos só das cópias
    locais); currículos e personas sintéticos; rótulo-ouro no formato que a Q-11-10 definir.
  - Bloqueio: Q-11-10 (formato do rótulo-ouro com matriz gerada) e Q-11-12.
  - Pronto quando: como na 11.13.

- [ ] **11.15 Avaliação com mudança de área e rascunho** · RN-904, RN-905, RN-908 · Tamanho M · Depende de: 11.13, 11.14
  - Teste primeiro: `test_rn904_relatorio_separa_mudanca_de_area_e_rascunho`;
    `test_rn908_relatorio_registra_versao_do_prompt_do_rascunho`;
    `test_rn904_tentativas_e_falhas_do_rascunho_contadas_sem_texto`.
  - Implementação: `evaluation/run.py` inclui os casos novos em todas as métricas da RN-904, com
    quebra por categoria; para rascunho, registra versão do prompt e código da ocupação.
  - Pronto quando: `uv run python -m evaluation.run` grava relatório com as categorias novas e nenhuma
    métrica de meta 0 acima de 0.

## Decisões técnicas

- **Erros do rascunho no log.** Se o rascunho reaproveitar o schema e o caminho de erros da 02.2
  (`MatrixFileError`), só o `code` vai para log: o rascunho tem competência adicionada pela
  pessoa e texto escrito pelo LLM (RN-407), e um ID ou chave dele não é conteúdo do repositório
  como o de uma matriz curada (RN-804).
- **LLM só reordena:** a reordenação é aceita só se for uma permutação exata dos códigos devolvidos
  pela busca; qualquer outra saída é descartada e vale a ordem lexical.
- **Geração com temperatura 0**, como a RN-501, para reduzir variação entre rodadas.
- **Um rascunho por (conta, ocupação, versão do prompt)**, reaproveitado se a pessoa confirmar a
  mesma ocupação de novo (mantém as edições e evita custo; RN-814).
- **Identificador do rascunho** gerado pelo código (prefixo `RASCUNHO_` e UUID), nunca pelo LLM;
  versão inteira crescente, conforme a Q-11-8.
- **Validação pura no domínio**, recebendo o conjunto de códigos ESCO existentes; o caso de uso faz a
  leitura pela porta `References`.
- **Casos de uso novos** `gerar_matriz_rascunho` e `editar_matriz_rascunho`, chamados por
  `set_goal`.
- **Toda resposta da API que carrega matriz informa a `fonte`**, para o frontend rotular sem lógica própria.

## Riscos

- **Competências genéricas ou inventadas no rascunho.** Mitigação: `referencia_esco` conferida na
  cópia local, validação, rótulo "gerada por IA" e edição pela pessoa.
- **Texto da pessoa no prompt do rascunho.** Mitigação: teste da 11.3 sobre o prompt montado e revisão
  do `guardiao-privacidade`.
- **Avaliação instável**, porque o rascunho varia entre rodadas. Mitigação: temperatura 0, rascunho
  reaproveitado e Q-11-10.
- **Cópia local sem habilidades da ESCO.** Mitigação: 11.3 estende o script de coleta (RN-405).
- **Rótulo esquecido em alguma tela.** Mitigação: `fonte` em toda resposta e componente único (11.12).
- **Sobreposição com as etapas 6, 7 e 9** (RN-514, RN-605 e telas). Mitigação: cada tarefa diz o que
  reaproveita; se a outra etapa já entregou, a tarefa só acrescenta o caso de rascunho.

## Questões abertas sobre as regras

> Respostas do autor na issue #12 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

- **Q-11-1** (RN-402): "Se a ocupação confirmada tem as mesmas referências de um cargo curado, vale a
  matriz curada." A ocupação confirmada tem um código (ESCO ou CBO); a matriz curada tem vários. O que
  é "as mesmas referências"? Opções: (a) o código da ocupação está entre as `referencias` do mesmo
  sistema na matriz; (b) igualdade de todos os códigos (quase nunca ocorre); (c) (a) mais uma
  correspondência ESCO–CBO, se houver fonte oficial nas cópias locais. E se duas matrizes curadas
  tiverem o mesmo código? (i) o validador proíbe código repetido entre matrizes curadas; (ii) a pessoa
  escolhe entre elas; (iii) vale a primeira pela ordem. Tarefas bloqueadas: 11.2 (equivalência) e,
  na resposta (i), uma checagem nova nas matrizes da etapa 10.
- **Q-11-2** (RN-406, RN-402): o rascunho é gerado "a partir da ocupação confirmada (descrição e
  habilidades da cópia local)" e cada competência precisa de `referencia_esco`. Se a pessoa confirmar
  uma ocupação que só existe na CBO, de onde vêm as habilidades e as referências ESCO? Opções:
  (a) só ocupação ESCO gera rascunho; resultado só da CBO serve para achar cargo curado; (b) ocupação
  da CBO gera rascunho só com competências transversais; (c) as competências podem citar habilidades
  ESCO achadas por busca lexical na cópia local, mesmo sem ligação com a ocupação; (d) usar uma
  correspondência CBO–ESCO, se houver fonte oficial nas cópias locais. Tarefas bloqueadas: 11.3 e 11.4
  (só para ocupações da CBO).
- **Q-11-3** (RN-406, seção 4): como se marca uma competência "como dimensão transversal"? O modelo
  tem `referencia_esco: str | None` e `adicionada_pela_pessoa`, mas nenhum campo para isso. Opções:
  (a) `referencia_esco = None` e `adicionada_pela_pessoa = false` significa transversal; (b) campo
  novo `dimensao_transversal` com uma das cinco dimensões do glossário; (c) valor reservado em
  `referencia_esco`. E a `referencia_esco` precisa ser habilidade **ligada à ocupação confirmada** ou
  basta existir na cópia local? Tarefas bloqueadas: 11.4 (marca e conferência).
- **Q-11-4** (RN-406, CLAUDE.md "Convenções"): "o LLM tenta de novo até `MAX_TENTATIVAS_RASCUNHO`
  vezes". Com o valor 2, são 2 tentativas no total ou 1 + 2 = 3? E a nova tentativa genérica por
  schema inválido (CLAUDE.md) conta dentro desse limite ou é separada? Opções: (a) 2 no total,
  contando schema inválido e validação reprovada; (b) 1 + 2, contando os dois tipos de falha;
  (c) schema inválido com sua própria nova tentativa, e `MAX_TENTATIVAS_RASCUNHO` só para reprovação
  na RN-404. Tarefas bloqueadas: 11.4 (`test_rn406_tenta_de_novo_ate_max_tentativas_rascunho`).
- **Q-11-5** (RN-406, RN-402): depois da última falha, a etapa "sugere o cargo curado mais próximo
  pela busca da RN-402", mas essa busca procura ocupações nas cópias da ESCO e da CBO, não cargos
  curados. Como achar o "mais próximo"? Opções: (a) a mesma busca lexical aplicada ao texto digitado
  contra os nomes pt e en dos cargos curados; (b) os resultados da busca da RN-402 convertidos em cargo
  curado pelas `referencias`; (c) mostrar todos os cargos curados. E se nenhum tiver pontuação acima
  de zero? Tarefas bloqueadas: 11.4 (só o erro) e 11.11 (só a tela de erro).
- **Q-11-6** (RN-406, RN-401, glossário): quantos degraus tem um rascunho e com que nomes? A RN-401
  exige degrau-alvo, a ESCO não traz escada e a RN-102 só fala de nomes reais para enfermagem curada.
  Opções: (a) degrau único sempre; (b) o LLM propõe degraus (nomes sem fonte); (c) conjunto fixo de
  degraus genéricos, com nomes definidos pelo autor nos arquivos de tradução. Tarefas bloqueadas: 11.3
  (schema), 11.7 e 11.14.
- **Q-11-7** (RN-104, seção 4): qual a `area` de uma matriz rascunho e como se deriva o tipo de
  transição quando o alvo é rascunho? Pela RN-104, cargo atual na área OUTRA sempre dá MUDANCA_AREA,
  até para quem sobe de nível no mesmo cargo fora de tecnologia e enfermagem. Opções: (a) rascunho
  sempre OUTRA, e vale a RN-104 literal; (b) a pessoa escolhe a área ao confirmar a ocupação; (c) área
  derivada do grupo da ocupação por uma tabela mantida à mão, com fonte. E "mesmo cargo" com cargo
  atual em texto livre: (i) nunca é SUBIR_NIVEL; (ii) compara o texto normalizado; (iii) a pessoa
  indica. Tarefas bloqueadas: 11.9 (só `test_rn104_alvo_rascunho_deriva_tipo_de_transicao`).
- **Q-11-8** (RN-407, RN-403, RN-410): quando a pessoa edita o rascunho, (1) valem os limites
  `MIN_COMPETENCIAS_MATRIZ` e `MAX_COMPETENCIAS_MATRIZ` e o "ao menos um indicador por nível"?
  (2) cada edição gera nova `matriz_versao`? (3) editar depois de o plano existir altera o plano na
  hora ou só no próximo check-in (RN-410)? Opções para (1): (a) todos os limites valem e a edição que
  os quebra é recusada; (b) valem só os de schema, sem mínimo e máximo; (c) a pessoa pode sair dos
  limites com aviso. Tarefas bloqueadas: 11.7.
- **Q-11-9** (RN-514): o casamento "pela mesma `referencia_esco`" precisa de regras de borda.
  (1) `None` nunca casa com `None`? (2) Se duas competências antigas casam com uma nova (ou o
  contrário), qual tipo vale? (3) O tipo é mantido mesmo quando o novo `nivel_esperado` o contradiz
  (por exemplo, INFORMACAO mantido com nível aceito abaixo do novo esperado, que pela RN-510 seria
  COMPETENCIA)? (4) A evidência de conversa carrega `indicador_id` da matriz antiga; na nova, pela
  RN-304, indicador de outra competência vale 0. Ela é reavaliada pela RN-501 contra os indicadores
  novos? Opções: (a) manter tipo e evidência literalmente; (b) manter a evidência, reavaliar o nível
  pela RN-501 e reaplicar a RN-510 para recalcular o tipo; (c) manter só tipos que não dependem de
  nível (EVIDENCIA, COMPETENCIA por declaração, PENDENTE). Tarefas bloqueadas: 11.10 e 12.8.
- **Q-11-10** (RN-902, RN-904): o rótulo-ouro traz competências, níveis e lacunas por
  `competencia_id`, mas o rascunho é gerado em tempo de execução, com IDs que podem variar. Como medir
  precisão e recall de lacunas nos casos de rascunho? Opções: (a) congelar, por caso, um rascunho
  revisado pelo autor e avaliar o resto do fluxo contra ele, medindo a geração só pela validação da
  RN-404; (b) rótulo-ouro por `referencia_esco`; (c) nos casos de rascunho, só as métricas de meta 0 e
  a nota do juiz. Tarefas bloqueadas: 11.14 (formato do rótulo) e parte da 11.15.
- **Q-11-11** (RN-407, RN-408, RN-812): a RN-407 dá o rótulo "Matriz rascunho, gerada por IA" e a
  RN-408 dá o aviso de requisitos só em português; a interface também é em inglês. Opções: (a) o agente
  propõe a tradução no PR, o autor aprova e a RN é atualizada com o texto en; (b) o autor escreve os
  textos en na RN antes. Tarefas bloqueadas: 11.8 e 11.12 (só as chaves en).
- **Q-11-12** (RN-902): as categorias da RN-902 ("para cada cargo curado", "mais" casos de mudança de
  área e de rascunho) são disjuntas? Um caso de mudança de área com alvo TEC_DADOS conta também para
  TEC_DADOS? Um caso de rascunho com cargo atual em outra área conta como mudança de área? Opções:
  (a) disjuntas; (b) um caso conta em todas as categorias em que se encaixa. Se a etapa 3 já tiver
  questão equivalente, unificar. Tarefas bloqueadas: 11.13 e 11.14 (só a contagem).
