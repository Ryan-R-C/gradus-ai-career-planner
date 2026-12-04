# Etapa 10 — As outras cinco matrizes curadas e os casos de teste de cada uma

> Origem: CLAUDE.md, "Ordem de implementação", item 10.
> Status: PENDENTE

## Objetivo

Ao fim da etapa, `dados/matrizes/` tem as cinco matrizes curadas que faltam na RN-102 (TEC_TECH_LEAD,
TEC_DADOS, ENF_TECNICO, ENF_ENFERMEIRO, ENF_COORDENADOR), cada item com fonte registrada e revisado
pelo autor, e o conjunto de teste tem `MIN_CURRICULOS_POR_CARGO` casos sintéticos por cargo, com a
avaliação rodando e passando nas metas zero para os seis cargos.

**Esta etapa depende do autor.** O agente pesquisa, registra as fontes e escreve uma *proposta* de
cada matriz e de cada rótulo-ouro. Nada entra na `main` sem revisão e merge do autor (RN-403;
CODEOWNERS de `dados/` e `backend/avaliacao/dados/`). Competências, indicadores, nomes de degraus,
requisitos formais, códigos CBO/ESCO e URLs nunca são escritos de memória.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-102 | Matrizes dos cinco cargos que faltam, com nome e área da tabela; nomes dos degraus de enfermagem com fonte em vagas ou planos de carreira reais | sim (TEC_DEV na etapa 2) |
| RN-104 | Teste de integração das transições entre os seis cargos curados | parcial (derivação na etapa 1; alvo rascunho na etapa 11) |
| RN-105 | Textos em pt e en nas cinco matrizes; casos metade pt, metade en | parcial (resto nas etapas 2, 9 e 11) |
| RN-204 | Número de registro profissional da enfermagem trocado por `[DOCUMENTO]` | parcial (anonimizador na etapa 4) |
| RN-209 | Casos de enfermagem que separam saúde como área de trabalho de dado de saúde da própria pessoa | parcial (etapas 4 e 6) |
| RN-402 | Busca por termo nas cópias locais (base da sugestão de ocupações) | parcial (fluxo completo na etapa 11) |
| RN-403 | Conteúdo completo das cinco matrizes | sim (schema na etapa 2) |
| RN-404 | Cinco matrizes validadas; códigos ESCO e CBO conferidos nas cópias locais | parcial (validador na etapa 2; rascunho na etapa 11) |
| RN-405 | Consulta só de leitura às cópias locais | parcial (script de coleta na etapa 2) |
| RN-408 | Requisitos formais das cinco matrizes, cada um com `fonte_oficial` | parcial (rascunho na etapa 11; plano na etapa 7) |
| RN-410 | Versão inicial de cada matriz registrada | parcial (etapas 2, 11 e 12) |
| RN-514 | Política de IDs de competência entre matrizes (Q-10-7) | parcial (comportamento nas etapas 6 e 11) |
| RN-605 | `tipos_prova` de cada matriz nova | parcial (etapas 7 e 11) |
| RN-607 | Domínios permitidos da área ENFERMAGEM | parcial (lista e busca na etapa 7) |
| RN-608 | Casos com requisito formal faltando nos cargos que têm requisitos | parcial (bloco do plano na etapa 7) |
| RN-901 | Casos novos sintéticos, com dados pessoais gerados por script | parcial (etapa 3) |
| RN-902 | `MIN_CURRICULOS_POR_CARGO` casos para cada um dos cinco cargos; casos obrigatórios | parcial (mudança de área e rascunho na etapa 11) |
| RN-903 | Personas com roteiro para os casos novos | parcial (executor na etapa 3) |
| RN-904 | Métricas da rodada separadas por cargo | parcial (etapas 6, 11 e 13) |
| RN-905 | Portão de CI rodando com os seis cargos | parcial (etapa 6; custo na Q-10-9) |
| RN-908 | Versão de cada uma das seis matrizes no relatório | parcial (etapas 6 e 13) |

