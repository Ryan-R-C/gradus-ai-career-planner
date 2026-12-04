# Etapa 04 — Leitura do currículo e anonimização

> Origem: CLAUDE.md, "Ordem de implementação", item 4.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

O currículo (PDF com texto, DOCX ou texto colado) é lido em memória, recusado quando foge do
formato, do tamanho ou do idioma, e anonimizado sem LLM com os marcadores da RN-204; links viram
`[LINK_n]` com o mapa só na sessão; mensagens passam pelo mesmo anonimizador. Ao fim da etapa,
`uv run python -m avaliacao.rodar` mede, nos casos da etapa 3, os dados pessoais que chegariam à
porta LLM (meta 0) e sai com código diferente de 0 se algum chegar.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-201 | Leitura de PDF com texto (pypdf), DOCX (python-docx) e texto colado, em memória; formato pelo conteúdo; PDF sem texto recusado com motivo próprio | parcial (mensagem na interface na etapa 9; limiar de PDF parcialmente escaneado na Q-04-5) |
| RN-202 | Limites de páginas e de caracteres do texto extraído, parâmetros em `config.py` | parcial (páginas de DOCX e de texto colado na Q-04-4) |
| RN-203 | Detecção com lingua; pt e en seguem; outro idioma ou confiança abaixo de `CONFIANCA_MIN_IDIOMA` recusa | sim (mensagem na interface na etapa 9) |
| RN-204 | Anonimizador com Presidio, spaCy (pt e en) e reconhecedores próprios; marcadores exatos da tabela; ficam empresas, instituições, cargos, cidades e datas; imagens descartadas | parcial (nomes de terceiros na Q-04-1; partes isoladas do nome na Q-04-2) |
| RN-205 | Falha do anonimizador vira erro sem texto; `TextoAnonimizado` só nasce no anonimizador; conferência final da saída | parcial (prova de "zero chamadas ao LLM" na etapa 5, quando a porta LLM existe) |
| RN-206 | URL vira `[LINK_n]` numerado; mapa `n → url` só no contexto da sessão, em memória; tipo pelo domínio com `dados/dominios_prova.yaml` | parcial (confirmação pela pessoa na etapa 5; o que fica na conta na etapa 8) |
| RN-207 | Mensagens pelo mesmo anonimizador, com o contexto da sessão (nome aprendido no currículo, numeração de links) | parcial (uso na entrevista na etapa 6; mensagens fora da sessão do currículo na Q-04-3) |
| RN-208 | Arquivo lido em memória; nada gravado em disco (teste de arquitetura e de execução) | parcial (descarte do texto anonimizado ao gerar o plano nas etapas 7 e 8) |
| RN-803 | Mapa de marcadores e partes do nome só em memória, nunca em objeto persistível | parcial (persistência na etapa 8) |
| RN-804 | Leitura e anonimização sem log; `repr` dos tipos com texto não mostra conteúdo | parcial (logs da aplicação na etapa 8) |
| RN-904 | Métrica "dados pessoais que chegaram ao LLM" sobre os dados plantados nos casos | parcial (sobre o texto completo das chamadas a partir da etapa 5) |
| RN-905 | `avaliacao.rodar` existe e sai com código diferente de 0 quando a métrica passa de 0 | parcial (portão completo na etapa 6) |
| RN-908 | Relatório registra a versão do conjunto de teste | parcial (prompts e modelo na etapa 5) |
| RN-901 | Testes da etapa usam só dados do gerador da etapa 3 | sim, para esta etapa |

## Depende de

- Etapa 3 (gerador de dados sintéticos, casos e lista de dados plantados: base dos testes de
  propriedade e da métrica).
- Etapa 1 (convenções de `dominio/modelos.py` e o padrão `Parametros`/`carregar_parametros()` de
  `config.py`, tarefa 01.2: o domínio recebe parâmetros como argumentos nomeados). Os enums
  `IdiomaCurriculo` e `IdiomaInterface` vêm da tarefa 03.2; o enum do tipo de prova pública da
  seção 4 não está na etapa 1 e entra em 04.10.
- Etapa 2 (biblioteca de YAML adotada, usada para ler `dados/dominios_prova.yaml`).

## Entregáveis

- `backend/src/gradus/portas/leitor_curriculo.py`, `portas/detector_idioma.py`,
  `portas/anonimizador.py` (`TextoAnonimizado`, `ContextoAnonimizacao`, `FalhaAnonimizacao`).
