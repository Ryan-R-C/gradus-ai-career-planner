# Etapa 08 — Persistência, login por link mágico, consentimento, exclusão e "baixar meus dados"

> Origem: CLAUDE.md, "Ordem de implementação", item 8.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

Ao fim da etapa, a conta existe de verdade: PostgreSQL com migrações Alembic, login sem senha por
link mágico (token só como hash), aceite do aviso de privacidade antes da primeira análise,
persistência só do que a RN-803 permite (perfis, evidências, objetivos, avaliações, lacunas, estado
da sessão e planos, em versões), "apagar minha conta" na hora, exclusão por inatividade com aviso,
"baixar meus dados" em JSON e logs só com IDs e métricas. A aplicação FastAPI nasce aqui, com as
rotas de entrada e de conta; as rotas do fluxo e todas as telas são da etapa 9.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-101 | Conta aberta a qualquer pessoa com as regras de privacidade valendo por inteiro (login, consentimento, exclusão, logs) | parcial (implantação na 09.29) |
| RN-206 | Só provas públicas confirmadas vão para o banco; o mapa `n → url` nunca | parcial (confirmação na 09.20; memória na 08.14) |
| RN-208 | Nada do arquivo nem do texto completo do currículo no banco; descarte da memória da sessão | parcial (travessia entre requisições na Q-08-1) |
| RN-302 | Evidência gravada é o trecho literal já conferido, sem o texto da fonte | parcial (conferência na etapa 1) |
| RN-307 | Provas públicas confirmadas ficam na conta, ligadas às competências | parcial (ligação na Q-09-4) |
| RN-309 | Marca `editada_pela_pessoa` persistida | parcial (edição nas etapas 5 e 9) |
| RN-410 | `matriz_id` e `matriz_versao` gravados com avaliações, lacunas e planos; plano antigo não muda | parcial (check-in na etapa 12) |
| RN-501 | Resultado da avaliação guardado por (`perfil_versao`, `matriz_id`, `matriz_versao`, versão do prompt) | parcial (avaliação na etapa 5) |
| RN-514 | Estado salvo recomeça `perguntas_feitas` ao mudar de objetivo | parcial (regra na etapa 1, rota na 9) |
| RN-607 | Cache da busca no PostgreSQL por `CACHE_BUSCA_DIAS` (passo 6), sem dado da pessoa | parcial (busca na etapa 7) |
| RN-706 | Versões de perfil e de plano nunca são sobrescritas | parcial (check-in na etapa 12) |
| RN-801 | Link mágico de uso único, válido por `VALIDADE_LINK_MAGICO_MIN`, sem senha, token só como hash; sessão de login por cookie | sim (telas na etapa 9) |
| RN-802 | Aceite com data em `consentimento_em`; nenhuma análise sem aceite; chaves do aviso com os quatro itens | parcial (tela na etapa 9; Q-08-4) |
| RN-803 | Esquema só com o que pode ser guardado, guarda por teste e canário de privacidade | sim |
| RN-804 | Política global de log: só IDs, etapas, estados, tipos, contagens, tempos e custos | sim (conferida de ponta a ponta na 09.9) |
| RN-805 | Exclusão imediata de tudo da conta; exclusão por inatividade com aviso prévio | parcial (agendamento em produção na 09.29; Q-08-2) |
| RN-806 | JSON com todos os dados da conta | parcial (botão na etapa 9) |
| RN-812 | Textos dos e-mails e do aviso de privacidade no catálogo de traduções | parcial (frontend na etapa 9) |

## Depende de

- Etapa 1: entidades, `Sessao` e máquina de estados, `Parametros` em `config.py`, porta `Relogio`.
- Etapa 3: gerador de dados sintéticos e casos (currículo do canário, 08.18).
- Etapa 4: `MemoriaSessao` e contexto do anonimizador (decisão 11 da etapa 4 deixa para cá a
  travessia entre requisições); anonimizador.
- Etapa 5: `analisar_curriculo`, avaliação contra a matriz (RN-501) e custo por chamada.
- Etapa 6: `conduzir_entrevista` e o estado da entrevista.
- Etapa 7: entidades do plano (07.1), `CatalogoTextos` (07.7), porta `CacheBusca` (07.25) e
  `gerar_plano` (07.27).

As etapas 5 a 7 usam repositórios em memória; esta etapa implementa as mesmas portas com
SQLAlchemy (a convenção do CLAUDE.md é a porta `RepositorioContas`, dividida em protocolos menores
no mesmo módulo se crescer). Etapas de outros lotes que dependem desta: 9 (API e telas), 11
(rascunho na conta, 11.6), 12 (conta, `EnvioEmail`, tarefas periódicas; os campos
`lembrete_email` e `intervalo_checkin_semanas` entram na 12.10).

