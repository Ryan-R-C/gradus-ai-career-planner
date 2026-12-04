# Etapa 09 — API e frontend do fluxo completo, em pt-BR e en

> Origem: CLAUDE.md, "Ordem de implementação", item 9.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

Ao fim da etapa, uma pessoa consegue, pelo navegador, entrar por link mágico, aceitar o aviso de
privacidade, enviar o currículo, revisar o perfil, definir o objetivo, passar pela entrevista, receber
o plano, revisá-lo, exportá-lo e cuidar da conta (idioma, baixar dados, apagar), tudo em pt-BR e en e
em WCAG 2.2 AA. A API expõe os casos de uso das etapas 4 a 8 com contrato versionado, limites da demo
e nenhum texto da pessoa em log, erro ou armazenamento do navegador. A demo pública só vai ao ar
quando as questões de hospedagem e de custo tiverem resposta.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-101 | Demo pública com conta aberta | parcial (09.29, bloqueada por Q-09-1, Q-09-2 e provedores) |
| RN-104 | Tipo de transição mostrado só como texto | parcial (derivação na etapa 1) |
| RN-105 | Interface em pt-BR e en à escolha; plano no idioma da interface; trechos no idioma original, marcados com `lang` | sim (troca de idioma com plano pronto na Q-07-8) |
| RN-106 | Só web: nenhum outro canal | sim |
| RN-201, RN-202, RN-203, RN-205 | Mensagens de recusa e de falha do anonimizador na interface, por código | parcial (regras na etapa 4) |
| RN-204, RN-207 | Canário ponta a ponta: LLM falso só recebe texto anonimizado | parcial (anonimizador na etapa 4) |
| RN-206, RN-307 | Confirmação de links como prova pública e das competências | parcial (09.20, bloqueada por Q-09-4) |
| RN-208 | Arquivo lido do corpo da requisição em memória, sem arquivo temporário; nada no armazenamento do navegador | parcial (memória da sessão na 08.14) |
| RN-308, RN-309, RN-310 | Rotas e telas de autopercepção, edição do perfil e cargo atual | parcial (regras nas etapas 1 e 5) |
| RN-401 | Formulário do objetivo, sem julgar viabilidade | parcial (validação na etapa 1) |
| RN-402 | Só cargos curados nesta etapa | parcial (texto livre na etapa 11, 11.11) |
| RN-501 | Rota do objetivo dispara a avaliação contra a matriz | parcial (etapa 5) |
| RN-506 | Pontos fortes marcados no mapa e no plano | parcial (etapa 1) |
| RN-507, RN-508, RN-509, RN-510, RN-511 | Rotas e tela da entrevista: pergunta, resposta, pular, encerrar, retomada | parcial (etapas 1 e 6) |
| RN-514 | Voltar ao objetivo a partir da entrevista e do plano | parcial (etapas 1 e 6) |
| RN-601, RN-602, RN-603, RN-607, RN-608, RN-609, RN-610, RN-611, RN-612, RN-613 | Rotas e tela do plano: seções na ordem, origem dos itens, horas, recursos, "sem recurso verificado", requisitos, revisão, exportação | parcial (geração na etapa 7) |
| RN-801, RN-802, RN-805, RN-806 | Telas de entrada, aviso de privacidade, apagar conta e baixar dados | parcial (backend na etapa 8) |
| RN-803, RN-804 | Canário ponta a ponta pela API | parcial (etapa 8) |
| RN-807 | Aviso fixo exato junto ao plano | parcial (exportação na etapa 7) |
| RN-808 | Nenhum texto fixo da interface casa com a lista de termos proibidos | parcial (lista na etapa 7) |
| RN-809 | Mesmo tom nos textos fixos de subestimação, pontos fortes e lacunas | parcial (prompts nas etapas 5 a 7) |
| RN-810 | Evidência visível no mouse, no toque e no foco | sim |
| RN-811 | Mapa de lacunas com nível atual e esperado lado a lado, prioridade e tipo; cor nunca sozinha | sim |
| RN-812 | Todo texto fixo nos arquivos de tradução; guardas automáticas | sim |
| RN-813 | WCAG 2.2 AA: componentes, checagem automática e auditoria manual | sim |
| RN-814 | Limite de análises por conta e dia e pausa por custo | sim, depois de Q-09-1 |

## Depende de

- Etapa 8: aplicação FastAPI, entrada, cookie de sessão, consentimento (`exige_consentimento`),
  persistência, exclusão, "baixar meus dados", política de log.
- Etapa 7: `gerar_plano`, `revisar_plano`, `exportar_plano`, `CatalogoTextos` e as chaves
  `plano.*` nos arquivos de tradução.
- Etapas 4 a 6: `preparar_curriculo` e `MemoriaSessao`, `analisar_curriculo`, avaliação contra a
  matriz e custo por chamada, `conduzir_entrevista`.
- Etapa 2: `RepositorioMatrizes` (lista de cargos curados lida das matrizes).
- Etapa 1: máquina de estados da sessão (01.22 e 01.23, esta bloqueada por Q-01-11).
- Etapa 3: dados sintéticos para as respostas simuladas do frontend e o canário.