## Depende de

- Etapa 2: schema e validador de matriz (`uv run python -m gradus.adaptadores.matrizes`), porta
  `Referencias`, cópias locais da ESCO e da CBO, padrão de nome de arquivo e de versão adotado em TEC_DEV.
- Etapa 3: formato do caso de avaliação, gerador de dados pessoais sintéticos, personas, executor da
  entrevista simulada e teste de composição da RN-902.
- Etapa 4: anonimizador (a 10.9 completa o registro profissional da enfermagem).
- Etapa 6: `avaliacao.rodar`, relatório e portão de CI (RN-905).
- Etapa 7: `dados/dominios_permitidos.yaml` e bloco de requisitos formais do plano (RN-608).
- Etapa 9: lista de cargos curados lida do repositório de matrizes (cargo novo sem mudar código).

## Entregáveis

- `dados/matrizes/`: um YAML para cada cargo (TEC_TECH_LEAD, TEC_DADOS, ENF_TECNICO, ENF_ENFERMEIRO,
  ENF_COORDENADOR), com o mesmo padrão de nome e de versão do arquivo de TEC_DEV (etapa 2).
- `dados/dominios_permitidos.yaml`: domínios da área ENFERMAGEM.
- `backend/src/gradus/adaptadores/referencias/busca.py` e `backend/scripts/consultar_referencias.py`.
- `backend/src/gradus/adaptadores/anonimizacao/`: reconhecedor do registro profissional da enfermagem,
  se o da etapa 4 não cobrir.
- `backend/src/gradus/dominio/matriz.py`: checagem da fonte dos degraus de enfermagem (10.8).
- `backend/avaliacao/dados/`: 50 casos novos (10 por cargo), no formato da etapa 3.
- `backend/avaliacao/rodar.py`: relatório com quebra por cargo e idioma.
- Testes em `backend/tests/` (domínio, adaptadores e avaliação).

## Tarefas

Cada tarefa vira um branch `etapa-10/<slug>` e um PR. Ordem de execução de cima para baixo.
As tarefas de matriz e de casos ficam prontas só com o merge do autor; enquanto esperam revisão,
o agente pode seguir com as tarefas independentes da etapa 11 (11.1 a 11.7 dependem só da 10.1).

### Protocolo de curadoria (vale para 10.3 a 10.7)

1. **Referências.** Achar candidatos ESCO e CBO com `consultar_referencias.py` (10.1). Registrar
   sistema, código, rótulo e data de coleta da cópia local. Nenhum código de memória.
2. **Competências** (de `MIN_COMPETENCIAS_MATRIZ` a `MAX_COMPETENCIAS_MATRIZ`). Cada uma com fonte:
   habilidade ESCO ligada à ocupação, atividade da CBO, vaga real ou plano de carreira publicado
   (URL e data da consulta, aberta com WebFetch). `referencia_esco` só quando a habilidade existe
   na cópia local.
3. **Indicadores dos níveis 1 a 4.** Especializam `GEN_1` a `GEN_4` (seção 2.1) para a competência,
   sem acrescentar fatos.
4. **Degraus e nível esperado.** Nomes pela proposta da RN-102 e pela fonte (Q-10-3, Q-10-4). Todo
   `nivel_esperado` sem fonte externa vai marcado no PR como "proposta do agente, decisão do autor".
5. **Requisitos formais.** Pesquisar se existem; cada um com `fonte_oficial` (Q-10-6). Lista vazia
   quando não houver, com a pesquisa feita descrita no PR.
6. **Tipos de prova** da área, com justificativa de cada um.
7. **Textos em pt e en** (RN-105).
8. **Bloco `curadoria`**: fontes; autor e data conforme a Q-10-2.
9. **PR próprio**, só com a matriz (CLAUDE.md, "Convenções"), com a tabela
   "item → fonte → data da consulta" (Q-10-1) e a lista do que é proposta sem fonte.
10. **IDs de competência** conforme a Q-10-7.