## Entregáveis

- `backend/pyproject.toml` e `backend/uv.lock`: SQLAlchemy 2, Alembic, o driver de PostgreSQL do
  ADR, FastAPI com o servidor da instalação indicada na documentação do FastAPI (para o
  `fastapi dev` do CLAUDE.md).
- `backend/alembic.ini`; `backend/src/gradus/adaptadores/persistencia/`: `banco.py`, `tabelas.py`,
  `mapa_rn803.py`, repositórios e `migracoes/`.
- `backend/src/gradus/dominio/conta.py` (novo): validade do link e situação de inatividade.
- `backend/src/gradus/portas/`: `repositorio_contas.py` (`RepositorioContas`), `email.py`
  (`EnvioEmail`).
- `backend/src/gradus/casos_de_uso/`: `entrar.py`, `consentir.py`, `excluir_conta.py`,
  `baixar_meus_dados.py`, `excluir_contas_inativas.py`.
- `backend/src/gradus/adaptadores/email/`: `memoria.py` e o adaptador do provedor (08.6).
- `backend/src/gradus/api/`: `main.py`, `composicao.py`, `log.py`, `erros.py`, `autenticacao.py`,
  `rotas/entrada.py`, `rotas/conta.py`, `inatividade.py` (comando).
- `backend/src/gradus/config.py`: `VALIDADE_LINK_MAGICO_MIN`, `DIAS_INATIVIDADE_EXCLUSAO`,
  `DIAS_AVISO_EXCLUSAO` e configurações técnicas (duração da sessão de login, nome de exibição do
  provedor de LLM, ambiente).
- `frontend/src/i18n/pt-BR.json` e `en.json`: chaves `email.*` e `privacidade.aviso.*`.
- `.github/workflows/ci.yml`: serviço `postgres:16` no job Backend e `alembic upgrade head`.
- `.env.example`: variáveis novas, sem segredo.
- ADR: driver de PostgreSQL e modo síncrono; tarefas periódicas (a etapa 12 reaproveita).
- Testes em `backend/tests/adaptadores/persistencia/`, `backend/tests/casos_de_uso/` e
  `backend/tests/api/`.

## Tarefas

Cada tarefa vira um branch `etapa-08/<id>-<slug>` e um PR. Ordem de execução de cima para baixo.

### Banco

- [ ] **08.1 Banco, Alembic e PostgreSQL no CI** · RN-803 · Tamanho M · Depende de: —
  - Teste primeiro: `test_rn803_migracoes_sobem_descem_e_sobem` (upgrade head → downgrade base →
    upgrade head); `test_rn803_toda_tabela_corresponde_a_um_item_que_pode_ser_guardado` (toda
    tabela do `MetaData` está em `mapa_rn803.py`, ligada a um item da lista "ficam" da RN-803 ou a
    um dado técnico sem conteúdo da pessoa, como o cache de busca); 
    `test_rn803_nenhuma_coluna_com_nome_de_conteudo_proibido` (guarda por nome: `curriculo`,
    `arquivo`, `mensagem`, `conversa`, `mapa_marcadores` e parecidos).
  - Implementação: ADR "Driver de PostgreSQL e SQLAlchemy síncrono" (driver escolhido entre os que
    a documentação do SQLAlchemy 2 lista para PostgreSQL, conferido lá); `uv add` das dependências;
    `adaptadores/persistencia/banco.py` (engine e fábrica de sessões a partir de `DATABASE_URL`,
    `echo` desligado); `backend/alembic.ini` e `migracoes/` lendo o `MetaData` de `tabelas.py`;
    fixture `banco` em `tests/conftest.py` (migração uma vez, transação revertida por teste);
    marcador `banco` registrado no `pyproject.toml`; no `ci.yml`, serviço `postgres:16`,
    `DATABASE_URL`, `EXIGIR_BANCO=1` (sem banco, o teste falha em vez de pular) e
    `uv run alembic upgrade head`.
  - Pronto quando: `docker compose up -d db && uv run alembic upgrade head` funciona e
    `uv run pytest -m banco -q` passa localmente e no CI.

### Conta e entrada

