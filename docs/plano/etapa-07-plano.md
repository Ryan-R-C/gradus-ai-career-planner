# Etapa 07 — Plano: template, ajustes, provas, trilha, alocação e busca na web

> Origem: CLAUDE.md, "Ordem de implementação", item 7.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

Ao fim da etapa, o caso de uso `gerar_plano` transforma o resultado da entrevista (etapa 6) num
`Plano` completo: requisitos formais, mapa de lacunas, pontos fortes, ajustes no currículo, provas,
trilha de estudo com horas, "a confirmar", visão geral e aviso fixo. A estrutura, os itens, as horas
e os links são decididos por código determinístico; o LLM só redige campos de texto, sob
salvaguardas. Os recursos vêm só da busca na web, em domínios da lista mantida à mão, e são
conferidos antes de aparecer. Há revisão pela pessoa e exportação em Markdown e PDF. Ainda sem banco
(planos e cache em memória; persistência na etapa 8) e sem tela (etapa 9).

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-105 | Textos gerados, consulta de busca e recursos no idioma da interface; trechos de evidência no idioma original | parcial (interface na etapa 9; Q-07-5, Q-07-8) |
| RN-208 | `gerar_plano` descarta o texto anonimizado do currículo da `MemoriaSessao` | parcial (retenção entre requisições na etapa 8, Q-08-1) |
| RN-210 | Prompts de redação do plano não recebem datas nem intervalos | parcial (regra geral nas etapas 4 a 6) |
| RN-401 | Tipo de empresa só entra na redação, depois do anonimizador | parcial (validação na etapa 1, formulário na 9) |
| RN-407 | Rótulo de matriz rascunho no template e nas exportações (chave de tradução) | parcial (rascunho na etapa 11; texto en na Q-11-11) |
| RN-408 | Requisito formal nunca vira lacuna nem item; rascunho sem requisitos e com o aviso no lugar | parcial (rascunho na etapa 11) |
| RN-410 | Plano registra `matriz_id`, `matriz_versao` e `perfil_versao` | parcial (persistência na 8, check-in na 12) |
| RN-502 | Itens, ordem, horas e links do plano determinísticos, sem LLM | parcial (domínio da etapa 1) |
| RN-506 | Pontos fortes entram no plano | parcial (cálculo na etapa 1; ordem na Q-01-10) |
| RN-512 | Toda evidência de conversa aceita nos passos 2 e 3 da RN-510 vira item AJUSTE_CURRICULO | sim (a classificação é da etapa 1) |
| RN-513 | Lacunas PENDENTE e NAO_CLASSIFICADA vão para "a confirmar" | sim |
| RN-601 | Montagem por template, na ordem da regra; LLM só nos campos de texto | sim (exibição na etapa 9) |
| RN-602 | Todo item aponta `competencia_id` e evidências | parcial (exibição da origem na etapa 9) |
| RN-603 | Horizonte usado na alocação do plano | parcial (cálculo na etapa 1, 01.11) |
| RN-604 | Ajustes: um por evidência, limite, prioridade, semana 1, números conferidos | sim, exceto Q-07-5, Q-07-6 e Q-07-7 |
| RN-605 | Provas: um item por lacuna EVIDENCIA, tipo da matriz, critério de pronto, regra da certificação | parcial (tipos padrão do rascunho na etapa 11; Q-07-3) |
| RN-606 | Trilha: até `MAX_TOPICOS_POR_LACUNA` tópicos com critério "como saber que aprendi" | sim, depois de Q-07-1 |
| RN-607 | Busca: consulta sem dado da pessoa, lista de domínios, conferência do link, limite, cache, "sem recurso verificado", LLM sem URL | sim, depois de Q-07-2, Q-07-9, Q-07-10 e Q-07-11 |
| RN-608 | Bloco de requisitos formais com fonte oficial e situação marcada pela pessoa | parcial (tela na etapa 9) |
| RN-609 | "A confirmar" sem horas e fora da trilha | sim (desempate na Q-01-10) |
| RN-610 | Integração da alocação da etapa 1 aos itens PROVA e ESTUDO; frase "dedique X h por semana, nas semanas A a B" | parcial (algoritmo na etapa 1) |
| RN-611 | Itens que saem do horizonte aparecem na visão geral, sem horas | sim, depois de Q-01-8 |
| RN-612 | Marcar FEITO ou DESCARTADO, novo texto sob as mesmas regras, redistribuição | parcial (redistribuição na Q-07-4; tela na etapa 9) |
| RN-613 | Exportação em Markdown e PDF com data, versão, matriz, rótulo de rascunho e aviso fixo | parcial (rota e botões na etapa 9) |
| RN-704 | Marcar FEITO no plano não sobe nível | parcial (check-in na etapa 12) |
| RN-807 | Aviso fixo exato nos arquivos de tradução e nas exportações | parcial (tela na etapa 9) |
| RN-808 | Lista de termos proibidos (pt e en), filtro, nova geração e template neutro | parcial (textos fixos da interface conferidos na etapa 9) |
| RN-809 | Prompts de redação com o mesmo tom para pontos fortes e lacunas | parcial (textos fixos na etapa 9) |
| RN-812 | Catálogo de textos fixos do backend lido dos arquivos de tradução | parcial (frontend na etapa 9) |
| RN-904 | Métricas de links fora da lista, links quebrados e números trocados por `[preencher]` | parcial (demais métricas nas etapas 4 a 6 e 13) |
| RN-905 | Workflow de avaliação também roda quando mudam a busca, as listas e os prompts do plano | parcial (etapa 6) |
| RN-908 | Versão da lista de domínios e dos prompts do plano registrada na rodada | parcial (etapas 4 a 6) |

## Depende de

- Etapa 1: entidades e enums (`modelos.py`), lacunas, prioridade e ordem (RN-505), pontos fortes
  (RN-506), horizonte (01.11), classificação que devolve as evidências aceitas nos passos 2 e 3
  (01.15), alocação (`distribuir_horas`, `alocar_horas` e `agendar`, 01.19 a 01.21), `Parametros`
  em `config.py` e porta `Relogio`.
- Etapa 2: matriz validada (competências, importância, indicadores, `tipos_prova`,
  `requisitos_formais`) e a matriz TEC_DEV.
- Etapa 3: casos sintéticos e executor (07.33).
- Etapa 4: `MemoriaSessao`, anonimizador (tipo de empresa), porta `DetectorIdioma` com o adaptador
  lingua (idioma da página) e `avaliacao.rodar` com códigos de saída.
- Etapa 5: porta `LLM`, validação por schema com uma nova tentativa, prompts versionados.
- Etapa 6: entrevista de ponta a ponta (lacunas classificadas e evidências de conversa) e o script
  de avaliação no CI.

Etapas de outros lotes que dependem desta: 10 (domínios de ENFERMAGEM em
`dados/dominios_permitidos.yaml`, 10.2), 11 (tipos de prova padrão, rótulo e aviso do rascunho,
11.5 e 11.8), 12 (geração de nova versão, RN-612 e filtro da RN-808) e 13 (o juiz lê os planos).

## Entregáveis

- `backend/src/gradus/dominio/modelos.py`: `Plano`, `ItemPlano`, `Recurso`, `Topico` e extensões
  (ver Decisões técnicas).
- `backend/src/gradus/dominio/plano.py`: "a confirmar", pontos fortes, requisitos, itens, horas,
  montagem e seções do template, revisão (RN-601 a RN-612).
- `backend/src/gradus/dominio/salvaguardas.py` (novo): números (RN-604), URL, preço, duração e
  avaliação (RN-607, passo 5), termos proibidos (RN-808), nome de certificação (RN-605).
- `backend/src/gradus/dominio/recursos.py` (novo): domínio permitido, termo-chave e limite de links
  (RN-607).
- `backend/src/gradus/portas/`: `busca_web.py` (`BuscaWeb`), `verificador_link.py`
  (`VerificadorLink`), `cache_busca.py` (`CacheBusca`), `catalogo_textos.py` (`CatalogoTextos`),
  `listas.py` (`ListaDominiosPermitidos`, `ListaTermosProibidos`), `conversor_pdf.py` (`ConversorPdf`).
