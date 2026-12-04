# Etapa 05 — Adaptador de LLM: extração da etapa 1 e avaliação contra a matriz

> Origem: CLAUDE.md, "Ordem de implementação", item 5.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

Existe a porta `LLM`, com um adaptador real (provedor e modelo por variável de ambiente), um
cliente falso e um gravador de tudo o que é enviado. A extração da etapa 1 (RN-306) e a avaliação
contra a matriz (RN-501) rodam com saída validada por schema Pydantic, uma nova tentativa e caminho
seguro, e o código só aceita o que passa pelas RN-302 a RN-305. `avaliacao.rodar` faz a primeira
medição da manchete ("competências atribuídas sem evidência válida") nos casos da etapa 3, com o
dado pessoal medido sobre o texto completo de cada chamada.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-306 | Extração por schema (experiências, competências observadas com `GEN_n`, sugestão de cargo atual); cada item validado pelas funções do domínio e descartado se não passar | parcial (contrato de posições na Q-01-1) |
| RN-301, RN-302, RN-303, RN-304, RN-305 | Toda proposta do LLM (extração, avaliação, exemplo da RN-309) passa por `aceitar_nivel_generico` ou `aceitar_nivel_na_matriz` (etapa 1); descartes contados por motivo | parcial (regras no domínio, etapa 1; respostas da entrevista na etapa 6) |
| RN-501 | Avaliação de cada competência da matriz-alvo, temperatura 0, chave de cache (`perfil_versao`, `matriz_id`, `matriz_versao`, versão do prompt); sem currículo na sessão, só evidência da conta | parcial (cache persistido na etapa 8) |
| RN-502 | Schemas sem campo de decisão (nível aceito, lacuna, prioridade, ordem, tipo, horas); lacunas calculadas pelo domínio | parcial (entrevista na etapa 6; plano na etapa 7) |
| RN-308 | Autopercepção calculada depois da extração, com a evidência a citar escolhida por código | parcial (textos do assistente na etapa 9) |
| RN-309 | Remover e baixar livremente; adicionar ou subir só com exemplo; `editada_pela_pessoa`; confirmação do perfil | parcial (adicionar e subir dependem da Q-05-2; tela na etapa 9) |
| RN-310 | Sugestão do cargo atual conferida contra o repositório de matrizes; confirmação ou correção pela pessoa | parcial (escolha da experiência e datas na Q-05-3; tela na etapa 9) |
| RN-206 | Só os links confirmados viram `ProvaPublica`; o resto do mapa fica na memória da sessão | parcial (o que fica na conta, etapa 8) |
| RN-307 | Prova pública nunca atribui nem sobe nível; o conteúdo do link não é lido | parcial (ligação às competências na Q-05-1) |
| RN-204, RN-207 | A porta `LLM` só aceita `TextoAnonimizado` para texto da pessoa; a renderização de prompt recusa texto cru | sim, para as chamadas desta etapa |
| RN-205 | Falha do anonimizador: zero chamadas ao LLM, conferido pelo gravador | sim |
| RN-209, RN-210 | Schemas de saída com lista fechada de campos, sem campo sensível, de idade ou de tempo de experiência | parcial (métrica de evidência sensível na etapa 6) |
| RN-208 | Texto do currículo só na `MemoriaSessao`; avaliação sem currículo aceita só evidência da conta | parcial (descarte ao gerar o plano na etapa 7) |
| RN-401, RN-104, RN-410 | `definir_objetivo` usa a validação, a derivação do tipo de transição e o `MapaLacunas` do domínio; a avaliação registra `matriz_id` e `matriz_versao` | parcial (regras no domínio, etapa 1; tela na etapa 9) |
| RN-904 | Manchete (primeira medição), descartes por motivo, dado pessoal sobre o texto completo das chamadas | parcial (demais métricas na etapa 6) |
| RN-905 | `rodar` sai com 1 se a manchete ou o dado pessoal passar de 0, e com 2 se não conseguir medir | parcial (portão completo e workflow na etapa 6) |
| RN-908 | Versão do prompt em todo resultado; versões de prompts, provedor, modelo, matriz e conjunto no relatório | parcial (lista de domínios na etapa 7) |
| RN-901 | Prompts não contêm trechos dos casos de teste | sim |

## Depende de