- [ ] **08.2 Conta e link mágico: domínio e casos de uso** · RN-801, RN-804 · Tamanho M · Depende de: etapa 1
  - Teste primeiro (portas falsas): `test_rn801_token_guardado_so_como_hash` (o repositório falso
    nunca recebe o token em claro); `test_rn801_link_vale_por_validade_link_magico_min` (antes e
    exatamente no limite); `test_rn801_link_de_uso_unico`;
    `test_rn801_link_expirado_ou_usado_nao_abre_sessao`;
    `test_rn801_pedido_responde_igual_com_e_sem_conta`;
    `test_rn801_primeira_entrada_cria_conta_sem_consentimento`;
    `test_rn801_sessao_de_login_tambem_guardada_so_como_hash`;
    `test_rn804_nenhum_log_com_email_ou_token` (caplog).
  - Implementação: `dominio/conta.py` com `Conta` (seção 4, sem os campos de check-in, que entram
    na 12.10) e `link_valido(link, *, agora)`; `portas/repositorio_contas.py` e `portas/email.py`;
    `casos_de_uso/entrar.py` com `pedir_link_magico(email, idioma)` (e-mail normalizado, token
    aleatório de alta entropia, SHA-256 guardado, validade de `VALIDADE_LINK_MAGICO_MIN`, e-mail
    com `URL_BASE_APP/entrar#token=…`), `entrar_com_link(token)` (consome o link, cria a conta na
    primeira vez, abre sessão de login com token próprio guardado como hash, atualiza
    `ultimo_acesso_em`) e `sair(token_sessao)`.
  - Pronto quando: `uv run pytest tests/casos_de_uso/test_entrar.py -q` passa;
    `VALIDADE_LINK_MAGICO_MIN` em `config.py` com o valor inicial da seção 13.

- [ ] **08.3 Persistência de contas, links e sessões de login** · RN-801, RN-803 · Tamanho M · Depende de: 08.1, 08.2
  - Teste primeiro (banco): `test_rn801_uso_unico_atomico_com_duas_confirmacoes_simultaneas` (duas
    conexões consomem o mesmo link; só uma consegue);
    `test_rn801_banco_nunca_tem_token_em_claro` (varre todas as colunas de texto);
    `test_rn801_links_expirados_sao_apagados`; `test_rn803_email_unico_por_conta`.
  - Implementação: tabelas `conta` (id, email, idioma_interface, consentimento_em, criada_em,
    ultimo_acesso_em, aviso_exclusao_enviado_em), `link_magico` (hash, email, idioma, criado_em,
    expira_em, usado_em) e `sessao_login` (hash, conta_id com `ON DELETE CASCADE`, criada_em,
    expira_em); consumo com `UPDATE … WHERE usado_em IS NULL AND expira_em > agora RETURNING`;
    repositório SQLAlchemy da parte de contas de `RepositorioContas`; migração.
  - Pronto quando: `uv run pytest -m banco -q` passa.

- [ ] **08.4 E-mail de entrada: porta, adaptador em memória e texto** · RN-801, RN-812, RN-804 · Tamanho P · Depende de: 08.2, 07.7
  - Teste primeiro: `test_rn801_email_de_entrada_so_tem_o_link_e_texto_fixo` (a função que monta o
    e-mail recebe só idioma e link); `test_rn812_textos_do_email_vem_do_catalogo_nos_dois_idiomas`;
    `test_rn804_envio_nao_registra_email_nem_link_no_log`.
  - Implementação: `adaptadores/email/memoria.py` (caixa de saída em memória, para testes e
    desenvolvimento; nada em log nem em disco); montagem do e-mail com o `CatalogoTextos`; chaves
    `email.entrada.*` em pt-BR e en. O idioma é o enviado no pedido (comum às opções da Q-08-3 para
    conta nova).
  - Pronto quando: os testes passam.

- [ ] **08.5 Idioma dos e-mails** (bloqueada por Q-08-3) · RN-801, RN-805, RN-105 · Tamanho P · Depende de: 08.4
  - Teste primeiro: `test_rn801_idioma_do_email_para_conta_existente` e
    `test_rn805_idioma_do_aviso_de_inatividade` (comportamento da resposta).
  - Implementação: `idioma_do_email(conta, idioma_do_pedido)` usada por 08.2 e 08.17.
  - Pronto quando: os testes passam.

- [ ] **08.6 Adaptador do provedor de e-mail** (bloqueada por Q-08-6) · RN-801, RN-804 · Tamanho M · Depende de: 08.4
  - Teste primeiro: `test_rn801_requisicao_ao_provedor_leva_so_destinatario_assunto_e_corpo`;
    `test_rn801_rastreamento_de_cliques_desligado` (o link do corpo enviado é exatamente o gerado);
    `test_rn804_erro_do_provedor_nao_vaza_email_no_log`.
  - Implementação: adaptador conforme a documentação oficial do provedor escolhido (conferida, não
    de memória); escolha por `EMAIL_PROVEDOR` em `api/composicao.py`; chave e remetente só do
    ambiente.
  - Pronto quando: os testes passam e um envio manual, com a chave do autor, chega.

### API