- `backend/src/gradus/casos_de_uso/`: `redigir.py`, `buscar_recursos.py`, `gerar_plano.py`,
  `revisar_plano.py`, `exportar_plano.py`.
- `backend/src/gradus/adaptadores/busca_web/`: `falso.py`, `fabrica.py`, `verificador_http.py`,
  `cache_memoria.py` e o adaptador do provedor (07.22).
- `backend/src/gradus/adaptadores/listas/`: leitura e validação dos YAML de domínios e de termos,
  com `__main__.py` (`uv run python -m gradus.adaptadores.listas`).
- `backend/src/gradus/adaptadores/textos/catalogo_json.py`.
- `backend/src/gradus/adaptadores/exportacao/pdf_weasyprint.py`.
- `backend/src/gradus/adaptadores/llm/prompts/`: `redigir_ajuste_curriculo`, `redigir_prova`,
  `redigir_topico_estudo` (e o de origem dos tópicos, se a Q-07-1 pedir), no formato versionado da
  etapa 5.
- `backend/src/gradus/config.py`: `MAX_AJUSTES_CURRICULO`, `MAX_TOPICOS_POR_LACUNA`,
  `MAX_LINKS_POR_TOPICO`, `CACHE_BUSCA_DIAS`, mais as configurações técnicas da busca (tempo limite,
  bytes lidos, saltos de redirecionamento) e o caminho dos arquivos de tradução.
- `dados/dominios_permitidos.yaml` e `dados/termos_proibidos.yaml`.
- `frontend/src/i18n/pt-BR.json` e `frontend/src/i18n/en.json`: chaves `plano.*`, `exportacao.*`,
  `plano.item_neutro.*`, `entrevista.pergunta_neutra`.
- `backend/avaliacao/rodar.py` e o executor: plano ao fim de cada caso e as métricas novas.
- `.github/workflows/ci.yml` (validação das listas, dependências de sistema do WeasyPrint) e
  `.github/workflows/avaliacao.yml` (caminhos novos).
- ADR: textos fixos do backend; cliente HTTP da busca (se ainda não houver um da etapa 5).
- Testes em `backend/tests/dominio/`, `backend/tests/casos_de_uso/` e `backend/tests/adaptadores/`.

## Tarefas

Cada tarefa vira um branch `etapa-07/<id>-<slug>` e um PR. Ordem de execução de cima para baixo.

### Estrutura do plano (domínio)

- [ ] **07.1 Entidades do plano** · Seção 4, RN-602, RN-410, RN-604 · Tamanho P · Depende de: etapa 1 (01.4)
  - Teste primeiro: `test_rn602_item_sem_competencia_id_e_invalido`;
    `test_rn410_plano_exige_matriz_id_matriz_versao_e_perfil_versao`;
    `test_rn604_item_ajuste_fica_na_semana_1_sem_horas` (invariante de `ItemPlano`);
    `test_rn607_recurso_tem_url_titulo_dominio_idioma_e_data`.
  - Implementação: em `dominio/modelos.py`, `Plano`, `ItemPlano`, `Recurso` (seção 4) e `Topico`
    (competência, posição e os campos que a Q-07-1 e a Q-07-2 fecharem), como dataclasses congeladas
    com os enums `TipoItem` (AJUSTE_CURRICULO, PROVA, ESTUDO), `StatusItem` e `SituacaoRequisito`;
    extensões: `Plano.idioma`, `Plano.versoes_prompt`, `Plano.itens_fora_do_horizonte`,
    `ItemPlano.tipo_prova_id`, `ItemPlano.texto_neutro`. Horas em `Fraction`, como a alocação.
  - Pronto quando: `uv run pytest tests/dominio/test_modelos.py -q` e `uv run mypy src` passam.

- [ ] **07.2 "A confirmar", pontos fortes e requisitos formais** · RN-609, RN-513, RN-506, RN-608, RN-408 · Tamanho M · Depende de: 07.1, etapa 2
  - Teste primeiro: `test_rn609_pendente_e_nao_classificada_vao_para_a_confirmar`;
    `test_rn609_a_confirmar_por_prioridade_alta_antes_de_media_antes_de_baixa` (só o nível de
    prioridade; o desempate é da 07.6); `test_rn609_a_confirmar_sem_horas_e_fora_da_trilha`;
    `test_rn513_lacuna_nao_resolvida_ao_fim_da_entrevista_vai_para_a_confirmar`;
    `test_rn506_pontos_fortes_do_conjunto_da_etapa_1_entram_no_plano`;
    `test_rn608_requisitos_da_matriz_entram_com_fonte_oficial_e_nao_informado`;
    `test_rn608_pessoa_marca_tenho_nao_tenho_ou_em_andamento`;
    `test_rn608_situacao_nao_e_deduzida_do_curriculo` (perfil com evidência que cita o requisito
    continua NAO_INFORMADO); `test_rn408_requisito_formal_nunca_vira_lacuna_nem_item`;
    `test_rn408_matriz_rascunho_sem_requisitos_e_com_aviso`.
  - Implementação: em `dominio/plano.py`, `competencias_a_confirmar(mapa_lacunas)`,
    `pontos_fortes_do_plano(...)`, `requisitos_do_plano(matriz)`,
    `marcar_requisito(plano, requisito_id, situacao)` e `mostra_aviso_requisitos_rascunho(matriz)`.
  - Pronto quando: `uv run pytest tests/dominio/test_plano.py -q` passa.

- [ ] **07.3 Itens do plano: ajustes, provas e estudo** · RN-604, RN-512, RN-605, RN-606, RN-602, RN-502 · Tamanho M · Depende de: 07.1, etapa 1 (01.15)
  - Teste primeiro: `test_rn604_um_ajuste_por_evidencia_de_conversa_aceita`;
    `test_rn604_no_maximo_max_ajustes_curriculo_dos_de_maior_prioridade` (desempate pela ordem da
    RN-505 e depois pela ordem das evidências); `test_rn604_ajuste_na_semana_1_sem_horas`;
    `test_rn512_ajuste_gerado_mesmo_quando_a_lacuna_continua` (passo 3 da RN-510);
    `test_rn605_um_item_prova_por_lacuna_evidencia`;
    `test_rn606_no_maximo_max_topicos_por_lacuna_por_lacuna_competencia`;
    `test_rn606_lacuna_pendente_ou_nao_classificada_nao_gera_item`;
    `test_rn602_todo_item_aponta_competencia_e_evidencias` (ajuste: a evidência de conversa; prova e
    estudo: as evidências da avaliação, quando houver);
    `test_rn502_propriedade_mesmas_entradas_mesmos_itens` (Hypothesis, inclusive com a entrada
    embaralhada).
  - Implementação: em `dominio/plano.py`, `itens_ajuste(evidencias_aceitas, mapa_lacunas, *,
    max_ajustes_curriculo)`, `itens_prova(mapa_lacunas, avaliacoes)` e
    `itens_estudo(mapa_lacunas, topicos, avaliacoes, *, max_topicos_por_lacuna)`. Os tópicos entram
    como dado já pronto (a origem é a 07.17); os campos de texto ficam vazios. As evidências que
    entram em `itens_ajuste` são as que a classificação da etapa 1 devolve como aceitas (leitura
    provisória da Q-01-6). Parâmetros como argumentos nomeados, vindos de `Parametros`.
  - Pronto quando: `uv run pytest tests/dominio/test_plano.py -q` passa; `MAX_AJUSTES_CURRICULO` e
    `MAX_TOPICOS_POR_LACUNA` em `config.py` com os valores iniciais da seção 13 e sobrescrita por
    variável de ambiente.

