# Etapa 02 — Matrizes e referências

> Origem: CLAUDE.md, "Ordem de implementação", item 2.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

Ao fim da etapa existem: a validação das matrizes (invariantes no domínio, schema YAML no
adaptador e o comando `python -m gradus.adapters.matrices`, que o CI já chama), as cópias
locais da ESCO (pt e en) e da CBO, geradas por `backend/scripts/download_references.py` com data de
coleta, e a primeira matriz curada, `dados/matrizes/TEC_DEV/1.0.yaml`, em pt e en, com fonte para
cada item e revisada pelo autor antes do merge.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| Seção 4 | Schema YAML de `Matrix`, `Competency`, `Indicator`, `Rung`, `FormalRequirement`, `ProofType`, `referencias` e `curadoria` | sim para a matriz |
| Seção 13 | `MIN_COMPETENCIAS_MATRIZ` e `MAX_COMPETENCIAS_MATRIZ` em `config.py` | parcial (cada parâmetro entra com a sua regra) |
| RN-102 | Matriz curada TEC_DEV | parcial (as outras cinco na etapa 10) |
| RN-105 | A validação exige nome, descrição e indicadores em pt e en; TEC_DEV nos dois idiomas | parcial (interface e plano nas etapas 7 e 9) |
| RN-403 | Invariantes da matriz curada no domínio e conteúdo completo da TEC_DEV | sim para TEC_DEV |
| RN-404 | Validação de schema ao carregar, códigos ESCO e CBO conferidos nas cópias locais, matriz curada inválida não carregada e CI vermelho | parcial (caminho do rascunho inválido, RN-406, na etapa 11) |
| RN-405 | Script de coleta, cópias versionadas com data de coleta e checksum que denuncia edição à mão | sim |
| RN-408 | Todo requisito formal com `fonte_oficial`; TEC_DEV só lista requisito com fonte oficial | parcial (rascunho sem requisitos e aviso do plano nas etapas 7 e 11) |
| RN-410 | `versao` obrigatória na matriz e registrada pela TEC_DEV | parcial (objetivo e lacunas na etapa 1; planos e check-ins nas etapas 7 e 12; versões antigas em Q-02-3) |

## Depende de

- Etapa 1, só as tarefas 01.1 (enums), 01.2 (`config.py`) e 01.4 (entidades da matriz). As
  tarefas bloqueadas da etapa 1 não seguram esta etapa.
- 02.3, 02.4 e 02.8 a 02.10 não dependem de código da etapa 1 e podem andar em paralelo com ela,
  se o README do plano permitir.

## Entregáveis

- `backend/src/gradus/domain/matrix.py`: `validate_matrix` e `MatrixError`.
- `backend/src/gradus/config.py`: `MIN_COMPETENCIAS_MATRIZ`, `MAX_COMPETENCIAS_MATRIZ`.
- `backend/src/gradus/ports/matrix_repository.py` e `backend/src/gradus/ports/references.py`.
- `backend/src/gradus/adapters/matrices/`: `schema.py`, `reader.py`, `yaml_repository.py`,
  `__main__.py`.
- `backend/src/gradus/adapters/references/local.py`.
- `backend/scripts/download_references.py`.
- `docs/adr/NNNN-referencias-esco-e-cbo.md` (próximo número livre; ver Riscos sobre a numeração).
- `dados/referencias/` (gerado pelo script) e `dados/referencias/metadata.json`.
- `dados/matrizes/curadoria/TEC_DEV.yaml` (material de curadoria com fonte por item) e
  `dados/matrizes/TEC_DEV/1.0.yaml` (um arquivo por versão, Q-02-3 (A)); `dados/README.md` cita
  `matrizes/curadoria/` e o layout por versão.
- `backend/tests/domain/test_matrix.py`, `backend/tests/adapters/matrices/`,
  `backend/tests/adapters/references/`, `backend/tests/scripts/`, `backend/tests/dados/`.
- Dependências novas: `pydantic` e `pyyaml` (execução), `types-PyYAML` (dev).

## Tarefas

Cada tarefa vira um branch `etapa-02/<id>-<slug>` e um PR. Ordem de execução de cima para baixo.
Em todas, "Pronto quando" inclui `/verificar` passando; abaixo fica só o critério específico. Os
comandos rodam em `backend/`. PRs que mudam `dados/` passam pela revisão do responsável por
`/dados/` no CODEOWNERS.