- [ ] **08.7 API: aplicação, composição, erros e logs** · RN-804, RN-101 · Tamanho M · Depende de: —
  - Teste primeiro: `test_rn804_log_so_com_campos_permitidos` (campo fora da lista some da saída);
    `test_rn804_excecao_com_texto_nao_vaza_para_o_log_nem_para_a_resposta` (rota de teste que
    levanta exceção com uma frase-canário); `test_rn804_erro_de_validacao_nao_ecoa_o_valor_recebido`;
    `test_rn804_log_de_acesso_sem_query_string`; `test_rn804_erro_de_banco_registra_so_o_tipo`.
  - Implementação: `api/main.py` (aplicação e `GET /api/saude`); `api/composicao.py` (monta os
    adaptadores conforme `config.py`); `api/log.py` (configuração global: saída estruturada só com
    os campos permitidos, como `evento`, `*_id`, `etapa`, `estado`, `tipo`, `contagem`,
    `duracao_ms`, `custo_usd`; argumentos de mensagem descartados; log de acesso sem query string;
    `conta_id` fora da lista pela leitura provisória da Q-08-2); `api/erros.py` (respostas com
    `codigo`, sem texto recebido; log só com o tipo da exceção e o id da requisição, nunca
    `str(exc)`).
  - Pronto quando: `uv run fastapi dev src/gradus/api/main.py` sobe, `/api/saude` responde 200 e os
    testes passam.

- [ ] **08.8 API de entrada: link, confirmação, sessão por cookie e saída** · RN-801, RN-804 · Tamanho M · Depende de: 08.3, 08.4, 08.7
  - Teste primeiro: `test_rn801_pedir_e_confirmar_abre_sessao`;
    `test_rn801_token_nunca_em_url_do_servidor` (o link usa `#token`; nenhuma rota recebe token em
    query string); `test_rn801_confirmar_duas_vezes_falha_na_segunda`;
    `test_rn801_cookie_httponly_secure_e_samesite`;
    `test_rn801_post_de_outra_origem_e_recusado`; `test_rn801_sair_apaga_a_sessao_de_login`;
    `test_rn804_fluxo_de_entrada_sem_email_no_log`.
  - Implementação: `api/rotas/entrada.py` com `POST /api/entrada/link` ({email, idioma}; 202
    sempre), `POST /api/entrada/confirmar` ({token}; define o cookie), `POST /api/entrada/sair`;
    `GET /api/conta` (e-mail, idioma, se já aceitou o aviso); `api/autenticacao.py` com a
    dependência `conta_atual` (401 sem sessão; atualiza `ultimo_acesso_em` no máximo uma vez por
    hora) e a conferência de `Origin` em métodos que mudam estado; rota de caixa de saída só com
    `AMBIENTE=desenvolvimento`.
  - Pronto quando: os testes passam; o fluxo funciona com o frontend de desenvolvimento da 09.14.

- [ ] **08.9 Consentimento: aceite e portão** · RN-802, RN-812 · Tamanho M · Depende de: 08.8, 07.7
  - Teste primeiro: `test_rn802_analise_sem_consentimento_e_recusada` (dependência
    `exige_consentimento` numa rota de teste; código `CONSENTIMENTO_PENDENTE`);
    `test_rn802_aceite_grava_consentimento_em_pelo_relogio`;
    `test_rn802_aviso_tem_os_quatro_itens_nos_dois_idiomas` (chaves de: o que é guardado, envio do
    texto anonimizado ao provedor `{provedor}` com processamento possível fora do Brasil, prazo de
    guarda, como apagar); `test_rn802_nome_do_provedor_vem_da_configuracao`.
  - Implementação: `casos_de_uso/consentir.py`; `POST /api/conta/consentimento`;
    `GET /api/conta/aviso-privacidade` (nome de exibição do provedor de LLM, de configuração, e
    os prazos `DIAS_INATIVIDADE_EXCLUSAO` e `DIAS_AVISO_EXCLUSAO`); dependência
    `exige_consentimento`, que a etapa 9 põe em toda rota que analisa; chaves
    `privacidade.aviso.*` em pt-BR e en, com o texto proposto no PR para o autor revisar.
  - Pronto quando: os testes passam e o autor aprovou o texto do aviso no PR.

- [ ] **08.10 Versão do aviso e novo aceite** (bloqueada por Q-08-4) · RN-802 · Tamanho P · Depende de: 08.9
  - Teste primeiro: `test_rn802_aviso_novo_pede_novo_aceite` e
    `test_rn802_aviso_cita_o_provedor_de_email` (conforme a resposta).
  - Implementação: versão do aviso aceita (se a resposta pedir) e chaves novas.
  - Pronto quando: os testes passam.

### Dados da conta