- `backend/src/gradus/dominio/curriculo.py` (RN-201 a RN-203: motivos de recusa e decisões puras).
- `backend/src/gradus/dominio/provas.py` (classificação do link pelo domínio, RN-206).
- `backend/src/gradus/adaptadores/leitura/` (`leitor_texto.py`, `leitor_docx.py`,
  `leitor_pdf.py`, despacho por formato).
- `backend/src/gradus/adaptadores/idioma/` (detector com lingua).
- `backend/src/gradus/adaptadores/anonimizacao/` (Presidio, reconhecedores próprios, nome, links).
- `backend/src/gradus/casos_de_uso/analisar_curriculo.py` (`preparar_curriculo`) e
  `casos_de_uso/memoria_sessao.py` (`MemoriaSessao`, `anonimizar_mensagem`).
- `backend/src/gradus/config.py`: `MAX_PAGINAS_CURRICULO`, `MAX_CARACTERES_CURRICULO`,
  `CONFIANCA_MIN_IDIOMA`.
- `dados/dominios_prova.yaml` (schema nesta etapa; conteúdo com revisão humana em 04.11).
- `backend/avaliacao/metricas/dados_pessoais.py`, `backend/avaliacao/rodar.py`,
  `backend/avaliacao/relatorio.py`.
- `backend/tests/arquitetura/test_privacidade.py`, `backend/tests/dominio/test_curriculo.py`,
  `backend/tests/adaptadores/leitura/`, `tests/adaptadores/anonimizacao/`,
  `tests/casos_de_uso/`, `tests/avaliacao/`.
- `docs/adr/NNNN-anonimizacao-presidio-spacy.md` (próximo número livre).
- `pyproject.toml`/`uv.lock`: `pypdf`, `python-docx`, `lingua-language-detector`,
  `presidio-analyzer`, `presidio-anonymizer`, `spacy` e os modelos spaCy pt e en.

## Tarefas

Cada tarefa vira um branch `etapa-04/<slug>` e um PR. Ordem de execução de cima para baixo.
Depois de 04.1, as frentes de leitura (04.3 a 04.6) e de anonimização (04.7 a 04.12) podem andar
em paralelo.

- [ ] **04.1 Portas e tipos de leitura, idioma e anonimização** · RN-201, RN-203, RN-204, RN-205, RN-804 · Tamanho P · Depende de: etapa 1
  - Teste primeiro: `test_rn804_repr_do_texto_anonimizado_nao_mostra_conteudo`;
    `test_rn804_repr_do_contexto_nao_mostra_nome_nem_url`;
    `test_rn204_tipos_de_marcador_sao_os_da_tabela` (NOME, EMAIL, TELEFONE, ENDERECO, DOCUMENTO,
    NASCIMENTO, LINK).
  - Implementação: `LeitorCurriculo.ler(entrada: EntradaCurriculo) -> TextoExtraido` (texto e
    número de páginas, `None` quando o formato não tem página); `DetectorIdioma.detectar(texto)
    -> DeteccaoIdioma` (código do idioma e confiança); `Anonimizador.anonimizar(texto, contexto)
    -> ResultadoAnonimizacao` (`TextoAnonimizado`, novo `ContextoAnonimizacao`, contagem por tipo
    de marcador); `FalhaAnonimizacao`. Enum `MotivoRecusa` em `dominio/curriculo.py`
    (`FORMATO_NAO_ACEITO`, `PDF_SEM_TEXTO`, `PAGINAS_DEMAIS`, `CARACTERES_DEMAIS`,
    `IDIOMA_NAO_ACEITO`, `IDIOMA_INCERTO`).
  - Pronto quando: `uv run pytest`, `uv run mypy src` (estrito em portas e domínio) e
    `uv run lint-imports` passam.

- [ ] **04.2 Guardas de arquitetura de privacidade** · RN-205, RN-208, RN-804 · Tamanho P · Depende de: 04.1
  - Teste primeiro: `test_rn208_leitura_anonimizacao_e_casos_de_uso_nao_gravam_em_disco` (AST: sem
    `open` em modo de escrita, `tempfile`, `write_text`, `write_bytes`, `shutil`, `pickle.dump` em
    `adaptadores/leitura`, `adaptadores/anonimizacao`, `adaptadores/idioma` e `casos_de_uso`);
    `test_rn804_leitura_e_anonimizacao_nao_usam_logging_nem_print`;
    `test_rn205_texto_anonimizado_so_e_construido_no_anonimizador` (AST: chamadas a
    `TextoAnonimizado(` só em `adaptadores/anonimizacao`).
  - Implementação: `tests/arquitetura/test_privacidade.py`. Os testes passam vazios agora e
    protegem as tarefas seguintes; a etapa 5 estende a lista de pastas a `adaptadores/llm`.
  - Pronto quando: `uv run pytest tests/arquitetura` passa.