### Protocolo dos casos (vale para 10.10 a 10.14)

1. Dados pessoais e nomes de organizações gerados pelo gerador sintético da etapa 3; `sintetico: true`
   nos metadados (RN-901). Nenhuma instituição real recebe fatos inventados.
2. `MIN_CURRICULOS_POR_CARGO` currículos, metade pt e metade en; variar degrau atual e alvo, com
   SUBIR_NIVEL e MUDANCA_FUNCAO dentro da área.
3. Rótulo-ouro escrito a partir dos indicadores da matriz: competências com nível atual e trecho
   (conferido pela RN-302 no teste da etapa 3), lacunas com tipo e prioridade, persona com roteiro
   fixo (RN-903): uma resposta por competência e uma de aprofundamento.
4. Casos obrigatórios da RN-902: enquanto a Q-10-8 (igual à Q-03-1) não for respondida, cada cargo traz os que se
   aplicam a ele (a leitura mais exigente serve às duas respostas).
5. Enfermagem: trechos de saúde como área de trabalho marcados como **não sensíveis** (RN-209); ao
   menos um caso por cargo com número de registro profissional sintético no currículo (10.9); caso
   de requisito formal faltando quando a matriz tiver requisitos (RN-608: situação `NAO_INFORMADO`,
   requisito nunca vira lacuna).
6. O autor revisa os rótulos-ouro antes do merge.

### Lista

- [ ] **10.1 Consulta às cópias locais para a curadoria** · RN-405, RN-404, RN-402 (base da busca) · Tamanho M · Depende de: etapa 2
  - Teste primeiro: `test_rn405_consulta_nao_altera_copias_locais` (hash dos arquivos antes e
    depois); `test_rn402_busca_por_termo_acha_ocupacao_pelo_rotulo_pt_e_en` e
    `test_rn402_busca_e_deterministica`, com uma cópia local mínima em `tests/` no formato da etapa 2
    e códigos fictícios marcados como de teste.
  - Implementação: função pura de pontuação lexical em `adaptadores/referencias/busca.py`; métodos
    `buscar(texto, limite)` e `detalhar(codigo)` (descrição e habilidades ligadas) na porta
    `Referencias`; `backend/scripts/consultar_referencias.py "<termo>"`, que imprime sistema, código,
    rótulos pt/en e data de coleta.
  - Pronto quando: `uv run python scripts/consultar_referencias.py "enfermagem"` lista ocupações das
    cópias locais com sistema, código e data de coleta; `uv run pytest -k "rn402 or rn405"` passa.

- [ ] **10.2 Domínios permitidos da área de enfermagem** · RN-607 · Tamanho M · Depende de: etapa 7
  - Teste primeiro: `test_rn607_2_area_enfermagem_tem_dominios_em_pt_e_en`;
    `test_rn607_2_todo_dominio_tem_area_e_idiomas` (se a etapa 7 já tiver, só passa a cobrir os novos).
  - Implementação: pesquisar com WebSearch/WebFetch domínios de órgãos públicos, instituições de
    ensino e entidades da profissão que publiquem material de estudo de enfermagem em pt e en.
    No PR, para cada domínio: quem mantém, por que é confiável e data da consulta. Conferir também se
    os domínios de TECNOLOGIA cobrem análise de dados e liderança técnica. PR próprio, revisão do autor.
  - Pronto quando: testes passam; `uv run python -m avaliacao.rodar` sem métrica de meta 0 acima de 0;
    autor fez o merge.