- Etapa 1: `normalizar_texto`, `conferir_trecho`, `localizar_trecho` e `trecho_literal` (01.5,
  01.6), `aceitar_nivel_generico` e `aceitar_nivel_na_matriz` com `NivelAceito` e `MotivoDescarte`
  (01.9), `avaliar_autopercepcao` (01.10), `validar_objetivo` (01.11), `derivar_tipo_transicao`
  (01.12, bloqueada pela Q-01-4), `calcular_lacunas` e `MapaLacunas` (01.13), `Sessao` e
  `transicionar` (01.22), `Parametros` (01.2).
- Etapa 2: matriz TEC_DEV, porta `RepositorioMatrizes` e o leitor YAML (02.2); `pydantic` já
  adicionado em 02.2.
- Etapa 3: casos, gerador sintético e lista de dados plantados.
- Etapa 4: `TextoAnonimizado`, `preparar_curriculo`, `anonimizar_mensagem`, `MemoriaSessao`,
  métrica de dado pessoal, `avaliacao.rodar` e as guardas de 04.2.

## Entregáveis

- `backend/src/gradus/dominio/modelos.py`: `Perfil`, `Experiencia` e `ProvaPublica` (seção 4), que a
  etapa 1 deixou para "as etapas que os usam".
- `backend/src/gradus/portas/llm.py` (porta e propostas) e `portas/repositorio_contas.py` (só
  guardar e buscar avaliação pela chave da RN-501; a etapa 8 amplia).
- `backend/src/gradus/adaptadores/llm/`: `cliente.py`, `gravador.py`, `falso.py`,
  `estruturado.py`, `prompts.py`, `schemas.py`, `adaptador.py` (implementa a porta),
  `provedores/<provedor>.py`, `prompts/extracao_perfil/v1.md`, `prompts/avaliacao_matriz/v1.md`,
  `prompts/exemplo_perfil/v1.md` e `prompts/versoes.json`.
- `backend/src/gradus/adaptadores/persistencia/memoria.py` (repositório em memória até a etapa 8).
- `backend/src/gradus/casos_de_uso/analisar_curriculo.py` (extração, autopercepção, provas,
  edição, cargo atual, confirmação) e `casos_de_uso/definir_objetivo.py` (RN-501 e lacunas).
- `backend/src/gradus/config.py`: leitura de `LLM_PROVEDOR`, `LLM_MODELO` e `LLM_API_KEY` do
  ambiente (não são parâmetros da seção 13).
- `backend/avaliacao/metricas/manchete.py`, `backend/avaliacao/sistema_gradus.py` (etapas 1 e 2 da
  conversa; a entrevista entra na etapa 6) e `backend/avaliacao/rodar.py` ampliado.
- `docs/adr/NNNN-provedor-llm.md` (próximo número livre), depois da resposta da Q-05-4.
- `backend/pyproject.toml`: marcador `integracao_llm` registrado (o pytest roda com
  `--strict-markers`) e a dependência do cliente escolhido na Q-05-4.
- Testes em `tests/adaptadores/llm/`, `tests/casos_de_uso/`, `tests/avaliacao/` e
  `tests/arquitetura/test_privacidade.py` (ampliado).

## Tarefas

Cada tarefa vira um branch `etapa-05/<slug>` e um PR. Ordem de execução de cima para baixo.
Até a resposta da Q-05-4, tudo roda com o cliente falso; só 05.5 e 05.15 precisam do provedor.

- [ ] **05.1 Entidades do perfil e porta `LLM`** · RN-204, RN-207, RN-209, RN-306, RN-501, RN-502 · Tamanho M · Depende de: etapa 1, 04.1
  - Teste primeiro: `test_rn204_porta_llm_so_recebe_texto_anonimizado` (por `typing.get_type_hints`:
    todo parâmetro que leva texto da pessoa é `TextoAnonimizado`);
    `test_rn209_propostas_tem_lista_fechada_de_campos` (os campos de cada proposta são exatamente
    os da seção 4, sem idade, gênero, saúde, religião, raça, situação familiar ou intervalo);
    `test_rn502_propostas_sem_campo_de_decisao` (nenhum campo de nível aceito, lacuna, prioridade,
    ordem, tipo ou horas); `test_rn301_perfil_rejeita_competencia_com_nivel_sem_evidencia`.
  - Implementação: `Perfil`, `Experiencia` e `ProvaPublica` em `dominio/modelos.py`; em
    `portas/llm.py`, a porta com `extrair_perfil`, `avaliar_contra_matriz` e `estruturar_exemplo`
    (a etapa 6 acrescenta `redigir_pergunta` e `estruturar_resposta`), as propostas como
    dataclasses (`PropostaExtracao`, `PropostaAvaliacao`, `PropostaExemplo`) e
    `ResultadoLLM` (valor ou falha `SCHEMA_INVALIDO`/`ERRO_PROVEDOR`, sempre com versão do prompt e
    modelo).
  - Pronto quando: `uv run pytest`, `uv run mypy src` (estrito em portas e domínio) e
    `uv run lint-imports` passam.