- [ ] **04.3 Regras de recusa no domínio e parâmetros** · RN-201, RN-202, RN-203 · Tamanho P · Depende de: 04.1
  - Teste primeiro: `test_rn202_exatamente_max_paginas_aceita`;
    `test_rn202_uma_pagina_acima_recusa`; `test_rn202_caracteres_acima_do_maximo_recusa`;
    `test_rn202_propriedade_recusa_se_e_somente_se_passa_de_um_limite` (Hypothesis);
    `test_rn203_idioma_fora_de_pt_e_en_recusa`; `test_rn203_confianca_abaixo_do_minimo_recusa`;
    `test_rn203_confianca_igual_ao_minimo_aceita`; `test_rn201_texto_sem_caractere_visivel_recusa`.
  - Implementação: em `dominio/curriculo.py`, `verificar_texto_extraivel(texto)`,
    `verificar_tamanho(paginas, caracteres, max_paginas, max_caracteres)` (páginas `None` não é
    conferida até a Q-04-4) e `decidir_idioma(deteccao, *, confianca_min) -> IdiomaCurriculo |
    MotivoRecusa`; parâmetros `MAX_PAGINAS_CURRICULO` (6), `MAX_CARACTERES_CURRICULO` (30.000) e
    `CONFIANCA_MIN_IDIOMA` (0,8) em `Parametros` (`config.py`), no padrão da tarefa 01.2, com
    sobrescrita por variável de ambiente.
  - Pronto quando: `uv run pytest tests/dominio/test_curriculo.py` e `uv run mypy src` passam.

- [ ] **04.4 Leitura de texto colado e DOCX em memória** · RN-201, RN-202, RN-204, RN-208 · Tamanho M · Depende de: 04.1, 04.3 · Bloqueio parcial: Q-04-4 (páginas de DOCX e texto)
  - Teste primeiro: `test_rn201_texto_colado_aceito`; `test_rn201_docx_lido_em_memoria` (DOCX
    montado no teste com python-docx a partir de um caso sintético: parágrafos, tabelas,
    cabeçalho e rodapé na ordem do documento); `test_rn204_docx_descarta_imagens` (imagem PNG
    mínima gerada no teste); `test_rn201_formato_nao_aceito_recusa` (bytes que não são PDF nem
    DOCX); `test_rn208_leitor_docx_nao_toca_o_disco` (monkeypatch de `open` e `tempfile` que
    falha se chamado durante a leitura).
  - Implementação: `uv add python-docx`; `adaptadores/leitura/leitor_texto.py`,
    `leitor_docx.py` e `__init__.py` com `LeitorCurriculoPadrao`, que identifica o formato pela
    assinatura do conteúdo (não pela extensão) e só recebe bytes ou texto, nunca caminho de
    arquivo.
  - Pronto quando: `uv run pytest tests/adaptadores/leitura` passa.

- [ ] **04.5 Leitura de PDF com camada de texto** · RN-201, RN-202, RN-208 · Tamanho M · Depende de: 04.4 · Bloqueio parcial: Q-04-5 (limiar de PDF parcialmente escaneado)
  - Teste primeiro: `test_rn201_pdf_com_texto_extrai_o_texto`;
    `test_rn201_pdf_sem_texto_recusa_pedindo_docx_ou_texto` (página em branco gerada com pypdf no
    teste); `test_rn202_pdf_informa_numero_de_paginas`;
    `test_rn201_pdf_protegido_ou_corrompido_recusa`; `test_rn208_leitor_pdf_nao_toca_o_disco`.
  - Implementação: `uv add pypdf`; `adaptadores/leitura/leitor_pdf.py`. PDF com texto para os
    testes montado por um helper só com a biblioteca padrão
    (`tests/adaptadores/leitura/pdf_sintetico.py`), a partir de texto dos casos sintéticos.
  - Pronto quando: `uv run pytest tests/adaptadores/leitura` passa.