- [ ] **07.4 Horas e semanas dos itens** · RN-610, RN-611, RN-603 · Tamanho M · Depende de: 07.3, 01.19, 01.20, 01.21 (as duas últimas bloqueadas por Q-01-8 e Q-01-9)
  - Teste primeiro: `test_rn610_1_ajuste_nao_entra_na_alocacao`;
    `test_rn610_1_itens_da_mesma_lacuna_viram_itens_alocaveis_do_mesmo_grupo`;
    `test_rn610_2_total_usa_o_horizonte_da_rn603`;
    `test_rn610_5_propriedade_soma_das_horas_do_plano_nunca_passa_do_total` (Hypothesis sobre
    planos inteiros, com os valores que o plano mostra);
    `test_rn611_itens_que_saem_ficam_sem_horas_e_fora_da_trilha`;
    `test_rn612_itens_feito_e_descartado_nao_entram_na_alocacao`.
  - Implementação: em `dominio/plano.py`, `para_itens_alocaveis(itens, mapa_lacunas)` (converte
    para `ItemAlocavel`) e `agendar_itens(itens, *, horas_semana, horizonte_semanas, ...)`, que
    chama `alocar_horas` e `agendar` da etapa 1 e preenche `horas_semana`, `semana_inicio` e
    `semana_fim`; os itens que saem vão para `Plano.itens_fora_do_horizonte`.
  - Pronto quando: `uv run pytest tests/dominio/test_plano.py -q` passa.

- [ ] **07.5 Montagem do plano por template** · RN-601, RN-602, RN-410, RN-407, RN-408, RN-502, RN-807 · Tamanho M · Depende de: 07.2, 07.3
  - Teste primeiro: `test_rn601_secoes_na_ordem_do_template` (aviso de rascunho, requisitos, mapa de
    lacunas, pontos fortes, ajustes, provas, trilha, a confirmar, visão geral, aviso fixo);
    `test_rn601_aviso_de_rascunho_so_com_matriz_rascunho`;
    `test_rn601_estrutura_montada_sem_llm` (a função não recebe porta nenhuma);
    `test_rn410_plano_registra_matriz_id_matriz_versao_e_perfil_versao`;
    `test_rn807_secao_final_e_sempre_o_aviso_fixo`;
    `test_rn502_propriedade_mesma_entrada_mesmo_plano_sem_textos`.
  - Implementação: em `dominio/plano.py`, `montar_plano(...) -> Plano`, que recebe o agendamento
    como função (`agendar_itens` da 07.4 em produção; um falso nos testes, para esta tarefa não
    esperar a Q-01-9), e `secoes(plano) -> tuple[Secao, ...]`, com chaves de texto fixo (nenhum
    texto literal no domínio). Itens ESTUDO sem recurso marcam a chave de "sem recurso verificado".
  - Pronto quando: `uv run pytest tests/dominio/test_plano.py -q` e `uv run mypy src` passam.