- [ ] **08.11 Persistência do perfil, evidências e provas públicas** · RN-803, RN-206, RN-307, RN-309, RN-302, RN-706 · Tamanho M · Depende de: 08.1
  - Teste primeiro (banco): `test_rn803_perfil_salvo_e_lido_por_versao`;
    `test_rn706_nova_analise_cria_nova_versao_sem_apagar_a_anterior`;
    `test_rn302_evidencia_gravada_e_o_trecho_literal_sem_o_texto_da_fonte`;
    `test_rn206_so_provas_publicas_confirmadas_chegam_ao_repositorio`;
    `test_rn309_editada_pela_pessoa_persistida`.
  - Implementação: tabelas `evidencia` (conta_id, id, origem, trecho, fonte_id, inicio, fim,
    exemplo em JSONB, criada_em) e `perfil` (conta_id, versao, idioma_curriculo, nível
    autodeclarado e evidenciado, autopercepção, e cargo atual, experiências, competências
    observadas e provas públicas em JSONB); repositório das portas que a etapa 5 usa em memória;
    migração; `mapa_rn803.py` atualizado.
  - Pronto quando: `uv run pytest -m banco -q` passa.

- [ ] **08.12 Persistência de objetivo, avaliações, lacunas e estado da sessão** · RN-803, RN-501, RN-410, RN-514 · Tamanho M · Depende de: 08.11
  - Teste primeiro (banco): `test_rn501_resultado_reaproveitado_pela_mesma_chave`;
    `test_rn501_outra_versao_de_prompt_ou_de_matriz_nao_reaproveita`;
    `test_rn803_retomada_usa_estado_salvo_sem_conversa` (depois de "reiniciar", a próxima pergunta
    é a mesma que viria sem reinício); `test_rn410_avaliacoes_e_lacunas_registram_matriz_e_versao`;
    `test_rn514_mudar_objetivo_recomeca_perguntas_feitas_no_estado_salvo`.
  - Implementação: tabelas `objetivo`, `avaliacao` (chave da RN-501), `estado_lacunas` (mapa de
    lacunas com tipos e aprofundamentos, em JSONB) e `sessao` (id, conta_id, etapa,
    perguntas_feitas, criada_em, atualizada_em); repositórios das portas das etapas 5 e 6; migração.
  - Pronto quando: `uv run pytest -m banco -q` passa.

- [ ] **08.13 Persistência dos planos e do cache de busca** · RN-803, RN-607 (passo 6), RN-410, RN-706 · Tamanho M · Depende de: 08.12, 07.25, 07.27
  - Teste primeiro (banco): `test_rn706_nova_geracao_cria_versao_sem_sobrescrever`;
    `test_rn410_plano_antigo_mantem_matriz_versao`;
    `test_rn607_6_cache_no_banco_expira_em_cache_busca_dias`;
    `test_rn607_1_cache_de_busca_nao_tem_coluna_de_conta`.
  - Implementação: tabelas `plano` (conta_id, versao, criado_em, matriz_id, matriz_versao,
    perfil_versao, idioma, conteúdo em JSONB) e `cache_busca` (chave = hash da consulta normalizada,
    idioma e área; recursos em JSONB; `consultado_em`); repositório do plano e adaptador
    PostgreSQL da porta `CacheBusca`; migração.
  - Pronto quando: `uv run pytest -m banco -q` passa.

- [ ] **08.14 Memória da sessão entre requisições** (bloqueada por Q-08-1) · RN-208, RN-206, RN-501, RN-803 · Tamanho M · Depende de: 08.12, etapa 4 (`MemoriaSessao`)
  - Teste primeiro: `test_rn208_texto_disponivel_ate_o_plano_e_descartado_depois`;
    `test_rn208_texto_nunca_em_disco` (e "nunca no banco", conforme a opção);
    `test_rn206_mapa_de_links_some_com_a_sessao`;
    `test_rn501_sem_texto_do_curriculo_usa_so_evidencias_da_conta`;
    `test_rn803_mapa_de_marcadores_nunca_persistido`.
  - Implementação: a opção da resposta para guardar a `MemoriaSessao` entre requisições, com
    descarte ao gerar o plano (07.27), ao expirar e ao apagar a conta (08.15).
  - Pronto quando: os testes passam e a revisão do `guardiao-privacidade` não tem achados.

- [ ] **08.15 Apagar minha conta** · RN-805, RN-803 · Tamanho M · Depende de: 08.11, 08.12, 08.13
  - Teste primeiro (banco): `test_rn805_exclusao_remove_toda_linha_de_toda_tabela_com_conta_id`
    (percorre o `MetaData`, valendo para tabelas futuras, como as da etapa 12);
    `test_rn805_exclusao_e_imediata_e_encerra_as_sessoes_de_login`;
    `test_rn805_email_some_do_banco`; `test_rn805_memoria_da_sessao_descartada_na_exclusao`;
    `test_rn805_cache_de_busca_sem_dado_pessoal_permanece`.
  - Implementação: `ON DELETE CASCADE` em toda tabela com `conta_id`;
    `casos_de_uso/excluir_conta.py`; `DELETE /api/conta` com corpo de confirmação explícita
    (204 e cookie apagado); descarte da `MemoriaSessao` da conta.
  - Pronto quando: os testes passam.