- [ ] **04.6 Detector de idioma com lingua** · RN-203 · Tamanho P · Depende de: 04.3
  - Teste primeiro: `test_rn203_curriculos_pt_do_conjunto_detectados_como_pt`;
    `test_rn203_curriculos_en_do_conjunto_detectados_como_en`;
    `test_rn203_todos_os_casos_passam_no_limiar_de_confianca` (calibração de
    `CONFIANCA_MIN_IDIOMA` no conjunto, como pede a seção 13);
    `test_rn203_outro_idioma_recusado` (texto sintético em espanhol escrito no teste).
  - Implementação: `uv add lingua-language-detector`; `adaptadores/idioma/detector_lingua.py`,
    construído com um conjunto de idiomas maior que pt e en (para que "outro idioma" seja
    detectável), registrado na docstring; carregado uma vez por processo.
  - Pronto quando: os testes passam e o tempo de carga e a memória ficam anotados no PR.

- [ ] **04.7 Base do anonimizador: Presidio, spaCy pt e en, e-mail e conferência final** · RN-204, RN-205, RN-901 · Tamanho M · Depende de: 04.1
  - Teste primeiro: `test_rn204_email_vira_marcador`;
    `test_rn204_empresa_instituicao_cargo_cidade_e_datas_ficam` (pedaços dos casos sintéticos);
    `test_rn204_mesma_entrada_mesma_saida` (determinismo, base do cache da RN-501);
    `test_rn205_modelo_spacy_ausente_vira_falha_anonimizacao`;
    `test_rn205_erro_inesperado_do_presidio_vira_falha_anonimizacao`;
    `test_rn205_sobra_de_email_ou_url_na_saida_vira_falha` (conferência final).
  - Implementação: ADR "Anonimização com Presidio e spaCy" (modelos pt e en, nome e tamanho
    conferidos na documentação do spaCy, forma de instalação pelo uv com versão travada no
    `uv.lock`); `uv add presidio-analyzer presidio-anonymizer spacy` e os modelos;
    `adaptadores/anonimizacao/anonimizador_presidio.py` com o motor por idioma detectado, ordem de
    substituição e resolução de sobreposição (decisão 7) e conferência final por expressão
    regular (decisão 8).
  - Pronto quando: `uv sync --locked` instala os modelos do zero (como no CI) e
    `uv run pytest tests/adaptadores/anonimizacao` passa.

- [ ] **04.8 Telefone e documentos** · RN-204 · Tamanho M · Depende de: 04.7
  - Teste primeiro: `test_rn204_telefone_em_varios_formatos_vira_marcador`;
    `test_rn204_cpf_com_e_sem_pontuacao_vira_documento`;
    `test_rn204_rg_cnh_passaporte_e_registro_profissional_viram_documento`;
    `test_rn204_numeros_de_experiencia_ficam` (períodos, versões, tamanho de equipe);
    `test_rn204_propriedade_telefone_e_documento_gerados_nunca_sobrevivem` (Hypothesis: dados do
    gerador da etapa 3, com sementes e posições aleatórias, dentro de textos dos casos; comparação
    só pelos dígitos).
  - Implementação: reconhecedores próprios de CPF, RG e telefone (stack) e padrões com palavra de
    contexto para CNH, passaporte e número de registro profissional, em
    `adaptadores/anonimizacao/reconhecedores.py`.
  - Pronto quando: os testes passam, inclusive a propriedade com o número de exemplos padrão do
    Hypothesis.

- [ ] **04.9 Endereço, CEP, nascimento e idade** · RN-204, RN-210 · Tamanho M · Depende de: 04.7
  - Teste primeiro: `test_rn204_logradouro_numero_e_cep_viram_endereco_e_cidade_fica`;
    `test_rn204_endereco_em_ingles_vira_marcador`; `test_rn204_data_de_nascimento_vira_marcador`;
    `test_rn204_idade_vira_marcador`; `test_rn204_anos_de_experiencia_nao_sao_idade`
    (ex.: "5 anos de experiência" fica); `test_rn204_datas_de_formacao_ficam`.
  - Implementação: reconhecedor próprio de CEP e padrões de logradouro (pt e en), de data de
    nascimento e de idade por palavra de contexto, em `reconhecedores.py`.
  - Pronto quando: os testes passam.