Etapas de outros lotes que dependem desta: 10 (a rota de cargos lista os seis cargos sem mudar código,
10.15), 11 (telas de cargo em texto livre e rótulo de rascunho, 11.11 e 11.12; toda resposta com
matriz informa a `fonte`), 12 (telas de check-in e histórico, 12.13 e 12.14) e 14 (endereço da demo,
se o autor publicar).

## Entregáveis

- `backend/src/gradus/api/`: `esquemas/`, `rotas/sessoes.py`, `rotas/matrizes.py`,
  `rotas/planos.py`, `limites.py`, `openapi.py` (gera o contrato).
- `backend/src/gradus/dominio/limites.py` (novo, RN-814) e as tabelas de uso e custo.
- `backend/tests/api/`: rotas, limites e canário ponta a ponta.
- `frontend/`: `package.json`, `package-lock.json`, `vite.config.ts`, `tsconfig.json`, `index.html`,
  configuração do linter, `src/main.tsx`, `src/App.tsx`, `src/i18n/` (`index.ts`, `pt-BR.json`,
  `en.json`), `src/api/` (`cliente.ts`, `tipos.ts`, `openapi.json`), `src/navegacao/`,
  `src/componentes/`, `src/telas/`, `src/testes/`.
- ADR: ferramentas do frontend (executor de testes, linter, checagem automática de acessibilidade,
  navegação entre telas).
- `.env.example`: variáveis de limites e de preço por chamada (sem valores inventados).

## Tarefas

Cada tarefa vira um branch `etapa-09/<id>-<slug>` e um PR. Ordem de execução de cima para baixo.
Os testes do frontend usam o mesmo formato de nome (`test_rnXXX_...`) no título do caso, para a
rastreabilidade.

### API do fluxo

- [ ] **09.1 Contrato da API: esquemas, códigos de erro e OpenAPI versionado** · RN-812, RN-804 · Tamanho M · Depende de: 08.7
  - Teste primeiro: `test_rn812_erros_da_api_sao_codigos_sem_texto`;
    `test_rn804_resposta_de_erro_nao_ecoa_texto_da_pessoa`; `test_openapi_versionado_atualizado`
    (o arquivo em `frontend/src/api/openapi.json` é igual ao gerado).
  - Implementação: `api/esquemas/` com modelos Pydantic de entrada e saída (nenhum objeto do
    domínio exposto direto; toda resposta com matriz traz `fonte`, como a etapa 11 pede); enum de
    códigos de erro (`CURRICULO_SEM_TEXTO`, `CURRICULO_GRANDE_DEMAIS`, `IDIOMA_NAO_SUPORTADO`,
    `ANONIMIZACAO_FALHOU`, `CONSENTIMENTO_PENDENTE`, `ETAPA_INVALIDA`, `LIMITE_ANALISES_DIA`,
    `PAUSA_POR_CUSTO` e os outros que as rotas precisarem); `uv run python -m gradus.api.openapi`
    grava o contrato.
  - Pronto quando: os testes passam.

- [ ] **09.2 Etapa 1 na API: envio do currículo** · RN-201, RN-202, RN-203, RN-204, RN-205, RN-208, RN-802 · Tamanho M · Depende de: 09.1, 08.9, 08.12, etapas 4 e 5
  - Teste primeiro: `test_rn208_envio_nao_cria_arquivo_temporario` (diretório temporário igual
    antes e depois; funções de arquivo temporário trocadas por uma que falha);
    `test_rn201_pdf_sem_texto_recusado_com_codigo`; `test_rn202_acima_do_limite_recusado_com_codigo`;
    `test_rn203_idioma_nao_suportado_recusado_com_codigo`;
    `test_rn205_falha_do_anonimizador_responde_erro_sem_chamar_o_llm`;
    `test_rn802_envio_sem_consentimento_recusado`; `test_rn208_corpo_acima_do_limite_tecnico_recusado_sem_ler`.
  - Implementação: `POST /api/sessoes` (sessão nova em CURRICULO; com outra sessão aberta, ver
    09.3) e `POST /api/sessoes/{id}/curriculo` com o arquivo no corpo cru (`Content-Type` de PDF,
    de DOCX ou `text/plain` para texto colado), lido em memória com teto técnico de bytes, sem
    multipart; chama `analisar_curriculo`; responde o perfil proposto (experiências, competências
    observadas com evidências, origem e idioma de cada trecho) ou o código de recusa.
  - Pronto quando: os testes passam; revisão do `guardiao-privacidade` sem achados.

- [ ] **09.3 Sessão em andamento e análise nova** (bloqueada por Q-09-3) · RN-208, RN-814, RN-803 · Tamanho P · Depende de: 09.2
  - Teste primeiro: `test_rn803_curriculo_novo_com_sessao_aberta` (comportamento da resposta).
  - Implementação: a regra da resposta em `POST /api/sessoes`. Até ela, a rota recusa abrir sessão
    nova com outra aberta (`SESSAO_EM_ANDAMENTO`) e a interface oferece retomar.
  - Pronto quando: o teste passa.