- [ ] **08.16 Baixar meus dados** · RN-806, RN-803 · Tamanho M · Depende de: 08.11, 08.12, 08.13
  - Teste primeiro (banco): `test_rn806_exportacao_cobre_toda_tabela_com_conta_id` (percorre o
    `MetaData`; só as tabelas de segredos de autenticação ficam numa lista de exceção, com
    justificativa); `test_rn806_so_dados_da_propria_conta`;
    `test_rn806_sem_hash_de_token_nem_de_sessao`; `test_rn806_json_gerado_em_memoria_sem_arquivo`.
  - Implementação: `casos_de_uso/baixar_meus_dados.py` (conta sem segredos, perfis, evidências,
    provas públicas, objetivos, avaliações, lacunas, sessões e planos, com `versao_formato`);
    `GET /api/conta/dados` com `Content-Disposition` de download.
  - Pronto quando: os testes passam.

- [ ] **08.17 Exclusão por inatividade e tarefas periódicas** · RN-805, RN-804 · Tamanho M · Depende de: 08.15, 08.4
  - Teste primeiro: `test_rn805_aviso_dias_aviso_exclusao_antes_da_exclusao`;
    `test_rn805_conta_excluida_depois_de_dias_inatividade_exclusao`;
    `test_rn805_acesso_depois_do_aviso_cancela_a_exclusao`;
    `test_rn805_sem_aviso_enviado_nao_exclui`;
    `test_rn805_propriedade_nunca_exclui_sem_aviso_com_antecedencia` (Hypothesis sobre datas);
    `test_rn805_rodar_duas_vezes_no_mesmo_dia_nao_reenvia_aviso`;
    `test_rn805_email_de_aviso_sem_dado_do_perfil_nem_do_plano`;
    `test_rn804_comando_registra_so_contagens`.
  - Implementação: em `dominio/conta.py`, `situacao_inatividade(ultimo_acesso_em,
    aviso_enviado_em, *, agora, dias_inatividade_exclusao, dias_aviso_exclusao)` → NADA, AVISAR ou
    EXCLUIR; `casos_de_uso/excluir_contas_inativas.py`; comando
    `uv run python -m gradus.api.inatividade`, idempotente; idioma do aviso por função injetada
    (08.5); ADR "Tarefas periódicas" (comando idempotente chamado por um agendador da hospedagem,
    a escolher na 09.29; a etapa 12 reaproveita para os lembretes).
  - Pronto quando: os testes passam e o ADR está no PR; `DIAS_INATIVIDADE_EXCLUSAO` e
    `DIAS_AVISO_EXCLUSAO` em `config.py`.

- [ ] **08.18 Canário de privacidade na persistência** · RN-803, RN-804, RN-208, RN-206 · Tamanho M · Depende de: 08.11, 08.12, 08.13, 07.27
  - Teste primeiro (banco): `test_rn803_banco_sem_curriculo_conversa_mapa_ou_link_nao_confirmado`
    (casos de uso das etapas 5 a 7 com LLM e busca falsos e repositórios reais; currículo
    sintético com frases-canário que não viram evidência, um link não confirmado e mensagens com
    canário; depois do plano, todas as colunas de todas as tabelas, convertidas em texto, sem
    canário, sem a URL não confirmada e sem marcadores com seus valores);
    `test_rn804_logs_do_fluxo_sem_texto_nem_email`.
  - Implementação: só o teste, mais as correções que ele revelar.
  - Pronto quando: os testes passam e a revisão do `guardiao-privacidade` não tem achados.

- [ ] **08.19 Limite de pedidos de link** (bloqueada por Q-08-5) · RN-801, RN-101 · Tamanho P · Depende de: 08.8
  - Teste primeiro: `test_rn801_pedidos_acima_do_limite_nao_enviam_email` (conforme a resposta,
    com a mesma resposta 202 para não revelar contas).
  - Implementação: o limite que a resposta definir (parâmetro novo entra na seção 13 antes).
  - Pronto quando: o teste passa.

## Decisões técnicas

- **SQLAlchemy síncrono** com rotas FastAPI síncronas (rodam no pool de threads); mais simples de
  testar e suficiente para a demo. O driver vem da documentação do SQLAlchemy 2; ADR na 08.1.
