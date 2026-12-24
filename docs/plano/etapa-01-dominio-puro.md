# Etapa 01 — Domínio puro e testes

> Origem: CLAUDE.md, "Ordem de implementação", item 1.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

O pacote `gradus.domain` passa a ter as entidades da seção 4 que as regras de cálculo usam e as
regras puras de evidência, nível aceito, autopercepção, objetivo, lacunas, prioridade, ordem,
pontos fortes, classificação, fim da entrevista, alocação de horas e máquina de estados da sessão.
Cada regra tem testes com o ID da RN no nome (com propriedades em Hypothesis onde a regra é
numérica), e os parâmetros da seção 13 vêm de `config.py`. Não há I/O, LLM nem banco: as etapas
seguintes chamam estas funções.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| Seção 2.1 | Escala de 0 a 4 e indicadores `GEN_1` a `GEN_4` (IDs e níveis) | parcial (descrições nos arquivos de tradução e nos prompts, etapas 5 e 9) |
| Seção 2.2 | `GapType` com os cinco tipos | sim |
| Seção 2.3 | `Priority` e o mapeamento a partir da importância | sim |
| Seção 2.4 | `EvidenceOrigin` (CURRICULO, CONVERSA) | sim (rótulos da interface na etapa 9) |
| Seção 4 | Entidades usadas pelas regras desta etapa (lista em 01.3 e 01.4) e `Session` | parcial (Conta, Perfil, Experiencia, ProvaPublica, Plano, ItemPlano, Recurso e CheckIn entram nas etapas que os usam) |
| Seção 13 | `config.py` com os parâmetros das regras desta etapa | parcial (cada parâmetro entra com a sua regra) |
| RN-104 | Derivação do tipo de transição | sim, depois de Q-01-4 |
| RN-301 | Invariante "nível ≥ 1 só com evidência" nas entidades; aceitação de nível que nunca atribui nível sem evidência válida, com propriedade | sim no domínio (uso nos casos de uso das etapas 5 e 6) |
| RN-302 | Normalização, conferência do trecho com posições e localização do trecho na fonte | sim no domínio; o contrato de posições com o LLM depende de Q-01-1 (etapas 5 e 6) |
| RN-303 | Contagem de palavras e teto 1 para trecho curto | sim (leitura provisória em Q-01-3) |
| RN-304 | Nível aceito pelo menor dos três tetos; indicador inexistente ou de outra competência dá 0; descartes contados por motivo | sim |
| RN-305 | Exemplo concreto que sustenta nível | sim (exemplos com fato inventado são medidos na avaliação, etapas 3 e 6) |
| RN-308 | Nível evidenciado e autopercepção | sim (o que o assistente diz: etapa 5) |
| RN-309 | Transição CURRICULO → OBJETIVO quando a pessoa confirma o perfil | parcial (edição do perfil fica com as etapas da extração e da API) |
| RN-401 | Validação do objetivo | sim (formulário na etapa 9) |
| RN-410 | Objetivo e mapa de lacunas registram `matriz_id` e `matriz_versao` | parcial (versão da matriz na etapa 2; planos e check-ins nas etapas 7 e 12) |
| RN-502 | Funções deterministas, com propriedades: mesma entrada, mesma saída, independente da ordem de entrada e do `PYTHONHASHSEED` | parcial (a ausência de LLM nessas decisões é conferida nas etapas 5 a 7) |
| RN-503 | Lacunas e distância | sim |
| RN-504 | Prioridade pela importância | sim |
| RN-505 | Ordem das lacunas | sim |
| RN-506 | Pontos fortes (como conjunto) | sim; ordem de exibição em Q-01-10 (etapa 7) |
| RN-507 | Escolha da próxima lacuna a perguntar | parcial (redação da pergunta pelo LLM na etapa 6) |
| RN-508 | Fim da entrevista por teto, por pedido e "sem lacunas" | condição (a) na 01.18 (Q-01-7 respondida: (B) e (B1)) |
| RN-509 | Trecho inválido conta como sem exemplo; resposta sem schema válido entra como vaga | parcial (nova tentativa de schema na etapa 6) |
| RN-510 | Classificação, passos 1 a 6, e atualização da lacuna | sim (passo 2 pela Q-01-5 (A)) |
| RN-511 | Limite de aprofundamentos e contagem em `perguntas_feitas` | sim |
| RN-512 | A classificação devolve a evidência de conversa aceita nos passos 2 e 3 | parcial (item AJUSTE_CURRICULO na etapa 7) |
| RN-514 | Voltar a OBJETIVO zera `perguntas_feitas` | parcial (recalcular lacunas mantendo tipo e evidências: etapa da entrevista, 6) |
| RN-603 | Horizonte em semanas | sim |
| RN-705, RN-708 | Estados da sessão de check-in (começa em CHECKIN; mudança de objetivo volta a OBJETIVO) | parcial, depois de Q-01-11 (perguntas, teto e caso de uso na etapa 12) |
| RN-610 | Passos 1 a 5 (pesos, horas proporcionais, saída da última lacuna abaixo do mínimo, agendamento semanal pela Q-01-9 (B) e pelo #72 e, pelo #77, saída da última lacuna enquanto algum item não começa ou fica abaixo do mínimo no horizonte, com propriedades) | parcial: frase "dedique X h" e arredondamento na etapa 7 |
| RN-611 | O agendamento devolve as competências que saem pelo passo 3 e pelo laço do #77 (01.29), na ordem da RN-505 | parcial (bloco do plano na etapa 7) |

## Depende de

- Nenhuma etapa. Usa só o que já existe: `backend/pyproject.toml` (pytest, Hypothesis, mypy
  estrito no domínio, contratos do import-linter) e `backend/tests/architecture/test_pure_domain.py`.

## Entregáveis

- `backend/src/gradus/config.py`: parâmetros desta etapa.
- `backend/src/gradus/domain/`: `models.py`, `evidence.py`, `self_perception.py`,
  `goal.py` (módulo novo, ver Decisões), `gaps.py`, `interview.py`, `allocation.py`,
  `plan.py` (só a RN-603 nesta etapa) e `session.py`.
- `backend/tests/test_config.py`.
- `backend/tests/domain/`: `__init__.py`, `conftest.py` (perfis do Hypothesis), `factories.py`
  (matrizes, evidências e textos sintéticos), `estrategias.py` (estratégias do Hypothesis) e um
  `test_<modulo>.py` por módulo, mais `test_propriedades.py`.
- Nenhuma dependência de execução nova.

## Tarefas

Cada tarefa vira um branch `etapa-01/<id>-<slug>` e um PR. Ordem de execução de cima para baixo.
Em todas, "Pronto quando" inclui `/verificar` passando (pytest, ruff, mypy, lint-imports,
rastreabilidade); abaixo fica só o critério específico. Os comandos rodam em `backend/`.

- [x] **01.1 Escalas, enums e base dos testes do domínio** · Seção 2, RN-304, RN-305, RN-504 · Tamanho P · Depende de: —
  - Teste primeiro: `test_rn504_prioridade_pela_importancia` (ESSENCIAL → ALTA, IMPORTANTE → MEDIA,
    DESEJAVEL → BAIXA); `test_rn304_gen_n_vale_n` (`GEN_1` a `GEN_4` valem 1 a 4; `GEN_0`, `GEN_5`
    e `gen_1` não são indicadores genéricos); `test_rn305_contextos_que_sustentam_nivel`
    (TRABALHO, ESTAGIO, VOLUNTARIADO e PROJETO_PROPRIO sim; CURSO e OUTRO não);
    `test_section22_tipos_de_lacuna_com_os_nomes_da_especificacao`.
  - Implementação: `domain/models.py` com `StrEnum`s nos nomes exatos da seção 4: `Area`,
    `Importance`, `Priority`, `GapType`, `EvidenceOrigin`, `ExampleContext`,
    `KnowledgeClaim`, `SelfPerception`, `TransitionType`, `SessionStage`, `MatrixSource`,
    `ReferenceSystem`, `RequirementType`, `PlanItemType`; limites da escala (0 a 4);
    `priority_for_importance()`; `generic_indicator_level()`. `tests/domain/__init__.py` e
    `conftest.py` com perfis `dev` e `ci` do Hypothesis (`ci` escolhido quando a variável `CI`
    existe; `deadline=None` nos dois, para não falhar por lentidão do runner).
  - Pronto quando: `uv run pytest tests/domain -q` passa e os testes de `tests/architecture`
    passam a cobrir `models.py`.

- [x] **01.2 Parâmetros desta etapa em `config.py`** · Seção 13, RN-303, RN-401, RN-508, RN-511, RN-603, RN-610 · Tamanho P · Depende de: 01.1
  - Teste primeiro: `test_section13_config_valor_inicial_min_palavras_6`;
    `test_section13_config_valores_iniciais_de_peso_minimo_e_simultaneos` (PESO_IMPORTANCIA 3, 2 e 1;
    MIN_HORAS_ITEM 4; MAX_ITENS_SIMULTANEOS 2); `test_section13_config_sobrescrita_por_variavel_de_ambiente`
    (`MAX_QUESTIONS=20` no ambiente vira 20); `test_section13_config_valor_invalido_falha_com_o_nome_do_parametro`
    (texto não numérico, zero ou negativo; MAX_APROFUNDAMENTOS aceita 0);
    `test_section13_valores_iniciais_iguais_a_tabela_do_documento` (lê a tabela da seção 13 de
    `docs/regras-de-negocio.md` e compara com os valores iniciais de cada parâmetro presente em
    `config.py`, para o código não divergir do documento).
  - Implementação: `config.py` com `Parameters` (dataclass congelada) contendo
    MIN_PALAVRAS_EVIDENCIA_NIVEL, MAX_PRAZO_MESES, MAX_HORAS_SEMANA, TETO_PERGUNTAS,
    MAX_APROFUNDAMENTOS, HORIZONTE_SEMANAS, PESO_IMPORTANCIA, MIN_HORAS_ITEM e
    MAX_ITENS_SIMULTANEOS, com os valores iniciais da seção 13, e
    `load_parameters(ambiente: Mapping[str, str]) -> Parameters`, que o ponto de composição
    chama com `os.environ`. Formato de PESO_IMPORTANCIA no ambiente:
    `ESSENCIAL=3,IMPORTANTE=2,DESEJAVEL=1`.
  - Pronto quando: `uv run pytest tests/test_config.py -q` passa e `lint-imports` confirma que o
    domínio não importa `gradus.config`.

- [x] **01.3 Entidades de evidência e competência** · Seção 4, RN-301, RN-305 · Tamanho M · Depende de: 01.1
  - Teste primeiro: `test_rn301_competencia_observada_com_nivel_e_sem_evidencia_e_rejeitada`;
    `test_rn301_avaliacao_com_nivel_e_sem_evidencia_e_rejeitada`;
    `test_rn301_nivel_0_sem_evidencia_e_aceito`; `test_rn305_evidencia_de_curriculo_nao_tem_exemplo`;
    `test_rn304_nivel_proposto_fora_de_0_a_4_e_rejeitado`.
  - Implementação: em `models.py`, `Evidence`, `ConcreteExample`, `ObservedCompetency`,
    `CompetencyAssessment` e `StructuredAnswer`, como dataclasses congeladas com tuplas e
    conferência em `__post_init__` (ValueError). A entidade garante "nível ≥ 1 ⇒ ao menos uma
    evidência"; a validade da evidência é garantida por 01.9, que é o único caminho que produz
    nível. `tests/domain/factories.py` com construtores de evidências e frases sintéticas (RN-901).
  - Pronto quando: `uv run pytest tests/domain/test_models.py -q` passa.

- [x] **01.4 Entidades de matriz, objetivo e lacuna** · Seção 4, RN-304, RN-410, RN-503 · Tamanho M · Depende de: 01.1
  - Teste primeiro: `test_rn304_matriz_localiza_competencia_e_nivel_do_indicador`;
    `test_rn304_matriz_com_id_de_indicador_repetido_e_rejeitada`;
    `test_rn503_nivel_esperado_fora_de_1_a_4_e_rejeitado`;
    `test_rn410_objetivo_registra_matriz_id_e_versao`.
  - Implementação: em `models.py`, `BilingualText`, `Indicator`, `Competency`, `Rung`,
    `FormalRequirement`, `ProofType`, `ExternalReference`, `Curation`, `Matrix` (com
    `competencia()`, `degrau()` e `locate_indicator()` → competência e nível), `CurrentRole`,
    `Goal` e `Gap`. Só invariantes locais (faixas de valores, IDs únicos de competência,
    indicador e degrau); as regras de conteúdo da RN-403 ficam em `domain/matrix.py`, na etapa 2.
    `factories.py` ganha uma matriz sintética pequena, com IDs e textos visivelmente fictícios.
  - Pronto quando: `uv run pytest tests/domain/test_models.py -q` passa.

- [x] **01.5 Normalização de texto com mapa de posições** · RN-302 · Tamanho P · Depende de: —
  - Teste primeiro: `test_rn302_normaliza_nfc_minusculas_e_espacos`;
    `test_rn302_unifica_aspas_e_travessoes` (tabela provisória de Q-01-2);
    `test_rn302_propriedade_normalizar_e_idempotente`;
    `test_rn302_propriedade_mapa_aponta_para_o_texto_original` (Hypothesis com texto Unicode
    qualquer, inclusive "İ", que vira dois caracteres em minúsculas, "e" seguido de acento
    combinante, que o NFC junta, e quebras de linha: o texto do mapa é igual a
    `normalize_text` e cada posição aponta, em ordem não decrescente, para o original).
  - Implementação: em `domain/evidence.py`, `normalize_text(texto) -> str` e
    `normalize_with_map(texto) -> tuple[str, tuple[int, ...]]`. A tabela de aspas e travessões
    fica numa constante única. Comprimento muda com NFC e com minúsculas, por isso o mapa.
  - Pronto quando: `uv run pytest tests/domain/test_evidence.py -k rn302 -q` passa.

- [x] **01.6 Conferência e localização do trecho na fonte** · RN-302 · Tamanho M · Depende de: 01.5
  - Teste primeiro: `test_rn302_trecho_nas_posicoes_certas_e_valido`;
    `test_rn302_diferenca_so_de_caixa_espacos_aspas_ou_travessao_continua_valida`;
    `test_rn302_trecho_fora_da_fonte_e_invalido`; `test_rn302_posicoes_que_nao_conferem_invalidam`;
    `test_rn302_posicoes_fora_do_texto_invalidam` (início negativo, fim além do texto, início ≥ fim);
    `test_rn302_trecho_sem_letra_nem_digito_e_invalido` (provisório, Q-01-2);
    `test_rn302_localiza_todas_as_ocorrencias_em_ordem`;
    `test_rn302_trecho_guardado_e_o_literal_da_fonte`;
    `test_rn302_propriedade_todo_pedaco_da_fonte_com_letra_e_valido_nas_suas_posicoes`;
    `test_rn302_propriedade_posicoes_localizadas_sempre_conferem`;
    `test_rn302_propriedade_trecho_com_caractere_ausente_da_fonte_nunca_e_valido`.
  - Implementação: em `evidence.py`, `verify_excerpt(texto_fonte, trecho, inicio, fim) -> bool`
    (estrito: o trecho normalizado é igual ao pedaço `[inicio, fim)` da fonte normalizado),
    `locate_excerpt(texto_fonte, trecho) -> tuple[tuple[int, int], ...]` e
    `literal_excerpt(texto_fonte, inicio, fim) -> str`. As duas primeiras servem a qualquer resposta
    de Q-01-1.
  - Pronto quando: `uv run pytest tests/domain/test_evidence.py -q` passa e
    `python3 ../scripts/rn_traceability.py --code` mostra RN-302 com teste e implementação.

- [x] **01.7 Teto do trecho curto** · RN-303 · Tamanho P · Depende de: 01.5
  - Teste primeiro: `test_rn303_menos_de_min_palavras_limita_a_1`;
    `test_rn303_exatamente_min_palavras_nao_limita` (6 palavras com o valor inicial 6);
    `test_rn303_conta_palavras_do_texto_normalizado` (provisório, Q-01-3: marcadores do
    anonimizador e pontuação solta não contam); `test_rn303_varias_evidencias_vale_a_melhor`
    (provisório, Q-01-3); `test_rn303_propriedade_teto_e_1_ou_4`.
  - Implementação: em `evidence.py`, `count_words(trecho) -> int` e
    `short_excerpt_cap(trechos, *, min_palavras_evidencia_nivel) -> int`.
  - Pronto quando: `uv run pytest tests/domain/test_evidence.py -k rn303 -q` passa.

- [x] **01.8 Exemplo concreto da conversa** · RN-305, RN-509 · Tamanho P · Depende de: 01.3, 01.6
  - Teste primeiro: `test_rn305_exemplo_completo_de_trabalho_sustenta_nivel`;
    `test_rn305_cada_contexto_aceito_sustenta` (parametrizado);
    `test_rn305_curso_ou_outro_nao_sustenta`; `test_rn305_campo_vazio_ou_so_espacos_nao_sustenta`;
    `test_rn305_conversa_sem_exemplo_nao_sustenta`; `test_rn305_curriculo_nao_precisa_de_exemplo`;
    `test_rn509_trecho_invalido_na_mensagem_conta_como_sem_exemplo`.
  - Implementação: em `evidence.py`, `DiscardReason`, `exemplo_sustenta_nivel(exemplo) ->
    bool`, `FonteTexto(origem, texto)`, `motivo_para_nao_sustentar(evidencia, fontes) ->
    MotivoDescarte | None` (RN-302 e, para CONVERSA, RN-305; evidência com origem diferente da
    fonte é FONTE_DESCONHECIDA, porque só a fonte diz se a evidência dispensa exemplo) e
    `answer_excerpt_in_message(resposta, mensagem) -> (inicio, fim) | None` (RN-509: a
    primeira ocorrência, pela Q-01-1 (A); None conta como sem exemplo).
  - Pronto quando: `uv run pytest tests/domain/test_evidence.py -k "rn305 or rn509" -q` passa.

- [x] **01.9 Nível aceito, na etapa 1 e contra a matriz** · RN-304, RN-301, RN-303, RN-305 · Tamanho M · Depende de: 01.4, 01.6, 01.7, 01.8
  - Teste primeiro: `test_rn304_nivel_aceito_e_o_menor_dos_tres` (parametrizado: proposto,
    indicador e teto da RN-303 alternando como o menor); `test_rn304_indicador_inexistente_ou_none_da_0`;
    `test_rn304_indicador_de_outra_competencia_da_0`; `test_rn304_gen_n_citado_contra_matriz_e_inexistente`;
    `test_rn304_indicador_de_matriz_citado_na_etapa_1_e_inexistente`;
    `test_rn304_evidencia_invalida_e_descartada_e_contada_por_motivo`;
    `test_rn301_sem_evidencia_valida_o_nivel_e_0`;
    `test_rn301_propriedade_nivel_aceito_positivo_tem_evidencia_que_confere_na_fonte` (Hypothesis
    com propostas, evidências e fontes aleatórias, inclusive trechos inventados e fontes
    desconhecidas: se o nível é ≥ 1, ao menos uma evidência devolvida passa em `verify_excerpt`
    na sua fonte e, se for de CONVERSA, em `example_supports_level`);
    `test_rn304_propriedade_nivel_aceito_nunca_passa_do_proposto_nem_do_indicador`.
  - Implementação: em `evidence.py`, `accept_generic_level(...)` (etapa 1, `GEN_n`) e
    `accept_level_in_matrix(matrix, competency_id, ...)`, sobre um núcleo comum que devolve
    `AcceptedLevel(level, valid_evidence, discards)`; `discards` conta por `DiscardReason`
    (INVALID_EXCERPT, UNKNOWN_SOURCE, INSUFFICIENT_EXAMPLE, INVALID_INDICATOR), sem texto.
    `min_palavras_evidencia_nivel` chega como argumento.
  - Pronto quando: `uv run pytest tests/domain/test_evidence.py tests/domain/test_accepted_level.py -q`
    passa e a rastreabilidade mostra RN-301 e RN-304 com teste e implementação (os testes do
    nível aceito ficaram em arquivo próprio).

- [x] **01.10 Autopercepção** · RN-308 · Tamanho P · Depende de: 01.3
  - Teste primeiro: `test_rn308_evidenciado_maior_que_autodeclarado_e_subestimacao`;
    `test_rn308_evidenciado_igual_e_alinhada`;
    `test_rn308_evidenciado_menor_e_sem_evidencia_do_nivel_declarado`;
    `test_rn308_sem_competencias_observadas_o_evidenciado_e_0`;
    `test_rn308_autodeclarado_fora_de_1_a_4_e_rejeitado`;
    `test_rn308_devolve_as_competencias_do_maior_nivel_na_ordem_recebida`;
    `test_rn308_nenhum_identificador_fala_em_superestimacao`.
  - Implementação: `domain/self_perception.py` com `avaliar_autopercepcao(nivel_autodeclarado,
    competencias) -> ResultadoAutopercepcao(nivel_evidenciado, autopercepcao,
    competencias_de_maior_nivel)`. A escolha de qual evidência citar fica para a etapa 5.
  - Pronto quando: `uv run pytest tests/domain/test_self_perception.py -q` passa.

- [x] **01.11 Validação do objetivo e horizonte** · RN-401, RN-603, RN-410 · Tamanho P · Depende de: 01.2, 01.4
  - Teste primeiro: `test_rn401_limites_de_prazo_e_horas_sao_aceitos` (1 e o máximo);
    `test_rn401_fora_dos_limites_e_recusado` (0 e máximo + 1);
    `test_rn401_degrau_inexistente_na_matriz_e_recusado`;
    `test_rn401_qualquer_degrau_e_aceito_inclusive_pulando`; `test_rn401_prazo_curto_nao_e_julgado`;
    `test_rn401_tipo_de_empresa_e_opcional`;
    `test_rn603_horizonte_e_o_menor_entre_parametro_e_prazo_vezes_4` (com HORIZONTE_SEMANAS 13:
    prazo 1 → 4, 3 → 12, 4 → 13, 60 → 13); `test_rn410_objetivo_valido_leva_matriz_id_e_versao`.
  - Implementação: `domain/goal.py` com `validate_goal(...) -> tuple[GoalError, ...]`
    (TARGET_ROLE_MISSING, RUNG_NOT_FOUND, DEADLINE_OUT_OF_RANGE, HOURS_OUT_OF_RANGE) e
    `build_goal(...) -> Goal`; `domain/plan.py` com `compute_horizon_weeks(deadline_months, *,
    horizon_weeks)`.
  - Pronto quando: `uv run pytest tests/domain/test_goal.py tests/domain/test_plan.py -q` passa
    (`test_objetivo.py` virou `test_goal.py`, com o módulo `goal.py`).

- [x] **01.12 Tipo de transição** · RN-104 · Tamanho P · Depende de: 01.4 · (Q-01-4 respondida no #2: opção (B))
  - Teste primeiro: `test_rn104_mesmo_cargo_curado_e_subir_nivel`;
    `test_rn104_cargo_curado_diferente_na_mesma_area_e_mudanca_funcao`;
    `test_rn104_area_diferente_e_mudanca_area`; `test_rn104_cargo_atual_em_outra_e_mudanca_area`;
    mais os casos que a resposta de Q-01-4 definir (cargo atual digitado, alvo rascunho, cargo
    atual em OUTRA com o mesmo cargo).
  - Implementação: em `goal.py`, `derivar_tipo_transicao(cargo_atual, matriz_alvo) -> TransitionType`.
  - Pronto quando: `uv run pytest tests/domain/test_goal.py -k rn104 -q` passa.

- [x] **01.13 Lacunas, prioridade, ordem e pontos fortes** · RN-503, RN-504, RN-505, RN-506, RN-410, RN-502 · Tamanho M · Depende de: 01.4
  - Teste primeiro: `test_rn503_e_lacuna_quando_esperado_maior_que_atual`;
    `test_rn503_atual_igual_ou_acima_do_esperado_nao_e_lacuna`;
    `test_rn503_competencia_sem_avaliacao_conta_como_nivel_0`;
    `test_rn503_avaliacao_de_competencia_fora_da_matriz_e_recusada`;
    `test_rn503_lacuna_nova_comeca_nao_classificada_e_sem_aprofundamento`;
    `test_rn504_prioridade_da_lacuna_pela_importancia`;
    `test_rn505_ordem_por_prioridade_distancia_e_posicao_na_matriz` (com empate em cada critério);
    `test_rn505_ordem_comeca_em_1_e_nao_tem_buracos`;
    `test_rn506_essencial_ou_importante_no_esperado_ou_acima_e_ponto_forte`;
    `test_rn506_desejavel_nunca_e_ponto_forte`; `test_rn410_mapa_de_lacunas_registra_matriz_id_e_versao`;
    `test_rn502_propriedade_lacunas_nao_dependem_da_ordem_das_avaliacoes`.
  - Implementação: `domain/gaps.py` com `compute_gaps(matrix, rung_id, assessments) ->
    GapMap(matrix_id, matrix_version, rung_id, gaps)`, `sort_gaps(gaps, matrix)`
    e `strengths(matriz, mapa, avaliacoes) -> frozenset[str]` (recebe o mapa, e não o
    `degrau_id`, para excluir as lacunas INFORMACAO pela Q-01-5 (A); ver "Decisões técnicas").
  - Pronto quando: `uv run pytest tests/domain/test_gaps.py -q` passa.

- [x] **01.14 Próxima pergunta e fim da entrevista por teto, pedido ou falta de lacunas** · RN-507, RN-508, RN-511 · Tamanho P · Depende de: 01.2, 01.13
  - Teste primeiro: `test_rn507_escolhe_a_primeira_nao_classificada_na_ordem`;
    `test_rn507_sem_nao_classificada_nao_ha_proxima`;
    `test_rn507_lacuna_em_aprofundamento_continua_sendo_a_proxima`;
    `test_rn508_b_termina_quando_perguntas_feitas_chega_ao_teto` (teto − 1 continua; teto termina);
    `test_rn508_c_termina_quando_a_pessoa_pede`; `test_rn508_sem_lacunas_a_etapa_3_e_pulada`.
  - Implementação: `domain/interview.py` com `next_gap(gap_map) -> Gap | None` e
    `interview_end_reason(gap_map, *, questions_asked, wants_to_stop, max_questions) ->
    InterviewEndReason | None` (NO_GAPS, QUESTION_LIMIT, PERSON_REQUEST). A condição (a) entra em 01.18.
  - Pronto quando: `uv run pytest tests/domain/test_interview.py -k "rn507 or rn508" -q` passa.

- [x] **01.15 Classificação da resposta** · RN-510 (passos 1 a 6), RN-509, RN-511, RN-512, RN-304, RN-305 · Tamanho M · Depende de: 01.9, 01.13
  - Teste primeiro: `test_rn510_1_pulou_vira_pendente`; `test_rn510_1_pulou_vale_mesmo_com_exemplo_valido`;
    `test_rn510_2_exemplo_valido_no_nivel_esperado_vira_informacao`;
    `test_rn510_3_exemplo_abaixo_do_esperado_vira_competencia`;
    `test_rn510_4_sem_exemplo_e_declara_saber_vira_evidencia`;
    `test_rn510_5_sem_exemplo_e_nao_sabe_vira_competencia`;
    `test_rn510_6_vaga_com_aprofundamento_disponivel_pede_aprofundamento`;
    `test_rn510_6_vaga_sem_aprofundamento_vira_pendente`;
    `test_rn510_exemplo_de_curso_cai_nos_passos_sem_exemplo`;
    `test_rn509_resposta_sem_schema_valido_conta_como_vaga`;
    `test_rn509_trecho_invalido_cai_nos_passos_sem_exemplo`;
    `test_rn509_tem_exemplo_falso_do_llm_nao_vira_exemplo_valido`;
    `test_rn511_max_aprofundamentos_0_faz_vaga_virar_pendente`;
    `test_rn512_evidencia_aceita_nos_passos_2_e_3_e_devolvida`;
    `test_rn510_3_exemplo_com_nivel_aceito_0_vira_competencia_sem_evidencia_aceita` (provisório, Q-01-6);
    `test_rn502_propriedade_classificacao_deterministica`.
  - Implementação: em `interview.py`, `classificar_resposta(*, lacuna, matriz, resposta,
    evidencia, fontes, id_evidencia, pulou, min_palavras_evidencia_nivel, max_aprofundamentos) ->
    Classificacao(tipo, aprofundar, nivel_aceito, evidencia_aceita, indicador_id)`.
    `id_evidencia` vem de quem chama (por exemplo, o id da mensagem), para a evidência de conversa
    não repetir id depois da RN-514. `evidencia` é validada e não é lida (Q-01-1 (A)); a etapa 6
    decide se ela fica na assinatura ou sai. `resposta=None` representa
    o schema inválido depois da nova tentativa (RN-509). "Exemplo válido" (RN-510) é o trecho
    localizado por `answer_excerpt_in_message` **e** a RN-305 (`example_supports_level`);
    trecho localizado com exemplo de CURSO ou OUTRO não é exemplo válido. `competencia_id` da resposta diferente
    do da lacuna é erro de programação (ValueError); o adaptador da etapa 6 trata como schema
    inválido.
  - Pronto quando: `uv run pytest tests/domain/test_interview.py -k "rn509 or rn510 or rn511 or rn512" -q`
    passa e a rastreabilidade mostra RN-510 com teste e implementação.

- [x] **01.16 Atualização da lacuna pelos passos 1, 3, 4, 5 e 6** · RN-510, RN-511, RN-505, RN-301 · Tamanho P · Depende de: 01.15
  - Teste primeiro: `test_rn510_3_nivel_atual_vira_o_maior_entre_atual_e_aceito`;
    `test_rn510_3_distancia_e_recalculada`; `test_rn510_3_aceito_menor_que_atual_nao_baixa_o_nivel`;
    `test_rn301_nivel_que_sobe_leva_a_evidencia_aceita`;
    `test_rn511_aprofundar_soma_1_e_mantem_nao_classificada`;
    `test_rn510_passos_1_4_e_5_so_mudam_o_tipo`;
    `test_rn505_ordem_e_recalculada_depois_da_mudanca_de_distancia`;
    `test_rn510_2_classificacao_informacao_e_recusada_ate_q_01_5`.
  - Implementação: em `interview.py`, `aplicar_classificacao(mapa, avaliacoes, competencia_id,
    classificacao, matriz) -> tuple[GapMap, avaliacoes]`, que atualiza a avaliação (nível e
    evidências) e a lacuna (nível, distância, tipo, aprofundamentos) e reordena. Classificação
    INFORMACAO é recusada com ValueError até 01.17.
  - Ponto em aberto: o `source_id` da evidência de conversa ainda é a chave fixa
    `message_current`; a etapa 6 define o id da mensagem.
  - Pronto quando: `uv run pytest tests/domain/test_interview.py -q` passa.

- [x] **01.17 Atualização da lacuna pelo passo 2 (INFORMACAO)** · RN-510 (passo 2), RN-503, RN-506 · Tamanho P · Depende de: 01.16 · (Q-01-5 respondida no #2: opção (A))
  - Teste primeiro: `test_rn510_2_competency_takes_the_evidence_and_the_new_level`;
    `test_rn510_2_distance_after_step_2_is_0`; `test_rn506_no_strength_after_step_2`;
    `test_rn510_2_information_gap_has_distance_0_and_current_at_or_above_expected`.
  - Implementação: `apply_classification` passa a aceitar INFORMATION; o teste de recusa de 01.16 sai.
  - Pronto quando: `uv run pytest tests/domain/test_interview.py -q` passa.

- [x] **01.18 Fim da entrevista pela condição (a)** · RN-508, RN-510 (passo 6), RN-511 · Tamanho P · Depende de: 01.14 · (Q-01-7 respondida no #2: (a) opção (B); (b) opção (B1))
  - Teste primeiro: `test_rn508_a_ends_when_no_gap_is_unclassified` (todas as lacunas
    classificadas, abaixo do teto, termina; mapa vazio continua NO_GAPS);
    `test_rn508_a_goes_on_to_medium_and_low_after_high` (ALTA todas classificadas e uma MEDIA
    NAO_CLASSIFICADA: não termina, e `next_gap` devolve a MEDIA);
    `test_rn511_limit_reached_with_follow_up_pending_stays_unclassified` (B1); rever
    `test_rn508_b_limit_ends_even_with_every_gap_classified` com a ordem dos motivos.
  - Implementação: `interview_end_reason` ganha o motivo da condição (a) com a resposta (B):
    termina quando não resta lacuna NAO_CLASSIFICADA, de qualquer prioridade; e, pela (B1), a
    lacuna que esperava aprofundamento quando a entrevista acaba fica NAO_CLASSIFICADA.
  - Ordem dos motivos: NO_GAPS, depois a condição (a), depois (b) e (c). Um mapa vazio também
    satisfaz "nenhuma NAO_CLASSIFICADA", e (a) e (b) podem valer juntas quando a última pergunta
    classifica a última lacuna no teto.
  - Pronto quando: `uv run pytest tests/domain/test_interview.py -k rn508 -q` passa e
    `test_pending_01_18_interview_ends_when_no_gap_is_left_to_ask` perde o `xfail` e passa. A
    resposta (B) muda o texto da RN-508 (a) ("nenhuma lacuna ALTA está NAO_CLASSIFICADA" passa a
    "nenhuma lacuna está NAO_CLASSIFICADA"), a atualizar em `docs/regras-de-negocio.md` e em
    `docs/business-rules.md` com pedido do autor.

- [x] **01.19 Alocação: pesos e horas proporcionais** · RN-610 (passos 1, 2 e 5) · Tamanho M · Depende de: 01.2, 01.13
  - Teste primeiro: `test_rn610_1_so_prova_e_estudo_recebem_horas`;
    `test_rn610_1_peso_da_lacuna_e_peso_importancia_vezes_distancia`;
    `test_rn610_1_itens_da_mesma_lacuna_dividem_o_peso_em_partes_iguais`;
    `test_rn610_2_total_e_horas_semana_vezes_horizonte`;
    `test_rn610_2_horas_proporcionais_ao_peso_somam_o_total`; `test_rn610_sem_itens_nao_aloca_nada`;
    `test_rn610_5_propriedade_soma_das_horas_nunca_passa_do_total` (Hypothesis: 0 a 30 itens, as
    três importâncias, distâncias de 1 a 4, várias lacunas com vários itens, horas por semana de
    1 a MAX_HORAS_SEMANA, horizonte de 1 a HORIZONTE_SEMANAS).
  - Implementação: `domain/allocation.py` com `AllocatableItem(id, kind, competency_id,
    importance, distance, gap_order, position_in_group)` e `distribute_hours(items, *,
    weekly_hours, horizon_weeks, importance_weight) -> Mapping[str, Fraction]`, em aritmética
    exata.
  - Pronto quando: `uv run pytest tests/domain/test_allocation.py -q` passa.

- [x] **01.20 Alocação: saída de itens abaixo do mínimo** · RN-610 (passos 3 e 5), RN-611 · Tamanho P · Depende de: 01.19 · (Q-01-8 respondida no #2: opção (B))
  - Teste primeiro: `test_rn610_3_item_below_the_minimum_removes_the_last_gap_by_rn505`;
    `test_rn610_3_item_with_exactly_the_minimum_stays`; `test_rn610_3_redistributes_after_each_removal`;
    `test_rn610_3_resume_adjustment_only_gap_is_never_picked`;
    `test_rn610_3_result_does_not_depend_on_item_order` (e a propriedade
    `test_rn610_3_property_result_does_not_depend_on_item_order`);
    `test_rn610_3_property_every_remaining_item_has_at_least_the_minimum`;
    `test_rn610_5_property_sum_never_exceeds_the_total_after_removals`;
    `test_rn611_removed_gaps_go_to_the_overview_in_rn505_order`;
    `test_rn611_property_every_proof_or_study_item_is_allocated_or_in_the_overview`.
  - Implementação: em `allocation.py`, `allocate_hours(items, *, weekly_hours, horizon_weeks,
    importance_weight, min_item_hours) -> AllocationResult(hours_by_item, overview)`.
    Só os itens de `RECEIVES_HOURS` (PROVA e ESTUDO) entram no passo 3: uma lacuna só com
    AJUSTE_CURRICULO (INFORMACAO, distância 0) pode ser a última pela RN-505, e tirá-la não muda
    o cálculo, então o laço não andaria. Se a lacuna que sai pela Q-01-8 (B) leva junto os seus
    ajustes (pela RN-604 eles ficam na semana 1), abrir `duvida-rn` ao começar a tarefa.
    Questão aberta no #73: `allocate_hours` não decide, deixa os
    AJUSTE_CURRICULO fora da escolha e do resultado e registra a questão na docstring.
  - Pronto quando: `uv run pytest tests/domain/test_allocation.py -q` passa.

- [x] **01.21 Alocação: agendamento semanal** · RN-610 (passos 4 e 5), RN-611, RN-603 · Tamanho M · Depende de: 01.11, 01.20 · (Q-01-9 respondida no #2: opção (B)) · (#72 respondida pelo autor em 2026-12-22: as horas que sobram não são usadas)
  - Teste primeiro: `test_rn610_4_items_are_scheduled_in_rn505_order`;
    `test_rn610_4_at_most_max_concurrent_items_in_every_week` (confere todas as semanas);
    `test_rn610_4_weeks_inside_the_horizon`;
    `test_rn610_4_leftover_hours_of_a_finishing_item_are_not_used` (o caso da Q-01-9, em frações
    exatas: o item 2 termina na semana 9, o item 3 começa na 10 e recebe 10 h das suas 65/6);
    `test_rn610_4_item_alone_gets_all_the_weekly_hours`;
    `test_rn610_4_item_left_alone_gets_all_the_weekly_hours`;
    `test_rn611_items_that_do_not_start_in_the_horizon_are_returned_unscheduled` (11 itens
    iguais, 20 h por semana, 4 semanas: 8 agendados e 3 em `unscheduled`);
    `test_rn611_overview_holds_only_the_step_3_exits`;
    `test_rn611_later_item_that_does_not_start_is_unscheduled_and_earlier_items_keep_hours`;
    `test_rn604_resume_adjustment_items_stay_in_week_1_without_hours`;
    `test_rn610_4_result_does_not_depend_on_item_order`; `test_rn610_4_hours_stay_exact_fractions`;
    e as propriedades (Hypothesis: lacunas, importâncias, distâncias e itens por lacuna variados,
    horas por semana de 1 a MAX_WEEKLY_HOURS, horizonte de 1 a HORIZON_WEEKS, mínimo de horas,
    de 1 a 3 itens simultâneos) `test_rn610_5_property_scheduled_hours_never_exceed_the_total`
    (soma de `total_hours` ≤ `weekly_hours` × `horizon_weeks`, e X × (B − A + 1) = `total_hours`
    em cada item), `test_rn610_4_property_weekly_load_never_exceeds_weekly_hours` (pela carga real
    de cada semana em `weekly_breakdown`),
    `test_rn610_4_property_never_more_than_max_concurrent_items_in_a_week`,
    `test_rn610_4_property_active_items_split_the_week_in_equal_parts`,
    `test_rn611_property_every_proof_or_study_item_is_scheduled_unscheduled_or_in_the_overview`
    (em exatamente um lugar), `test_rn610_4_property_no_week_is_empty_while_an_item_waits`, `test_rn610_4_property_no_item_gets_more_than_its_allocated_hours` e
    `test_rn610_4_property_result_does_not_depend_on_item_order`.
  - Implementação: em `allocation.py`, `schedule(items, *, weekly_hours, horizon_weeks,
    importance_weight, min_item_hours, max_concurrent_items) -> ScheduleResult(entries,
    unscheduled, overview, resume_adjustments)` (`unscheduled` removed by 01.29), com `entries: tuple[ScheduledItem(item_id, weekly_hours,
    start_week, end_week, total_hours, allocated_hours, weekly_breakdown), ...]` ordenadas por
    `start_week` e depois pela RN-505, em frações exatas (arredondamento para exibição na
    etapa 7). Pela Q-01-9 (B), semana a semana, os primeiros itens não concluídos (até
    `max_concurrent_items`) dividem `weekly_hours` em partes iguais; `weekly_hours` do item é a
    média entre a primeira e a última semana. Só os itens de `RECEIVES_HOURS` contam em
    `MAX_CONCURRENT_ITEMS`; os AJUSTE_CURRICULO ficam na semana 1 sem horas (RN-604) e vêm todos
    em `resume_adjustments`, sem decidir o #73.
  - Resposta do autor ao #72 (2026-12-22): quando um item atinge as suas horas no meio da semana,
    o resto da sua parte naquela semana não é usado (nem pelo outro item, nem pelo próximo).
    Uma só passada: item que começou e não atinge as horas alocadas até o fim do horizonte fica
    agendado com o que recebeu (nunca mais que o alocado); item que não começa no horizonte vem
    em `unscheduled` (ids, ordem da RN-505), e `overview` traz só as saídas do passo 3. Em
    aberto, para uma `duvida-rn`: como os itens de `unscheduled` aparecem no plano (a
    competência ficaria na trilha e na visão geral ao mesmo tempo, o conflito da Q-01-8) e se um
    item cortado pelo fim do horizonte com menos de MIN_ITEM_HOURS é aceitável.
  - Superseded by 01.29 (#77 answered on 2026-12-24: options 1 (C) and 2 (B)): `schedule` is
    no longer one pass. While some item does not start or receives fewer than MIN_ITEM_HOURS in
    the horizon, the last gap by RN-505 leaves to the overview and everything is redone;
    `unscheduled` is gone, and `overview` holds the exits of step 3 and of that loop. 01.29
    replaced or renamed these 01.21 tests:
    `test_rn611_items_that_do_not_start_in_the_horizon_are_returned_unscheduled`,
    `test_rn611_overview_holds_only_the_step_3_exits`,
    `test_rn611_later_item_that_does_not_start_is_unscheduled_and_earlier_items_keep_hours`,
    `test_rn611_property_every_proof_or_study_item_is_scheduled_unscheduled_or_in_the_overview`,
    `test_rn610_4_property_no_week_is_empty_while_an_item_waits` and
    `test_rn610_4_property_no_item_gets_more_than_its_allocated_hours` (now
    `test_rn610_4_property_entries_get_the_hours_allocated_to_the_gaps_that_stay`).
  - Pronto quando: `uv run pytest tests/domain/test_allocation.py -q` passa, a rastreabilidade
    mostra RN-610 com teste e implementação e as docstrings de `allocation.py` perdem a marca
    `(partial)`.

- [x] **01.22 Máquina de estados: fluxo das etapas 1 a 4** · Seção 4 (Sessao), RN-309, RN-508, RN-511, RN-514 · Tamanho M · Depende de: 01.1
  - Teste primeiro: `test_rn309_perfil_confirmado_leva_de_curriculo_a_objetivo`;
    `test_rn508_objetivo_confirmado_com_lacunas_leva_a_lacunas`;
    `test_rn508_objetivo_confirmado_sem_lacunas_pula_para_plano`;
    `test_rn508_entrevista_encerrada_leva_a_plano`;
    `test_rn514_voltar_ao_objetivo_de_lacunas_ou_plano_zera_perguntas_feitas`;
    `test_rn511_pergunta_feita_soma_1_so_em_lacunas`;
    `test_section4_transicao_nao_prevista_e_recusada` (ex.: CURRICULO → PLANO);
    `test_section4_propriedade_qualquer_sequencia_de_eventos_mantem_estado_valido`
    (`RuleBasedStateMachine` do Hypothesis: etapa sempre do enum, `perguntas_feitas` nunca
    negativo, eventos inválidos sempre recusados).
  - Implementação: `domain/session.py` com `Session` (dataclass congelada: id, conta_id, etapa,
    perguntas_feitas), `Event` (PERFIL_CONFIRMADO, OBJETIVO_CONFIRMADO, PERGUNTA_FEITA,
    ENTREVISTA_ENCERRADA, VOLTAR_AO_OBJETIVO), `new_analysis_session()` (começa em CURRICULO),
    `transition(sessao, evento, *, has_gaps=None) -> Session` e `InvalidTransition`.
  - Pronto quando: `uv run pytest tests/domain/test_session.py -q` passa.

- [x] **01.23 Máquina de estados: CONCLUIDA e sessão de check-in** · Seção 4 (Sessao), RN-514, RN-705, RN-708 · Tamanho P · Depende de: 01.22 · (Q-01-11 respondida no #2: opção (A))
  - Teste primeiro: `test_section4_plan_goes_to_completed`; `test_section4_completed_is_final`;
    `test_rn514_back_to_goal_from_completed_is_refused`;
    `test_rn705_checkin_session_starts_at_checkin`;
    `test_rn705_question_asked_in_checkin_adds_1_and_stays_in_checkin`;
    `test_section4_checkin_ended_goes_to_plan_keeping_questions`;
    `test_rn708_back_to_goal_in_checkin_goes_to_goal_and_resets_questions`;
    `test_rn705_checkin_without_goal_change_runs_to_completed`;
    `test_rn708_checkin_with_goal_change_runs_through_goal_and_gaps_to_completed`;
    `test_rn708_checkin_with_goal_change_and_no_gaps_skips_to_plan_and_completed`; e revisar os
    testes de 01.22 que a opção (A) muda: `test_rn514_back_to_goal_resets_questions_asked`,
    `test_rn511_question_asked_adds_1_in_gaps_and_is_refused_outside_gaps_and_checkin` e
    `test_rn514_back_to_goal_is_allowed_in_gaps_plan_and_checkin`.
  - Implementação: eventos e transições que faltam em `session.py` (SESSION_COMPLETED e
    CHECKIN_ENDED), inclusive `new_checkin_session()`. A etapa 12 usa essas transições; a
    contagem contra TETO_PERGUNTAS_CHECKIN e o caso de uso do check-in ficam lá.
  - Pronto quando: `uv run pytest tests/domain/test_session.py -q` passa.

- [x] **01.24 Propriedades transversais do domínio** · RN-301, RN-502, RN-610 · Tamanho P · Depende de: 01.9, 01.13, 01.15, 01.19
  - Teste primeiro: `test_rn502_same_result_with_different_pythonhashseed` (roda o mesmo
    cenário sintético em quatro subprocessos, com `PYTHONHASHSEED` 0, 1, 2 e 3, e compara
    lacunas, ordem, tipos, avaliações e horas; o cenário termina com quatro empates de prioridade
    e distância, desfeitos só pela ordem da matriz, e passa por `accept_level_in_matrix`,
    `compute_gaps`, `classify_answer`, `apply_classification` e `distribute_hours`, com todos os
    passos da RN-510, inclusive o passo 6 que vira PENDING depois do follow-up, conferido por
    `test_rn502_scenario_goes_through_every_step_of_the_chain`);
    `test_rn502_property_result_does_not_depend_on_input_order`;
    `test_rn301_property_chain_never_assigns_a_level_without_valid_evidence` (propostas
    aleatórias, como as de um LLM que inventa níveis, indicadores, trechos, `source_id` e
    exemplos, passam por `accept_level_in_matrix`, `compute_gaps`, `classify_answer` e
    `apply_classification`; toda avaliação com nível ≥ 1 tem evidência que confere na fonte do
    seu próprio `source_id` e indicador da competência no nível ou acima, conferidos por um
    verificador escrito a partir do texto das RN-301 a RN-305, sem as funções de produção que ele
    verifica), com `test_rn301_chain_applies_resume_and_conversation_levels_and_checks_them` e
    `test_rn301_checker_catches_a_level_the_chain_did_not_justify`.
  - Implementação: só `tests/domain/test_properties.py`, mais as correções que os testes revelarem.
  - Pronto quando: `CI=1 uv run pytest tests/domain/test_properties.py -q` passa no perfil `ci`.

- [x] **01.25 Normalização ampla e pontas aparadas** · RN-302 · Tamanho P · Depende de: 01.5, 01.6 · (Q-01-2 respondida no #2: opção (2) e item (d2))
  - Teste primeiro: trocar os testes `_provisorio` da Q-01-2 por
    `test_rn302_unifica_todas_as_aspas_e_tracos` (aspas duplas “ ” „ « » ″ viram `"`; simples
    ‘ ’ ‚ ′ viram `'`; traços ‐ ‑ ‒ – — ― − viram `-`);
    `test_rn302_invisiveis_de_pdf_sao_removidos` (U+00AD e U+200B);
    `test_rn302_pontas_com_espaco_sao_aparadas_antes_de_comparar` (`Python` confere com o pedaço
    `Python\n` da fonte, e ` Python ` confere com `Python`); as propriedades do mapa de posições
    continuam valendo.
  - Implementação: em `evidence.py`, a tabela de unificação ampliada, os invisíveis removidos em
    `normalize_with_map` (o mapa pula o caractere removido) e as pontas aparadas em
    `verify_excerpt` e em `locate_excerpt`, que devolve a posição sem os espaços das pontas. A
    divisão das aspas em duplas e simples é leitura da opção (2), que só diz "unificadas".
  - Pronto quando: `uv run pytest tests/domain/test_evidence.py -q` passa sem nenhum teste
    `_provisorio` da Q-01-2. A resposta muda o texto da RN-302 (invisíveis removidos, pontas
    aparadas, trecho sem letra nem dígito inválido), a atualizar em `docs/regras-de-negocio.md`
    e em `docs/business-rules.md` com pedido do autor.

- [x] **01.26 Marcador do anonimizador no trecho** · RN-302, RN-303, RN-204 · Tamanho P · Depende de: 01.6, 01.7 · (Q-01-12 respondida no #2: opção (b), e o corte de marcador na ponta é recusado)
  - Teste primeiro: `test_rn302_trecho_so_de_marcadores_e_invalido` (`[NOME]`, `[NOME] [EMAIL]`);
    `test_rn302_trecho_com_marcador_e_texto_da_pessoa_vale` (`apresentei o projeto a [NOME] e à
    diretoria`); `test_rn302_posicao_que_corta_um_marcador_e_recusada` (`Docker [LINK_1`,
    `ME] Python`), em `verify_excerpt` e em `locate_excerpt`.
  - Implementação: em `evidence.py`, a trava de letra ou dígito ignora o texto dos marcadores
    (`ANONYMIZER_MARKERS`); `_posicoes_validas` recusa início ou fim dentro de um
    marcador; `locate_excerpt` não devolve ocorrência que corte marcador. A contagem de
    palavras da 01.7 já descarta marcadores e pedaços deles.
  - Pronto quando: `uv run pytest tests/domain/test_evidence.py -k "rn302" -q` passa e
    `test_pending_01_26_marker_only_excerpt_supports_no_level` (em `test_accepted_level.py`)
    perde o `xfail` e passa. A resposta muda o texto da RN-302, a atualizar em
    `docs/regras-de-negocio.md` com pedido do autor.

- [ ] **01.27 Lista de itens curtos tem teto 1** · RN-303 · Tamanho P · Depende de: 01.2, 01.7 · (Q-01-3 respondida no #2: (a1), (b1) e (c2), com "item curto" de até 3 palavras) · (bloqueada pela entrada de `MAX_PALAVRAS_ITEM_LISTA` na seção 13 das RN)
  - Teste primeiro: `test_section13_config_max_palavras_item_lista_vale_3`;
    `test_rn303_lista_de_itens_curtos_tem_teto_1` (`Python, Django, SQL, Docker, AWS, Linux`;
    `1) Python 2) Docker 3) SQL`; `• Python • Docker • SQL`; `Python; SQL; Docker`;
    `Spring Boot, Google Cloud Platform`); `test_rn303_frase_com_virgulas_nao_e_lista`
    (`liderei o time, entreguei o projeto no prazo`); `test_rn303_um_item_so_nao_e_lista`.
  - Implementação: `config.py` ganha `MAX_PALAVRAS_ITEM_LISTA` (3); em `evidence.py`, o trecho
    dividido por vírgula, ponto e vírgula, marcador (•, ·, -) ou numeração (`1)`, `1.`, `a)`) em
    2 itens ou mais, todos com até `MAX_PALAVRAS_ITEM_LISTA` palavras, tem teto 1, qualquer que
    seja o tamanho total; `short_excerpt_cap` recebe o parâmetro novo.
  - Pronto quando: `uv run pytest tests/domain/test_evidence.py -k "rn303" -q` passa e
    `test_pending_01_27_list_of_short_items_has_cap_1` (em `test_accepted_level.py`) perde o
    `xfail` e passa. O parâmetro novo entra na tabela da seção 13 com pedido do autor (regra de
    ouro 7).

- [x] **01.28 A level proposal with no valid evidence counts as a discard** · RN-304, RN-904 · Size S · Depends on: 01.9 · (#45 answered: option (B))
  - Test first, in `tests/domain/test_accepted_level.py`:
    `test_rn304_proposal_without_valid_evidence_is_counted_once` (parametrized: no evidence
    cited; every cited piece discarded, each still counted under its own reason);
    `test_rn304_proposal_0_without_evidence_counts_no_valid_evidence_0`;
    `test_rn304_one_valid_evidence_counts_no_valid_evidence_0` (also with a nonexistent
    indicator, which gives level 0 with valid evidence);
    `test_rn304_invalid_indicator_and_no_valid_evidence_count_both`;
    `test_rn304_property_no_valid_evidence_never_changes_the_accepted_level`.
  - Implementation: in `evidence.py`, `DiscardReason.NO_VALID_EVIDENCE`, which discards the level
    proposal (like `INVALID_INDICATOR`), counted once in `_accept` when `proposed_level >= 1` and
    no cited evidence passed the check, whatever the indicator. The `DiscardReason` docstring and
    the 01.9 note under "Decisões técnicas" name the new reason. The accepted level never changes
    (RN-301). `DiscardReason` is not in `RULE_ENUMS`, so the glossary needs no row.
  - Done when: `uv run pytest tests/domain/test_evidence.py tests/domain/test_accepted_level.py -q`
    passes. The count is the RN-904 headline measured on the LLM inside Gradus, comparable with the
    baseline (RN-906). If the RN-304 text is to name the reason, that waits for the author's
    request (golden rule 7).

- [x] **01.29 Allocation: gaps whose items do not fit the schedule leave to the overview** · RN-610 (step 4), RN-611 · Size S · Depends on: 01.21 · (#77 answered: options 1 (C) and 2 (B))
  - Test first, in `tests/domain/test_allocation.py`:
    `test_rn610_4_gap_whose_item_does_not_start_leaves_and_everything_is_redone` (the first case
    of #77: 10 h per week, 3 weeks, one item at a time; gaps 3 and 2 leave, gap 1 takes the 30 h);
    `test_rn610_4_item_cut_below_the_minimum_moves_the_last_gap_to_the_overview` (the second case
    of #77: 7 h per week, 3 weeks, 2 at a time; gap 3 leaves, gaps 1 and 2 get 9 h and 21/2 h);
    `test_rn610_4_item_with_exactly_the_minimum_in_the_horizon_stays`;
    `test_rn610_4_gaps_whose_items_do_not_start_leave_to_the_overview` (the 11 equal gaps of
    01.21: gaps 11, 10 and 9 leave one by one, 8 items of 10 h stay);
    `test_rn611_overview_holds_step_3_and_loop_exits_in_rn505_order`; and the properties
    `test_rn611_property_every_proof_or_study_item_is_an_entry_or_in_the_overview` (in exactly
    one place; the overview in RN-505 order, with every step 3 exit, and only gaps after every
    scheduled gap), `test_rn610_4_property_every_entry_starts_and_gets_at_least_the_minimum` and
    `test_rn610_4_property_entries_get_the_hours_allocated_to_the_gaps_that_stay` (in place of
    `test_rn610_4_property_no_week_is_empty_while_an_item_waits`, which no longer applies). The
    01.21 tests that read `unscheduled` now read the overview.
  - Implementation: in `allocation.py`, `schedule` loops: steps 1 to 3 (`allocate_hours`) and
    step 4 over the items that stay; while some PROOF or STUDY item gets no week in the horizon
    (1 (C)) or receives fewer than `MIN_ITEM_HOURS` hours in it (2 (B)), the last gap by RN-505
    among those that stay leaves whole, as in step 3, and everything is redone. The loop ends when
    every item that stays starts and receives at least the minimum, or no item is left; each pass
    removes one gap, so it ends. `ScheduleResult.unscheduled` goes away (it would always be
    empty), and `overview` holds the competencies that left by step 3 and by the loop, in RN-505
    order (Q-01-10 (A)), each once: no gap is in the track and in the overview at once (Q-01-8
    (B)). `resume_adjustments` does not change (#73 still open).
  - Done when: `uv run pytest tests/domain/test_allocation.py -q` passes. The RN-610 and RN-611
    texts are updated to the answer to #77 only at the author's request (golden rule 7).

## Decisões técnicas

- **Normalização estrita (RN-302, tarefa 01.5).** Duas escolhas que só apertam a conferência (a
  terceira, não aparar as pontas, caiu com a resposta (d2) da Q-01-2; ver 01.25):
  - a minúscula é feita por pedaço, sem o contexto da palavra, então Σ vira sempre σ, também
    no fim da palavra (onde `str.lower()` do texto inteiro daria ς): "οδος" não confere com
    "ΟΔΟΣ";
  - cada pedaço que a NFC normaliza junto é indivisível: corte no meio dele é recusado, mesmo
    quando teria correspondente no original.
- **Normalização ampla (01.25, Q-01-2 (2) e (d2)).**
  - A unificação vai além da lista da tarefa, pela leitura de "todas as variantes" (a questão
    citava os caracteres como exemplos). É uma lista decidida, não uma propriedade Unicode; o
    #50 pede ao autor que confirme os dois conjuntos, sem bloquear nada. Aspas
    duplas “ ” „ ‟ « » ″ ＂ viram `"`; simples ‘ ’ ‚ ‛ ‹ › ′ ＇ viram `'`; traços ‐ ‑ ‒ – — ― −
    ⸺ ⸻ ﹘ ﹣ － viram `-`. Ficam fora os parecidos de outra natureza: acento agudo e grave
    (símbolos) e o apóstrofo modificador ʼ (letra, que mudaria a palavra).
  - Os invisíveis removidos são seis caracteres de formatação que juntam ou quebram palavras
    sem aparecer: U+00AD, U+200B, U+200C, U+200D, U+2060 e U+FEFF. Marcas de direção e
    operadores matemáticos invisíveis ficam de fora (ver #50).
  - A remoção vem antes da NFC: "e" + invisível + acento vira "é", e nenhuma posição entre eles
    é corte válido. Entre dois pedaços, qualquer posição na sequência de invisíveis que os
    separa é corte.
  - Aparar as pontas (d2) fica na comparação, não em `normalize_text`, que continua só
    colapsando os espaços. `verify_excerpt` aceita posições que incluem espaços e invisíveis
    nas pontas; `locate_excerpt` devolve a posição sem eles. Quando as posições vêm de
    `locate_excerpt` (Q-01-1 (A)), o trecho guardado (`literal_excerpt`) não começa nem termina
    com espaço ou invisível; por isso o caso de uso das etapas 5 e 6 grava as posições de
    `locate_excerpt`, não as que recebe.
  - Os testes `_provisional` da RN-303 (Q-01-3 e Q-01-12) ficam para as tarefas deles.
- **Custo da normalização.** O pior caso de `normalize_with_map` é quadrático numa sequência
  longa de acentos combinantes (cerca de 0,3 s para 30 mil). O currículo tem no máximo
  `MAX_CARACTERES_CURRICULO` (30 mil) caracteres, e prosa desse tamanho leva cerca de 50 ms.
  Rever se mensagens da conversa sem limite de tamanho passarem por aqui.
- **Parâmetros no domínio.** O contrato do import-linter proíbe `gradus.domain` de importar
  `gradus.config`. Por isso cada função do domínio recebe os parâmetros de que precisa como
  argumentos nomeados, sem valor padrão (nenhum número da seção 13 fica no domínio). `config.py`
  monta `Parameters` a partir do ambiente, com os valores iniciais da seção 13, e quem compõe a
  aplicação repassa. Um teste confere que os valores iniciais batem com a tabela do documento.
- **Entidades.** Dataclasses congeladas, coleções em tuplas, enums `StrEnum` com os nomes da
  especificação, invariantes locais em `__post_init__`. Entram só as entidades que as regras desta
  etapa usam; as outras entram com as suas etapas. A seção 4 não dá `matriz_id` à `Gap`; a
  RN-410 é atendida por um contêiner `GapMap` com `matriz_id`, `matriz_versao` e `degrau_id`.
- **Lacunas e pontos fortes (01.13).** `pontos_fortes` recebe o `GapMap`: o degrau é o do
  mapa, o mapa precisa ser da mesma matriz e versão (RN-410), e competência que está no mapa não
  é ponto forte, porque pela Q-01-5 (A) a lacuna INFORMACAO continua lacuna. Avaliação repetida
  da mesma competência é recusada (o adaptador da etapa 5 trata repetição na saída do LLM como
  schema inválido), e competência sem avaliação fica no nível 0 (RN-301). Para as próximas
  tarefas: a 01.16 recebe a matriz e confere `matriz_id` e `matriz_versao` do mapa antes de
  reordenar; e um recálculo do mapa com avaliações novas (RN-514, check-in) precisa preservar as
  lacunas INFORMACAO, que `compute_gaps` sozinho não recria.
- **Próxima pergunta e fim da entrevista (01.14).** `next_gap` segue a ordem do mapa (RN-505,
  garantida por `compute_gaps` e `sort_gaps`); lacuna em aprofundamento continua
  NAO_CLASSIFICADA e por isso continua sendo a próxima; lacuna PENDENTE não volta. Escolhas sem
  RN:
  - quando mais de uma condição vale ao mesmo tempo, o motivo segue uma ordem do plano, sem
    RN (a RN-508 lista "sem lacunas" por último): sem lacunas primeiro, porque nada foi
    perguntado, depois a condição (a) (01.18), depois o teto (b) e o pedido da pessoa (c);
  - `questions_asked` acima do teto também termina pelo teto;
  - até a 01.18, um mapa com lacunas, todas classificadas, e abaixo do teto não tem próxima
    pergunta nem motivo de fim; o caso está em `test_interview.py` como `xfail(strict=True)`.
- **Nível aceito (01.9).** `accept_generic_level` e `accept_level_in_matrix` (em
  `evidence.py`, testes em `tests/domain/test_accepted_level.py`) devolvem
  `AcceptedLevel(level, valid_evidence, discards)`. Escolhas sem RN, neutras para a regra de
  ouro 1 ou mais estritas, nenhuma em conflito com as respostas de #2 e #3:
  - indicador inexistente, `None` ou de outra competência conta uma vez como
    `INVALID_INDICATOR`, mas só quando o LLM propôs nível 1 ou mais (com proposta 0 não há
    nível a justificar);
  - since 01.28 (#45, option (B)), a proposal of level 1 or above with no valid evidence (none
    cited, or every piece discarded) also counts once as `NO_VALID_EVIDENCE`, independently of
    the indicator: a nonexistent indicator with no valid evidence counts both reasons. The
    accepted level does not change (0, RN-301);
  - as evidências válidas voltam mesmo com nível 0 (por exemplo, indicador inexistente), na
    ordem recebida (por isso `set` é recusado). Pela Q-01-6 (A), "aceita" quer dizer nível ≥ 1:
    com nível 0, quem chama não liga a evidência à competência nem gera AJUSTE_CURRICULO
    (RN-512). A decisão é por `level`, nunca só por `valid_evidence`;
  - ID de evidência repetido é erro (`ValueError`), como avaliação repetida na 01.13. O LLM
    citar o mesmo trecho duas vezes é previsível (Q-01-1 (A) localiza a primeira ocorrência):
    o caso de uso da etapa 5 deduplica evidências idênticas (mesma `source_id`, `start` e
    `end`) antes da chamada, e só ID repetido com conteúdo diferente chega aqui, como schema
    inválido;
  - `discards` holds every `DiscardReason` (five since 01.28), with zero when nothing was
    discarded, and no text. A proposal ≥ 1 with no valid evidence counts `NO_VALID_EVIDENCE`
    (see the 01.28 bullet above);
  - a evidência volta como chegou; trocar o trecho pelo pedaço literal da fonte
    (`literal_excerpt`) é de quem cria a evidência, na etapa 5.
- **Alocação: pesos e horas (01.19).** `distribute_hours` devolve as horas por ID, só dos itens
  PROVA e ESTUDO, na ordem recebida, num mapa imutável. Decisões:
  - item AJUSTE_CURRICULO entra na lista, mas não recebe horas (RN-604) nem conta na divisão do
    peso da lacuna: pelo passo 2, cada item recebe horas proporcionais ao seu peso, então uma
    fatia do peso daria horas ao ajuste;
  - distância de 0 a 4 para AJUSTE_CURRICULO, porque a lacuna INFORMACAO continua lacuna com
    distância 0 (RN-503 e Q-01-5 (A)); de 1 a 4 para PROVA e ESTUDO, cujo peso precisa ser
    positivo. Ajuste de competência que não é lacuna não entra na alocação: não tem `Gap.order`
    e não recebe horas;
  - itens da mesma lacuna (mesmo `competency_id`) precisam trazer a mesma importância,
    distância e `gap_order` (`Gap.order`); duas lacunas não dividem `gap_order`, e
    `position_in_group` não se repete numa lacuna. Essas posições ordenam os passos 3 e 4, e
    qualquer divergência é `ValueError`. Posições esparsas são aceitas (itens FEITO e
    DESCARTADO filtrados antes, RN-612);
  - a docstring citava `RN-610 (partial)`, pela decisão do #38, até a 01.21, que completou a regra
    e tirou a marca.
- **Integridade da matriz (01.4).** Além dos IDs únicos, a `Matrix` recusa: chave de
  `Rung.expected_level` que não é competência da matriz (a completude de cada degrau é da
  RN-403, etapa 2); indicador com ID `GEN_1` a `GEN_4`, reservados pela seção 2.1; e `ordem` de
  degrau repetida ou menor que 1 (sem RN: a seção 4 só diz `int`, e a ordem posiciona o degrau
  no cargo). `Competency` e `Rung` guardam mapas em `MappingProxyType`; cópia e pickle
  funcionam por `__reduce__`, `dataclasses.asdict` não (adaptadores convertem campo a campo).
  A 01.13 monta cada `Gap` já com a `ordem` final, e a 01.16 troca `nivel_atual` e
  `distancia` no mesmo `dataclasses.replace`, porque a entidade confere a RN-503 a cada criação.
- **Posições do trecho.** `inicio` e `fim` são contados em caracteres (code points) do texto
  anonimizado original, com `fim` exclusivo, como no fatiamento do Python. A conferência compara
  textos normalizados; o trecho guardado é sempre o pedaço literal da fonte (`literal_excerpt`),
  não a cópia devolvida pelo LLM, porque o glossário define evidência como "trecho literal".
- **Leituras provisórias.** Q-01-2 (aplicada na 01.25), Q-01-3 e Q-01-6 não bloqueiam tarefas: o plano adota a leitura
  literal e, onde ela não decide, a mais estrita (nada é atribuído na dúvida). Cada uma fica numa
  constante ou função única, com teste marcado "provisório" no nome ou na docstring, e a resposta
  muda só esse ponto.
- **Leituras estritas que não precisam de resposta.** Indicador `None` é "indicador inexistente"
  (RN-304) e dá 0. Evidência com `fonte_id` sem texto disponível é inválida. "Preenchido" (RN-305)
  é não vazio depois de tirar espaços. Exemplo válido exige `tem_exemplo` verdadeiro na resposta do
  LLM **e** a conferência das RN-302 e RN-305 pelo código: o LLM só pode tirar um exemplo, nunca
  acrescentar.
- **Casos sem dado.** Sem competências observadas, `nivel_evidenciado` é 0, porque o nível 0 da
  seção 2.1 é "nenhuma evidência válida". Competência da matriz sem avaliação conta como nível 0
  (RN-301). Avaliação de competência que não está na matriz-alvo é erro de programação.
- **Ordem.** `Gap.order` começa em 1 e é recalculada sempre que a distância muda, porque a
  RN-505 ordena pelo estado atual. Nenhuma saída ordenada depende de iterar `set` ou `dict` de
  textos (o `PYTHONHASHSEED` muda essa ordem entre processos); 01.24 confere isso.
- **Horas em aritmética exata.** `fractions.Fraction` em toda a alocação, inclusive no
  agendamento (01.21); o arredondamento para exibição fica na etapa 7. Com `float`, a propriedade
  "nunca passa do total" falharia por erro de arredondamento.
- **Alocação desacoplada do plano.** `allocation.py` trabalha com `ItemAlocavel` e devolve horas e
  semanas por ID; a etapa 7 converte para `PlanItem` e filtra itens FEITO e DESCARTADO (RN-612).
- **Módulo `goal.py`.** A RN-104 e a RN-401 não cabem nos módulos listados na "Estrutura" do
  CLAUDE.md; o módulo (chamado `objetivo.py` antes do código em inglês) entrou lá na 01.11.
- **Objetivo (01.11).** `validate_goal` devolve os erros em ordem fixa (`GoalError`:
  TARGET_ROLE_MISSING, RUNG_NOT_FOUND, DEADLINE_OUT_OF_RANGE, HOURS_OUT_OF_RANGE), como códigos
  para os arquivos de tradução; `build_goal` monta o `Goal` com `matrix_id` e `matrix_version` da
  matriz ou levanta `InvalidGoal` com esses erros. Escolhas sem RN:
  - sem matriz (cargo não confirmado), o degrau não é conferido: só sai TARGET_ROLE_MISSING;
  - degrau ausente ou em branco é RUNG_NOT_FOUND; o ID é comparado sem normalizar. O
    formulário da etapa 9 escolhe o degrau numa lista da matriz e não envia degrau vazio, então
    não há código separado para "degrau não escolhido";
  - tipo de empresa em branco vale como não respondido (None);
  - valor de outro tipo (texto no prazo, `bool`, `float`) ou prazo e horas ausentes (`None`) são
    erro de programação (`ValueError`), não erro da pessoa: a obrigatoriedade de prazo e horas fica
    no schema do formulário (campo obrigatório no Pydantic, resposta 422), que entrega inteiros e
    texto. O caso de uso captura `InvalidGoal`, não `ValueError`, para um defeito não virar
    resposta à pessoa;
  - o tipo de transição chega pronto de quem chama (01.12).
- **Textos da escala fora do domínio.** O domínio guarda só os IDs `GEN_n` e os níveis; as
  descrições da seção 2.1 vão para os arquivos de tradução (RN-812) e para os prompts (etapa 5).
- **Dados de teste sintéticos** (RN-901): matrizes com IDs e nomes visivelmente fictícios e frases
  inventadas, sem nomes, documentos ou contatos.
- Nenhuma decisão desta etapa exige ADR: todas são internas ao domínio e baratas de mudar.

## Riscos

- **Seis tarefas bloqueadas por questões** (01.12, 01.17, 01.18, 01.20, 01.21, 01.23). As tarefas
  são pequenas e isoladas, e as demais seguem. As questões desta etapa devem ser as primeiras a
  virar issue, porque as etapas 5 a 7 dependem delas.
- **Leitura provisória errada.** Se a resposta de Q-01-3 ou Q-01-6 for outra, a mudança
  fica numa constante ou numa função, mas os testes de propriedade e os conjuntos de teste da
  etapa 3 podem precisar de ajuste.
- **Unicode e posições.** NFC e minúsculas mudam o comprimento do texto ("İ" vira dois
  caracteres). O mapa de posições e as propriedades de 01.5 e 01.6, com texto Unicode aleatório,
  reduzem o risco de aceitar trecho errado ou recusar trecho certo.
- **Testes de propriedade lentos ou instáveis no CI.** Perfis do Hypothesis com `deadline=None` e
  estratégias com tamanho limitado; falha encontrada vira exemplo fixo (`@example`).
- **Entidades mudarem nas etapas seguintes.** Só entram as entidades usadas aqui, e a alocação não
  depende de `PlanItem`.
- **Nível aceito herda as lacunas de 01.26 e 01.27.** Até essas tarefas, um trecho só de
  marcadores (`[NOME] [EMAIL]`) sustenta nível 1, e uma lista de itens curtos com seis palavras
  ou mais (`Python, Django, SQL, Docker, AWS, Linux`) não tem teto. A 01.26 entra antes de
  qualquer caso de uso da etapa 5 chamar `accept_*`; os dois casos estão em
  `test_accepted_level.py` como `xfail(strict=True)` e falham assim que a tarefa entrar, para
  perderem a marca.
- **PRs desta etapa disparam o workflow de avaliação** (mudam `domain/**`); ele só passa a rodar
  quando `evaluation/run.py` existir (tarefa 04.16), sem chave de LLM até a etapa 5.

## Questões abertas sobre as regras

> Respostas do autor na issue #2 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

- **Q-01-1** (respondida no #2: opção (A)) (RN-302, RN-306, RN-501, RN-509): quem informa `inicio` e `fim` da evidência, e o que
  acontece quando não conferem? A RN-302 exige que o trecho esteja na fonte "e as posições inicio e
  fim conferem", mas não diz se as posições vêm do LLM ou do código, nem o que fazer quando o
  trecho existe na fonte em outra posição ou aparece mais de uma vez. Caso: o LLM cita "migrei o
  sistema de cobrança para filas" com início 120, e o trecho está na posição 118. Opções: (A) o LLM
  devolve só o trecho; o código localiza a ocorrência (a primeira, se houver mais de uma) e grava as
  posições, e a conferência de posições protege o que é gravado; (B) o LLM devolve trecho e
  posições, e posição errada invalida a evidência (mais estrito; LLMs costumam errar contagem de
  caracteres, o que deve derrubar muitas evidências verdadeiras); (C) as posições do LLM são uma
  dica: valem se conferirem; se não, vale a ocorrência única do trecho na fonte, e trecho repetido
  com posição errada é inválido. Tarefas bloqueadas: nenhuma desta etapa (01.6 entrega
  `verify_excerpt`, estrito, e `locate_excerpt`, que servem às três opções); a resposta define o
  schema de saída do LLM e os casos de uso das etapas 5 e 6.

- **Q-01-2** (respondida no #2: opção (2) e item (d2)) (RN-302): qual é o conjunto exato da normalização? (a) Quais caracteres contam como
  aspas e como travessões, e para qual caractere cada grupo é unificado? Aspas simples e duplas
  viram o mesmo caractere? O hífen comum ("-") entra no grupo dos travessões? (b) "Espaços
  colapsados" inclui quebra de linha, tabulação e espaço não separável (U+00A0)? Caracteres
  invisíveis comuns em PDF, como o hífen condicional (U+00AD) e o espaço de largura zero (U+200B),
  são removidos ou mantidos? (c) Trecho vazio, só com espaços ou só com pontuação (ex.: "—") é
  evidência válida? Pelo texto, ele é "pedaço contínuo" de quase qualquer fonte e, com a RN-303,
  sustentaria nível 1. Opções: (1) mínima: “ ” viram ", ‘ ’ viram ', – e — viram -, todo espaço
  Unicode vira um espaço, invisíveis mantidos, trecho sem letra nem dígito inválido; (2) ampla:
  todas as variantes de aspas (inclusive « » „ ‚ ′ ″) e de traço (‐ ‑ ‒ – — ― −) unificadas e
  invisíveis removidos. Quanto mais caracteres unificados, mais evidências verdadeiras sobrevivem a
  pequenas diferenças de digitação do LLM; quanto menos, mais estrita é a conferência. Provisório:
  01.5 e 01.6 implementam a opção (1). Tarefas bloqueadas: nenhuma.

- **Q-01-3** (respondida no #2: (a1), (b1) e (c2)) (RN-303, RN-304): (a) o que conta como palavra? Marcadores do anonimizador (`[NOME]`,
  `[LINK_1]`) contam? Pontuação solta ("–", "•") conta? "full-stack", "Node.js" e "C#" são uma
  palavra? (b) Com várias evidências válidas para a mesma competência, qual é o
  `teto_da_RN-303` da fórmula da RN-304? Caso: evidências "Python" (item de lista de habilidades) e
  "desenvolvi a API de pagamentos em Python com testes automatizados" (9 palavras), nível proposto
  2, indicador de nível 2: pela melhor evidência, 2; pela pior, 1. Opções: (a1) palavra é uma
  sequência sem espaço com ao menos uma letra ou dígito, sem contar marcadores; (a2) qualquer
  sequência sem espaço; (b1) vale a melhor evidência, porque a RN-303 fala do que cada evidência
  sustenta; (b2) vale a pior (qualquer evidência curta limita a 1; uma evidência a mais pode baixar
  o nível); (b3) soma das palavras de todas as evidências. Provisório: (a1), a mais estrita, e
  (b1), a leitura literal. Tarefas bloqueadas: nenhuma.

- **Q-01-4** (respondida no #2: opção (B)) (RN-104, RN-310): como decidir "mesmo cargo", e qual linha da tabela vale primeiro?
  (a) Quando o cargo atual foi digitado (`matriz_id` vazio) ou o alvo é uma matriz rascunho, o que
  torna os cargos "o mesmo": o mesmo `matriz_id`, a mesma referência ESCO ou CBO da ocupação
  confirmada (RN-402), ou o texto? (b) Cargo atual na área OUTRA com o mesmo cargo como alvo (ex.:
  subir de degrau numa ocupação sem matriz curada): vale SUBIR_NIVEL (primeira linha) ou
  MUDANCA_AREA ("ou cargo atual na área OUTRA")? Opções: (A) mesmo cargo só com o mesmo `matriz_id`
  não vazio; cargo digitado nunca é o mesmo cargo; OUTRA sempre dá MUDANCA_AREA; (B) mesmo cargo
  também quando a ocupação confirmada do alvo tem a mesma referência ESCO ou CBO do cargo atual, e
  a tabela é lida de cima para baixo (SUBIR_NIVEL primeiro); (C) como (B), mas OUTRA sempre dá
  MUDANCA_AREA. O tipo só muda textos e métricas, mas precisa ser determinista. Tarefas
  bloqueadas: 01.12.

- **Q-01-5** (respondida no #2: opção (A)) (RN-510 passo 2, RN-503, RN-506, RN-811): o que acontece com a lacuna depois do passo 2
  (INFORMACAO)? A competência "recebe a evidência e o novo nível", que é ≥ esperado; pela RN-503 ela
  deixaria de ser lacuna (distância ≤ 0) e, se ESSENCIAL ou IMPORTANTE, viraria ponto forte pela
  RN-506; ao mesmo tempo, INFORMACAO é um tipo de lacuna e o mapa da RN-811 mostra o tipo. Caso:
  esperado 2, atual 1, exemplo aceito no nível 4. Perguntas: a competência continua na lista de
  lacunas, com tipo INFORMACAO? A distância passa a ser 0, negativa (−2) ou continua a original
  (1)? Ela conta também como ponto forte? O nível atual vira 4 ou fica no esperado? Opções: (A)
  continua como lacuna INFORMACAO, nível atual = aceito, distância 0, não é ponto forte; (B)
  continua como lacuna INFORMACAO com a distância original, para o mapa, e também é ponto forte;
  (C) sai das lacunas e vira ponto forte, e o ajuste no currículo vem da RN-512. Tarefas
  bloqueadas: 01.17.

- **Q-01-6** (respondida no #2: opção (A)) (RN-510 passos 2 e 3, RN-512, RN-301): exemplo válido com nível aceito 0 (indicador
  inexistente ou de outra competência, ou nível proposto 0). Pela leitura literal, como 0 < esperado,
  vale o passo 3 e o tipo é COMPETENCIA. Essa evidência conta como "aceita" para a RN-512 (gera
  item AJUSTE_CURRICULO) e fica ligada à competência? E, no passo 3 com 0 < aceito ≤ atual, a
  evidência é ligada à competência? Opções: (A) passo 3 (COMPETENCIA); "aceita" quer dizer nível
  aceito ≥ 1, então a evidência de nível 0 não gera ajuste nem é ligada; (B) passo 3; toda
  evidência com exemplo válido é aceita e gera ajuste; (C) nível aceito 0 conta como "sem exemplo
  válido" e segue os passos 4 a 6. Provisório: (A), que segue a letra do passo 3 e não atribui
  nada. Tarefas bloqueadas: nenhuma (01.15 implementa (A); outra resposta muda 01.15 e 01.16).

- **Q-01-7** (respondida no #2: (a) opção (B); (b) opção (B1)) (RN-508, RN-507, RN-510 passo 6, RN-511, RN-513): (a) pela condição (a), a entrevista
  termina quando nenhuma lacuna ALTA está NAO_CLASSIFICADA. Como a RN-507 pergunta na ordem da
  RN-505 (ALTA primeiro), lacunas MEDIA e BAIXA nunca são perguntadas na etapa 3, e, se houver
  lacunas mas nenhuma ALTA, a entrevista termina sem nenhuma pergunta, embora a RN só diga que a
  etapa 3 é pulada "sem lacunas". Consequência: lacunas MEDIA e BAIXA vão todas para "a confirmar",
  sem provas nem trilha, até um check-in (RN-705). É essa a intenção? (b) Se `perguntas_feitas`
  chega ao TETO_PERGUNTAS logo depois de uma resposta vaga que ainda permitia aprofundamento, a
  lacuna fica NAO_CLASSIFICADA ou vira PENDENTE? (Os dois vão para "a confirmar", mas o tipo entra
  na métrica de acerto da RN-904.) Opções para (a): (A) leitura literal; (B) depois das ALTA, a
  entrevista segue para MEDIA e BAIXA até o teto ou o pedido da pessoa; (C) literal, mas, sem
  nenhuma lacuna ALTA, pergunta as MEDIA. Opções para (b): (B1) fica NAO_CLASSIFICADA; (B2) vira
  PENDENTE. Tarefas bloqueadas: 01.18.

- **Q-01-8** (respondida no #2: opção (B)) (RN-610 passo 3, RN-611, RN-606, seção 4 `Plan.overview`): qual item sai quando a
  última lacuna tem vários itens, e o que a visão geral guarda? A RN-505 ordena lacunas, não itens,
  e uma lacuna COMPETENCIA pode ter até MAX_TOPICOS_POR_LACUNA itens de estudo (RN-606). Além
  disso, `Plan.overview` é uma lista de `competencia_id`, mas a RN-611 fala de itens: se só
  parte dos itens de uma lacuna sai, a competência fica na trilha e na visão geral ao mesmo tempo.
  Opções: (A) sai só o último item da última lacuna (pede uma ordem dos itens dentro da lacuna,
  como a ordem dos tópicos), e a visão geral passa a listar itens; (B) sai a última lacuna inteira,
  com todos os seus itens, e a visão geral continua listando competências; (C) sai o último item,
  e a competência só vai para a visão geral quando todos os seus itens saírem. Tarefas
  bloqueadas: 01.20 (e, por dependência, 01.21).

- **Q-01-9** (respondida no #2: opção (B)) (RN-610 passos 2, 4 e 5, RN-603): como as horas de cada item viram "dedique X h por
  semana, nas semanas A a B"? A regra não diz: (a) se "dividindo horas_semana entre eles" é divisão
  igual ou proporcional ao peso, e se um item sozinho numa semana recebe todas as horas; (b) como
  tratar semanas inteiras, já que horas do item ÷ fatia semanal raramente dá número inteiro
  (arredondar para cima pode estourar o total e violar o passo 5; para baixo, sobram horas); (c) a
  granularidade de X (hora inteira, meia hora, uma casa decimal) e se o passo 5 vale sobre os
  valores mostrados; (d) se as horas do passo 2 são mantidas ou recalculadas pelo agendamento;
  (e) o que acontece com um item que não cabe no horizonte depois do agendamento. Caso: 5 h por
  semana, 13 semanas (total 65 h), três itens de pesos 3, 2 e 1, com 32,5 h, 21,67 h e 10,83 h, e
  dois itens por vez a 2,5 h cada. O primeiro ocupa as semanas 1 a 13. O segundo precisa de 8,67
  semanas; com semanas inteiras, termina na 8 ou na 9, e o terceiro, nas semanas restantes,
  precisa de cerca de 2,7 h por semana, o que leva a carga semanal a cerca de 5,2 h, acima das
  5 h. Opções: (A) trilhos fixos: MAX_ITENS_SIMULTANEOS trilhos de `horas_semana` ÷
  MAX_ITENS_SIMULTANEOS; cada item, na ordem da RN-505, ocupa o próximo trilho livre por semanas
  inteiras, com X arredondado para baixo na granularidade escolhida; horas que não cabem se perdem,
  e o item que passa do horizonte vai para a visão geral; (B) semana a semana: em cada semana, os
  primeiros itens não concluídos (até MAX_ITENS_SIMULTANEOS) dividem `horas_semana` em partes
  iguais, um item sozinho recebe tudo, e o plano mostra para cada item a média semanal entre a
  primeira e a última semana; (C) as horas do passo 2 viram só a ordem e as semanas; X é a fatia
  igual da semana, e as horas finais de cada item são X × semanas. Tarefas bloqueadas: 01.21.

- **Q-01-10** (respondida no #2: opção (A)) (RN-506, RN-609, RN-611): em que ordem aparecem os pontos fortes, e como desempatar
  "por prioridade" na visão geral e em "a confirmar"? A RN-506 não define ordem, e
  `Plan.strengths` é uma lista; a RN-609 e a RN-611 dizem só "por prioridade". Opções: (A)
  visão geral e "a confirmar" na ordem completa da RN-505 (prioridade, distância, posição na
  matriz); pontos fortes por prioridade e depois posição na matriz; (B) as três listas por
  prioridade e depois posição na matriz; (C) pontos fortes na ordem da matriz. Tarefas bloqueadas:
  nenhuma desta etapa (01.13 devolve os pontos fortes como conjunto; 01.20 já devolve a visão
  geral na ordem da RN-505, pela opção (A)); a resposta é usada na montagem do plano, na etapa 7.

- **Q-01-11** (respondida no #2: opção (A)) (seção 4 `Session`, RN-208, RN-508, RN-514, RN-705, RN-706, RN-708): quais transições
  da máquina de estados não descritas valem? As RN listam os estados, mas só permitem derivar
  CURRICULO → OBJETIVO (RN-309), OBJETIVO → LACUNAS ou PLANO (RN-508, "sem lacunas"), LACUNAS →
  PLANO (RN-508) e LACUNAS ou PLANO → OBJETIVO (RN-514), que 01.22 implementa. Faltam: (a) o que
  leva de PLANO a CONCLUIDA (plano gerado? a pessoa confirma? sai da tela?) e se CONCLUIDA é final;
  (b) se dá para voltar ao OBJETIVO a partir de CONCLUIDA na mesma sessão ("a qualquer momento",
  RN-514) ou se isso abre uma sessão nova ou um check-in; (c) se a sessão pode voltar a CURRICULO
  ou se uma nova análise é sempre uma sessão nova (RN-208: "uma nova análise completa exige enviar
  o currículo de novo"); (d) para o check-in: a sessão começa em CHECKIN? Depois das perguntas da
  RN-705 e de uma mudança de objetivo (RN-708), por quais estados passa até CONCLUIDA?
  `perguntas_feitas` conta as perguntas do check-in contra TETO_PERGUNTAS_CHECKIN? Opções: (A)
  PLANO → CONCLUIDA quando a versão do plano é gerada; CONCLUIDA é final; nova análise e check-in
  são sessões novas; o check-in vai de CHECKIN a PLANO (passando por OBJETIVO e LACUNAS se o
  objetivo mudar) e termina em CONCLUIDA, com `perguntas_feitas` contando as perguntas do
  check-in; (B) como (A), mas CONCLUIDA aceita VOLTAR_AO_OBJETIVO na mesma sessão. Tarefas
  bloqueadas: 01.23 (e, por dependência, as tarefas da etapa 12 que usam a sessão de check-in).

- **Q-01-12** (respondida no #2: opção (b), e o corte de marcador na ponta é recusado) (RN-302,
  RN-303, RN-204): um trecho que é só um marcador do anonimizador (`[NOME]`, `[LINK_1]`) é
  evidência válida? E a conferência deve recusar posições que cortam um marcador na ponta?
  Encontrada na revisão das tarefas 01.6 e 01.7; o texto completo está na issue #2. A resposta
  muda o texto da RN-302 e afeta a etapa 4.