- [ ] **10.3 Matriz TEC_TECH_LEAD** · RN-102, RN-105, RN-403, RN-404, RN-408, RN-605 · Tamanho G (a matriz só valida inteira: a RN-403 exige o mínimo de competências com indicadores nos quatro níveis) · Depende de: 10.1
  - Teste primeiro: acrescentar `TEC_TECH_LEAD` a `test_rn102_cargo_curado_com_nome_e_area_da_tabela`
    (parametrizado por uma lista explícita; confere `cargo.pt`, `cargo.en` e área exatamente como na
    tabela da RN-102); falha até o arquivo existir. O teste da etapa 2 que valida toda matriz (RN-404)
    passa a cobrir o arquivo novo.
  - Implementação: protocolo de curadoria. Degrau único na proposta da RN-102. O cargo entra como
    "pendente de casos" no manifesto `avaliacao/dados/conjunto.yaml` (mecanismo de pendência da 03.6,
    estendido a cargo se ainda não aceitar), para o teste de composição não reprovar a `main` antes
    da 10.10. Vale igual para 10.4 a 10.7.
  - Pronto quando: `uv run python -m gradus.adaptadores.matrizes` sai com 0 e lista TEC_TECH_LEAD;
    `uv run pytest -k "rn102 or rn404"` passa; avaliação do PR (RN-905) sem meta 0 acima de 0; autor
    revisou e fez o merge.

- [ ] **10.4 Matriz TEC_DADOS** · RN-102, RN-105, RN-403, RN-404, RN-408, RN-605 · Tamanho G (mesmo motivo da 10.3) · Depende de: 10.1
  - Teste primeiro: acrescentar `TEC_DADOS` a `test_rn102_cargo_curado_com_nome_e_area_da_tabela`.
  - Implementação: protocolo de curadoria. Degraus Júnior, Pleno e Sênior na proposta da RN-102.
  - Pronto quando: como na 10.3, para TEC_DADOS.

- [ ] **10.5 Matriz ENF_TECNICO** · RN-102, RN-105, RN-403, RN-404, RN-408, RN-605 · Tamanho G (mesmo motivo da 10.3) · Depende de: 10.1
  - Teste primeiro: acrescentar `ENF_TECNICO` a `test_rn102_cargo_curado_com_nome_e_area_da_tabela`;
    `test_rn408_todo_requisito_formal_tem_fonte_oficial` (parametrizado por todas as matrizes curadas,
    se a etapa 2 não tiver um equivalente).
  - Implementação: protocolo de curadoria. Nome do degrau conforme vagas ou planos de carreira reais
    (RN-102), com URL, data da consulta e trecho curto que mostra o nome. Requisitos formais de
    formação e registro profissional pesquisados em fonte oficial.
  - Bloqueio: Q-10-3 (se a fonte contrariar a proposta de degraus), Q-10-5 (ESCO sem equivalente),
    Q-10-6 (o que é fonte oficial).
  - Pronto quando: como na 10.3, para ENF_TECNICO, e o teste da RN-408 passa.

- [ ] **10.6 Matriz ENF_ENFERMEIRO** · RN-102, RN-105, RN-403, RN-404, RN-408, RN-605 · Tamanho G (mesmo motivo da 10.3) · Depende de: 10.1
  - Teste primeiro: acrescentar `ENF_ENFERMEIRO` a `test_rn102_cargo_curado_com_nome_e_area_da_tabela`.
  - Implementação: protocolo de curadoria; degraus Júnior, Pleno e Sênior só se as fontes reais
    usarem esses nomes (RN-102).
  - Bloqueio: Q-10-3, Q-10-5, Q-10-6.
  - Pronto quando: como na 10.3, para ENF_ENFERMEIRO.

- [ ] **10.7 Matriz ENF_COORDENADOR** · RN-102, RN-105, RN-403, RN-404, RN-408, RN-605 · Tamanho G (mesmo motivo da 10.3) · Depende de: 10.1
  - Teste primeiro: acrescentar `ENF_COORDENADOR` a `test_rn102_cargo_curado_com_nome_e_area_da_tabela`.
  - Implementação: protocolo de curadoria; degrau único na proposta da RN-102, com nome tirado da fonte.
  - Bloqueio: Q-10-3, Q-10-5, Q-10-6.
  - Pronto quando: como na 10.3, para ENF_COORDENADOR.