- [ ] **09.4 Etapa 1 na API: autopercepção, edição, cargo atual e confirmação** · RN-308, RN-309, RN-310, RN-207, RN-104 · Tamanho M · Depende de: 09.2
  - Teste primeiro: `test_rn308_autopercepcao_calculada_pelo_codigo`;
    `test_rn309_remover_e_baixar_nivel_sem_exemplo`;
    `test_rn309_subir_nivel_sem_exemplo_valido_e_recusado`;
    `test_rn309_mudanca_marca_editada_pela_pessoa`;
    `test_rn310_cargo_atual_curado_com_degrau_ou_texto_com_area`;
    `test_rn207_texto_livre_passa_pelo_anonimizador`;
    `test_rn309_confirmar_perfil_leva_a_objetivo`.
  - Implementação: em `api/rotas/sessoes.py`: `POST …/autopercepcao` (nível 1 a 4 e texto livre
    opcional), `PATCH …/perfil` (remover, baixar nível), `POST …/perfil/exemplos` (exemplo para
    acrescentar competência ou subir nível), `PUT …/cargo-atual`, `POST …/perfil/confirmar`.
    Links não confirmados não vão para a conta (confirmação na 09.20).
  - Pronto quando: os testes passam.

- [ ] **09.5 Etapa 2 na API: cargos, objetivo, avaliação e mapa de lacunas** · RN-401, RN-402, RN-104, RN-501, RN-506, RN-514, RN-811, RN-410 · Tamanho M · Depende de: 09.4, 08.12, etapa 2
  - Teste primeiro: `test_rn401_prazo_e_horas_fora_dos_limites_recusados`;
    `test_rn401_qualquer_degrau_alvo_aceito`; `test_rn104_tipo_de_transicao_derivado_pelo_codigo`;
    `test_rn811_mapa_tem_uma_linha_por_competencia_da_matriz_alvo`;
    `test_rn514_voltar_ao_objetivo_recalcula_lacunas_e_recomeca_perguntas`;
    `test_rn501_sem_texto_do_curriculo_usa_evidencias_da_conta`;
    `test_rn402_lista_de_cargos_vem_do_repositorio_de_matrizes`.
  - Implementação: `GET /api/matrizes` (cargos curados com degraus, no idioma da interface, lidos do
    repositório); `PUT …/objetivo` (valida pela etapa 1, deriva o tipo de transição, dispara a
    avaliação contra a matriz e devolve o mapa de lacunas e os pontos fortes), aceito também em
    LACUNAS e PLANO (RN-514). A fonte da avaliação é o texto do currículo quando a 08.14 o mantiver;
    até lá, só as evidências da conta.
  - Pronto quando: os testes passam.

- [ ] **09.6 Etapa 3 na API: entrevista** · RN-507, RN-508, RN-509, RN-510, RN-511, RN-207, RN-803 · Tamanho M · Depende de: 09.5, etapa 6
  - Teste primeiro: `test_rn508_encerrar_a_pedido_vai_para_o_plano`;
    `test_rn508_teto_de_perguntas_encerra`; `test_rn508_pular_marca_pendente`;
    `test_rn508_sem_lacunas_pula_a_entrevista`; `test_rn207_resposta_passa_pelo_anonimizador`;
    `test_rn803_retomada_depois_de_reiniciar_a_api_usa_o_estado_salvo`.
  - Implementação: `GET …/pergunta` (pergunta atual, redigida no idioma da interface),
    `POST …/respostas`, `POST …/pular`, `POST …/encerrar`; estado salvo a cada passo; resposta com o
    mapa de lacunas atualizado.
  - Pronto quando: os testes passam.

- [ ] **09.7 Etapa 4 na API: plano** · RN-601, RN-602, RN-608, RN-612, RN-613, RN-807, RN-105 · Tamanho M · Depende de: 09.6, 07.27, 07.29, 07.31, 07.32, 08.13
  - Teste primeiro: `test_rn601_geracao_em_segundo_plano_devolve_plano_completo`;
    `test_rn602_item_com_competencia_e_origem_das_evidencias`;
    `test_rn608_marcar_requisito_pela_api`; `test_rn612_descartar_pela_api_nao_muda_lacunas`;
    `test_rn612_novo_texto_pela_api_muda_so_o_texto`;
    `test_rn613_exportacao_md_e_pdf_com_aviso_fixo`; `test_rn105_plano_no_idioma_da_interface`.
  - Implementação: em `api/rotas/planos.py`: `POST …/plano` (202; geração em segundo plano no
    processo; estado GERANDO, PRONTO ou ERRO), `GET …/plano`, `GET /api/planos` (versões),
    `GET /api/planos/{versao}`, `PUT /api/planos/{versao}/requisitos/{id}`,
    `PATCH /api/planos/{versao}/itens/{id}` (FEITO ou DESCARTADO),
    `POST /api/planos/{versao}/itens/{id}/novo-texto`,
    `GET /api/planos/{versao}/exportacao?formato=md|pdf` (gerada em memória). Cada geração cria
    versão nova.
  - Pronto quando: os testes passam.