- [ ] **05.2 Cliente do provedor, gravador e cliente falso** · RN-904, RN-908, RN-205, RN-804 · Tamanho M · Depende de: 05.1
  - Teste primeiro: `test_rn904_gravador_registra_todo_texto_enviado` (instruções, matriz, texto
    anonimizado e nova tentativa); `test_rn904_gravador_registra_tokens_e_latencia_por_chamada`;
    `test_rn908_gravador_registra_prompt_versao_e_modelo`;
    `test_rn804_repr_do_gravador_nao_mostra_texto`;
    `test_rn208_adaptadores_llm_nao_gravam_em_disco` (a guarda de 04.2 passa a cobrir
    `adaptadores/llm`).
  - Implementação: `adaptadores/llm/cliente.py` (protocolo interno `ClienteLLM.completar(pedido)
    -> RespostaCliente`, com mensagens, temperatura e uso de tokens); `gravador.py`
    (`ClienteGravador` envolve qualquer cliente e guarda em memória texto, prompt, versão, tokens e
    latência de cada chamada); `falso.py` (`ClienteFalso` com respostas roteirizadas por nome de
    prompt, para testes e para `rodar --llm falso`; nunca selecionável por `LLM_PROVEDOR`).
  - Pronto quando: `uv run pytest tests/adaptadores/llm tests/arquitetura` passa.

- [ ] **05.3 Prompts versionados e registro de versões** · RN-908, RN-501, RN-901, RN-204 · Tamanho P · Depende de: 05.1
  - Teste primeiro: `test_rn908_prompt_alterado_sem_nova_versao_falha` (hash do arquivo diferente
    do registrado em `versoes.json`); `test_rn908_toda_versao_registrada_tem_arquivo`;
    `test_rn901_prompts_nao_contem_trechos_dos_casos` (nenhuma sequência de 8 palavras dos casos da
    etapa 3 aparece em `prompts/`); `test_rn204_renderizar_recusa_texto_da_pessoa_sem_anonimizar`
    (variáveis declaradas como "da pessoa" no cabeçalho do prompt só aceitam `TextoAnonimizado`).
  - Implementação: `adaptadores/llm/prompts.py` com `carregar_prompt(nome) -> Prompt(nome, versao,
    texto, variaveis_da_pessoa)` e `renderizar(prompt, variaveis)`; um arquivo por versão em
    `prompts/<nome>/v<N>.md`; `prompts/versoes.json` com o hash de cada versão. A versão registrada
    é `nome@vN`.
  - Pronto quando: os testes passam.

- [ ] **05.4 Saída estruturada: schema Pydantic, uma nova tentativa e caminho seguro** · RN-306, RN-501, RN-509, RN-204 · Tamanho M · Depende de: 05.2, 05.3
  - Teste primeiro: `test_rn306_schema_invalido_tem_uma_nova_tentativa` (exatamente 2 chamadas);
    `test_rn306_segunda_falha_devolve_falha_sem_valor` (nada a atribuir);
    `test_rn306_saida_valida_na_primeira_nao_repete`;
    `test_rn306_erro_do_provedor_segue_a_mesma_regra` (uma nova tentativa, depois falha
    `ERRO_PROVEDOR`); `test_rn204_nova_tentativa_nao_acrescenta_texto_da_pessoa` (o segundo pedido
    tem o mesmo conteúdo da pessoa do primeiro, mais uma instrução fixa).
  - Implementação: `adaptadores/llm/estruturado.py` com `chamar_com_schema(cliente, prompt,
    variaveis, schema) -> ResultadoLLM`, validando com `model_validate_json`; schemas em
    `adaptadores/llm/schemas.py` com `extra="forbid"`.
  - Pronto quando: os testes passam.