- [ ] **10.8 Fonte dos nomes de degraus de enfermagem no validador** · RN-102, RN-403 · Tamanho P · Depende de: 10.5, 10.6, 10.7
  - Teste primeiro: `test_rn102_matriz_de_enfermagem_registra_fonte_dos_nomes_dos_degraus` (matriz
    da área ENFERMAGEM sem a fonte no lugar decidido na Q-10-4 é rejeitada).
  - Implementação: regra pura em `dominio/matriz.py`, chamada pelo validador da etapa 2.
  - Bloqueio: Q-10-4.
  - Pronto quando: o teste passa e as três matrizes de enfermagem validam.

- [ ] **10.9 Registro profissional da enfermagem: anonimização e gerador sintético** · RN-204, RN-901 · Tamanho M · Depende de: etapas 3 e 4
  - Teste primeiro: `test_rn204_registro_profissional_de_enfermagem_vira_documento` (amostras do
    gerador sintético no formato conferido, dentro de currículos pt e en);
    `test_rn901_gerador_cria_registro_profissional_sintetico`.
  - Implementação: conferir em fonte oficial o formato do número de registro profissional de técnicos
    e enfermeiros e citar a fonte no PR. A etapa 4 já prevê um padrão com palavra de contexto para
    registro profissional em `adaptadores/anonimizacao/reconhecedores.py`; esta tarefa confere que ele
    cobre o formato e as palavras de contexto da enfermagem (pt e en) e o completa se não cobrir. O
    gerador da etapa 3 passa a produzir o número.
  - Pronto quando: os testes passam; nenhum número de registro aparece no texto enviado ao LLM nos
    casos de enfermagem (medido na 10.16).

- [ ] **10.10 Casos de TEC_TECH_LEAD** · RN-901, RN-902, RN-903 · Tamanho G (a RN-902 exige os `MIN_CURRICULOS_POR_CARGO` casos do cargo de uma vez, metade em cada idioma) · Depende de: 10.3, etapa 3
  - Teste primeiro: tirar `TEC_TECH_LEAD` das pendências do manifesto; com isso
    `test_rn902_minimo_de_curriculos_por_cargo_curado` e `test_rn902_metade_pt_metade_en_por_cargo`
    (03.6) passam a exigir os casos do cargo e falham até eles existirem;
    `test_rn902_trecho_ouro_existe_no_curriculo_preenchido` (etapa 3) cobre os casos novos.
  - Implementação: protocolo dos casos.
  - Pronto quando: `uv run pytest -k rn902` passa; `uv run python -m avaliacao.rodar` roda os casos
    novos sem meta 0 acima de 0; autor revisou os rótulos e fez o merge.

- [ ] **10.11 Casos de TEC_DADOS** · RN-901, RN-902, RN-903 · Tamanho G (mesmo motivo da 10.10) · Depende de: 10.4, etapa 3
  - Teste primeiro: tirar `TEC_DADOS` das pendências do manifesto (como na 10.10).
  - Implementação: protocolo dos casos.
  - Pronto quando: como na 10.10, para TEC_DADOS.

- [ ] **10.12 Casos de ENF_TECNICO** · RN-901, RN-902, RN-903, RN-209, RN-608 · Tamanho G (mesmo motivo da 10.10) · Depende de: 10.5, 10.9, etapa 3
  - Teste primeiro: tirar `ENF_TECNICO` das pendências do manifesto (como na 10.10);
    `test_rn209_saude_como_area_de_trabalho_nao_e_tratada_como_dado_sensivel` (com o mecanismo da
    RN-209 adotado nas etapas 4 e 6, filtro ou só medição: o trecho de trabalho em saúde não é
    descartado nem contado como sensível; o dado de saúde da própria pessoa é).
  - Implementação: protocolo dos casos, com os itens de enfermagem.
  - Pronto quando: como na 10.10, para ENF_TECNICO, e o teste da RN-209 passa.