- [x] **02.1 Invariantes da matriz e parâmetros de tamanho** · RN-403, RN-404, RN-105, RN-408, RN-410 · Tamanho M · Depende de: 01.1, 01.2, 01.4
  - Teste primeiro: `test_rn403_matriz_curada_completa_nao_tem_erros`;
    `test_rn403_numero_de_competencias_fora_de_min_max_e_erro` (com 8 e 15: 7 e 16 erram, 8 e 15
    passam); `test_rn403_competencia_sem_indicador_em_algum_nivel_de_1_a_4_e_erro`;
    `test_rn403_degrau_sem_nivel_esperado_de_alguma_competencia_e_erro`;
    `test_rn403_degrau_com_competencia_desconhecida_e_erro`;
    `test_rn403_curada_sem_autor_data_ou_fontes_na_curadoria_e_erro`;
    `test_rn403_curada_sem_referencia_esco_ou_sem_cbo_e_erro`;
    `test_rn403_curada_sem_tipo_de_prova_e_erro`; `test_rn403_fonte_que_nao_e_url_http_e_erro`;
    `test_rn408_requisito_formal_sem_fonte_oficial_e_erro`;
    `test_rn105_nome_descricao_ou_indicador_sem_pt_ou_en_e_erro`;
    `test_rn410_matriz_sem_versao_e_erro`;
    `test_rn404_codigo_esco_ou_cbo_ausente_da_copia_local_e_erro`;
    `test_rn404_referencia_esco_de_competencia_ausente_da_copia_local_e_erro`;
    `test_rn404_todos_os_erros_sao_listados_de_uma_vez`;
    `test_section13_config_min_maior_que_max_falha_ao_carregar`.
  - Implementação: `domain/matrix.py` com `validate_matrix(matrix, *, min_competencies,
    max_competencies, reference_exists) -> tuple[MatrixError, ...]`. `reference_exists` é uma
    função `(ReferenceSystem, identificador) -> bool` recebida do chamador, para o domínio
    continuar puro. `MatrixError` tem um código (enum) e o caminho do campo, sem texto livre.
    Regras comuns a CURADA e RASCUNHO: textos em pt e en, indicador em cada nível de 1 a 4, nível
    esperado de toda competência em todo degrau, IDs conhecidos, versão, códigos ESCO e CBO
    existentes. Só CURADA: número de competências entre MIN e MAX, ao menos um degrau (Q-02-6),
    bloco `curadoria`, ao menos uma referência ESCO e uma CBO, ao menos um tipo de prova. Regras próprias do rascunho (RN-406,
    RN-407, requisitos vazios da RN-408) ficam para a etapa 11. `config.py` ganha
    `MIN_COMPETENCIAS_MATRIZ` (8) e `MAX_COMPETENCIAS_MATRIZ` (15).
  - Pronto quando: `uv run pytest tests/domain/test_matrix.py tests/test_config.py -q` passa e
    `python3 ../scripts/rn_traceability.py --code` mostra RN-403 e RN-404 com teste e
    implementação.

- [x] **02.2 Schema YAML, leitor e porta `MatrixRepository`** · RN-404, RN-403, seção 4 · Tamanho M · Depende de: 02.1
  - Teste primeiro: `test_rn404_yaml_valido_vira_matriz_do_dominio` (fixture sintética em
    `tests/adapters/matrices/fixtures/`); `test_rn404_campo_obrigatorio_ausente_e_erro_de_schema`;
    `test_rn404_campo_desconhecido_e_erro_de_schema`; `test_rn404_tag_yaml_de_objeto_python_e_recusada`;
    `test_rn404_ids_duplicados_viram_erro_e_nao_excecao`; `test_rn404_id_diferente_do_nome_do_arquivo_e_erro`;
    `test_rn404_erro_aponta_arquivo_e_caminho_do_campo`;
    `test_rn404_matriz_curada_invalida_nao_e_carregada_pelo_repositorio`;
    `test_rn404_texto_sem_pt_ou_en_url_invalida_versao_vazia_ou_degrau_com_competencia_desconhecida_sao_erros_de_schema`
    (os casos que a entidade recusa ao ser construída, desde a 02.1, viram erro de schema antes);
    `test_rn404_todos_os_erros_de_schema_e_de_conteudo_sao_listados_de_uma_vez`;
    `test_section4_curada_nao_aceita_adicionada_pela_pessoa` (a seção 4 diz "só em RASCUNHO").
  - Implementação: `uv add pydantic pyyaml` e `uv add --dev types-PyYAML`. Esta é a biblioteca de
    YAML que a etapa 4 reaproveita para `dados/dominios_prova.yaml`. `adapters/matrices/schema.py`
    com modelos Pydantic que espelham a seção 4, com `extra="forbid"`;
    `adapters/matrices/reader.py` (`read_matrix_file`: YAML seguro → schema → entidades do
    domínio → `validate_matrix`); `ports/matrix_repository.py` (`Protocol` com
    `get(matrix_id, version)`, `latest(matrix_id)` e `list_matrices()`, pela Q-02-3 (A));
    `adapters/matrices/yaml_repository.py` (`YamlMatrixRepository`), que lê
    `dados/matrizes/<ID>/<versão>.yaml`, menos `curadoria/`. Se houver log, só a pasta, o
    arquivo e o código do erro (RN-804).
  - Pronto quando: `uv sync --locked` funciona com o `uv.lock` atualizado e
    `uv run pytest tests/adapters/matrices -q` passa.