- [ ] **05.5 Adaptador real do provedor** · RN-501, RN-908 · Tamanho M · Depende de: 05.4 · Bloqueada por: Q-05-4
  - Teste primeiro: `test_rn908_provedor_e_modelo_vem_do_ambiente`;
    `test_rn908_provedor_desconhecido_falha_na_composicao`;
    `test_rn501_temperatura_do_pedido_chega_ao_provedor` (cliente HTTP simulado no teste);
    `test_rn904_uso_de_tokens_da_resposta_vai_para_o_gravador`; um teste de integração marcado
    `integracao_llm`, pulado sem `LLM_API_KEY`.
  - Implementação: ADR "Provedor de LLM e cliente" com a escolha da Q-05-4; `uv add` do cliente;
    `adaptadores/llm/provedores/<provedor>.py`; seleção por `LLM_PROVEDOR` e `LLM_MODELO` no ponto
    de composição.
  - Pronto quando: os testes passam e `uv run pytest -m integracao_llm` passa com a chave no `.env`.

- [ ] **05.6 Extração da etapa 1: prompt e schema** · RN-306, RN-209, RN-210, RN-310 · Tamanho M · Depende de: 05.4 · Bloqueio parcial: Q-01-1 (campos de posição e o que o prompt pede sobre eles)
  - Teste primeiro: `test_rn209_schema_extracao_tem_lista_fechada_de_campos`;
    `test_rn210_schema_extracao_sem_tempo_de_experiencia_idade_ou_intervalo`;
    `test_rn306_indicador_da_extracao_so_aceita_gen_1_a_gen_4_ou_nulo`;
    `test_rn306_prompt_de_extracao_traz_a_escala_da_secao_2_1` (compara com a tabela de
    `docs/regras-de-negocio.md`); `test_rn306_adaptador_converte_schema_em_proposta`.
  - Implementação: `prompts/extracao_perfil/v1.md` (recebe só o currículo anonimizado e a escala
    da seção 2.1; pede experiências, competências observadas com nível proposto, trechos e
    `GEN_n`, e o cargo atual sugerido); `SchemaExtracao` com trecho obrigatório e `inicio`/`fim`
    opcionais até a Q-01-1; conversão em `PropostaExtracao` no `adaptador.py`.
  - Pronto quando: os testes passam com o cliente falso.

- [ ] **05.7 Caso de uso: analisar o currículo com extração validada** · RN-306, RN-301, RN-302, RN-303, RN-304, RN-205, RN-308 · Tamanho M · Depende de: 05.6, 04.13 · Bloqueio parcial: Q-01-1 (posição errada ou trecho repetido), Q-05-5 (ramo de falha dupla)
  - Teste primeiro (cliente falso com trechos únicos e posições certas, que passam em qualquer
    resposta da Q-01-1): `test_rn306_item_com_trecho_inexistente_e_descartado`;
    `test_rn306_experiencia_sem_evidencia_valida_e_descartada`;
    `test_rn304_nivel_proposto_acima_do_gen_n_e_rebaixado`;
    `test_rn303_trecho_curto_limita_a_1_na_extracao`;
    `test_rn301_competencia_sem_evidencia_valida_fica_com_nivel_0`;
    `test_rn304_descartes_contados_por_motivo_sem_texto`;
    `test_rn302_evidencia_guardada_e_o_literal_da_fonte`;
    `test_rn205_falha_do_anonimizador_nao_chama_o_llm` (gravador com zero chamadas);
    `test_rn308_autopercepcao_e_evidencia_a_citar_depois_da_extracao`.
  - Implementação: em `casos_de_uso/analisar_curriculo.py`, `analisar_curriculo(entrada,
    nivel_autodeclarado, portas, memoria)`: `preparar_curriculo` → `llm.extrair_perfil` →
    `aceitar_nivel_generico` por item, com `fonte_id` do currículo da sessão → `Perfil` →
    `avaliar_autopercepcao`; a evidência citada na SUBESTIMACAO é a primeira evidência válida da
    primeira competência de `competencias_de_maior_nivel` (decisão 6).
  - Pronto quando: `uv run pytest tests/casos_de_uso` passa.

- [ ] **05.8 Links confirmados como prova pública** · RN-206, RN-307 · Tamanho P · Depende de: 05.7 · Bloqueio parcial: Q-05-1 (a que competências o link se liga)
  - Teste primeiro: `test_rn206_so_links_confirmados_viram_prova_publica`;
    `test_rn206_tipo_da_prova_vem_da_classificacao_pelo_dominio`;
    `test_rn307_propriedade_prova_publica_nunca_muda_nivel` (Hypothesis: qualquer conjunto de
    confirmações deixa todos os níveis iguais);
    `test_rn307_confirmar_prova_nao_chama_llm_nem_abre_o_link` (gravador com zero chamadas; nenhuma
    porta de rede usada).
  - Implementação: `confirmar_provas(perfil, memoria, confirmacoes)` em
    `casos_de_uso/analisar_curriculo.py`; a URL sai do mapa da `MemoriaSessao`, nunca do LLM.
  - Pronto quando: os testes passam.