- [ ] **09.8 Limites da demo** (bloqueada por Q-09-1) · RN-814 · Tamanho M · Depende de: 09.2, 09.7
  - Teste primeiro: `test_rn814_analise_acima_do_limite_do_dia_recusada`;
    `test_rn814_teto_atingido_pausa_llm_e_busca`;
    `test_rn814_com_teto_atingido_plano_exportacao_e_exclusao_funcionam`;
    `test_rn814_contagem_da_conta_some_com_a_conta`.
  - Implementação: `dominio/limites.py` (decisões puras com contagem, limite, soma e teto);
    tabelas de uso por conta e dia e de custo por mês (esta sem conta); dependência nas rotas que
    chamam LLM ou busca; custo acumulado a partir do custo por chamada da etapa 5 e do preço por
    consulta de busca (variáveis de ambiente preenchidas pelo autor);
    `LIMITE_ANALISES_POR_CONTA_DIA` e `TETO_CUSTO_MENSAL_USD` em `config.py`.
  - Pronto quando: os testes passam.

- [ ] **09.9 Canário ponta a ponta pela API** · RN-803, RN-804, RN-208, RN-204, RN-207, RN-607 (passo 1) · Tamanho M · Depende de: 09.7
  - Teste primeiro (banco): `test_rn803_fluxo_completo_sem_curriculo_nem_conversa_no_banco`;
    `test_rn804_fluxo_completo_sem_texto_nem_email_no_log`;
    `test_rn204_llm_falso_so_recebeu_texto_anonimizado` (dados pessoais sintéticos da etapa 3);
    `test_rn607_1_busca_falsa_so_recebeu_consultas_sem_dado_da_pessoa`;
    `test_rn208_fluxo_completo_sem_arquivo_temporario`.
  - Implementação: só o teste (fluxo inteiro pela API, com LLM, busca e e-mail falsos e banco
    real), mais as correções que ele revelar.
  - Pronto quando: os testes passam e a revisão do `guardiao-privacidade` não tem achados.

### Base do frontend

- [ ] **09.10 Esqueleto do frontend** · RN-105, RN-812, RN-813, RN-106 · Tamanho M · Depende de: —
  - Teste primeiro: `test_rn105_troca_de_idioma_muda_textos_e_lang_do_html`;
    `test_rn813_link_para_pular_ao_conteudo`.
  - Implementação: ADR "Ferramentas do frontend": executor de testes, linter, checagem automática
    de acessibilidade e navegação entre telas, escolhidos na documentação oficial do Vite e do React
    e aprovados pelo autor no PR; nenhuma outra dependência sem novo ADR. Projeto Vite com React e
    TypeScript (modelo oficial); scripts `dev`, `build`, `lint`, `typecheck` (`tsc --noEmit`) e
    `test` (roda uma vez e sai); `package-lock.json` versionado; proxy de `/api` para o FastAPI no
    desenvolvimento; react-i18next com `src/i18n/pt-BR.json` e `en.json`, preservando as chaves das
    etapas 7 e 8; seletor de idioma; `<html lang>` sincronizado; casca com link para o conteúdo e
    `<main>`.
  - Pronto quando: `npm ci && npm run lint && npm run typecheck && npm test && npm run build`
    passam e o job Frontend do CI roda e passa.

- [ ] **09.11 Guardas de texto fixo** · RN-812, RN-807, RN-808 · Tamanho P · Depende de: 09.10
  - Teste primeiro: `test_rn812_pt_br_e_en_tem_as_mesmas_chaves`;
    `test_rn812_interpolacoes_iguais_nos_dois_idiomas`;
    `test_rn812_componentes_sem_texto_literal` (API do compilador TypeScript sobre `src/**/*.tsx`:
    nenhum texto JSX com letras e nenhum literal em `aria-label`, `title`, `placeholder` e `alt`);
    `test_rn807_aviso_fixo_exato_nos_dois_idiomas`.
  - Implementação: só testes; o teste da RN-808 sobre os arquivos de tradução já existe (07.10) e
    passa a cobrir as chaves novas.
  - Pronto quando: `npm test` passa.

- [ ] **09.12 Base de acessibilidade e componentes** · RN-813, RN-811 · Tamanho M · Depende de: 09.10
  - Teste primeiro: `test_rn813_componentes_sem_violacoes_na_checagem_automatica`;
    `test_rn813_contraste_das_cores_do_tema_atende_aa` (cálculo de contraste das variáveis do tema:
    4,5:1 para texto, 3:1 para componentes);
    `test_rn813_foco_vai_para_o_titulo_ao_trocar_de_tela`;
    `test_rn813_erro_de_campo_anunciado_e_ligado_ao_campo`;
    `test_rn813_dialogo_prende_e_devolve_o_foco`.
  - Implementação: `src/componentes/`: `Botao`, `Campo` (rótulo, descrição e erro ligados por
    `aria-describedby`), `MensagemStatus` (`aria-live`), `Dialogo`, `Carregando`, `Etapas` (etapa
    atual com texto, nunca só cor); alvos de toque de pelo menos 24 × 24 px (2.5.8), foco visível
    (2.4.7) e não encoberto (2.4.11), conteúdo que reflui a 320 px de largura (1.4.10).
  - Pronto quando: os testes passam.

- [ ] **09.13 Cliente da API tipado** · RN-812 · Tamanho P · Depende de: 09.1, 09.10
  - Teste primeiro: `test_rn812_todo_codigo_de_erro_da_api_tem_traducao` (lê os códigos do
    `openapi.json`; chave `erros.<codigo>` nos dois idiomas); `test_cliente_usa_so_rotas_do_openapi`.
  - Implementação: `src/api/cliente.ts` (fetch com credenciais da mesma origem, JSON, códigos de
    erro traduzidos), `src/api/tipos.ts` (escritos à mão a partir do `openapi.json`).
  - Pronto quando: `npm test` e `npm run typecheck` passam.