- **Chaves relacionais e documentos em JSONB.** Conta, evidência, versões e chaves de cache são
  colunas; o conteúdo de perfil, mapa de lacunas e plano vai em JSONB, serializado por schemas
  Pydantic no adaptador (o domínio continua sem Pydantic).
- **Versões só se acrescentam.** Perfil e plano nunca são sobrescritos (RN-706, RN-410).
- **Exclusão e exportação guiadas pelo `MetaData`:** toda tabela com `conta_id` tem
  `ON DELETE CASCADE` e entra no JSON da RN-806, e os testes percorrem o `MetaData`, então uma
  tabela nova (etapas 11 e 12) fica coberta sem mudar o teste. Só os segredos de autenticação
  (hashes de link e de sessão) ficam fora do JSON, por serem credenciais, não dados da pessoa.
- **Token do link mágico:** aleatório de alta entropia, SHA-256 no banco (hash rápido basta para
  token aleatório longo), uso único por `UPDATE` atômico. O link leva o token no fragmento
  (`/entrar#token=…`): o fragmento não vai para o servidor, para logs de acesso nem para o
  cabeçalho Referer, e leitores automáticos de link no e-mail, que não rodam o JavaScript que faz o
  `POST`, não consomem o token.
- **Sessão de login** por cookie `HttpOnly`, `Secure` (fora do desenvolvimento) e `SameSite=Lax`,
  com token próprio guardado como hash; conferência de `Origin` nos métodos que mudam estado. A
  duração é uma configuração técnica fora da seção 13, com valor inicial proposto no PR da 08.8
  para o autor aprovar. O nome `SessaoLogin` evita confusão com a `Sessao` do domínio.
- **Mesma resposta** para qualquer e-mail no pedido de link, para não revelar quem tem conta.
- **Política de log global** (`api/log.py`): vale para todos os módulos, inclusive bibliotecas;
  nenhuma mensagem com argumentos, nenhum `str(exc)`, SQL sem parâmetros.
- **Conta nasce no primeiro login**; o aceite é separado e obrigatório antes da primeira análise.
- **`ultimo_acesso_em`** muda em qualquer requisição autenticada (no máximo uma escrita por hora).
- **Inatividade:** aviso enviado uma vez; exclusão só se o aviso saiu há pelo menos
  `DIAS_AVISO_EXCLUSAO` dias e não houve acesso depois; qualquer acesso zera o processo.
- **Campos de check-in** (`lembrete_email`, `intervalo_checkin_semanas`) entram com a etapa 12
  (12.10), com a regra de opt-in deles.
- **Testes com banco** marcados `banco`; no CI, falta de banco é falha, não pulo.

## Riscos

- **Q-08-1 sem resposta** deixa o texto do currículo só na requisição de envio. Mitigação: a
  RN-501 já define o caminho sem o texto (só evidências da conta); a qualidade da avaliação cai, mas
  nada é atribuído sem evidência.
- **Vazamento por exceção, SQL ou log de acesso.** Mitigação: política global da 08.7 e canários
  (08.7, 08.18, 09.9).
- **Backups e logs da hospedagem guardando conta apagada.** Mitigação: Q-08-2 e checklist da 09.29.
- **Consumo do link por leitores automáticos de e-mail.** Mitigação: token no fragmento, `POST`
  feito pelo frontend.
- **Uso do pedido de link para mandar e-mail em massa.** Mitigação: Q-08-5 e mesma resposta para
  todos.
- **Exclusão por inatividade parada** enquanto não houver agendador. Mitigação: comando
  idempotente pronto; a 09.29 não publica a demo sem agendador.
- **Esquema crescer sem guarda.** Mitigação: `mapa_rn803.py` e o teste da 08.1 barram tabela sem
  justificativa.

## Questões abertas sobre as regras

> Respostas do autor na issue #9 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

Questão de outra etapa usada aqui: **Q-04-3** (como reconhecer o nome da pessoa em mensagens quando
o currículo já saiu da sessão; a escolha da Q-08-1 pesa nela).