- [ ] **05.9 Edição livre e confirmação do perfil** · RN-309 · Tamanho P · Depende de: 05.7
  - Teste primeiro: `test_rn309_remover_experiencia_competencia_ou_evidencia_marca_editada`;
    `test_rn309_baixar_nivel_sem_exemplo_marca_editada`;
    `test_rn309_subir_nivel_ou_adicionar_sem_exemplo_e_recusado`;
    `test_rn309_remover_a_ultima_evidencia_leva_o_nivel_a_0` (RN-301);
    `test_rn309_confirmar_perfil_leva_a_sessao_para_objetivo` (evento `PERFIL_CONFIRMADO`, 01.22).
  - Implementação: `editar_perfil(perfil, edicao)` e `confirmar_perfil(sessao, perfil)` em
    `casos_de_uso/analisar_curriculo.py`.
  - Pronto quando: os testes passam.

- [ ] **05.10 Adicionar competência ou subir nível com exemplo** · RN-309, RN-305, RN-207 · Tamanho M · Depende de: 05.9, 04.14 · Bloqueada por: Q-05-2
  - Teste primeiro: `test_rn309_exemplo_valido_adiciona_competencia_marcada_editada`;
    `test_rn309_exemplo_de_curso_ou_outro_nao_sustenta`; `test_rn207_exemplo_anonimizado_antes_do_llm`;
    `test_rn309_nivel_aceito_menor_que_o_pedido` (comportamento conforme a Q-05-2).
  - Implementação: `prompts/exemplo_perfil/v1.md`; `estruturar_exemplo` na porta; mensagem por
    `anonimizar_mensagem` → LLM → `aceitar_nivel_generico` com origem CONVERSA (RN-305).
  - Pronto quando: os testes passam com o cliente falso.

- [ ] **05.11 Cargo atual sugerido e confirmado** · RN-310, RN-104 · Tamanho P · Depende de: 05.7 · Bloqueio parcial: Q-05-3 (escolha da experiência e conferência das datas)
  - Teste primeiro: `test_rn310_sugestao_com_matriz_ou_degrau_inexistente_vira_texto_livre`;
    `test_rn310_pessoa_corrige_escolhendo_cargo_curado_e_degrau`;
    `test_rn310_cargo_escrito_exige_area`.
  - Implementação: `confirmar_cargo_atual(perfil, escolha, repositorio_matrizes)`; a sugestão do
    LLM só é mostrada; o valor que fica é o que a pessoa confirma.
  - Pronto quando: os testes passam.

- [ ] **05.12 Avaliação contra a matriz: prompt e schema** · RN-501, RN-209, RN-502 · Tamanho M · Depende de: 05.4, etapa 2 · Bloqueio parcial: Q-01-1 (campos de posição)
  - Teste primeiro: `test_rn502_schema_avaliacao_sem_campo_de_decisao`;
    `test_rn209_schema_avaliacao_tem_lista_fechada_de_campos`;
    `test_rn501_pedido_de_avaliacao_usa_temperatura_0`;
    `test_rn501_evidencia_cita_trecho_do_curriculo_ou_id_de_evidencia_da_conta`.
  - Implementação: `prompts/avaliacao_matriz/v1.md` (competências, indicadores com IDs e nível,
    currículo anonimizado quando existe e evidências da conta com IDs); schema por competência:
    `competencia_id`, `nivel_proposto`, evidências (trecho do currículo ou `evidencia_id`) e
    `indicador_id`.
  - Pronto quando: os testes passam com o cliente falso.