- [ ] **04.10 Links: `[LINK_n]`, mapa da sessão e tipo pelo domínio** · RN-206, RN-204, RN-803 · Tamanho M · Depende de: 04.7
  - Teste primeiro: `test_rn206_cada_url_vira_link_numerado_na_ordem_de_aparicao`;
    `test_rn206_mesma_url_mesmo_numero`; `test_rn206_url_sem_esquema_tambem_vira_link`
    (`www.` e `dominio.tld/caminho`); `test_rn204_nome_dentro_de_link_some_com_o_link`;
    `test_rn206_mapa_fica_so_no_contexto_da_sessao` (nenhum campo de `TextoAnonimizado` nem do
    resultado do caso de uso tem a URL); `test_rn206_tipo_pelo_dominio_conforme_tabela`;
    `test_rn206_subdominio_de_dominio_listado_herda_o_tipo`;
    `test_rn206_dominio_fora_da_tabela_e_outro`; `test_rn206_dominios_prova_valida_schema`.
  - Implementação: `adaptadores/anonimizacao/links.py`; função pura
    `classificar_link(host, tabela) -> TipoProvaPublica` em `dominio/provas.py`, com o enum
    `TipoProvaPublica` (REPOSITORIO, PUBLICACAO, CURRICULO_ACADEMICO, PORTFOLIO, OUTRO, seção 4)
    criado aqui; leitura de
    `dados/dominios_prova.yaml` (schema: versão e lista de `{dominio, tipo, fonte, conferido_em}`)
    no adaptador, criado com lista vazia nesta tarefa.
  - Pronto quando: os testes passam.

- [ ] **04.11 Conteúdo inicial de `dados/dominios_prova.yaml`** · RN-206 · Tamanho P · Depende de: 04.10
  - Teste primeiro: `test_rn206_dominios_prova_valida_schema` (já existe) e
    `test_rn206_caso_link_de_prova_classificado_fora_de_outro` (o caso `LINK_PROVA_PUBLICA` da
    etapa 3 passa a usar um host da tabela).
  - Implementação: PR só de dados. Cada domínio entra com o tipo, a fonte (página do próprio
    serviço que mostra o que ele hospeda) e a data da conferência; nenhum domínio de memória.
    Atualiza o gerador da etapa 3 para usar um host de repositório da tabela nos links de prova.
  - Pronto quando: os testes passam e o autor aprova o PR (revisão humana obrigatória).

- [ ] **04.12 Nome da pessoa em qualquer lugar do texto** · RN-204, RN-803 · Tamanho M · Depende de: 04.7, 04.10 · Bloqueio parcial: Q-04-1 (nomes de terceiros), Q-04-2 (partes isoladas, homônimos, iniciais e handles)
  - Teste primeiro: `test_rn204_nome_no_cabecalho_vira_marcador`;
    `test_rn204_nome_em_maiusculas_ou_sem_acento_vira_marcador`;
    `test_rn204_nome_completo_repetido_no_corpo_vira_marcador`;
    `test_rn204_primeiro_nome_sozinho_no_corpo_vira_marcador`;
    `test_rn204_curriculo_sem_nome_nao_falha`;
    `test_rn204_partes_do_nome_ficam_so_no_contexto_da_sessao`;
    `test_rn204_propriedade_nome_gerado_nunca_sobrevive` (Hypothesis, nome completo e primeiro
    nome). Bloqueados: `test_rn204_sobrenome_homonimo_de_cidade` (Q-04-2) e
    `test_rn204_nome_de_terceiro` (Q-04-1).
  - Implementação: `adaptadores/anonimizacao/nome.py`: identifica o nome da pessoa no início do
    currículo (entidade PERSON do spaCy antes da primeira seção, confirmada pelo e-mail quando
    houver), gera variantes (maiúsculas, sem acento, possessivo em inglês) e troca as ocorrências
    em todo o texto; guarda as partes do nome só no `ContextoAnonimizacao`.
  - Pronto quando: os testes não bloqueados passam e os bloqueados estão marcados `skip` com o ID
    da questão.

- [ ] **04.13 Caso de uso `preparar_curriculo`, sem caminho para o texto original** · RN-201, RN-202, RN-203, RN-205, RN-208 · Tamanho M · Depende de: 04.3 a 04.10
  - Teste primeiro (portas falsas): `test_rn201_recusa_interrompe_antes_de_anonimizar`;
    `test_rn203_idioma_detectado_no_texto_extraido`;
    `test_rn205_falha_do_anonimizador_vira_erro_sem_texto` (o resultado só tem o código do erro);
    `test_rn205_qualquer_excecao_do_anonimizador_vira_falha` (Hypothesis sobre tipos de exceção);
    `test_rn208_resultado_nao_guarda_o_texto_original`;
    `test_rn204_curriculo_preparado_so_tem_texto_anonimizado`.
  - Implementação: `casos_de_uso/analisar_curriculo.py` com `preparar_curriculo(entrada,
    portas) -> CurriculoPreparado | Recusa | ErroAnonimizacao` (ler → texto extraível → tamanho →
    idioma → anonimizar); `casos_de_uso/memoria_sessao.py` com `MemoriaSessao` (texto anonimizado
    do currículo com seu `fonte_id`, contexto de anonimização), só em memória.
  - Pronto quando: `uv run pytest tests/casos_de_uso` e `uv run lint-imports` passam.