### Telas

- [ ] **09.14 Telas de entrada** · RN-801, RN-813 · Tamanho M · Depende de: 09.12, 09.13, 08.8
  - Teste primeiro: `test_rn801_token_lido_do_fragmento_e_removido_da_url`;
    `test_rn801_mesma_mensagem_para_qualquer_email`;
    `test_rn801_link_expirado_ou_usado_oferece_novo_pedido`;
    `test_rn813_entrada_sem_senha_nem_teste_cognitivo` (3.3.8) e sem violações automáticas.
  - Implementação: `src/telas/Entrar.tsx`, `ConfirmarEntrada.tsx` (lê `#token`, limpa o fragmento
    com `history.replaceState`, faz o `POST`), saída no menu da conta.
  - Pronto quando: os testes passam e o fluxo funciona com o backend local.

- [ ] **09.15 Aviso de privacidade** · RN-802, RN-813 · Tamanho P · Depende de: 09.14, 08.9
  - Teste primeiro: `test_rn802_sem_aceite_nao_chega_ao_envio_do_curriculo`;
    `test_rn802_aviso_mostra_provedor_e_prazos_da_configuracao`.
  - Implementação: `src/telas/AvisoPrivacidade.tsx` com as chaves da 08.9, interpolando o provedor
    e os prazos da API; botão de aceite; sem aceite, as telas de análise levam para cá.
  - Pronto quando: os testes passam.

- [ ] **09.16 Envio do currículo** · RN-201, RN-202, RN-203, RN-205, RN-208, RN-813 · Tamanho M · Depende de: 09.15, 09.2
  - Teste primeiro: `test_rn201_pdf_sem_texto_mostra_pedido_de_docx_ou_texto_colado`;
    `test_rn202_mensagem_de_tamanho`; `test_rn203_mensagem_de_idioma`;
    `test_rn205_mensagem_de_falha_sem_texto_da_pessoa`;
    `test_rn208_curriculo_nao_vai_para_armazenamento_do_navegador` (espiões em `localStorage`,
    `sessionStorage` e `indexedDB`); `test_rn813_envio_por_teclado_sem_arrastar` (2.5.7).
  - Implementação: `src/telas/Curriculo.tsx` com campo de arquivo (PDF, DOCX) e área de texto
    colado; arrastar é opcional, nunca o único meio; envio do corpo cru; mensagens por código;
    estado em andamento anunciado.
  - Pronto quando: os testes passam.

- [ ] **09.17 Evidência visível** · RN-810, RN-105, RN-813 · Tamanho M · Depende de: 09.12
  - Teste primeiro: `test_rn810_trecho_e_origem_no_mouse_no_toque_e_no_foco`;
    `test_rn810_com_prova_publica_quando_houver`;
    `test_rn105_trecho_marcado_com_o_idioma_original` (3.1.2);
    `test_rn813_conteudo_ao_passar_o_mouse_dispensavel_com_esc_e_persistente` (1.4.13).
  - Implementação: `src/componentes/Evidencia.tsx`: botão que abre o trecho, o rótulo de origem
    ("Documentada" ou "Declarada na conversa", das traduções) e "com prova pública", quando houver.
  - Pronto quando: os testes passam.

- [ ] **09.18 Perfil: competências, experiências, edição e confirmação** · RN-309, RN-301, RN-810, RN-811 · Tamanho M · Depende de: 09.17, 09.4
  - Teste primeiro: `test_rn309_remover_e_baixar_nivel_sem_exemplo`;
    `test_rn309_subir_nivel_ou_acrescentar_competencia_pede_exemplo`;
    `test_rn309_mudanca_mostra_marca_de_editada`;
    `test_rn301_nivel_mostrado_com_numero_e_nome_da_escala` (nunca só cor).
  - Implementação: `src/telas/Perfil.tsx` (experiências, competências observadas com nível, nome
    da escala da seção 2.1 vindo das traduções e evidência), ações de edição e confirmação.
  - Pronto quando: os testes passam.

- [ ] **09.19 Autopercepção e cargo atual** · RN-308, RN-809, RN-310, RN-104 · Tamanho M · Depende de: 09.18
  - Teste primeiro: `test_rn308_sem_evidencia_do_nivel_declarado_nao_fala_em_superestimacao`
    (nenhuma chave pt ou en usa "superestim" ou "overestim");
    `test_rn308_subestimacao_cita_a_evidencia_de_maior_nivel`;
    `test_rn809_mensagens_das_tres_situacoes_com_a_mesma_estrutura` (mesmas interpolações; o tom é
    revisado pelo autor no PR); `test_rn310_cargo_curado_com_degrau_ou_texto_com_area`.
  - Implementação: `src/telas/Autopercepcao.tsx` (níveis 1 a 4 com as descrições da seção 2.1 e
    texto livre opcional) e `src/telas/CargoAtual.tsx`.
  - Pronto quando: os testes passam.