- [x] **02.3 Fontes oficiais da ESCO e da CBO (pesquisa e ADR)** · RN-405, RN-404 · Tamanho P · Depende de: —
  - Teste primeiro: não se aplica (tarefa de pesquisa). O formato registrado aqui vira as fixtures
    e os testes de 02.4.
  - Implementação: pesquisar nos sites oficiais (ESCO, da Comissão Europeia; CBO, do Ministério do
    Trabalho e Emprego) e registrar num ADR: URL oficial de cada fonte, aberta com sucesso, com
    data de acesso; versão vigente; licença e exigência de atribuição; forma de obtenção (download
    direto, formulário, API); formato e colunas dos arquivos; identificadores que existem (código,
    URI) e como a matriz os cita em `codigo_ou_url` e `referencia_esco`; se a ESCO traz habilidades
    e a ligação ocupação–habilidade (a etapa 11 precisa delas); domínios que o script e o ambiente
    precisam acessar; limite de tamanho por arquivo versionado. Nada de espelho não oficial. Se a
    rede do ambiente bloquear os domínios, registrar o bloqueio e abrir uma issue pedindo a
    liberação ao autor.
  - Pronto quando: o ADR existe com todos os itens acima e o autor aceitou o PR (a escolha da
    fonte é dele).

- [x] **02.4 Script `download_references.py` (leitura, recorte e gravação)** · RN-405 · Tamanho M · Depende de: 02.3
  - Teste primeiro: `test_rn405_recorta_so_os_campos_previstos`;
    `test_rn405_saida_ordenada_e_deterministica`;
    `test_rn405_metadados_registram_fonte_versao_data_de_coleta_e_checksum`;
    `test_rn405_entrada_com_coluna_faltando_falha_sem_gravar_nada`;
    `test_rn405_testes_nao_gravam_em_dados_referencias`. Fixtures sintéticas pequenas em
    `tests/scripts/fixtures/`, no formato registrado no ADR, com identificadores visivelmente
    fictícios.
  - Implementação: `backend/scripts/download_references.py`, só com biblioteca padrão, em passos
    separados: obter (download, ou caminho de arquivo local, conforme Q-02-1), ler, recortar e
    gravar CSV UTF-8 ordenado por identificador, mais `metadata.json` com fonte, versão, data de
    coleta e sha256 de cada arquivo. Data de coleta e diretório de saída injetáveis por argumento,
    para teste. Os campos guardados cobrem o que a RN-404 confere e o que a RN-402 e a RN-406
    (etapa 11) vão usar: identificadores, rótulos preferidos e alternativos em pt e en, descrição,
    habilidades e ligação ocupação–habilidade, quando a fonte trouxer.
  - Pronto quando: `uv run pytest tests/scripts -q` passa e
    `uv run python scripts/download_references.py --help` lista as opções.

- [x] **02.5 Porta `References` e adaptador das cópias locais** · RN-404 · Tamanho P · Depende de: 01.1, 02.4
  - Teste primeiro: `test_rn404_identificador_esco_existente_e_encontrado`;
    `test_rn404_identificador_inexistente_nao_e_encontrado`;
    `test_rn404_codigo_cbo_existente_e_encontrado`;
    `test_rn404_sem_copia_local_o_adaptador_falha_com_mensagem_clara` (fixtures no formato de 02.4).
  - Implementação: `ports/references.py` (`Protocol` `References` com
    `existe(sistema, identificador) -> bool` para ocupações ESCO e CBO e
    `esco_skill_exists(uri) -> bool`, mais `MissingLocalCopy`; a busca da RN-402 entra na
    etapa 11) e `adapters/references/local.py` (lê `dados/referencias/` e monta índices em
    memória; aceita só a forma canônica do ADR 0003, sem normalizar, porque o script já grava
    assim e uma forma alternativa quebraria as comparações por referência).
  - Pronto quando: `uv run pytest tests/adapters/references -q` passa.

- [x] **02.6 Comando de validação das matrizes** · RN-404 · Tamanho P · Depende de: 02.2, 02.5
  - Teste primeiro: `test_rn404_comando_sem_matrizes_sai_com_0`;
    `test_rn404_comando_sai_com_1_quando_uma_matriz_curada_e_invalida`;
    `test_rn404_comando_lista_erros_por_arquivo_e_campo`;
    `test_rn404_comando_confere_codigos_nas_copias_locais`;
    `test_rn404_toda_matriz_de_dados_matrizes_e_valida` (parametrizado pelos arquivos de
    `dados/matrizes/<ID>/<versão>.yaml`; as etapas 10 e 11 contam com ele).
  - Implementação: `adapters/matrices/__main__.py`, sobre `read_matrix_file` e os erros
    `MatrixFileError` da 02.2: valida todos os `dados/matrizes/<ID>/<versão>.yaml` (pode usar
    `YamlMatrixRepository.errors`)
    com o adaptador `References` local e os parâmetros de `config.py`; imprime quantas matrizes
    validou e os erros por arquivo; sai com código diferente de 0 se alguma CURADA for inválida.
    O caminho de `dados/` vem de um argumento, com padrão que funciona rodando de `backend/`, como
    no CI. A existência do arquivo ativa o passo "Matrizes (RN-404)" que já está no `ci.yml`.
  - Pronto quando: `uv run python -m gradus.adapters.matrices` sai com 0 no repositório e o
    passo do CI roda no PR.