- **Q-08-1** (RN-208, RN-206, RN-803, RN-501; regra de ouro 3; decisão 11 da etapa 4): como a
  `MemoriaSessao` (texto anonimizado do currículo, mapa `n → url` dos links e contexto do
  anonimizador) atravessa as requisições entre o envio do currículo e a geração do plano, se cada
  passo do fluxo é uma requisição HTTP separada? A RN-208 manda descartar o texto só depois do
  plano; a RN-803 proíbe guardar o texto "depois da sessão" e o mapa de marcadores sempre; a regra
  de ouro 3 diz que nada do currículo vai para o disco. Ao pé da letra, a RN-803 permitiria guardar
  o texto anonimizado no banco durante a sessão, mas não o mapa. Opções: (a) memória do processo da
  API, por sessão, com expiração: nada toca o disco, mas exige um único processo, e reinício ou
  implantação apagam a memória (a pessoa reenvia o currículo; sem ele, a avaliação usa só as
  evidências da conta, como a RN-501 prevê); (b) banco, só o texto anonimizado (o mapa fica em
  memória), apagado ao gerar o plano e ao expirar: sobrevive a reinício, mas contraria a leitura
  estrita da regra de ouro 3 e pode ir para backups (Q-08-2); (c) navegador: o servidor devolve o
  texto anonimizado e o mapa de links com uma assinatura (HMAC com chave do servidor), o frontend
  guarda só em memória e reenvia nas chamadas que precisam; o servidor confere a assinatura (impede
  forjar evidência) e não guarda nada; recarregar a página perde a memória; (d) banco, cifrado com
  chave que só existe em memória. Tarefas bloqueadas: 08.14; na etapa 9, o uso do texto do currículo
  depois da requisição de envio (09.5) e a confirmação de links (09.20).

- **Q-08-2** (RN-805, RN-804): o que pode sobrar depois de "apagar minha conta" e da exclusão por
  inatividade? (i) A RN-804 permite IDs nos logs; log com `conta_id` continua ligando eventos a uma
  conta apagada. (ii) Backups do banco na hospedagem guardam a conta por um tempo depois da exclusão.
  (iii) A RN-805 diz que ficam "só métricas agregadas, sem identificação", sem dizer quais. Opções
  para (i): (a) logs nunca levam `conta_id`, só IDs aleatórios de requisição e de sessão (leitura
  provisória mais estrita, usada na 08.7); (b) levam `conta_id`, com retenção curta definida pelo
  autor; (c) `conta_id` é aceitável, porque sem a conta não identifica ninguém. Para (ii): (a) sem
  backup na demo; (b) backups com retenção máxima informada no aviso da RN-802. Para (iii): uma lista
  de métricas permitidas (por exemplo, análises por dia e custo por mês, sem conta). Tarefas
  bloqueadas: nenhuma inteira (a 08.7 segue (i)(a)); a resposta muda a lista de campos do log e o
  checklist da 09.29.

- **Q-08-3** (RN-801, RN-805, RN-105): em que idioma vão o e-mail do link mágico e o aviso de
  exclusão por inatividade, e em que idioma abre a página do link? Opções: (a) o idioma da página em
  que a pessoa pediu o link (o frontend envia); (b) o `idioma_interface` da conta quando ela existe,
  e (a) para conta nova; (c) e-mail bilíngue (pt-BR e en no mesmo e-mail). O aviso de inatividade
  não tem página de origem, então só (b) ou (c) servem para ele. Tarefas bloqueadas: 08.5 (até lá,
  08.4 e 08.8 usam o idioma do pedido, que (a) e (b) dão para conta nova, e 08.17 recebe o idioma
  por função injetada).

- **Q-08-4** (RN-802): (i) o aviso de privacidade deve citar também o provedor de e-mail, que recebe
  o endereço da pessoa (a RN-802 só exige o provedor de LLM)? E o provedor de busca, que só recebe
  consultas sem dado pessoal? (ii) Se o aviso mudar (por exemplo, troca do provedor de LLM), a pessoa
  precisa aceitar de novo antes da próxima análise? O modelo só tem `consentimento_em`. Opções para
  (i): (a) só o que a RN-802 lista; (b) incluir o provedor de e-mail. Para (ii): (a) aceite único;
  (b) guardar a versão do aviso aceita e pedir novo aceite quando ela mudar. Tarefas bloqueadas:
  08.10.

- **Q-08-5** (RN-801, RN-814, RN-101): a demo é pública e o pedido de link manda e-mail para
  qualquer endereço digitado. Sem limite, o Gradus pode ser usado para mandar e-mails a terceiros e
  gastar a cota do provedor; a RN-814 limita análises, não pedidos de link. Opções: (a) sem limite;
  (b) limite por e-mail (por exemplo, N pedidos por hora), com parâmetro novo na seção 13; (c) limite
  por e-mail e por origem da requisição, contado só em memória. Tarefas bloqueadas: 08.19.

- **Q-08-6** (RN-801, RN-805, RN-702; decisão do autor, não ambiguidade de RN): qual provedor de
  e-mail e qual endereço remetente? O adaptador precisa de envio por API, domínio remetente
  configurado para entrega, e rastreamento de aberturas e de cliques desligado: o rastreamento troca
  o link por um redirecionamento do provedor, que recebe a URL inteira, inclusive o fragmento com o
  token, como parâmetro. O plano não sugere nomes. Tarefas bloqueadas: 08.6 (e, por ela, a 09.29).