- [ ] **04.14 Mensagens pelo mesmo anonimizador** · RN-207, RN-205, RN-206 · Tamanho P · Depende de: 04.12, 04.13
  - Teste primeiro: `test_rn207_mensagem_com_nome_aprendido_no_curriculo_vira_marcador`;
    `test_rn207_mensagem_com_email_e_telefone_vira_marcador`;
    `test_rn207_link_na_mensagem_continua_a_numeracao_da_sessao`;
    `test_rn207_falha_na_mensagem_nao_devolve_texto`.
  - Implementação: `anonimizar_mensagem(texto, memoria) -> MensagemAnonimizada | ErroAnonimizacao`
    em `casos_de_uso/memoria_sessao.py`; cada mensagem recebe um `fonte_id` (fonte de evidência de
    origem CONVERSA, RN-302).
  - Pronto quando: os testes passam.

- [ ] **04.15 Métrica de dado pessoal que chega ao LLM** · RN-904, RN-901, RN-804 · Tamanho M · Depende de: 03.2, 04.13, 04.14 · Bloqueio parcial: Q-04-1, Q-04-2 (contagem de nomes de terceiros e de partes isoladas do nome)
  - Teste primeiro: `test_rn904_cpf_sem_pontuacao_conta_como_vazamento`;
    `test_rn904_telefone_com_outros_separadores_conta`;
    `test_rn904_nome_em_maiusculas_sem_acento_conta`; `test_rn904_url_plantada_conta`;
    `test_rn904_marcador_nao_conta`;
    `test_rn904_resultado_so_tem_ids_tipos_e_contagens` (nenhum valor plantado no resultado).
  - Implementação: `avaliacao/metricas/dados_pessoais.py` com `contar_vazamentos(textos_enviados,
    plantados) -> ResultadoDadosPessoais` (por caso e por tipo de marcador), independente de onde
    vêm os textos: nesta etapa, todo `TextoAnonimizado` entregue à porta LLM; a partir da etapa 5,
    o texto completo de cada chamada, pelo gravador.
  - Pronto quando: os testes passam.

- [ ] **04.16 `avaliacao.rodar` mínimo: métrica de privacidade e código de saída** · RN-904, RN-905, RN-908 · Tamanho M · Depende de: 04.15
  - Teste primeiro: `test_rn905_rodar_sai_com_1_quando_meta_zero_passa_de_zero` (anonimizador
    falso que deixa passar um CPF); `test_rn905_rodar_sai_com_0_quando_metas_zero_batem`;
    `test_rn905_rodar_sai_com_2_quando_o_conjunto_e_invalido`;
    `test_rn904_relatorio_registra_dados_pessoais_por_tipo`;
    `test_rn908_relatorio_registra_versao_do_conjunto`;
    `test_rn904_relatorio_sem_texto_de_curriculo_nem_de_conversa`.
  - Implementação: `avaliacao/rodar.py` (`python -m avaliacao.rodar`): carrega os casos, roda
    `preparar_curriculo` com os adaptadores reais (texto, lingua, Presidio) e
    `anonimizar_mensagem` em toda resposta do roteiro, mede a métrica e grava
    `avaliacao/relatorios/AAAA-MM-DD.md` por `avaliacao/relatorio.py` (versão do conjunto, versões
    dos componentes do anonimizador, tabela de metas zero, só IDs, tipos e números). Não precisa de
    chave de LLM nesta etapa.
  - Pronto quando: `cd backend && uv run python -m avaliacao.rodar` sai com 0 e o relatório mostra
    "dados pessoais que chegaram ao LLM: 0" nos 10 casos; o job "Avaliação (metas zero)" do
    workflow `avaliacao.yml` roda verde no PR.

## Decisões técnicas

1. **Formato pelo conteúdo.** PDF e DOCX são identificados pela assinatura dos bytes, não pela
   extensão; o leitor recebe bytes ou texto, nunca caminho de arquivo.