- [ ] **10.13 Casos de ENF_ENFERMEIRO** · RN-901, RN-902, RN-903, RN-209, RN-608 · Tamanho G (mesmo motivo da 10.10) · Depende de: 10.6, 10.9, etapa 3
  - Teste primeiro: tirar `ENF_ENFERMEIRO` das pendências do manifesto (como na 10.10).
  - Implementação: protocolo dos casos, com os itens de enfermagem.
  - Pronto quando: como na 10.10, para ENF_ENFERMEIRO.

- [ ] **10.14 Casos de ENF_COORDENADOR** · RN-901, RN-902, RN-903, RN-209, RN-608 · Tamanho G (mesmo motivo da 10.10) · Depende de: 10.7, 10.9, etapa 3
  - Teste primeiro: tirar `ENF_COORDENADOR` das pendências do manifesto (como na 10.10).
  - Implementação: protocolo dos casos, com os itens de enfermagem.
  - Pronto quando: como na 10.10, para ENF_COORDENADOR.

- [ ] **10.15 Os seis cargos de ponta a ponta** · RN-102, RN-104, RN-902 · Tamanho M · Depende de: 10.3 a 10.7, 10.10 a 10.14
  - Teste primeiro: `test_rn102_seis_cargos_curados_disponiveis_sem_mudar_codigo` (o repositório de
    matrizes e a rota de cargos da etapa 9 listam exatamente os seis IDs da RN-102);
    `test_rn902_nenhum_cargo_curado_pendente_de_casos` (o manifesto não tem mais pendência de cargo);
    `test_rn104_transicoes_entre_cargos_curados` (com as matrizes reais: mesmo
    cargo → SUBIR_NIVEL; TEC_DEV → TEC_TECH_LEAD e ENF_TECNICO → ENF_ENFERMEIRO → MUDANCA_FUNCAO;
    ENF_ENFERMEIRO → TEC_DADOS → MUDANCA_AREA); `test_rn902_casos_obrigatorios_presentes`.
  - Implementação: só testes e, se faltar, ajuste na rota de cargos (sem código por cargo).
  - Bloqueio: Q-10-8 / Q-03-1 (só a forma de contar os casos obrigatórios).
  - Pronto quando: `uv run pytest -k "rn102 or rn104 or rn902"` passa.

- [ ] **10.16 Avaliação com os seis cargos** · RN-904, RN-905, RN-908 · Tamanho M · Depende de: 10.15, 10.9
  - Teste primeiro: `test_rn904_relatorio_separa_metricas_por_cargo_e_idioma`;
    `test_rn908_relatorio_registra_versao_de_cada_matriz`.
  - Implementação: quebra por cargo e idioma em `avaliacao/rodar.py`; versões das seis matrizes no
    relatório. Ajuste do workflow `avaliacao.yml` só depois da Q-10-9.
  - Bloqueio: Q-10-9 (só a mudança no workflow).
  - Pronto quando: `uv run python -m avaliacao.rodar` grava relatório com os seis cargos e nenhuma
    métrica de meta 0 acima de 0.

## Decisões técnicas