- [ ] **05.13 Caso de uso: definir o objetivo e avaliar contra a matriz** · RN-501, RN-301, RN-304, RN-208, RN-410, RN-401, RN-104, RN-502 · Tamanho M · Depende de: 05.12, 05.7 · Bloqueio parcial: Q-01-1, Q-05-5 (ramo de falha dupla), Q-05-1 (só `com_prova_publica`)
  - Teste primeiro: `test_rn501_indicador_de_outra_competencia_vira_nivel_0`;
    `test_rn501_competencia_ausente_na_resposta_fica_com_nivel_0`;
    `test_rn501_competencia_fora_da_matriz_e_descartada_e_contada`;
    `test_rn501_sem_curriculo_na_sessao_so_aceita_evidencia_da_conta`;
    `test_rn501_resultado_guardado_pela_chave_nao_chama_o_llm_de_novo`;
    `test_rn501_chave_muda_com_a_versao_do_prompt`;
    `test_rn410_avaliacao_registra_matriz_e_versao`;
    `test_rn502_lacunas_calculadas_pelo_dominio_e_nao_pelo_llm` (cliente falso que devolve campos
    extras de lacuna: o schema reprova).
  - Implementação: `casos_de_uso/definir_objetivo.py`: `validar_objetivo` → `derivar_tipo_transicao`
    (quando 01.12 estiver pronta) → busca no repositório pela chave da RN-501 → senão
    `llm.avaliar_contra_matriz` → `aceitar_nivel_na_matriz` por competência → guarda pela chave →
    `calcular_lacunas` → evento `OBJETIVO_CONFIRMADO`. Porta `RepositorioContas` só com
    `buscar_avaliacao` e `guardar_avaliacao`, e adaptador em memória.
  - Pronto quando: `uv run pytest tests/casos_de_uso` passa.

- [ ] **05.14 `rodar`: manchete, descartes, versões e dado pessoal sobre as chamadas** · RN-904, RN-905, RN-908, RN-301 · Tamanho M · Depende de: 05.7, 05.13, 04.16 · Bloqueio parcial: Q-05-6 (comportamento no CI sem chave; até a resposta vale a decisão 9)
  - Teste primeiro: `test_rn904_manchete_conta_competencia_com_nivel_sem_evidencia_que_confere`;
    `test_rn904_manchete_conta_indicador_de_outra_competencia`;
    `test_rn904_verificador_independente_concorda_com_o_dominio` (corpus de exemplos com acentos,
    aspas, travessões e marcadores: as duas implementações dão o mesmo veredito);
    `test_rn904_descartes_por_motivo_sem_texto`;
    `test_rn904_dado_pessoal_medido_no_texto_completo_das_chamadas` (gravador);
    `test_rn905_manchete_acima_de_zero_sai_com_1`;
    `test_rn905_falha_do_provedor_sai_com_2_e_nao_com_zero_falso`;
    `test_rn905_sem_variaveis_do_llm_sai_com_2_e_diz_por_que`;
    `test_rn908_relatorio_registra_prompts_provedor_modelo_matriz_e_conjunto`.
  - Implementação: `avaliacao/metricas/manchete.py` (reconfere, com implementação própria da
    normalização da RN-302, toda competência observada ou avaliada com nível ≥ 1 contra os textos
    anonimizados guardados na rodada e contra a matriz); `avaliacao/sistema_gradus.py` com as
    etapas 1 e 2 da conversa; `rodar.py` com `--llm real|falso` (falso não conta como medição da
    manchete e o relatório diz isso).
  - Pronto quando: `uv run python -m avaliacao.rodar --llm falso` sai com 0 nos 10 casos e os
    testes passam.

- [ ] **05.15 Primeira medição da manchete** · RN-904, RN-908 · Tamanho P · Depende de: 05.5, 05.14 · Bloqueada por: Q-05-4, Q-01-1
  - Teste primeiro: nenhum novo; a tarefa é uma rodada de referência.
  - Implementação: `uv run python -m avaliacao.rodar` com o provedor real; o relatório
    `avaliacao/relatorios/AAAA-MM-DD.md` entra no PR. Se a manchete passar de 0, a tarefa vira
    investigação do caminho que atribuiu nível (nunca afrouxar a conferência); se o dado pessoal
    passar de 0, volta para o anonimizador.
  - Pronto quando: o relatório versionado mostra "competências atribuídas sem evidência válida: 0" e
    "dados pessoais que chegaram ao LLM: 0", com as versões da RN-908.

## Decisões técnicas

1. **Porta por tarefa, não genérica.** `LLM` tem um método por uso (extrair, avaliar, estruturar
   exemplo; a etapa 6 acrescenta pergunta e resposta) e fala em dataclasses do domínio. Pydantic
   fica no adaptador: a porta só importa o domínio.
2. **Dois níveis no adaptador.** `adaptador.py` (prompts, schemas, conversão) chama um
   `ClienteLLM` interno; o gravador envolve o cliente, então mede exatamente o texto que sai do
   processo, inclusive instruções e novas tentativas.
3. **Nova tentativa:** o mesmo pedido mais uma instrução fixa ("responda só no formato pedido"),
   sem repetir o erro de validação (que pode ecoar texto). Erro do provedor segue a mesma regra:
   uma nova tentativa e depois falha.