2. **pypdf** (a stack admite pypdf ou pdfplumber; fica uma só). PDF protegido por senha ou
   corrompido é recusado com o mesmo motivo de PDF sem texto (a mensagem já pede DOCX ou texto).
3. **DOCX:** corpo, tabelas, cabeçalhos e rodapés, na ordem do documento. Caixas de texto podem
   ficar de fora (ver riscos).
4. **Fixtures geradas no teste.** DOCX com python-docx; PDF com texto por helper só com a
   biblioteca padrão; PDF sem texto com página em branco do pypdf. Nada disso é versionado, embora
   o `.gitignore` permita.
5. **Idioma no texto extraído**, antes da anonimização (é código, sem LLM), com um conjunto de
   idiomas maior que pt e en no detector.
6. **Anonimizador:** Presidio com spaCy pt e en, motor escolhido pelo idioma detectado;
   reconhecedores próprios de CPF, RG, telefone e CEP (stack) e padrões com palavra de contexto
   para CNH, passaporte, registro profissional, logradouro, nascimento e idade. Modelos spaCy e
   instalação em ADR.
7. **Ordem e sobreposição:** URL e e-mail são trocados inteiros primeiro (nome dentro deles some
   junto); depois documentos, telefones, endereço, nascimento e nome. Na sobreposição, vence o
   trecho maior.
8. **Conferência final:** expressões regulares de e-mail, URL, CPF e telefone rodam na saída; se
   algo casar, `FalhaAnonimizacao` e nada segue (RN-205).
9. **Determinismo:** mesma entrada e mesmo contexto dão a mesma saída (o cache da RN-501 depende
   disso).
10. **`[LINK_n]`:** numeração por sessão, na ordem de aparição, continuando nas mensagens; mesma
    URL, mesmo número. Tipo: host igual ou subdomínio de um domínio da tabela; fora dela, OUTRO.
    A classificação é função pura no domínio; a leitura do YAML fica no adaptador de anonimização,
    sem porta nova.
11. **Memória da sessão** (`MemoriaSessao`, `ContextoAnonimizacao`) só em memória, com `repr` que
    esconde o conteúdo. Como ela atravessa requisições sem ser "guardada" (RN-803) é decisão da
    etapa 8.
12. **Métrica:** cada dado plantado é procurado com normalização (minúsculas, sem acento);
    números são comparados pelos dígitos, com quaisquer separadores entre eles.
13. **Relatório e saída de `rodar`:** `avaliacao/relatorios/AAAA-MM-DD.md` (a rodada do mesmo dia
    sobrescreve); código 0 (metas zero batem), 1 (alguma meta zero acima de 0), 2 (erro de
    execução, conjunto inválido ou avaliação incompleta).

## Riscos

- **Nome não reconhecido** pelo spaCy vaza para o LLM. Mitigação: o nome é aprendido no cabeçalho
  e procurado no texto todo; propriedade com nomes gerados; métrica com portão no CI.
- **Falso positivo** (empresa, cidade ou cargo vira marcador) tira contexto das competências.
  Mitigação: teste "ficam" com textos dos casos; as questões Q-04-1 e Q-04-2 decidem o limite.
- **Modelos spaCy no CI** não vêm do PyPI. Mitigação: instalação travada no `uv.lock` e descrita no
  ADR; 04.7 só fecha se `uv sync --locked` funcionar do zero.
- **Tempo de carga e memória** do Presidio, do spaCy e do lingua. Mitigação: carregar uma vez por
  processo; números anotados nos PRs.
- **Helper de PDF sem acentos** pode não cobrir todo caractere. Mitigação: acentos testados em
  DOCX e texto; o PDF testa extração e páginas.
- **Caixas de texto do DOCX** podem se perder (conteúdo, não privacidade). Mitigação: registrado
  como limitação; caso de teste futuro se aparecer.
- **O workflow de avaliação passa a rodar a partir de 04.16** (o `avaliacao.yml` roda quando
  `avaliacao/rodar.py` existe), antes da etapa 6, inclusive em PRs que só mexem em `dominio/`.
  Mitigação: nesta etapa `rodar` não precisa de chave de LLM e só mede dado pessoal; o comportamento
  sem chave a partir da etapa 5 depende da Q-05-6.

## Questões abertas sobre as regras

> Respostas do autor na issue #5 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