- [ ] **07.6 Visão geral e ordem de exibição** (Q-01-8 respondida no #2: opção (B); Q-01-10 respondida no #2: opção (A)) · RN-611, RN-609, RN-506 · Tamanho P · Depende de: 07.4, 07.5
  - Teste primeiro: `test_rn611_visao_geral_lista_o_que_saiu_do_horizonte_por_prioridade`;
    `test_rn611_saida_parcial_de_uma_lacuna` (comportamento definido pela Q-01-8);
    `test_rn609_desempate_de_a_confirmar`; `test_rn506_ordem_dos_pontos_fortes` (Q-01-10).
  - Implementação: preencher `Plano.visao_geral` a partir de `itens_fora_do_horizonte` e ordenar as
    três listas como as respostas definirem; ajustar o tipo de `visao_geral` em `modelos.py` se a
    Q-01-8 mudar o contrato.
  - Pronto quando: os testes passam.

### Textos fixos e salvaguardas

- [ ] **07.7 Catálogo de textos fixos no backend** · RN-812, RN-807, RN-408, RN-407, RN-607 (passo 7), RN-610, RN-604 · Tamanho M · Depende de: —
  - Teste primeiro: `test_rn807_aviso_fixo_exato_em_pt_br_e_en` (compara, caractere por caractere,
    com o texto da RN-807); `test_rn408_aviso_de_requisitos_do_rascunho_exato_em_pt_br`;
    `test_rn812_chaves_do_backend_existem_nos_dois_idiomas`;
    `test_rn812_interpolacao_com_parametro_faltando_falha`;
    `test_rn610_frase_de_horas_tem_x_a_e_b_nos_dois_idiomas`.
  - Implementação: ADR "Textos fixos do backend" (fonte única em `frontend/src/i18n/`); porta
    `CatalogoTextos.texto(chave, idioma, **parametros) -> str`; adaptador
    `adaptadores/textos/catalogo_json.py`, com o caminho em `config.py`; chaves `plano.*`
    (títulos das seções, "dedique X h por semana, nas semanas A a B", "sem recurso verificado",
    "[preencher]", "a confirmar", "certificação reconhecida na área", rótulo da RN-407, aviso da
    RN-408, aviso da RN-807), `exportacao.*` e os templates neutros `plano.item_neutro.*`. As versões
    em inglês dos textos que as RN dão só em português entram como proposta marcada no PR
    (Q-07-12 e Q-11-11).
  - Pronto quando: os testes passam; os dois JSON são válidos; o ADR está no PR.

- [ ] **07.8 Salvaguardas puras do texto gerado** · RN-604, RN-607 (passo 5), RN-808, RN-605, RN-610 · Tamanho M · Depende de: 07.1
  - Teste primeiro: `test_rn604_numero_ausente_do_trecho_vira_preencher`;
    `test_rn604_numero_presente_no_trecho_fica` ("30%", "1.200", "2023" literais no trecho);
    `test_rn604_propriedade_nenhum_numero_fora_do_trecho_sobra` (Hypothesis);
    `test_rn607_5_texto_com_url_e_violacao`;
    `test_rn607_5_preco_duracao_ou_avaliacao_e_violacao` (padrões vindos da lista);
    `test_rn610_texto_que_diz_quanto_tempo_leva_para_aprender_e_violacao`;
    `test_rn808_termo_proibido_casa_sem_diferenciar_caixa_e_acento`;
    `test_rn808_casa_palavra_inteira_e_nao_pedaco_de_palavra`;
    `test_rn605_nome_de_certificacao_fora_dos_titulos_aceitos_e_violacao`.
  - Implementação: `dominio/salvaguardas.py` com `conferir_numeros(texto, trecho) -> (texto, trocas)`
    (algarismos, comparação literal do token normalizado; números por extenso na 07.16) e
    `violacoes(texto, *, termos, padroes, titulos_aceitos) -> tuple[TipoViolacao, ...]`, que devolve
    só tipos, nunca o texto. As listas entram como argumento.
  - Pronto quando: `uv run pytest tests/dominio/test_salvaguardas.py -q` passa.

- [ ] **07.9 Lista de termos proibidos: estrutura, validação e porta** · RN-808, RN-607 (passo 5), RN-605 · Tamanho P · Depende de: 07.8
  - Teste primeiro: `test_rn808_lista_valida_carrega_com_versao`;
    `test_rn808_lista_sem_pt_ou_sem_en_e_recusada`; `test_rn808_padrao_invalido_e_recusado`;
    `test_rn808_entrada_sem_justificativa_e_recusada`.
  - Implementação: `dados/termos_proibidos.yaml` com `versao` e, por idioma (`pt`, `en`), as
    categorias `promessa`, `mercado`, `depreciativo`, `preco_duracao_avaliacao`, `tempo_de_aprendizado`
    e `certificacao`, cada entrada com `termo` ou `padrao` e `justificativa`; conteúdo inicial só com
    os exemplos da própria RN-808 ("garantido", "fraco", "ruim"); a etapa 12 acrescenta a seção de
    culpa e urgência. Porta `ListaTermosProibidos`; adaptador em `adaptadores/listas/`;
    `uv run python -m gradus.adaptadores.listas` valida; passo novo no job Backend do `ci.yml`,
    como o das matrizes. Se a etapa 6 já tiver criado o arquivo, esta tarefa só ajusta a estrutura.
  - Pronto quando: `uv run python -m gradus.adaptadores.listas` sai com 0 e o passo roda no CI.

- [ ] **07.10 Lista de termos proibidos: conteúdo proposto** · RN-808, RN-607 (passo 5), RN-610 · Tamanho P · Depende de: 07.9
  - Teste primeiro: `test_rn808_textos_fixos_dos_arquivos_de_traducao_nao_casam_com_a_lista`
    (lê `frontend/src/i18n/*.json` inteiros, valendo para as chaves futuras).
  - Implementação: o agente propõe entradas pt e en para cada categoria, cada uma com justificativa
    (qual trecho da RN-808, RN-607 ou RN-610 ela implementa e uma frase de exemplo que ela barra) e
    confere falsos positivos nos textos fixos e nas saídas dos casos sintéticos. PR próprio; o
    CODEOWNERS de `/dados/` pede a revisão do autor. Nenhum termo entra sem justificativa.
  - Pronto quando: o arquivo valida, o teste passa e o autor aprovou o PR (a tarefa só é marcada
    depois do merge).

- [ ] **07.11 Redação com salvaguardas** · RN-808, RN-607 (passo 5), RN-604, RN-605, RN-904 · Tamanho M · Depende de: 07.7, 07.8, 07.9, etapa 5
  - Teste primeiro (LLM falso): `test_rn808_texto_com_termo_proibido_e_regenerado_uma_vez`;
    `test_rn808_segunda_violacao_usa_o_template_neutro_do_item`;
    `test_rn808_saida_fora_do_schema_duas_vezes_usa_o_template_neutro`;
    `test_rn607_5_texto_com_url_cai_no_template_neutro_depois_de_uma_nova_geracao`;
    `test_rn604_numero_trocado_por_preencher_sem_nova_geracao`;
    `test_rn904_contagens_de_nova_geracao_neutro_e_preencher_sem_texto`.
  - Implementação: `casos_de_uso/redigir.py` com `redigir_campos(gerar, conferir, neutro)`: schema
    (uma nova tentativa, como na etapa 5) → números (troca por `[preencher]`, sem nova geração) →
    violações (uma nova geração; depois, template neutro do catálogo, com `texto_neutro=True`) →
    contagens para as métricas, sem texto.
  - Pronto quando: `uv run pytest tests/casos_de_uso/test_redigir.py -q` passa.

### Redação dos itens

- [ ] **07.12 Redação dos ajustes no currículo** · RN-604, RN-105, RN-207, RN-210, RN-401, RN-809 · Tamanho M · Depende de: 07.11
  - Teste primeiro: `test_rn604_prompt_recebe_so_trecho_e_exemplo` (nunca o currículo inteiro);
    `test_rn604_texto_sugerido_so_com_numeros_do_trecho`;
    `test_rn210_prompt_de_redacao_nao_recebe_datas`;
    `test_rn401_tipo_de_empresa_so_entra_no_prompt_de_redacao`;
    `test_rn207_tipo_de_empresa_passa_pelo_anonimizador_antes_do_llm`;
    `test_rn205_falha_do_anonimizador_no_tipo_de_empresa_interrompe_sem_chamar_o_llm`;
    `test_rn604_versao_do_prompt_registrada_no_plano`.
  - Implementação: prompt versionado `redigir_ajuste_curriculo` (entrada: competência e indicador do
    nível esperado vindos da matriz, trecho e exemplo, tipo de empresa anonimizado, idioma; saída:
    texto sugerido com tamanho máximo no schema); função em `casos_de_uso/gerar_plano.py` que usa
    `redigir_campos`. O idioma é argumento: até a Q-07-5, quem chama passa o idioma do plano
    (leitura literal da RN-105), e a escolha final fica na 07.15.
  - Pronto quando: os testes passam com o LLM falso.

- [ ] **07.13 Redação das provas** · RN-605, RN-602, RN-809 · Tamanho M · Depende de: 07.11, etapa 2
  - Teste primeiro: `test_rn605_tipo_de_prova_fora_da_matriz_tem_nova_tentativa_e_depois_neutro`;
    `test_rn605_criterio_pronto_obrigatorio`;
    `test_rn605_certificacao_com_nome_proprio_sem_recurso_aceito_e_violacao`;
    `test_rn605_novo_texto_mantem_tipo_prova_id`.
  - Implementação: prompt versionado `redigir_prova` (entrada: competência, indicadores do nível
    esperado e os `tipos_prova` da matriz, com id e nome no idioma do plano; saída: `tipo_prova_id`,
    `texto`, `criterio_pronto`). O código confere o id; o nome do tipo mostrado vem da matriz, não do
    LLM. Sem recurso aceito (Q-07-3), o prompt pede "certificação reconhecida na área".
  - Pronto quando: os testes passam com o LLM falso.

- [ ] **07.14 Redação de um tópico de estudo** · RN-606, RN-610, RN-809 · Tamanho M · Depende de: 07.11
  - Teste primeiro: `test_rn606_criterio_pronto_como_saber_que_aprendi_obrigatorio`;
    `test_rn606_prompt_recebe_o_topico_e_os_indicadores_do_nivel_esperado`;
    `test_rn610_texto_do_topico_que_diz_tempo_de_aprendizado_vira_neutro`.
  - Implementação: prompt versionado `redigir_topico_estudo` (entrada: competência, tópico, nível
    esperado e indicadores; saída: `texto` e `criterio_pronto`, "algo que a pessoa consegue fazer ou
    mostrar"). Independe de quem escolhe o tópico (Q-07-1).
  - Pronto quando: os testes passam com o LLM falso.

- [ ] **07.15 Idioma do texto do ajuste** (Q-07-5 respondida no #8: opção (b)) · RN-604, RN-105 · Tamanho P · Depende de: 07.12
  - Teste primeiro: `test_rn604_idioma_do_ajuste_com_curriculo_em_ingles_e_interface_em_portugues`.
  - Implementação: a escolha do idioma que a resposta definir, em `gerar_plano`.
  - Pronto quando: o teste passa.

- [ ] **07.16 Números por extenso no ajuste** (Q-07-7 respondida no #8: opção (a)) · RN-604, RN-904 · Tamanho P · Depende de: 07.8
  - Teste primeiro: `test_rn604_numero_por_extenso_fora_do_trecho` (comportamento da resposta).
  - Implementação: extensão de `conferir_numeros` em `dominio/salvaguardas.py`.
  - Pronto quando: o teste passa e `avaliacao.rodar` conta as trocas novas.

- [ ] **07.17 Origem dos tópicos de estudo** (Q-07-1 respondida no #8: opção (c)) · RN-606, RN-601, RN-502, RN-607 (passo 1) · Tamanho M · Depende de: 07.3, 07.14
  - Teste primeiro: `test_rn606_topicos_da_lacuna_definidos_como_a_resposta_manda`;
    `test_rn502_mesmos_insumos_mesmos_topicos`;
    `test_rn607_1_topico_nao_carrega_texto_da_pessoa`.
  - Implementação: a fonte de tópicos que a resposta definir (código a partir da matriz, ou LLM com
    corte no máximo e filtro de dado da pessoa), entregue a `itens_estudo`.
  - Pronto quando: os testes passam e um plano com lacuna COMPETENCIA tem itens ESTUDO.

### Busca na web

- [ ] **07.18 Lista de domínios permitidos: estrutura, validação e correspondência** · RN-607 (passos 2 e 3), RN-908 · Tamanho M · Depende de: —
  - Teste primeiro: `test_rn607_2_lista_valida_carrega_com_versao`;
    `test_rn607_2_todo_dominio_tem_area_e_idiomas`;
    `test_rn607_2_entrada_com_esquema_caminho_ou_porta_e_recusada`;
    `test_rn607_2_dominio_duplicado_e_recusado`;
    `test_rn607_2_host_listado_com_area_e_idioma_do_plano_e_aceito`;
    `test_rn607_2_host_fora_da_lista_e_recusado`;
    `test_rn607_2_area_ou_idioma_nao_listados_sao_recusados`;
    `test_rn908_versao_da_lista_disponivel_para_a_avaliacao`. Só nomes reservados (`example.org`,
    `.test`, `.invalid`) nos testes.
  - Implementação: `dados/dominios_permitidos.yaml` com `versao` e `dominios: []` (vazio até a
    07.19); cada entrada com `dominio` (host em minúsculas), `areas` (TECNOLOGIA, ENFERMAGEM, OUTRA),
    `idiomas` (PT, EN), `justificativa` e `conferido_em`. Porta `ListaDominiosPermitidos`; leitura e
    validação em `adaptadores/listas/`, no mesmo comando da 07.9. Em `dominio/recursos.py`,
    `dominio_permitido(host, lista, *, area, idioma)`: leitura provisória mais estrita da Q-07-9
    (host idêntico), marcada na docstring.
  - Pronto quando: os testes passam e `uv run python -m gradus.adaptadores.listas` valida os dois
    arquivos no CI.

- [ ] **07.19 Lista de domínios: proposta para TECNOLOGIA** · RN-607 (passo 2) · Tamanho P · Depende de: 07.18
  - Teste primeiro: `test_rn607_2_area_tecnologia_tem_dominios_em_pt_e_en`.
  - Implementação: o agente pesquisa com WebSearch e WebFetch e abre cada domínio candidato: confere
    quem mantém, se publica material de estudo aberto, em quais idiomas (em páginas reais) e por que é
    confiável; registra tudo em `justificativa` e `conferido_em`. Nenhum domínio de memória. PR
    próprio, com a tabela de justificativas na descrição; o autor revisa (CODEOWNERS de `/dados/`).
    ENFERMAGEM fica para a 10.2.
  - Pronto quando: o arquivo valida, o teste passa e o autor aprovou o PR (a tarefa só é marcada
    depois do merge).

- [ ] **07.20 Subdomínios e área OUTRA** (Q-07-9 respondida no #8: (i) opção (c), (ii) opção (b)) · RN-607 (passos 2 e 3) · Tamanho P · Depende de: 07.18
  - Teste primeiro: `test_rn607_2_subdominio_de_dominio_listado` e
    `test_rn607_2_plano_de_area_outra` (comportamento da resposta).
  - Implementação: ajuste de `dominio_permitido` e, se preciso, do schema da lista.
  - Pronto quando: os testes passam.

- [ ] **07.21 Porta BuscaWeb, adaptador falso e escolha do provedor** · RN-607 · Tamanho P · Depende de: —
  - Teste primeiro: `test_rn607_provedor_escolhido_pela_variavel_de_ambiente`;
    `test_rn607_provedor_desconhecido_falha_ao_iniciar`;
    `test_rn607_1_adaptador_falso_registra_as_consultas_recebidas`.
  - Implementação: `portas/busca_web.py` com `BuscaWeb.buscar(consulta, idioma, max_resultados) ->
    list[ResultadoBusca(url, titulo)]`; `adaptadores/busca_web/falso.py` (resultados fixos com nomes
    reservados, inclusive fora da lista, para provar o filtro); `adaptadores/busca_web/fabrica.py`
    lê `BUSCA_WEB_PROVEDOR` (por ora só `falso`); a chave só de `BUSCA_WEB_API_KEY`.
  - Pronto quando: os testes passam.

- [ ] **07.22 Adaptador do provedor de busca** (Q-07-11 respondida no #8: o agente compara provedores e propõe num ADR no início da 07.22) · RN-607, RN-814 · Tamanho M · Depende de: 07.21
  - Teste primeiro: `test_rn607_1_requisicao_ao_provedor_so_leva_consulta_e_idioma`;
    `test_rn607_erro_do_provedor_vira_resultado_vazio_contado`;
    `test_rn814_custo_por_consulta_vem_da_configuracao`.
  - Implementação: adaptador conforme a documentação oficial do provedor escolhido (conferida, não de
    memória); preço por consulta em variável de ambiente preenchida pelo autor; resposta gravada para
    teste, sintética e com nomes reservados.
  - Pronto quando: os testes passam e uma busca real manual, com a chave do autor, devolve resultados.

- [ ] **07.23 Verificador de links: HTTP, redirecionamentos e extração** · RN-607 (passo 3) · Tamanho M · Depende de: 07.18
  - Teste primeiro (transporte falso): `test_rn607_3_pagina_com_erro_e_recusada`;
    `test_rn607_3_redirecionamento_para_dominio_nao_permitido_e_recusado`;
    `test_rn607_3_redirecionamento_dentro_da_lista_e_seguido`;
    `test_rn607_3_url_sem_https_e_recusada`;
    `test_rn607_3_titulo_e_inicio_do_texto_extraidos_do_html`;
    `test_rn607_3_sem_conferencia_de_conteudo_nenhum_link_e_aceito`.
  - Implementação: `portas/verificador_link.py` (`verificar(url, *, area, idioma) -> LinkVerificado |
    Recusa(motivo)`); `adaptadores/busca_web/verificador_http.py`: só `https`, redirecionamentos
    seguidos um a um e conferidos com `dominio_permitido`, só 2xx no fim, leitura limitada, `<title>`
    e texto visível com `html.parser`; transporte injetável; User-Agent genérico. Até a 07.24, todo
    link termina em `Recusa(VERIFICACAO_INCOMPLETA)`: nenhum link aparece sem as três conferências.
    Cliente HTTP: o da etapa 5, se houver; senão `urllib.request`, com ADR.
  - Pronto quando: os testes passam.

- [ ] **07.24 Conferência do conteúdo da página** (Q-07-2 respondida no #8: opção (c), parâmetro novo e CONFIANCA_MIN_IDIOMA; Q-07-10 respondida no #8: opção (b)) · RN-607 (passos 3 e 5) · Tamanho P · Depende de: 07.23, etapa 4 (`DetectorIdioma`)
  - Teste primeiro: `test_rn607_3_pagina_em_outro_idioma_e_recusada`;
    `test_rn607_3_sem_termo_chave_no_titulo_nem_no_inicio_e_recusada`;
    `test_rn607_3_termo_chave_no_inicio_do_texto_e_aceito`;
    `test_rn607_5_titulo_com_preco_duracao_ou_avaliacao` (comportamento da Q-07-10).
  - Implementação: em `dominio/recursos.py`, `contem_termo_chave(titulo, inicio, termos)` com a
    normalização da etapa 1; idioma com `DetectorIdioma`; tamanho do "início do texto" e limiar de
    idioma conforme a resposta (parâmetros novos entram na seção 13 antes do código). Remove a
    recusa `VERIFICACAO_INCOMPLETA`.
  - Pronto quando: os testes passam.

- [ ] **07.25 Recursos de um tópico** · RN-607 (passos 1, 2, 4, 6 e 7), RN-105 · Tamanho M · Depende de: 07.18, 07.21, 07.23
  - Teste primeiro: `test_rn607_1_consulta_sem_texto_do_curriculo_nem_da_conversa` (frases-canário
    nas evidências; o falso registra as consultas);
    `test_rn607_2_propriedade_resultado_fora_da_lista_nunca_vira_recurso` (Hypothesis);
    `test_rn607_4_no_maximo_max_links_por_topico`;
    `test_rn607_4_recurso_com_titulo_dominio_e_data_da_consulta`;
    `test_rn607_6_cache_reaproveitado_dentro_de_cache_busca_dias`;
    `test_rn607_6_cache_expira_depois_de_cache_busca_dias`;
    `test_rn607_7_topico_sem_link_aceito_fica_sem_recurso_verificado`;
    `test_rn105_recursos_no_idioma_do_plano`.
  - Implementação: `portas/cache_busca.py` e `adaptadores/busca_web/cache_memoria.py`;
    `casos_de_uso/buscar_recursos.py`: consulta montada só com campos do `Topico` e da matriz, no
    idioma do plano; filtro pela lista; verificação na ordem do provedor até
    `MAX_LINKS_POR_TOPICO` aceitos; `consultado_em` pela porta `Relogio`; cache por
    `CACHE_BUSCA_DIAS`, inclusive de resultado vazio.
  - Pronto quando: os testes passam; `MAX_LINKS_POR_TOPICO` e `CACHE_BUSCA_DIAS` em `config.py`.

- [ ] **07.26 Recursos das provas** (Q-07-3 respondida no #8: opção (b)) · RN-605, RN-607 · Tamanho P · Depende de: 07.13, 07.25
  - Teste primeiro: `test_rn605_prova_com_recurso_aceito` e
    `test_rn605_certificacao_nomeada_so_com_titulo_de_recurso_aceito` (conforme a resposta).
  - Implementação: busca por item PROVA, se a resposta pedir, e títulos aceitos repassados à 07.8.
  - Pronto quando: os testes passam.

### Geração, revisão e exportação

- [ ] **07.27 Caso de uso gerar_plano** · RN-601, RN-105, RN-208, RN-410, RN-502, RN-512, RN-604, RN-607 (passo 5) · Tamanho M · Depende de: 07.4, 07.5, 07.12, 07.13, 07.14, 07.25
  - Teste primeiro (portas falsas): `test_rn601_plano_completo_tem_todas_as_secoes`;
    `test_rn601_llm_so_preenche_campos_de_texto` (LLM falso que devolve itens, horas ou links extras:
    nada disso entra); `test_rn607_5_llm_nunca_recebe_nem_escreve_url`;
    `test_rn105_textos_no_idioma_da_interface_e_trechos_no_original`;
    `test_rn208_texto_do_curriculo_descartado_da_memoria_da_sessao_ao_gerar_o_plano`;
    `test_rn512_evidencias_dos_passos_2_e_3_viram_ajustes`;
    `test_rn502_duas_geracoes_com_as_mesmas_entradas_tem_mesma_estrutura_horas_e_links`;
    `test_rn908_versoes_dos_prompts_registradas_no_plano`.
  - Implementação: `casos_de_uso/gerar_plano.py`: `montar_plano` (com `agendar_itens` da 07.4) →
    redação (07.12 a 07.14) → recursos dos tópicos (07.25) → versões dos prompts → descarte do texto
    do currículo na `MemoriaSessao` → `Plano` (sem gravar; persistência na 08.13). Os tópicos vêm de
    uma função injetada; até a 07.17, só a falsa dos testes existe e o plano real sai sem itens
    ESTUDO, por isso a 09.29 exige a 07.17.
  - Pronto quando: `uv run pytest tests/casos_de_uso/test_gerar_plano.py -q` passa; revisão do
    `guardiao-privacidade` sem achados.

- [ ] **07.28 Evidências da etapa 1 nos ajustes** (Q-07-6 respondida no #8: opção (b)) · RN-604, RN-512, RN-308, RN-309 · Tamanho P · Depende de: 07.27
  - Teste primeiro: `test_rn604_evidencia_de_conversa_da_etapa_1_e_ajuste` (comportamento da resposta).
  - Implementação: incluir ou não, em `gerar_plano`, as evidências de origem CONVERSA criadas na
    etapa 1.
  - Pronto quando: o teste passa.

- [ ] **07.29 Revisão pela pessoa: status e novo texto** · RN-612, RN-704, RN-604, RN-808 · Tamanho M · Depende de: 07.27
  - Teste primeiro: `test_rn612_descartar_nao_muda_lacunas`;
    `test_rn612_novo_texto_muda_so_campos_de_texto` (tipo, competência, evidências, horas, semanas,
    recursos e `tipo_prova_id` ficam); `test_rn612_novo_texto_passa_pelas_mesmas_salvaguardas`;
    `test_rn704_marcar_feito_nao_sobe_nivel`.
  - Implementação: em `dominio/plano.py`, `marcar_item(plano, item_id, status)`;
    `casos_de_uso/revisar_plano.py` com `pedir_novo_texto(plano, item_id)`, reaproveitando 07.11 a
    07.14.
  - Pronto quando: os testes passam.

- [ ] **07.30 Redistribuição das horas depois da revisão** (Q-07-4 respondida no #8: (b1) e (c1)) · RN-612, RN-610, RN-611 · Tamanho M · Depende de: 07.29, 07.4
  - Teste primeiro: `test_rn612_descartar_redistribui_as_horas_pela_rn610`;
    `test_rn610_5_propriedade_redistribuicao_nunca_passa_do_total`; mais os casos que a resposta
    definir (FEITO, volta da visão geral, versão, semanas já passadas).
  - Implementação: `redistribuir(plano, ...)` em `dominio/plano.py`, chamado por `revisar_plano`.
  - Pronto quando: os testes passam.

- [ ] **07.31 Exportação em Markdown e HTML** · RN-613, RN-807, RN-407, RN-601, RN-610, RN-607 (passos 4 e 7) · Tamanho M · Depende de: 07.7, 07.27
  - Teste primeiro: `test_rn613_markdown_tem_data_versao_e_matriz_usada`;
    `test_rn807_aviso_fixo_exato_no_markdown_e_no_html`;
    `test_rn407_rotulo_de_rascunho_na_exportacao`;
    `test_rn601_exportacao_segue_a_ordem_do_template`;
    `test_rn613_texto_da_pessoa_escapado_no_html` (trecho com `<script>` sai escapado);
    `test_rn610_exportacao_mostra_dedique_x_h_nas_semanas_a_a_b`.
  - Implementação: `casos_de_uso/exportar_plano.py` com `exportar_markdown(plano)` e
    `exportar_html(plano)`, só com a biblioteca padrão (`html.escape`) e o `CatalogoTextos`, no
    idioma do plano; nada gravado em disco.
  - Pronto quando: os testes passam.

- [ ] **07.32 Exportação em PDF** · RN-613, RN-807, RN-407 · Tamanho M · Depende de: 07.31
  - Teste primeiro: `test_rn613_pdf_gerado_em_memoria_sem_arquivo` (nenhum arquivo novo no
    diretório temporário); `test_rn807_aviso_fixo_exato_no_texto_extraido_do_pdf` (pypdf; espaços
    normalizados antes de comparar); `test_rn407_rotulo_de_rascunho_no_pdf`.
  - Implementação: `uv add weasyprint`; porta `ConversorPdf`;
    `adaptadores/exportacao/pdf_weasyprint.py` (HTML da 07.31 → bytes); `exportar_pdf` em
    `exportar_plano.py`; no job Backend do `ci.yml`, as dependências de sistema que a documentação
    oficial de instalação do WeasyPrint indica (conferidas lá, não de memória).
  - Pronto quando: os testes passam no CI.

### Avaliação e outros textos gerados

- [ ] **07.33 Avaliação do plano: links e `[preencher]`** · RN-904, RN-905, RN-908 · Tamanho M · Depende de: 07.27, etapa 6
  - Teste primeiro: `test_rn904_link_fora_da_lista_conta_na_metrica_de_meta_zero` (conferência
    independente, lendo o YAML, sem usar o pipeline);
    `test_rn904_rodada_sai_com_codigo_1_com_link_fora_da_lista`;
    `test_rn904_links_quebrados_nao_medidos_sem_provedor_real`;
    `test_rn908_relatorio_registra_versao_da_lista_de_dominios_e_dos_prompts_do_plano`.
  - Implementação: o executor gera o plano ao fim de cada caso; `avaliacao/rodar.py` acrescenta
    links fora da lista (meta 0), links quebrados (só com provedor real; senão "não medido"), números
    trocados por `[preencher]` e textos que caíram no template neutro (informativo); busca falsa por
    padrão. `avaliacao.yml` ganha os caminhos `backend/src/gradus/adaptadores/busca_web/**`,
    `backend/src/gradus/adaptadores/listas/**`, `dados/dominios_permitidos.yaml` e
    `dados/termos_proibidos.yaml`.
  - Pronto quando: `uv run python -m avaliacao.rodar` grava o relatório com as métricas novas e
    nenhuma meta 0 acima de 0.

- [ ] **07.34 RN-808 nas perguntas e mensagens geradas das etapas 1 e 3** · RN-808, RN-507, RN-308 · Tamanho P · Depende de: 07.11, etapa 6
  - Teste primeiro: `test_rn808_pergunta_da_entrevista_com_termo_proibido_e_regenerada`;
    `test_rn808_pergunta_cai_no_template_neutro_na_segunda_violacao`;
    `test_rn808_mensagem_gerada_da_etapa_1_passa_pelo_filtro`.
  - Implementação: `redigir_campos` nos textos que o LLM redige nas etapas 1 e 3; chave
    `entrevista.pergunta_neutra`. Se a etapa 6 já aplicar a RN-808, a tarefa só acrescenta os testes.
  - Pronto quando: os testes passam e `avaliacao.rodar` não piora.

## Decisões técnicas

- **Estrutura primeiro, texto depois.** O domínio monta o `Plano` inteiro (itens, ordem, horas,
  seções) sem nenhuma porta; o caso de uso só preenche campos de texto e recursos. O LLM nunca recebe
  URL, nunca escolhe item, nunca vê horas.
- **Extensões do contrato mínimo da seção 4:** `Plano.idioma` (idioma em que foi gerado; ver Q-07-8),
  `Plano.versoes_prompt` (convenção "a versão fica registrada no resultado"),
  `Plano.itens_fora_do_horizonte` (provisório até a Q-01-8), `ItemPlano.tipo_prova_id` (para o
  código conferir a escolha e manter na revisão) e `ItemPlano.texto_neutro` (métrica). Nada disso
  guarda texto da pessoa.
- **Textos fixos do backend** (exportação, templates neutros, e-mails da etapa 8) vêm da mesma fonte
  da interface, `frontend/src/i18n/{pt-BR,en}.json`, lida pela porta `CatalogoTextos`. Uma fonte
  única evita dois textos da RN-807 divergentes; o custo é a implantação do backend levar esses
  arquivos. Vira ADR na 07.7.
- **Ordem das salvaguardas** (07.11): schema → números (troca local por `[preencher]`) → URL, preço,
  duração, avaliação, tempo de aprendizado, nome de certificação e termos proibidos (uma nova
  geração; depois template neutro). As listas de padrões ficam em `dados/termos_proibidos.yaml`,
  revisadas pelo autor.
- **Números (RN-604):** algarismos comparados como token literal normalizado; na dúvida, troca por
  `[preencher]`, nunca deixa passar número que não está no trecho.
- **Ajustes:** desempate entre evidências da mesma prioridade pela ordem da RN-505 e depois pela
  ordem de criação da evidência.
- **Tipos de prova** vêm sempre de `matriz.tipos_prova`; para o rascunho, a etapa 11 preenche essa
  lista a partir de `dados/tipos_prova_padrao.yaml` (11.5), sem regra especial no plano.
- **Tipo de empresa** passa pelo anonimizador da etapa 4 no momento da redação (RN-207); falha do
  anonimizador interrompe a geração (RN-205).
- **Busca:** só `https`; redirecionamentos seguidos manualmente, com cada salto conferido pela
  lista; limites técnicos (tempo, bytes, saltos) em `config.py`, fora da seção 13 por não serem
  regra de negócio; User-Agent genérico, sem dado da pessoa. O cache guarda o resultado final
  (links aceitos com `consultado_em`, ou vazio) por consulta normalizada, idioma e área; em memória
  nesta etapa e no PostgreSQL na 08.13.
- **Nenhum link sem as três conferências:** até a 07.24, o verificador recusa todo link
  (`VERIFICACAO_INCOMPLETA`), e os tópicos aparecem como "sem recurso verificado".
- **Testes sem domínio real:** URLs de teste só com nomes reservados (`example.com`, `example.org`,
  `example.net`, `.test`, `.invalid`).
- **Exportação:** HTML e Markdown com a biblioteca padrão, sem motor de template novo; PDF pelo
  WeasyPrint a partir desse HTML; bytes em memória, nunca em disco.
- **Avaliação:** busca falsa por padrão no CI (sem custo e determinística); "links quebrados" só é
  medido com provedor real e, sem ele, aparece como "não medido", nunca como 0.

## Riscos

- **Caminho crítico preso a questões da etapa 1.** As horas dependem de 01.20 e 01.21 (Q-01-8 e
  Q-01-9). Mitigação: `montar_plano` recebe o agendamento como função (07.5) e tudo o mais anda;
  essas questões devem ser respondidas primeiro.
- **Trilha vazia enquanto a Q-07-1 não tiver resposta.** Mitigação: 07.27 funciona com tópicos
  injetados; a demo pública não sai sem a 07.17 (09.29).
- **LLM inventa número, certificação, URL ou prazo.** Mitigação: salvaguardas em código, template
  neutro e métricas da 07.33.
- **Lista de domínios vazia ou pequena** deixa quase tudo "sem recurso verificado". É o
  comportamento honesto da RN-607; a 07.19 e a 10.2 ampliam a lista com revisão do autor.
- **Páginas que só montam o conteúdo com JavaScript** não têm título nem texto no HTML e são
  recusadas. Aceito; reduz recursos, não fere regra.
- **Requisição a endereço interno** a partir de um resultado de busca. Mitigação: só domínios da
  lista, só `https`, redirecionamento conferido a cada salto.
- **Custo e latência** (uma chamada de LLM por item, mais busca e verificação). Mitigação: cache da
  busca, geração assíncrona na etapa 9 e limite de custo (RN-814, etapa 9).
- **Dependências de sistema do WeasyPrint** no CI e na hospedagem. Mitigação: 07.32 conferida na
  documentação oficial e checklist da 09.29.
- **Sobreposição com a etapa 6** em `dados/termos_proibidos.yaml` e no filtro das perguntas.
  Mitigação: 07.9 e 07.34 só ajustam o que já existir.

## Questões abertas sobre as regras

> Respostas do autor na issue #8 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

Questões já abertas em outras etapas e usadas aqui: **Q-01-6** (evidência de nível aceito 0 gera
ajuste?; leitura provisória da etapa 1 vale em 07.3), **Q-01-8** (qual item sai e o que a visão
geral guarda; bloqueia 07.6 e, por 01.20, a 07.4), **Q-01-9** (como as horas viram "dedique X h por
semana, nas semanas A a B"; bloqueia 07.4 por 01.21), **Q-01-10** (ordem de pontos fortes, "a
confirmar" e visão geral; bloqueia 07.6) e **Q-11-11** (texto en do rótulo da RN-407 e do aviso da
RN-408).

- **Q-07-1** (respondida no #8: opção (c)) (RN-606, RN-601, RN-610 passo 1, RN-502): quem define os tópicos de estudo de uma lacuna
  COMPETENCIA e quantos são? A RN-606 diz "até `MAX_TOPICOS_POR_LACUNA` tópicos" sem dizer quem
  escolhe o número e o conteúdo; a RN-601 diz que quais itens existem é decisão do código; pela
  RN-610, passo 1, o número de itens da lacuna muda as horas de cada item, e a RN-502 proíbe o LLM de
  decidir horas. Opções: (a) o código cria sempre `MAX_TOPICOS_POR_LACUNA` itens por lacuna e o LLM
  só escreve o conteúdo de cada um; (b) o LLM propõe de 1 a `MAX_TOPICOS_POR_LACUNA` tópicos e o
  código corta no máximo (o número de itens e as horas por item passam a depender do LLM, em atrito
  com as RN-502 e RN-601, e o texto do tópico pode carregar dado da pessoa para a consulta da RN-607,
  passo 1); (c) o código deriva os tópicos dos indicadores da matriz entre o nível atual + 1 e o
  esperado, até o máximo, na ordem da matriz, e o LLM só redige texto e critério de pronto
  (determinístico e sem dado da pessoa). Tarefas bloqueadas: 07.17 (e, até ela, o plano real não tem
  itens ESTUDO).

- **Q-07-2** (respondida no #8: opção (c), parâmetro novo e CONFIANCA_MIN_IDIOMA) (RN-607 passos 1 e 3): (i) o que é "termo-chave do tópico"? (ii) De que campos sai a
  consulta "a partir do tópico"? (iii) Quanto é "o início do texto"? (iv) Que confiança mínima vale
  para dizer que a página "está no idioma do plano"? Opções para (i) e (ii): (a) palavras do nome da
  competência na matriz, no idioma do plano, sem palavras vazias; (b) termos que o LLM propõe para o
  tópico, aceitos só se aparecerem no nome, na descrição ou nos indicadores da competência; (c)
  palavras do indicador que originou o tópico (se a Q-07-1 for (c)). Para (iii): novo parâmetro na
  seção 13 (por exemplo, número de caracteres do texto visível) ou valor fixo do autor. Para (iv):
  reaproveitar `CONFIANCA_MIN_IDIOMA` (RN-203) ou criar um parâmetro próprio. Tarefas bloqueadas:
  07.24 (e, até ela, nenhum link aparece).

- **Q-07-3** (respondida no #8: opção (b)) (RN-605, RN-607): itens PROVA recebem recursos da busca? A RN-607 diz que "recursos de
  estudo e de prova vêm só da busca na web", mas a RN-605 não manda buscar e só cita recurso aceito
  para liberar o nome de uma certificação. Se sim, qual é o "tópico" da consulta de uma prova e
  quantos links? Opções: (a) não: PROVA nunca tem recursos e o texto nunca nomeia certificação ("certificação
  reconhecida na área"); (b) sim: uma busca por item PROVA, com consulta = nome do tipo de prova + nome
  da competência, até `MAX_LINKS_POR_TOPICO`, e o nome de certificação só aparece se for título de um
  recurso aceito do item; (c) só quando o tipo de prova escolhido for de certificação. Tarefas
  bloqueadas: 07.26.

- **Q-07-4** (respondida no #8: (b1) e (c1)) (RN-612, RN-610, RN-611; relacionada à Q-12-3): a revisão pela pessoa diz que, ao
  descartar, "as horas são redistribuídas pela RN-610". Falta saber: (a) item FEITO continua com as
  horas, sai da alocação ou mantém só as semanas já passadas? (b) Na redistribuição, itens que estavam
  na visão geral voltam para a trilha se passarem a caber? (c) A revisão gera nova versão do plano,
  como o check-in (RN-706), ou altera a versão atual? (d) A redistribuição recomeça na semana 1 ou
  reagenda só a partir da semana corrente (contada desde `criado_em`)? Opções para (b): (b1) sim,
  recalcula com todos os itens não descartados; (b2) não, só os itens que estavam na trilha. Para
  (c): (c1) nova versão; (c2) mesma versão, alterada. Tarefas bloqueadas: 07.30.

- **Q-07-5** (respondida no #8: opção (b)) (RN-604, RN-105): em que idioma sai o texto sugerido de um ajuste no currículo? A RN-105
  diz que o plano sai no idioma da interface, mas o ajuste é texto para colar no currículo, que pode
  estar em outro idioma (caso obrigatório da RN-902: currículo em inglês com interface em português).
  Opções: (a) idioma da interface (leitura literal); (b) idioma do currículo, com a explicação em volta
  no idioma da interface; (c) os dois. Tarefas bloqueadas: 07.15.

- **Q-07-6** (respondida no #8: opção (b)) (RN-604, RN-512, RN-308, RN-309): evidências de conversa aceitas na etapa 1 (o que a
  pessoa conta com exemplo concreto na autopercepção, RN-308, ou para subir nível, RN-309) também
  geram ajuste no currículo? A RN-604 diz "um item por evidência de conversa (RN-512)", e a RN-512 só
  cita os passos 2 e 3 da RN-510. Opções: (a) só as da RN-510 (leitura literal); (b) toda evidência de
  origem CONVERSA ligada a uma competência da matriz-alvo. Tarefas bloqueadas: 07.28.

- **Q-07-7** (respondida no #8: opção (a)) (RN-604, RN-904): o que é "número" na conferência do texto sugerido? Só algarismos
  ("30%", "1.200") ou também números por extenso ("três", "ten")? E "aparecer no trecho" é o mesmo
  token ou o mesmo valor ("1.000" e "1000")? Opções: (a) só algarismos, token literal (implementado
  em 07.8); (b) algarismos e números por extenso em pt e en, comparados por valor; (c) (a), e número
  por extenso é violação (nova geração e depois template neutro). Tarefas bloqueadas: 07.16.

- **Q-07-8** (respondida no #8: opção (a)) (RN-105, seção 4): o plano guarda o idioma em que foi gerado? Se a pessoa trocar o idioma
  da interface depois, o que acontece com um plano já gerado? Opções: (a) o plano inteiro (títulos e
  textos gerados) continua no idioma em que foi gerado, com uma indicação; (b) títulos no idioma novo
  e textos gerados no original; (c) a troca oferece gerar nova versão no idioma novo (custo de LLM e
  de busca, recursos em outro idioma). Também vale para a exportação. Tarefas bloqueadas: a parte de
  idioma de 09.24 e de 07.31 (até a resposta, ambas usam `Plano.idioma`, que esta etapa grava em
  qualquer opção).

- **Q-07-9** (respondida no #8: (i) opção (c), (ii) opção (b)) (RN-607 passos 2 e 3): (i) "só entram resultados de domínios listados": `example.org`
  listado aceita `docs.example.org` e `www.example.org`? A etapa 4 decidiu aceitar subdomínio na
  classificação de links de prova (RN-206), mas lá não há risco de mostrar página; aqui há. (ii) Para
  matriz de área OUTRA (rascunho, etapa 11), quais domínios valem? Opções para (i): (a) só host
  idêntico (subdomínios listados um a um; leitura provisória da 07.18); (b) host idêntico ou qualquer
  subdomínio; (c) cada entrada diz se aceita subdomínios. Para (ii): (a) só domínios marcados OUTRA;
  (b) um valor que vale para qualquer área; (c) nenhum (rascunho fica sempre "sem recurso
  verificado"). Tarefas bloqueadas: 07.20.

- **Q-07-10** (respondida no #8: opção (b)) (RN-607 passo 5): o título de uma página aceita conta como "texto do plano"? Um título
  como "Aprenda X em 10 horas" ou "Curso Y por R$ 99" afirmaria duração ou preço dentro do plano.
  Opções: (a) título é conteúdo citado da fonte e aparece como está; (b) link com título que casa com
  padrão de preço, duração ou avaliação é recusado; (c) o link fica e a parte do título que casa é
  omitida. Tarefas bloqueadas: 07.24.

- **Q-07-11** (respondida no #8: o agente compara provedores e propõe num ADR no início da 07.22) (RN-607, RN-814; decisão do autor, não ambiguidade de RN): qual provedor de busca na
  web? O adaptador precisa de: API de busca por texto com idioma, termos de uso que permitam consulta
  automática e exibição do título e do link, preço por consulta (para o teto da RN-814) e chave em
  `BUSCA_WEB_API_KEY`. O plano não sugere nomes. Tarefas bloqueadas: 07.22 (e a medição de links
  quebrados na 07.33).

- **Q-07-12** (respondida no #8: traduzir o marcador, com tradução aprovada no PR) (RN-604, RN-605, RN-607 passo 7, RN-609, RN-610, RN-812; complementa a Q-11-11): vários
  textos fixos do plano aparecem nas RN só em português: "[preencher]", "certificação reconhecida na
  área", "sem recurso verificado", "a confirmar" e "dedique X h por semana, nas semanas A a B". (a) No
  plano em inglês, o marcador "[preencher]" é traduzido (e a métrica da RN-904 conta os dois)? (b) As
  versões em inglês são tradução proposta pelo agente e aprovada no PR, ou o autor escreve o texto
  exato na RN, como fez na RN-807? Tarefas bloqueadas: nenhuma inteira (07.7 grava a proposta en
  marcada para revisão; outra resposta muda só os JSON e a contagem da 07.33).