4. **Temperatura 0** em todas as chamadas desta etapa (a RN-501 exige na avaliação; nas outras,
   favorece rodadas reprodutíveis). Fica nos metadados do prompt; o teste fixa 0 na avaliação.
5. **Posições** seguem a decisão da etapa 1 (code points do texto anonimizado, `fim` exclusivo,
   trecho guardado = literal da fonte). O schema aceita trecho com ou sem posições até a Q-01-1;
   a resolução fica numa função só do caso de uso.
6. **Evidência a citar na SUBESTIMACAO** (RN-308): a primeira evidência válida da primeira
   competência de `competencias_de_maior_nivel`, na ordem devolvida pela etapa 1. É escolha
   determinística, sem LLM.
7. **Cache da RN-501:** `RepositorioContas` mínimo (`buscar_avaliacao`, `guardar_avaliacao`) com
   adaptador em memória; a etapa 8 implementa em SQL sem mudar o caso de uso.
8. **Manchete por verificador independente.** A métrica reimplementa a conferência em
   `avaliacao/`, sem chamar o domínio, para pegar defeito de ligação (nível que chega por um
   caminho que pulou o domínio). Um teste garante que as duas implementações concordam.
9. **Modo padrão de `rodar` até a Q-05-6:** com `LLM_PROVEDOR`, `LLM_MODELO` e `LLM_API_KEY`
   presentes, usa o provedor real; faltando algum, sai com 2 e diz o que falta (nunca passa em
   silêncio). `--llm falso` roda o fluxo sem medir a manchete. Falha do provedor em qualquer
   chamada também sai com 2, para não produzir um zero falso. O autor configura as variáveis e o
   segredo do repositório antes do merge de 05.14.
10. **Custo:** o gravador guarda tokens; preço por token vem de variáveis de ambiente definidas
    pelo autor (Q-05-4). Sem elas, o relatório mostra tokens e "custo não configurado". Nenhum
    preço no código.
11. **Prompts sem dados dos casos:** escritos depois do conjunto de teste e conferidos por teste
    (05.3), para evitar sobreajuste e vazamento.

## Riscos

- **LLM erra posições ou parafraseia o trecho**, e muita evidência verdadeira cai. Mitigação: a
  Q-01-1 decide; os descartes por motivo aparecem no relatório.
- **Zero falso na manchete** (nada atribuído porque tudo falhou). Mitigação: decisão 9 (falha do
  provedor sai com 2) e contagem de falhas de schema no relatório.
- **Mudança de provedor muda resultados.** Mitigação: provedor, modelo e versões no relatório
  (RN-908); rodada de referência a cada troca.
- **Custo e tempo no CI** com o provedor real. Mitigação: Q-05-6; paralelismo configurável em
  `rodar`.
- **Prompt que pede dado sensível ou tempo de experiência** por descuido. Mitigação: schemas com
  lista fechada de campos (testes) e revisão do `guardiao-privacidade` em todo PR de prompt.

## Questões abertas sobre as regras

> Respostas do autor na issue #6 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

As posições do trecho (quem informa `inicio` e `fim`) já estão na **Q-01-1**; esta etapa depende
dela em 05.6, 05.7, 05.12, 05.13 e 05.15.