- **Q-04-1** (respondida no #5: opção (b)) (RN-204, RN-904): só o nome da pessoa ou todo nome de pessoa? A tabela diz "Nome da
  pessoa", mas currículos trazem nomes de terceiros (referências com contato, gestores,
  orientador) e instituições com nome de pessoa (ex.: "Escola Estadual Fulano de Tal"), que pela
  RN-204 ficam. Opções: (a) trocar só o nome da pessoa dona do currículo; terceiros e instituições
  ficam, e o LLM recebe nomes de terceiros; (b) trocar todo nome de pessoa reconhecido, inclusive
  dentro de nome de instituição (perde contexto e contraria "ficam instituições de ensino");
  (c) trocar nome de pessoa fora de nome de organização ou instituição (depende do reconhecimento
  de organização, que é frágil). E: nome de terceiro conta na métrica "dados pessoais que chegaram
  ao LLM"? Tarefas bloqueadas: 04.12 (só terceiros) e 04.15 (só a contagem de terceiros).
- **Q-04-2** (respondida no #5: opção (c)) (RN-204): até onde vai "em qualquer lugar do texto"? Casos concretos: sobrenome que é
  também cidade ou empresa (sobrenome "Santos" e a cidade de Santos, que pela RN-204 fica);
  primeiro nome que é cidade ("Vitória"); partes que são palavras comuns ("Rosa", "Paz");
  iniciais ("F. de Tal"); handle sem link ("@fulanodetal"); nome colado. Opções: (a) trocar toda
  ocorrência de cada parte do nome, aceitando perder a cidade ou a empresa homônima; (b) trocar o
  nome completo, o primeiro nome e sequências de partes; parte isolada só quando o reconhecimento
  de entidades marcar pessoa; (c) a opção (b) mais handles e formas coladas derivadas do nome. E a
  métrica conta parte isolada do nome como vazamento? Tarefas bloqueadas: 04.12 (partes isoladas,
  homônimos, iniciais e handles) e 04.15 (contagem de partes isoladas).
- **Q-04-3** (respondida no #5: opções (a) e (c)) (RN-207, RN-803): como reconhecer o nome da pessoa em mensagens quando o currículo
  não está mais na sessão (entrevista retomada depois, check-in)? O anonimizador aprende o nome no
  currículo, e o mapa de marcadores não pode ser guardado. Opções: (a) fora da sessão do
  currículo, só o reconhecimento de entidades (primeiro nome sozinho pode escapar); (b) guardar na
  conta uma forma não reversível das partes do nome (ex.: hash com sal) para reconhecê-las, o que
  exige mudar a RN-803; (c) aviso para a pessoa não escrever o próprio nome, mais a métrica.
  Tarefas bloqueadas: nenhuma nas etapas 4 a 6 (tudo acontece numa sessão); afeta as etapas 8 e 12.
- **Q-04-4** (respondida no #5: opção (a)) (RN-202): como contar páginas de DOCX e de texto colado? DOCX não tem paginação
  confiável sem renderizar, e texto colado não tem página. Opções: (a) limite de páginas só para
  PDF; DOCX e texto só pelo limite de caracteres; (b) estimar páginas pelos caracteres; (c) usar o
  número de páginas gravado nos metadados do DOCX (pode faltar ou estar desatualizado). Tarefas
  bloqueadas: 04.4 (só a checagem de páginas de DOCX e texto).
- **Q-04-5** (respondida no #5: opção (b)) (RN-201): o que é "PDF sem texto extraível"? Opções: (a) nenhum caractere visível no
  documento; (b) menos que N caracteres por página (parâmetro novo na seção 13); (c) qualquer
  página sem texto já recusa (escaneamento parcial). Tarefas bloqueadas: 04.5 (só o limiar; PDF sem
  nenhum caractere é recusado em qualquer leitura).
- **Q-04-6** (respondida no #5: opção (b)) (RN-204, RN-209): estado civil, filhos, nacionalidade, gênero, deficiência e
  religião aparecem com frequência no cabeçalho de currículos (ex.: "brasileira, casada, 2
  filhos"), não estão na tabela da RN-204 e chegariam ao LLM. A RN-209 proíbe perguntar ou inferir
  esses dados, mas não diz se o texto deve chegar ao LLM. Opções: (a) a tabela é fechada: ficam no
  texto, e a proteção é só pelos schemas sem campo e pelo prompt; (b) novo marcador para esses
  dados (mudança na RN-204); (c) descartar o bloco de dados pessoais do cabeçalho. Esses dados
  contam na métrica? Tarefas bloqueadas: nenhuma (o plano segue a tabela atual); as opções (b) e
  (c) viram tarefa nova.