- **Fonte por item, enquanto a Q-10-1 não for respondida:** `curadoria.fontes` e `referencias` na
  matriz, mais a tabela "item → fonte → data da consulta" na descrição do PR (CLAUDE.md: "Matrizes
  mudam em PR próprio, com a fonte de cada mudança").
- **Pesquisa só com ferramentas e cópias locais.** URLs citadas foram abertas na data registrada
  (WebSearch e WebFetch estão liberados em `.claude/settings.json`). Vaga de emprego sai do ar: o PR
  guarda URL, data e um trecho curto com o nome do degrau.
- **Busca nas cópias locais** com normalização da RN-302 mais remoção de acentos, só na busca. A
  conferência de evidência continua exatamente pela RN-302.
- **Matriz e casos em PRs separados sem deixar a `main` vermelha.** O teste de catálogo da RN-102
  usa lista explícita, acrescida cargo a cargo. O teste de composição da 03.6 percorre todas as
  matrizes curadas; por isso a matriz entra com o cargo marcado como "pendente de casos" no
  manifesto da etapa 3, a tarefa de casos tira a marca, e a 10.15 confere que não sobrou pendência.
  O teste de composição nunca é enfraquecido.
- **Rótulos-ouro derivados dos indicadores da matriz**, com trecho conferido automaticamente e
  revisão do autor.
- **Relatório com quebra por cargo e idioma**, para localizar regressões de uma matriz nova.

## Riscos

- **Inventar conteúdo de domínio** (o maior risco, sobretudo em enfermagem). Mitigação: protocolo de
  curadoria, fonte por item, marcação explícita do que é proposta sem fonte, validador e revisão do autor.
- **Código ESCO ou CBO que existe mas é o errado.** O validador só confere existência. Mitigação: o PR
  mostra o rótulo e a descrição do código na cópia local ao lado da escolha, para o autor conferir.
- **Gargalo do autor.** Dez PRs de conteúdo esperam revisão. Mitigação: protocolos padronizados e
  tabelas de fontes no mesmo formato; a etapa 11 avança em paralelo.
- **Filtro de dado sensível derrubar evidência de enfermagem** (RN-209). Mitigação: teste da 10.12 e
  recall por cargo no relatório da 10.16.
- **Número de registro profissional vazando para o LLM.** Mitigação: 10.9 antes dos casos de enfermagem.
- **Circularidade:** rótulos-ouro propostos por um LLM avaliando um sistema baseado em LLM. Mitigação:
  trechos conferidos por código, revisão do autor e transparência no README (etapa 14).
- **Custo e tempo do portão de CI** com seis vezes mais casos (Q-10-9).

## Questões abertas sobre as regras

> Respostas do autor na issue #11 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

- **Q-10-1** (respondida pela Q-02-4 no #3: opção (B)) (RN-403, CLAUDE.md "Convenções"): onde fica a fonte de *cada item* da matriz
  (competência, indicador, nível esperado, nome de degrau, tipo de prova)? O modelo de dados só tem
  `curadoria.fontes: list[url]` no nível da matriz e `fonte_oficial` nos requisitos. Opções:
  (a) só na descrição do PR, com `curadoria.fontes` listando as URLs; (b) arquivo versionado ao lado
  da matriz (por exemplo `dados/matrizes/fontes/<ID>.md`); (c) campo `fontes` opcional em cada
  competência e degrau, mudando o schema da etapa 2. Tarefas bloqueadas: nenhuma para começar; se a
  resposta for (b) ou (c), as matrizes de 10.3 a 10.7 ganham uma tarefa de ajuste.
- **Q-10-2** (respondida pela Q-02-5 no #3: opção (B)) (RN-403): quem é o `autor` do bloco `curadoria` quando a proposta é escrita pelo agente
  e revisada pelo autor do projeto? Opções: (a) o revisor humano, que preenche autor e data no próprio
  PR antes do merge (o validador rejeita o campo vazio, e o PR fica vermelho até lá); (b) o agente
  como autor, com a revisão registrada pelo merge (CODEOWNERS); (c) novo campo `revisada_por`.
  Tarefas bloqueadas: 10.3 a 10.7 (só o preenchimento do bloco `curadoria`).
- **Q-10-3** (RN-102): a tabela da RN-102 traz degraus "proposta, confirmada na curadoria", mas a
  regra também diz que os nomes de enfermagem DEVEM seguir vagas ou planos de carreira reais. Se a
  pesquisa achar outra quantidade ou outros nomes (por exemplo, degraus numerados em vez de
  Júnior/Pleno/Sênior), o que vale? Opções: (a) a matriz segue a fonte e a tabela da RN-102 é
  atualizada antes do merge; (b) a proposta da tabela prevalece e a fonte só confirma; (c) o autor
  decide caso a caso no PR. Tarefas bloqueadas: 10.5, 10.6 e 10.7, só se houver divergência.
- **Q-10-4** (RN-102, RN-403, seção 4): onde fica a fonte dos nomes dos degraus de enfermagem, em
  `referencias` com `sistema: ESCADA_PUBLICADA` ou em `curadoria.fontes`? E o que é o sistema `QBQ`
  de `referencias` (não está no glossário) e como ele é conferido, já que a RN-404 só confere ESCO e
  CBO nas cópias locais? Opções: (a) ESCADA_PUBLICADA obrigatório em matriz de enfermagem; (b) basta
  `curadoria.fontes`; (c) definir QBQ e sua conferência numa nova versão das RN. Tarefas bloqueadas: 10.8.
- **Q-10-5** (RN-403, RN-404): a RN-403 exige referências ESCO **e** CBO. Se a ESCO não tiver
  ocupação equivalente ao cargo brasileiro (escopo diferente, como pode ocorrer com técnico de
  enfermagem), o que fazer? Opções: (a) usar a ocupação ESCO mais próxima e registrar a diferença no
  PR; (b) permitir matriz curada sem referência ESCO, mudando a RN-403; (c) referência ESCO só nas
  competências (`referencia_esco`), não na matriz. Tarefas bloqueadas: 10.5, 10.6 e 10.7, só se não
  houver equivalente.
- **Q-10-6** (RN-408): o que conta como `fonte_oficial` de um requisito formal? Opções: (a) só texto
  legal ou normativo publicado por órgão público ou pelo conselho profissional da área; (b) também
  páginas informativas desses órgãos; (c) também fontes secundárias (universidades, associações).
  Tarefas bloqueadas: requisitos formais de 10.5, 10.6 e 10.7.
- **Q-10-7** (RN-514): a RN-514 mantém tipo e evidências "para competências com o mesmo `id`", o que
  supõe IDs compartilhados entre matrizes. Qual a política de IDs nas matrizes curadas? Opções:
  (a) IDs globais: a mesma competência usa o mesmo `id` em todas as matrizes, e o validador exige
  nome e descrição iguais; (b) IDs locais por matriz, e a troca entre matrizes casa só por
  `referencia_esco`; (c) catálogo único de competências em `dados/matrizes/`, referenciado pelas
  matrizes. Como os IDs ficam gravados em planos, mudar depois é caro. Tarefas bloqueadas: 10.3 a
  10.7 (só a escolha dos IDs) e 11.10.
- **Q-10-8** (respondida pela Q-03-1 no #4: opção (b)) (RN-902): os casos obrigatórios (quem se subestima, intervalo sem emprego, currículo
  desorganizado, dado sensível na conversa, currículo em inglês com interface em português, link de
  prova pública, requisito formal faltando) valem **por cargo** ou **no conjunto**? "Requisito formal
  faltando" não se aplica a cargo com lista de requisitos vazia. Opções: (a) cada caso obrigatório ao
  menos uma vez por cargo, quando aplicável; (b) ao menos uma vez no conjunto inteiro; (c) por área.
  **É a mesma pergunta da Q-03-1 (etapa 3): uma única issue, e a resposta vale para as duas.** Esta
  entrada só registra o que ela bloqueia aqui. Tarefas bloqueadas: 10.15 (só o teste
  `test_rn902_casos_obrigatorios_presentes`).
- **Q-10-9** (respondida pela Q-05-6 no #6: opção (b)) (RN-905, RN-814): com seis cargos (60 casos ou mais, mais os da etapa 11), rodar a
  avaliação completa em todo PR que mexe em matriz, prompt ou domínio multiplica custo e tempo (o
  workflow tem limite de 45 minutos). A RN-905 exige o conjunto inteiro em todo PR? Opções: (a) sim,
  sempre o conjunto inteiro; (b) no PR, os casos dos cargos afetados mais um subconjunto fixo de
  todos os cargos, e o conjunto inteiro na `main` e sob demanda; (c) conjunto inteiro, mas só com as
  métricas de meta 0. Tarefas bloqueadas: 10.16 (só o ajuste do workflow).