- [ ] **02.7 Gerar e versionar as cópias locais** · RN-405 · Tamanho P · Depende de: 02.4, 02.13 · (#18 answered: the CBO comes from the CSV the author downloads from `cbo.mte.gov.br`; Q-02-1 respondida no #3: opção (A), the ESCO comes from the package the author downloads)
  - Teste primeiro: `test_rn405_copias_locais_conferem_com_o_checksum_registrado` (recalcula o
    sha256 de cada arquivo de `dados/referencias/` e compara com `metadata.json`: edição à mão
    quebra o teste); `test_rn405_metadados_tem_data_de_coleta_e_versao`.
  - Implementação: through Bash (the hook blocks manual writes to `dados/referencias/`), on the
    CBO files and the ESCO package the author downloaded, run
    `uv run python scripts/download_references.py --cbo-source <directory> --cbo-version
    <version shown on the site> --collected-on <the author's download date> --esco-dir <package>
    --esco-version <version> --esco-mapping <columns.json>`, and version the result. Record in
    ADR 0003 the date, the names of the CBO files and the terms of use of `cbo.mte.gov.br`. The
    script reads exactly `cbo2002-ocupacao.csv`, `cbo2002-sinonimo.csv` (6-digit codes) and
    `cbo2002-familia.csv` (4-digit codes), each with the header `CODIGO;TITULO` and `;` as the
    separator: if the files from `cbo.mte.gov.br` have another name or layout (the site calls its
    file "Estrutura CBO (CSV)"), stop and ask. Registrar no PR o tamanho de
    cada arquivo; se algum passar do limite do ADR, parar e perguntar (Git LFS exigiria outro ADR).
  - Pronto quando: os arquivos e `metadata.json` estão em `dados/referencias/`, o teste passa e
    `git diff --stat` mostra só arquivos gerados pelo script.

- [ ] **02.8 TEC_DEV: fontes, degraus e competências (proposta para revisão)** · RN-102, RN-403, RN-408 · Tamanho M · Depende de: 02.3
  - Teste primeiro: `test_rn403_curadoria_tem_fonte_para_cada_item` (em todo arquivo de
    `dados/matrizes/curadoria/`: cada item tem ao menos uma fonte, ou a marca `pendente_autor: true`
    com a pergunta para o autor, e toda URL citada está na lista de fontes do arquivo);
    `test_rn102_curadoria_tec_dev_tem_cargo_e_area_da_tabela` (nomes pt e en e área TECNOLOGIA,
    como na RN-102).
  - Implementação: `dados/matrizes/curadoria/TEC_DEV.yaml` com: fontes (URL, data de acesso,
    licença); degraus propostos na RN-102 (Júnior, Pleno, Sênior, Especialista), com a fonte que
    os confirma ou ajusta; de 8 a 15 competências com nome e descrição em pt e en, importância e
    justificativa, cada uma com fonte; ocupações ESCO e CBO candidatas, citadas por nome e fonte,
    **sem código** (códigos só em 02.11, tirados das cópias locais); tipos de prova da área, com
    fonte; requisitos formais só com fonte oficial (se nenhum for achado, lista vazia, e a
    pesquisa feita fica registrada no PR). O agente redige a partir das fontes, com texto próprio
    (sem copiar trecho longo de fonte protegida), e não acrescenta item sem fonte: o que faltar
    fica `pendente_autor`. PR com checklist de revisão item a item.
  - Pronto quando: o teste passa e o PR está aberto com a checklist. A tarefa só conta como
    concluída com o merge pelo autor, que é a revisão humana obrigatória da RN-403; o que ele cortar
    ou mudar fica assim no arquivo.

- [ ] **02.9 TEC_DEV: indicadores por nível (proposta para revisão)** · RN-403, RN-105, seção 2.1 · Tamanho M · Depende de: 02.8 (com merge)
  - Teste primeiro: `test_rn403_curadoria_tec_dev_tem_indicador_de_1_a_4_para_cada_competencia`;
    `test_rn105_indicadores_da_curadoria_tem_pt_e_en`.
  - Implementação: no arquivo de curadoria, para cada competência aprovada, ao menos um indicador
    por nível de 1 a 4, em pt e en, escrito como comportamento observável que especializa
    `GEN_1` a `GEN_4` (seção 2.1), cada um com fonte. Onde as fontes não sustentam um nível, o item
    fica `pendente_autor` com a pergunta. Se a lista aprovada tiver mais de 10 competências, abrir
    dois PRs, divididos por importância, para a revisão caber numa sessão.
  - Pronto quando: os testes passam e o autor fez o merge.

- [ ] **02.10 TEC_DEV: nível esperado por degrau (proposta para revisão)** · RN-403, RN-102 · Tamanho P · Depende de: 02.9 (com merge)
  - Teste primeiro: `test_rn403_curadoria_tec_dev_tem_nivel_esperado_de_cada_competencia_em_cada_degrau`
    (valores de 1 a 4).
  - Implementação: nível esperado de cada competência em cada degrau, com fonte (escada de carreira
    publicada que descreve o degrau) e justificativa curta; casos sem fonte ficam `pendente_autor`.
  - Pronto quando: o teste passa e o autor fez o merge.

- [ ] **02.11 TEC_DEV: arquivo da matriz** · RN-102, RN-403, RN-404, RN-105, RN-410 · Tamanho M · Depende de: 02.6, 02.7, 02.10 (com merge) · (Q-02-2 respondida no #3: opção (B); Q-02-4 respondida no #3: opção (B); Q-02-5 respondida no #3: opção (B))
  - Teste primeiro: `test_rn102_cargo_curado_com_nome_e_area_da_tabela` (parametrizado por uma
    lista explícita, hoje só TEC_DEV; a etapa 10 acrescenta os outros cinco);
    `test_rn403_tec_dev_passa_na_validacao_com_as_copias_locais`;
    `test_rn403_todo_item_da_tec_dev_tem_fonte_e_nenhum_pendente` (conforme a resposta de Q-02-4);
    `test_rn404_codigos_da_tec_dev_existem_nas_copias_locais`; `test_rn410_tec_dev_tem_versao`.
  - Implementação: `dados/matrizes/TEC_DEV/1.0.yaml`, montado só com o conteúdo aprovado em 02.8 a
    02.10; códigos ESCO e CBO (`referencias` e `referencia_esco`) procurados nos arquivos de
    `dados/referencias/`, nunca de memória; bloco `curadoria` preenchido como a resposta de Q-02-5
    definir; `versao: "1.0"`. O arquivo de curadoria fica, sai ou muda de lugar conforme Q-02-4.
  - Pronto quando: `uv run python -m gradus.adapters.matrices` sai com 0 e lista TEC_DEV;
    `uv run pytest -q` passa; o autor fez o merge.

**02.12 (removed on 2026-12-20).** The manual workflow that would download the CBO left the
plan, as its own "Before" step foresaw. News reports and the gov.br CSV indicate that the gov.br
copy predates the CBO update of March 2026, and the author chose the manual step: the author
downloads the CBO from `cbo.mte.gov.br` by hand and 02.7 reads the local directory
(`--cbo-source DIRECTORY`). The check and the author's answer are in ADR 0003, "Update on
2026-12-20", and #18.

- [ ] **02.13 The CBO metadata names the source the files came from** · RN-405 · Size S · Depends on: 02.4 · (#18 answered: the CBO comes from `cbo.mte.gov.br`, by hand)
  - Test first, in `tests/scripts/test_download_references.py`:
    `test_rn405_cbo_from_a_local_directory_records_cbo_mte_as_origin` (with `--cbo-source` a
    directory, `metadata.json` names the `cbo.mte.gov.br` downloads page, not gov.br, and no
    machine path); the test that pins the old gov.br text changes with it.
  - Implementation: in `backend/scripts/download_references.py`, `CBO_SOURCE` and `_cbo_origin`
    name the official page the files come from (`cbo.mte.gov.br/cbosite/pages/downloads.jsf`
    for a local directory; the URL itself for a URL), and ADR 0003 decision 4 stays as it is.
  - Done when: `uv run pytest tests/scripts -q` passes and the metadata of a run on a synthetic
    directory names `cbo.mte.gov.br`.

## Decisões técnicas

- **Validação em duas camadas.** O adaptador confere o schema (Pydantic com `extra="forbid"`,
  YAML lido só com `safe_load`); o domínio confere o conteúdo (RN-403 e RN-404) em
  `validate_matrix`, que é pura e recebe a conferência de códigos como função. Assim o domínio não
  lê arquivo, e o rascunho da etapa 11 passa pela mesma função.
- **O que a entidade já recusa (02.1).** A `Matrix` da 01.4 recusa ao ser construída: IDs
  repetidos, textos sem pt ou en, URL que não é http(s), versão vazia e degrau com competência
  desconhecida. Por isso os testes da 02.1 para RN-105, RN-408, RN-410, fonte sem URL e degrau
  com competência desconhecida conferem a recusa da entidade, e `validate_matrix` lista só o
  conteúdo. O schema da 02.2 detecta esses casos antes, com erro legível, e lista todos de uma vez.
- **Ocupação e habilidade ESCO não se trocam (02.1 e 02.5).** O ADR 0003 diz que
  `Matrix.references` com sistema ESCO leva o URI de uma ocupação, e `referencia_esco` de
  competência, o de uma habilidade. Por isso `validate_matrix` recebe duas conferências:
  `reference_exists(sistema, código)` para as ocupações ESCO e CBO da matriz e
  `esco_skill_exists(uri)` para as competências. A porta `References` tem os dois
  métodos. Sem isso, um URI do tipo errado passaria, e as comparações por referência da RN-402
  e da RN-514 falhariam sem aviso.
- **Regras comuns e só da curada.** Nesta etapa, uma matriz RASCUNHO passa só pelas regras comuns
  (listadas em 02.1). Se o mínimo e o máximo de competências valem para o rascunho, quem decide é
  a etapa 11.
- **IDs únicos em toda a matriz** (competência, indicador, degrau, requisito, tipo de prova): a
  RN-304 pressupõe que cada indicador pertence a uma só competência e a um só nível. O construtor
  da `Matrix` (01.4) já recusa duplicados; o schema de 02.2 detecta antes e devolve erro legível.
- **Arquivo e versão.** Um arquivo por versão, nunca apagado: `dados/matrizes/<ID>/<versão>.yaml`
  (Q-02-3 (A)), com `id` igual ao nome da pasta e `version` igual ao nome do arquivo (RN-403 e
  CLAUDE.md). Uma versão nova é um arquivo novo; a anterior continua servindo os planos que a
  registraram (RN-410). Chaves com os nomes do código, pelo glossário
  (`competencies`, `rungs`, `expected_level`), decisão registrada no #42 para os caminhos dos
  erros baterem com o arquivo; valores de enum também como no código (`CURATED`,
  `ESSENTIAL`); indicadores com chaves 1 a 4.
  `versao` no formato `MAIOR.MENOR` (ex.: "1.0"), com dígitos ASCII e sem zero à esquerda (uma
  grafia por número, para "1.0" e "1.00" nunca virarem duas versões iguais), conferido pelo
  schema porque é também o nome do arquivo; toda mudança de conteúdo vira um arquivo de versão
  nova no mesmo PR. A etapa 10 segue o mesmo padrão.
- **Material de curadoria.** Enquanto a matriz não está completa, ela não valida (a RN-403 exige
  todas as competências com indicadores nos quatro níveis) e não pode entrar em `dados/matrizes/`
  sem deixar o CI vermelho. Por isso as propostas de 02.8 a 02.10 ficam em
  `dados/matrizes/curadoria/TEC_DEV.yaml`, que a aplicação não lê. O destino desse arquivo depois
  de 02.11 depende de Q-02-4.
- **Cópias locais recortadas.** CSV UTF-8 ordenado por identificador (coletas novas geram diffs
  pequenos), só com os campos que as RN usam, mais `metadata.json` com fonte, versão, data de
  coleta e sha256. O script usa só a biblioteca padrão. O checksum transforma a regra "não editar
  à mão" (RN-405) em teste.
- **Dependências.** `pydantic` está na stack (ADR 0001). `pyyaml` não aparece na tabela da stack,
  mas o CLAUDE.md já pressupõe YAML; o PR de 02.2 registra a escolha. Conferidas no PyPI em
  01/12/2026: PyYAML 6.0.x (MIT), pydantic 2.x (MIT), types-PyYAML (Apache-2.0).
- **Comando sem matrizes sai com 0**, para o passo do CI poder existir antes da TEC_DEV.
- **Leitor e repositório (02.2).**
  - Tipos estritos no schema: `version: 1.0` (número) é recusado, para "1.10" nunca virar 1.1;
    a versão vai entre aspas no YAML. Data também estrita: texto e data com hora são recusados.
  - Opcionais no YAML: `esco_reference` (None) e `added_by_person` (falso) da competência. As
    demais chaves são obrigatórias; `curation` é obrigatória e pode ser nula.
  - Chave repetida no mesmo mapa é erro (`duplicate_key`, com a linha): o PyYAML guardaria só a
    última sem avisar.
  - Listas e mapas precisam ser sequência e mapa do YAML (um `!!set` mudaria de ordem a cada
    execução) e valores de enum precisam ser texto.
  - A chave de mesclagem `<<` também é recusada (`merge_key`), pelo mesmo motivo da chave
    repetida; e qualquer falha dos construtores do YAML (data impossível, `!!int abc`,
    aninhamento profundo) vira `invalid_yaml`, nunca exceção.
  - Os erros de schema saem numa passada só: `id` diferente da pasta, `version` diferente do
    arquivo, os de campo (Pydantic) e os que cruzam campos (ID repetido, degrau com competência
    desconhecida, ordem repetida, `added_by_person` em CURADA), calculados sobre o mapa cru. Os
    de conteúdo exigem a matriz montada, então saem numa segunda passada, quando o schema
    passa. A tarefa pedia "schema e conteúdo de uma vez"; as duas passadas são a leitura
    possível, já que o conteúdo precisa da entidade.
  - Cada erro é `MatrixFileError(file, path, code, layer, line)`, sem valor de campo copiado
    do arquivo (RN-804). O caminho usa as chaves e os IDs dos itens (com a posição entre
    colchetes quando o ID se repete); parte que não tem cara de chave ou ID vira `<key>`.
  - O repositório lê tudo na construção, guarda todas as versões válidas e recusa matriz
    RASCUNHO na pasta (`not_curated`, RN-407) e `.yaml` solto na raiz (`misplaced_file`).
    Pastas e arquivos ocultos, links simbólicos e outras extensões são ignorados. Versão nova
    inválida não esconde as anteriores. Pasta inexistente é erro de configuração
    (`NotADirectoryError`, sem caminho absoluto na mensagem). Cópia local ausente
    (`MissingLocalCopy`) não é erro da matriz e sobe.

## Riscos

- **Versão antiga que deixa de validar.** Com um arquivo por versão (Q-02-3 (A)), uma regra de
  conteúdo nova pode reprovar uma versão antiga que planos ainda registram, e o repositório
  deixaria de servi-la. Mitigação: o comando da 02.6 roda sobre todas as versões no CI, então
  a regra nova aparece no próprio PR que a cria, e quem decide é o autor.
- **A ESCO pede e-mail e aceite antes do download.** Na página de download do portal oficial
  (esco.ec.europa.eu, conferida em 01/12/2026), o pacote completo chega por um link enviado ao
  e-mail informado, depois de aceitar uma declaração de privacidade; a página também oferece a
  ESCO Local API e a API de web services. O agente não pode informar e-mail nem aceitar termos em
  nome do autor. Por isso há Q-02-1, e 02.7 está bloqueada.
- **Rede do ambiente.** O proxy de saída da nuvem pode bloquear os domínios oficiais da ESCO e da
  CBO. As partes sem rede (02.1, 02.2, 02.4 com fixtures, 02.5, 02.6) seguem; 02.3 e 02.7 podem
  precisar que o autor libere os domínios registrados no ADR. Answer in #18: the CBO is
  downloaded by hand by the author from `cbo.mte.gov.br`, since the gov.br copy predates the
  March 2026 update (02.12 left the plan on 2026-12-20; 02.13 fixes the origin in the metadata), and the ESCO needs no network (Q-02-1 (A)).
- **Fonte da CBO instável.** Uma tentativa de abrir a página da CBO no gov.br com ferramenta
  automatizada falhou em 01/12/2026. 02.3 registra só fonte oficial e, se ela não puder ser
  baixada por script, cai em Q-02-1.
- **Tamanho no git.** Pacotes completos de classificações ocupacionais podem ser grandes. O recorte
  de campos e o limite do ADR reduzem o risco; passar do limite interrompe a tarefa.
- **Rótulos da ESCO em português de Portugal.** É provável que os rótulos pt da ESCO sigam o
  português europeu (conferir na cópia). Os textos da TEC_DEV são redigidos em pt-BR na curadoria,
  e a busca lexical da RN-402 (etapa 11) precisa levar isso em conta.
- **Conteúdo inventado na TEC_DEV.** Fonte por item, marca `pendente_autor` em vez de preencher sem
  fonte, teste de cobertura de fontes e revisão humana em três PRs (02.8, 02.9, 02.10). Códigos só
  das cópias locais, em 02.11.
- **Fontes sem descrição por nível.** Escadas publicadas nem sempre descrevem os quatro níveis de
  cada competência; os itens sem fonte ficam para o autor decidir.
- **Direitos autorais das fontes.** Indicadores são texto próprio, com a fonte citada; a licença
  de cada fonte fica registrada no arquivo de curadoria.
- **Nível esperado 0.** O modelo só aceita 1 a 4. Se a curadoria quiser dizer que um degrau não
  exige uma competência, isso vira `duvida-rn`.
- **Versão esquecida.** Mudança de matriz sem subir a versão quebra a RN-410 em silêncio; a
  checklist do PR de matriz confere a versão.
- **Numeração de ADR.** O plano da etapa 12 também propõe um `0003`. Esta etapa usa o próximo
  número livre quando a tarefa 02.3 for feita; o README do plano deve fixar a ordem.

## Questões abertas sobre as regras

> Respostas do autor na issue #3 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

- **Q-02-1** (respondida no #3: opção (A)) (RN-405): como cumprir "baixadas por script" se a fonte oficial exige passo manual?
  Conferido em 01/12/2026: o pacote completo da ESCO é entregue por link enviado a um e-mail,
  depois de aceitar uma declaração de privacidade; a página também oferece a ESCO Local API e a
  API de web services. O agente não pode preencher e-mail nem aceitar termos pelo autor. A mesma
  pergunta vale para a CBO se 02.3 encontrar passo manual. Opções: (A) o autor baixa uma vez o
  pacote oficial (pt e en, CSV) e o script processa o arquivo local, cujo caminho recebe como
  argumento, registrando página de origem, versão, checksum do arquivo de entrada e data de coleta
  ("baixadas por script" lido como "geradas por script a partir do arquivo oficial"); (B) o script
  usa a API oficial de web services, sem formulário, ao custo de muitas requisições e dos termos
  de uso da API, que precisam ser conferidos; (C) o script usa a ESCO Local API rodando no
  ambiente, se ela puder ser obtida sem formulário. Tarefas bloqueadas: 02.7 (02.4 é planejada
  para aceitar arquivo local e, se a resposta for (B), ganha o cliente da API).

- **Q-02-2** (respondida no #3: opção (B)) (RN-403, RN-402, RN-404): quantas referências ESCO e CBO uma matriz curada pode ter, e
  como a RN-402 casa a ocupação confirmada com uma matriz curada? A RN-403 pede "referências ESCO
  e CBO", e a RN-402 diz que, se a ocupação confirmada "tem as mesmas referências de um cargo
  curado, vale a matriz curada". Para desenvolvedor(a) de software, a ESCO e a CBO podem ter mais
  de uma ocupação próxima (conferir nas cópias locais). Opções: (A) exatamente uma ocupação ESCO e
  um código CBO por matriz curada; (B) várias de cada, e para a RN-402 basta casar uma; (C)
  várias, e a RN-402 exige o mesmo conjunto. Tarefas bloqueadas: 02.11 (lista final de
  referências da TEC_DEV). 02.1 confere "ao menos uma ESCO e uma CBO", o que vale nas três opções.

- **Q-02-3** (respondida no #3: opção (A)) (RN-410, RN-403): como manter acessíveis as versões antigas de uma matriz curada? A
  RN-410 diz que mudar a matriz não altera planos existentes, mas a RN-403 e o CLAUDE.md preveem
  um arquivo por cargo, e depois da mudança só a versão nova fica em `dados/matrizes/`. Para
  mostrar um plano antigo (nomes de competências, indicadores e níveis esperados da versão 1.0) ou
  comparar versões no check-in, algo precisa guardar a versão antiga. Opções: (A) cada versão é
  um arquivo próprio (ex.: `dados/matrizes/TEC_DEV/1.0.yaml`), nunca apagado; (B) um arquivo por
  cargo, e avaliações e planos guardam no banco uma cópia do que mostram (etapa 8); (C) um arquivo
  por cargo, e versões antigas são lidas do histórico do git (indisponível na demo publicada).
  Tarefas bloqueadas: nenhuma desta etapa. A 02.2 já lê `dados/matrizes/<ID>/<versão>.yaml`, e a
  porta serve qualquer versão. A resposta afeta as etapas 7, 8 e 12.

- **Q-02-4** (respondida no #3: opção (B)) (RN-403, CLAUDE.md "Convenções"; mesma pergunta que Q-10-1): onde fica a fonte de
  cada item da matriz curada (competência, indicador, nível esperado, degrau, tipo de prova)? O
  modelo só tem `curadoria.fontes: list[url]` no nível da matriz e `fonte_oficial` nos requisitos;
  o CLAUDE.md pede "a fonte de cada mudança". Opções: (A) só na descrição do PR, com
  `curadoria.fontes` listando as URLs, e o arquivo de curadoria sai em 02.11; (B) o arquivo de
  curadoria fica versionado ao lado da matriz (`dados/matrizes/curadoria/<ID>.yaml`), e um teste
  confere que todo ID da matriz tem fonte; (C) campo `fontes` opcional em cada competência,
  indicador e degrau, mudando o schema de 02.2. Tarefas bloqueadas: 02.11 (02.8 a 02.10 usam o
  arquivo de curadoria como material de revisão em qualquer opção).

- **Q-02-5** (respondida no #3: opção (B)) (RN-403; mesma pergunta que Q-10-2): quem é o `autor` do bloco `curadoria` quando a
  proposta é redigida pelo agente e revisada pelo autor do projeto, e qual é a `data`? Opções:
  (A) o revisor humano preenche autor e data no próprio PR antes do merge (o validador recusa
  campo vazio, e o PR fica vermelho até lá, o que conflita com "/verificar passando antes do PR";
  o PR seria aberto como rascunho); (B) o agente preenche com o responsável por `/dados/` no
  CODEOWNERS e a data do PR, e o merge confirma; (C) campo novo `revisada_por`. Tarefas
  bloqueadas: 02.11 (só o bloco `curadoria`).
- **Q-02-6** (respondida no #3: opção (A)) (RN-403, RN-102, RN-401): uma matriz curada pode ter
  zero degraus? A RN-403 só
  diz "para cada degrau, o nível esperado de cada competência" e não exige degrau. Mas a RN-102
  dá a todo cargo curado ao menos um degrau ("Único" inclusive), e a RN-401 torna o degrau-alvo
  obrigatório. Opções: (A) a validação da curada exige ao menos um degrau, com um código de erro
  novo; (B) fica como está: zero degraus é válido, e cada matriz curada terá degraus pela curadoria.
  Desde a resposta no #3, `validate_matrix` segue (A), com os testes `test_rn403_curada_sem_degrau_e_erro`
  e `test_rn403_curada_com_um_degrau_so_e_valida`.
  Tarefas bloqueadas: nenhuma.