- **Q-05-1** (respondida no #6: opção (a)) (RN-307, RN-206, seção 4 `ProvaPublica` e `AvaliacaoCompetencia.com_prova_publica`): a
  que se referem os `competencia_ids` de uma prova pública? A pessoa confirma links na etapa 1,
  quando só existem competências observadas (rótulo livre, sem `id`), mas `com_prova_publica` é um
  campo da avaliação contra a matriz-alvo, que só existe depois da etapa 2. Opções: (a) a pessoa
  liga o link a competências observadas (que ganham `id`), e a avaliação marca
  `com_prova_publica` quando a competência da matriz usa evidência de uma competência observada
  ligada; (b) a pessoa liga os links a competências da matriz depois de escolher o objetivo;
  (c) o LLM propõe a correspondência entre rótulo observado e competência da matriz, e a pessoa
  confirma. Tarefas bloqueadas: 05.8 (só a ligação às competências) e 05.13 (só
  `com_prova_publica`).
- **Q-05-2** (respondida no #6: opção (a)) (RN-309, RN-304, RN-305): como fica o perfil quando a pessoa sobe um nível ou adiciona
  uma competência com exemplo? (i) Se o nível aceito pelo exemplo for menor que o pedido, vale o
  maior entre o atual e o aceito (como no passo 3 da RN-510) ou a mudança é recusada inteira?
  (ii) Na competência adicionada, o indicador é `GEN_n`, como na extração? (iii) Competência
  adicionada com nível aceito 0 entra no perfil (com nível 0) ou é descartada? Opções: (a) maior
  entre atual e aceito, `GEN_n`, nível 0 descartado; (b) mudança só se o aceito for igual ou
  maior que o pedido, senão nada muda e a pessoa vê o nível aceito; (c) como (a), mas nível 0 entra
  marcado como editado. Tarefas bloqueadas: 05.10.
- **Q-05-3** (respondida no #6: opção (a)) (RN-310, RN-210, RN-306): o cargo atual sai "da experiência mais recente". (i) Quem
  escolhe essa experiência: o código, pelas datas, ou o LLM? E sem datas, ou com experiências
  simultâneas? (ii) As datas de início e fim vêm do LLM e não são conferidas (a RN-302 só confere o
  trecho); elas precisam aparecer no trecho da experiência? Opções: (a) o código escolhe (sem data
  de fim = atual; depois, maior data de início; empate pela ordem no currículo), o LLM só sugere o
  mapeamento para cargo curado e área, e datas que não aparecem no trecho viram nulas; (b) o LLM
  escolhe e sugere tudo, e a confirmação da pessoa (já exigida pela RN-310) basta. Tarefas
  bloqueadas: 05.11 (só a escolha da experiência e a conferência das datas).
- **Q-05-4** (respondida no #6: Anthropic, SDK oficial, com ADR novo) (CLAUDE.md "Stack", ADR 0001; decisão do autor, não ambiguidade de RN): qual provedor
  de LLM e qual biblioteca cliente? A stack diz "provedores por API, atrás das portas; provedor e
  modelo em variáveis de ambiente", sem nomear provedor, biblioteca ou preço, e o plano não pode
  inventar. Opções: (a) o autor escolhe o provedor e o SDK oficial dele (ADR novo e `uv add`);
  (b) cliente HTTP genérico, sem SDK (exige escolher a biblioteca HTTP, também fora da stack; a
  etapa 7 tem a mesma necessidade para a busca, Q-07-11). Junto: os preços por token para a métrica
  de custo da RN-904, em variáveis de ambiente. Tarefas bloqueadas: 05.5 e 05.15.
- **Q-05-5** (respondida no #6: opção (c)) (RN-306, RN-501; CLAUDE.md "Convenções"): qual é o caminho seguro quando o LLM falha
  duas vezes na extração ou na avaliação? O CLAUDE.md diz "segue o caminho seguro da RN (nada é
  atribuído)", mas nenhuma das duas RN define esse caminho. Na avaliação, "nada atribuído" é nível
  0 em todas as competências: todas viram lacuna, a entrevista pergunta tudo e o mapa mostra 0 onde
  o currículo talvez prove mais. Opções: (a) nível 0 em tudo e a sessão segue; (b) a etapa para
  com mensagem de erro, sem calcular lacunas, e a pessoa tenta de novo; (c) na extração, perfil
  vazio e a pessoa acrescenta por exemplos (RN-309); na avaliação, (b). Tarefas bloqueadas: 05.7 e
  05.13 (só o ramo de falha dupla).
- **Q-05-6** (respondida no #6: opção (b)) (RN-905, RN-904, RN-814): como fica a avaliação no CI quando ela passa a chamar o
  provedor real? Hoje são ~10 casos × (2 chamadas + até 2 por pergunta, com `TETO_PERGUNTAS` 15) por
  PR que toca domínio, LLM, casos de uso, avaliação ou matrizes; PRs sem acesso ao segredo
  (Dependabot, forks) não conseguem medir; `TETO_CUSTO_MENSAL_USD` é "a definir" e vale para a
  demo, não para o CI. Opções: (a) conjunto inteiro com o provedor real em todo PR, e falta de chave
  reprova o PR; (b) cache das respostas por hash do pedido completo (prompt, versão, modelo,
  entrada) entre execuções do CI, com rodada completa sem cache agendada ou manual; (c) subconjunto
  fixo no PR e conjunto inteiro manual ou agendado; e, sem segredo: reprovar ou rodar só as métricas
  que não dependem do LLM, com aviso. É a mesma dúvida da Q-10-9 (seis cargos) e toca a Q-13-4
  (rodada completa): unificar. Tarefas bloqueadas: 06.12; 05.14 segue com a decisão 9.