- [ ] **09.20 Links de prova pública** (bloqueada por Q-08-1; Q-09-4 respondida pela Q-05-1 no #6: opção (a)) · RN-206, RN-307, RN-810 · Tamanho M · Depende de: 09.18
  - Teste primeiro: `test_rn206_so_links_confirmados_vao_para_a_conta`;
    `test_rn307_prova_publica_nao_muda_nivel`; `test_rn206_tipo_do_link_sugerido_pelo_dominio`.
  - Implementação: rota e tela de confirmação dos links (`[LINK_n]` com tipo sugerido), com a
    ligação às competências que a resposta definir.
  - Pronto quando: os testes passam.

- [ ] **09.21 Objetivo** · RN-401, RN-402, RN-104, RN-514, RN-813 · Tamanho M · Depende de: 09.12, 09.5
  - Teste primeiro: `test_rn401_limites_de_prazo_e_horas_com_erro_anunciado`;
    `test_rn401_nenhuma_mensagem_sobre_viabilidade_do_prazo`;
    `test_rn514_voltar_ao_objetivo_disponivel_na_entrevista_e_no_plano` (com aviso de que as lacunas
    serão recalculadas).
  - Implementação: `src/telas/Objetivo.tsx` (cargo curado e degrau, prazo, horas, tipo de empresa
    opcional; limites vindos da API; só cargos curados até a 11.11).
  - Pronto quando: os testes passam.

- [ ] **09.22 Mapa de lacunas** · RN-811, RN-506, RN-813 · Tamanho M · Depende de: 09.12, 09.17, 09.5
  - Teste primeiro: `test_rn811_uma_linha_por_competencia_com_atual_e_esperado_lado_a_lado`;
    `test_rn811_cor_nunca_sozinha_rotulo_e_numero_em_toda_celula`;
    `test_rn506_ponto_forte_marcado_com_texto`; `test_rn813_tabela_com_cabecalhos_associados`.
  - Implementação: `src/componentes/MapaLacunas.tsx` com `<table>` (competência, nível atual,
    nível esperado, prioridade, tipo), evidência pela 09.17.
  - Pronto quando: os testes passam.

- [ ] **09.23 Entrevista** · RN-507, RN-508, RN-511, RN-813, RN-208 · Tamanho M · Depende de: 09.22, 09.6
  - Teste primeiro: `test_rn508_pular_e_encerrar_sempre_disponiveis`;
    `test_rn508_ao_recarregar_mostra_a_pergunta_atual`;
    `test_rn813_resposta_em_processamento_anunciada` (4.1.3);
    `test_rn208_mensagens_nao_vao_para_armazenamento_do_navegador`.
  - Implementação: `src/telas/Entrevista.tsx` (pergunta, resposta, pular, encerrar, progresso em
    texto, mapa ao lado ou abaixo).
  - Pronto quando: os testes passam.

- [ ] **09.24 Plano: seções e itens** · RN-601, RN-602, RN-603, RN-607 (passos 4 e 7), RN-609, RN-610, RN-611, RN-807, RN-407, RN-408, RN-608, RN-105 · Tamanho M · Depende de: 09.17, 09.22, 09.7
  - Teste primeiro: `test_rn601_secoes_na_ordem_do_template`;
    `test_rn602_todo_item_mostra_a_origem`;
    `test_rn610_dedique_x_h_por_semana_nas_semanas_a_a_b` (número no formato do idioma);
    `test_rn607_4_recurso_com_titulo_dominio_e_data_da_consulta`;
    `test_rn607_7_topico_sem_recurso_mostra_sem_recurso_verificado`;
    `test_rn609_a_confirmar_e_visao_geral_sem_horas`;
    `test_rn807_aviso_fixo_exato_junto_ao_plano`;
    `test_rn408_rascunho_mostra_aviso_no_lugar_dos_requisitos`.
  - Implementação: `src/telas/Plano.tsx` e componentes de seção e de item; links externos com
    `rel="noopener noreferrer"`; idioma pelo `Plano.idioma` até a Q-07-8.
  - Pronto quando: os testes passam.

- [ ] **09.25 Plano: ações** · RN-608, RN-612, RN-613, RN-813 · Tamanho M · Depende de: 09.24
  - Teste primeiro: `test_rn608_marcar_tenho_nao_tenho_ou_em_andamento`;
    `test_rn612_descartar_pede_confirmacao_e_pedir_novo_texto`;
    `test_rn613_botoes_baixam_md_e_pdf`;
    `test_rn813_geracao_em_andamento_anunciada`.
  - Implementação: geração com estado (consulta periódica e `aria-live`), requisitos, FEITO,
    DESCARTADO e novo texto, exportação, lista de versões.
  - Pronto quando: os testes passam.

- [ ] **09.26 Conta** · RN-805, RN-806, RN-105, RN-814 · Tamanho M · Depende de: 09.14, 08.15, 08.16
  - Teste primeiro: `test_rn806_baixar_meus_dados_baixa_json`;
    `test_rn805_apagar_conta_explica_e_pede_confirmacao_e_sai`;
    `test_rn105_idioma_salvo_na_conta`;
    `test_rn814_mensagens_de_pausa_por_custo_e_de_limite_diario` (chaves e exibição pelo código de
    erro; os códigos só saem da API depois da 09.8).
  - Implementação: `src/telas/Conta.tsx` (idioma, baixar meus dados, apagar conta com diálogo que
    diz que é imediato e não tem volta); antes do login, só a preferência de idioma fica no
    navegador.
  - Pronto quando: os testes passam.

### Fechamento

- [ ] **09.27 Fluxo completo nos testes do frontend, em pt-BR e en** · RN-105, RN-812, RN-813 · Tamanho M · Depende de: 09.14 a 09.26 (as não bloqueadas)
  - Teste primeiro: `test_rn105_fluxo_completo_em_pt_br`; `test_rn105_fluxo_completo_em_en`;
    `test_rn812_nenhuma_chave_de_traducao_faltando_no_fluxo`;
    `test_rn813_todas_as_telas_sem_violacoes_automaticas`.
  - Implementação: respostas da API simuladas com dados sintéticos (nenhum currículo real), da
    entrada à exportação.
  - Pronto quando: `npm test` passa no CI.

- [ ] **09.28 Auditoria WCAG 2.2 AA** · RN-813 · Tamanho M · Depende de: 09.27
  - Teste primeiro: um teste de regressão por achado corrigido, `test_rn813_<criterio>_<tela>`.
  - Implementação: roteiro manual por tela (só teclado, leitor de tela, zoom de 200% e largura de
    320 px, contraste, alvos, foco, conteúdo no mouse, mensagens de status, idioma das partes,
    autenticação acessível); achados corrigidos ou abertos como issue; resultado registrado na
    descrição do PR.
  - Pronto quando: nenhum achado de nível A ou AA aberto sem issue; o autor aprovou o PR.

- [ ] **09.29 Implantação da demo pública** (bloqueada por Q-09-1, Q-09-2 e Q-08-6; Q-07-11 respondida no #8: o agente compara provedores e propõe num ADR no início da 07.22) · RN-101, RN-805, RN-814, RN-802, RN-804 · Tamanho M · Depende de: 09.8, 09.27, 08.6, 08.17, 07.17, 07.24
  - Teste primeiro: `test_rn101_configuracao_de_producao_exige_provedores_teto_e_segredos` (a
    aplicação não sobe em produção sem as variáveis obrigatórias).
  - Implementação: na hospedagem escolhida: HTTPS, frontend e API na mesma origem, variáveis de
    ambiente (nenhum segredo no git), migrações na implantação, agendamento diário de
    `gradus.api.inatividade`, dependências de sistema do WeasyPrint, política de log e de backup
    conforme a Q-08-2. Checklist no PR: teto de custo definido, provedores configurados, aviso com
    o nome real do provedor, nenhuma tarefa das etapas 7 a 9 bloqueada que afete o fluxo (07.17,
    07.24, 08.14) ainda aberta.
  - Pronto quando: o endereço da demo serve o fluxo completo, o agendamento rodou uma vez (log só
    com contagens) e o autor aprovou o checklist.

## Decisões técnicas

- **API REST com JSON sob `/api`, na mesma origem do frontend** (proxy do Vite no desenvolvimento;
  mesmo domínio em produção), para o cookie `SameSite=Lax` e a conferência de `Origin` da etapa 8.
- **Erros por código**, traduzidos no frontend; a API nunca devolve o texto recebido (nem no 422
  padrão do FastAPI, trocado na 08.7).
- **Currículo no corpo cru da requisição**, não em multipart: o `UploadFile` do Starlette usa
  arquivo temporário que pode ir para o disco acima de um tamanho (conferir no código e na
  documentação do Starlette), o que fere a RN-208. Teto técnico de bytes antes de ler.
- **Geração do plano em segundo plano** no próprio processo (202 e consulta periódica), porque o
  tempo cresce com o número de itens, chamadas de LLM e verificações de link. Reinício perde a
  geração em andamento; a pessoa pede de novo.
- **Toda geração de plano cria versão nova**; nada é sobrescrito (RN-706, RN-410).
- **Sessão do fluxo com id no caminho** (`/api/sessoes/{id}/…`), o que serve às opções da Q-09-3 e
  da Q-01-11.
- **Ferramentas do frontend por ADR** (09.10): a stack fixa React, Vite, TypeScript e react-i18next;
  executor de testes, linter, checagem automática de acessibilidade e navegação saem da documentação
  oficial do Vite e do React e passam pela aprovação do autor. Estado da aplicação com o próprio
  React; nenhuma biblioteca a mais sem ADR.
- **Tipos do cliente escritos à mão** a partir do `openapi.json` versionado, com teste de contrato
  dos dois lados (09.1 e 09.13), sem gerador de código novo.
- **Nada da pessoa no navegador além da memória da página:** currículo, mensagens e plano nunca vão
  para `localStorage`, `sessionStorage` ou `indexedDB`; só a preferência de idioma antes do login.
- **Idioma de cada trecho** informado pela API: CURRICULO pelo `idioma_curriculo`; CONVERSA pelo
  `DetectorIdioma` sobre o próprio trecho, na leitura, sem gravar. O frontend marca `lang` (3.1.2).
- **Só cargos curados** na tela de objetivo até a etapa 11, que traz o texto livre (RN-402) e o
  rascunho.

## Riscos

- **Frontend grande.** Mitigação: uma tela por tarefa, componentes de base primeiro (09.10 a 09.13).
- **Demora das chamadas de LLM.** Mitigação: estados anunciados (`aria-live`), geração do plano em
  segundo plano.
- **Regressão de acessibilidade.** Mitigação: checagem automática em todo teste de tela (09.12,
  09.27) e auditoria manual (09.28).
- **Contrato da API divergente do cliente.** Mitigação: OpenAPI versionado e testes dos dois lados.
- **Texto da pessoa vazando por erro, log, arquivo temporário ou navegador.** Mitigação: 09.2,
  09.9, 09.16, 09.23 e revisão do `guardiao-privacidade`.
- **Fluxo incompleto por questões abertas** (Q-07-1 sem itens de estudo, Q-07-2 sem links, Q-08-1
  sem o texto do currículo depois do envio, Q-09-4 sem provas públicas). Mitigação: cada parte segue
  com o caminho seguro e a 09.29 não publica a demo enquanto elas estiverem abertas.
- **Custo sem teto na demo pública.** Mitigação: 09.29 depende da 09.8 e da Q-09-1.

## Questões abertas sobre as regras

> Respostas do autor na issue #10 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

Questões de outras etapas usadas aqui: **Q-01-11** (transições da sessão, inclusive se uma análise
nova é sempre sessão nova), **Q-07-8** (idioma do plano quando a pessoa troca o idioma da interface),
**Q-08-1** (texto do currículo e mapa de links entre requisições), **Q-07-11** e **Q-08-6**
(provedores de busca e de e-mail).

- **Q-09-1** (RN-814, seção 13): os limites da demo têm quatro pontas soltas. (i)
  `TETO_CUSTO_MENSAL_USD` está "a definir": qual valor, e o que a aplicação faz se a variável não
  estiver definida (não sobe em produção, não tem teto ou teto zero)? (ii) "Mensal" e "por dia" são
  mês e dia de calendário, e em qual fuso (UTC ou America/Sao_Paulo), ou janelas móveis de 30 dias e
  24 horas? (iii) O que conta como análise: todo envio de currículo novo, ou só o que passa pela
  leitura e pela anonimização e chega ao LLM (um PDF escaneado recusado pela RN-201 conta)? (iv) O
  custo é medido com preços por token do LLM e por consulta de busca que o autor informa em variáveis
  de ambiente (o plano não pode inventar preços)? E uma geração de plano já em andamento quando o teto
  é atingido: (a) termina, e o teto pode ser ultrapassado por uma geração; (b) para, e os tópicos
  restantes ficam "sem recurso verificado"; (c) para, e o plano não é gerado? Tarefas bloqueadas:
  09.8 e 09.29.

- **Q-09-2** (RN-101, RN-805, RN-802): onde a demo pública roda? É preciso decidir a hospedagem da
  API (um processo ou vários, o que pesa na Q-08-1), o PostgreSQL gerenciado (com ou sem backups, ver
  Q-08-2), os arquivos do frontend na mesma origem da API, a execução diária da exclusão por
  inatividade (08.17), as dependências de sistema do WeasyPrint, o domínio com HTTPS e a região dos
  dados: o aviso da RN-802 fala só do LLM fora do Brasil; se o banco também ficar fora do Brasil, o
  aviso precisa dizer? O autor escolhe; o plano não sugere nomes. Tarefas bloqueadas: 09.29.

- **Q-09-3** (seção 4 `Sessao`, RN-208, RN-803, RN-814; relacionada à Q-01-11): uma conta pode ter
  mais de uma sessão aberta? O que acontece com a sessão em andamento (por exemplo, no meio da
  entrevista) quando a pessoa envia um currículo novo? Opções: (a) uma sessão aberta por conta;
  currículo novo encerra a anterior depois de confirmação, e perfis e planos anteriores continuam
  como versões; (b) várias sessões em paralelo, cada uma com seu objetivo; (c) currículo novo só é
  aceito depois de a sessão em andamento chegar ao plano ou ser abandonada pela pessoa. Tarefas
  bloqueadas: 09.3 (até a resposta, `POST /api/sessoes` recusa abrir sessão nova com outra aberta e a
  interface oferece retomar).

- **Q-09-4** (respondida pela Q-05-1 no #6: opção (a)) (RN-206, RN-307, RN-810, seção 4): a que competências a pessoa liga uma prova pública,
  e quando? A RN-206 manda confirmar os links "e de quais competências" durante a sessão (o mapa de
  links não pode ser guardado), mas na etapa 1 só existem competências observadas, de rótulo livre e
  sem `id` (`CompetenciaObservada`), e a matriz-alvo ainda não foi escolhida; depois, a avaliação
  contra a matriz tem `com_prova_publica`, que a RN-810 mostra. Opções: (a) liga às competências
  observadas, e uma competência da matriz fica "com prova pública" quando a avaliação usa evidência
  da mesma competência observada; (b) a confirmação das competências acontece depois da etapa 2,
  contra a matriz-alvo, ainda na mesma sessão; (c) na etapa 1 a pessoa só confirma quais links são
  prova, e liga as competências da matriz depois, na tela do mapa de lacunas. Tarefas bloqueadas:
  09.20.
