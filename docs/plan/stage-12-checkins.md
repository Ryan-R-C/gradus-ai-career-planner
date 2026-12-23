# Etapa 12 — Check-ins e lembrete por e-mail

> Origem: CLAUDE.md, "Ordem de implementação", item 12.
> Status: PENDENTE

## Objetivo

A pessoa volta quando quiser (com data sugerida pelo intervalo escolhido), registra o status dos
itens e evidência nova, responde a perguntas sobre lacunas a confirmar e recebe uma nova versão do
perfil e do plano quando algo mudou, sem que marcar FEITO suba nível. Quem optar recebe lembrete por
e-mail só com o link para entrar.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-107 | Check-ins no MVP | sim |
| RN-701 | Intervalo entre `INTERVALOS_CHECKIN_SEMANAS`, padrão `INTERVALO_CHECKIN_PADRAO`, data sugerida, check-in antecipado | sim |
| RN-702 | Lembrete com opt-in, desligável, e-mail só com o link | sim (agendador em produção depende do autor) |
| RN-703 | Registro de status e de evidência nova (exemplo ou link de prova pública) | sim |
| RN-704 | Marcar FEITO nunca sobe nível; pedido de exemplo após FEITO em PROVA ou ESTUDO | sim |
| RN-705 | Perguntas sobre lacunas PENDENTE ou NAO_CLASSIFICADA até `TETO_PERGUNTAS_CHECKIN` | sim |
| RN-706 | Nova versão do perfil e do plano; histórico consultável | sim |
| RN-707 | Sem penalidade por atraso; sem mensagens de culpa ou urgência | sim |
| RN-708 | Mudança de objetivo no check-in, pela RN-514 | sim (RN-514 nas etapas 6 e 11) |
| RN-206, RN-307 | Link de prova pública no check-in, sem subir nível | parcial (etapas 4 e 6) |
| RN-207 | Mensagens do check-in anonimizadas antes do LLM | parcial (etapa 4) |
| RN-305 | Evidência nova do check-in só sustenta nível com exemplo válido | parcial (etapa 1) |
| RN-407 | Rótulo de rascunho nas telas de check-in | parcial (etapa 11) |
| RN-410 | Check-in usa a versão nova da matriz e avisa a pessoa | parcial (etapas 2, 6 e 11) |
| RN-502 | Mesma entrada de check-in gera a mesma nova versão | parcial (etapa 1) |
| RN-514 | Reaproveitada pela RN-708 | parcial (etapas 6 e 11) |
| RN-603, RN-610, RN-612 | Horizonte, horas e itens descartados na nova versão | parcial (etapa 7) |
| RN-801 | Relação entre o link do lembrete e o link mágico (Q-12-2) | parcial (etapa 8) |
| RN-803, RN-804, RN-805, RN-806 | Check-ins guardados sem conversa, logs só com IDs, apagados com a conta e incluídos no "baixar meus dados" | parcial (etapa 8) |
| RN-808 | Textos gerados no check-in e no e-mail passam pela lista de termos | parcial (etapa 7) |
| RN-812, RN-813 | Textos do check-in em pt-BR e en; telas em WCAG 2.2 AA | parcial (etapa 9) |
| RN-814 | Check-in respeita a pausa por custo e não conta como análise | parcial (etapa 8 ou 9) |

## Depende de

- Etapa 1: máquina de estados com a etapa CHECKIN; nível aceito; classificação.
- Etapa 4: anonimizador das mensagens e mapa de links (RN-206).
- Etapa 6: perguntas e classificação da etapa 3, reaproveitadas pela RN-705; RN-514.
- Etapa 7: geração do plano, alocação (RN-610), revisão pela pessoa (RN-612), filtro da RN-808.
- Etapa 8: conta persistida (os campos `intervalo_checkin_semanas` e `lembrete_email` entram na
  12.10, não na etapa 8); porta `EmailSender` e adaptador;
  link mágico; o mecanismo de tarefa periódica da RN-805 (aviso e exclusão por inatividade), se a
  etapa 8 já o tiver definido.
- Etapa 9: frontend, i18n e checagem de acessibilidade.
- Etapa 11: RN-514 entre matrizes (11.10, para a 12.8) e componente de rótulo de rascunho (11.12, para a 12.13).

## Entregáveis

- `backend/src/gradus/domain/checkin.py` (novo): data sugerida, status, mudanças do check-in,
  decisão de nova versão.
- `backend/src/gradus/use_cases/do_checkin.py`; `backend/src/gradus/use_cases/enviar_lembretes.py` (novo).
- `backend/src/gradus/adapters/persistence/`: tabelas de check-in e histórico, migração Alembic.
- `backend/src/gradus/adapters/email/`: modelo do lembrete em pt-BR e en.
- `backend/src/gradus/api/`: rotas de check-in, histórico e preferências; comando de disparo dos lembretes.
- `backend/src/gradus/config.py`: `INTERVALOS_CHECKIN_SEMANAS`, `INTERVALO_CHECKIN_PADRAO`, `TETO_PERGUNTAS_CHECKIN`.
- `dados/termos_proibidos.yaml`: seção de termos de culpa e urgência (pt e en).
- `docs/adr/0003-tarefas-periodicas.md` (proposta, se a etapa 8 ainda não tiver um ADR equivalente).
- `frontend/src/`: telas de check-in, histórico e preferências; chaves pt-BR e en.

## Tarefas

Cada tarefa vira um branch `etapa-12/<slug>` e um PR. Ordem de execução de cima para baixo.

- [ ] **12.1 Intervalo e data sugerida** · RN-701 · Tamanho P · Depende de: etapa 8
  - Teste primeiro: `test_rn701_intervalo_fora_de_intervalos_checkin_semanas_e_recusado`;
    `test_rn701_sem_escolha_vale_intervalo_checkin_padrao`;
    `test_rn701_data_sugerida_e_base_mais_intervalo` (Hypothesis: para qualquer data-base e intervalo
    permitido, a diferença é exatamente o intervalo em semanas);
    `test_rn701_checkin_antes_da_data_sugerida_e_aceito`.
  - Implementação: `domain/checkin.py`: `validar_intervalo(intervalo, permitidos)` e
    `data_sugerida(base, intervalo_semanas)`; parâmetros em `config.py`.
  - Bloqueio: Q-12-1 (só qual data é a base, escolhida no caso de uso).
  - Pronto quando: `uv run pytest -k rn701` passa; `uv run mypy src` passa.

- [ ] **12.2 Status dos itens e nível só com evidência** · RN-703, RN-704, RN-707 · Tamanho M · Depende de: etapas 1 e 7
  - Teste primeiro: `test_rn703_status_aceitos_sao_os_quatro_da_especificacao`;
    `test_rn704_marcar_feito_nunca_sobe_nivel` (Hypothesis: qualquer sequência de mudanças de status
    em qualquer plano deixa todos os níveis iguais);
    `test_rn704_nivel_sobe_so_com_evidencia_aceita_pelas_rn302_a_rn305`;
    `test_rn707_atraso_do_checkin_nao_muda_niveis_lacunas_nem_itens` (Hypothesis sobre a data do
    check-in depois da data sugerida; horizonte e semanas ficam de fora até a Q-12-4).
  - Implementação: `domain/checkin.py`: `aplicar_status(...)` e `aplicar_evidencia_nova(...)`, que
    delega a `domain/evidence.py`.
  - Pronto quando: os testes passam.

- [ ] **12.3 Quando o check-in gera nova versão** · RN-706 · Tamanho P · Depende de: 12.2
  - Teste primeiro: `test_rn706_sem_mudanca_nao_gera_versao` (o check-in é registrado com
    `plano_gerado_id` vazio); `test_rn706_mudanca_de_status_gera_nova_versao_do_plano`;
    `test_rn706_mudanca_de_nivel_gera_nova_versao_do_perfil_e_do_plano`;
    `test_rn706_mudanca_de_matriz_gera_nova_versao`;
    `test_rn706_mudanca_so_de_status_e_a_versao_do_perfil`.
  - Implementação: `domain/checkin.py`: `mudancas_do_checkin(...)` e `versoes_a_gerar(mudancas)`.
  - Bloqueio: Q-12-3 (só `test_rn706_mudanca_so_de_status_e_a_versao_do_perfil`).
  - Pronto quando: os testes passam.

- [ ] **12.4 Caso de uso fazer_checkin: status e evidência nova** · RN-703, RN-704, RN-305, RN-206, RN-307, RN-207, RN-814 · Tamanho M · Depende de: 12.3, etapas 4 e 6
  - Teste primeiro: `test_rn703_checkin_registra_status_de_cada_item`;
    `test_rn207_mensagem_do_checkin_passa_pelo_anonimizador`;
    `test_rn305_exemplo_de_curso_no_checkin_nao_sustenta_nivel`;
    `test_rn307_link_de_prova_publica_no_checkin_nao_sobe_nivel`;
    `test_rn704_pedido_de_exemplo_so_para_item_feito_de_prova_ou_estudo`;
    `test_rn814_checkin_pausa_com_teto_de_custo_e_nao_conta_como_analise`.
  - Implementação: `use_cases/do_checkin.py` com portas falsas; sessão em CHECKIN até CONCLUIDA;
    link confirmado pela pessoa vira prova pública só como reforço.
  - Bloqueio: Q-12-6 (só a reclassificação da lacuna e o AJUSTE_CURRICULO a partir de evidência nova).
  - Pronto quando: os testes passam; revisão do `guardiao-privacidade` sem achados.

- [ ] **12.5 Perguntas sobre lacunas a confirmar** · RN-705, RN-507, RN-509, RN-510, RN-511 · Tamanho M · Depende de: 12.4, etapa 6
  - Teste primeiro: `test_rn705_checkin_pergunta_no_maximo_teto_perguntas_checkin` (Hypothesis sobre
    as respostas); `test_rn705_so_pergunta_lacunas_pendente_ou_nao_classificada`;
    `test_rn705_aprofundamento_conta_no_teto`; `test_rn705_pessoa_pode_pular_ou_encerrar`.
  - Implementação: reaproveitar `domain/interview.py` com teto e conjunto de lacunas elegíveis como
    parâmetros. `next_gap` (01.14) olha só NAO_CLASSIFICADA, como na etapa 3; no check-in, as
    PENDENTE também são elegíveis.
  - Bloqueio: Q-12-5 (ordem entre PENDENTE e NAO_CLASSIFICADA e aprofundamentos já usados).
  - Pronto quando: os testes passam.

- [ ] **12.6 Nova versão do perfil e do plano** · RN-706, RN-603, RN-610, RN-612, RN-502 · Tamanho M · Depende de: 12.3, 12.5, etapa 7
  - Teste primeiro: `test_rn706_itens_feito_e_descartado_ficam_no_historico`;
    `test_rn706_versao_anterior_continua_consultavel`;
    `test_rn610_5_nova_versao_nunca_passa_do_total_disponivel` (Hypothesis);
    `test_rn502_mesmo_checkin_gera_a_mesma_versao`; `test_rn603_horizonte_da_nova_versao`.
  - Implementação: montagem da nova versão em `domain/plan.py` e `use_cases/do_checkin.py`; o
    LLM só redige o texto de itens novos, como na etapa 7.
  - Bloqueio: Q-12-3 (o que passa de uma versão para a outra) e Q-12-4 (horizonte e semanas).
  - Pronto quando: os testes passam.

- [ ] **12.7 Matriz com versão nova no check-in** · RN-410, RN-706, RN-501 · Tamanho M · Depende de: 12.6
  - Teste primeiro: `test_rn410_mudar_matriz_curada_nao_altera_plano_existente`;
    `test_rn410_proximo_checkin_usa_versao_nova_e_avisa`;
    `test_rn501_reavaliacao_sem_curriculo_usa_so_evidencias_da_conta`.
  - Implementação: no início do check-in, comparar `matriz_versao` do plano com a versão carregada;
    aviso por chave de tradução.
  - Bloqueio: Q-12-7.
  - Pronto quando: os testes passam.

- [ ] **12.8 Objetivo no check-in** · RN-708, RN-514 · Tamanho P · Depende de: 12.4, 11.10
  - Teste primeiro: `test_rn708_mudar_objetivo_no_checkin_recalcula_lacunas_pela_rn514`.
  - Implementação: o check-in chama a mesma troca de objetivo da 11.10.
  - Bloqueio: Q-11-9 (herdada da RN-514).
  - Pronto quando: o teste passa.

- [ ] **12.9 Persistência do check-in e histórico** · RN-706, RN-803, RN-804, RN-805, RN-806 · Tamanho M · Depende de: 12.6, etapa 8
  - Teste primeiro: `test_rn706_historico_lista_todas_as_versoes_do_plano`;
    `test_rn803_checkin_nao_grava_mensagens_da_conversa`; `test_rn805_excluir_conta_apaga_checkins`;
    `test_rn806_baixar_meus_dados_inclui_checkins`; `test_rn804_log_do_checkin_so_com_ids_e_contagens`.
  - Implementação: tabelas de check-in e versões; migração Alembic; consultas de histórico.
  - Pronto quando: `uv run alembic upgrade head` aplica; os testes passam; revisão do `guardiao-privacidade`.

- [ ] **12.10 Preferências de intervalo e de lembrete** · RN-701, RN-702 · Tamanho P · Depende de: 12.1, etapa 8
  - Teste primeiro: `test_rn702_lembrete_comeca_desligado`; `test_rn702_pessoa_desliga_lembrete_a_qualquer_momento`;
    `test_rn701_api_aceita_so_intervalos_permitidos`.
  - Implementação: rotas de preferências na `api/`; `lembrete_email` e `intervalo_checkin_semanas` na conta.
  - Pronto quando: os testes passam.

- [ ] **12.11 Envio dos lembretes** · RN-702, RN-707, RN-801, RN-804 · Tamanho M · Depende de: 12.10
  - Teste primeiro: `test_rn702_sem_opt_in_nao_envia`;
    `test_rn702_email_nao_contem_nada_do_perfil_nem_do_plano` (Hypothesis: textos aleatórios no
    perfil e no plano nunca aparecem no assunto nem no corpo; a função que monta o e-mail não recebe
    perfil nem plano); `test_rn702_email_traz_so_o_link_para_entrar`;
    `test_rn702_envio_e_idempotente_no_mesmo_ciclo`;
    `test_rn707_texto_do_lembrete_sem_termos_de_culpa_ou_urgencia`; `test_rn804_log_do_lembrete_sem_email`.
  - Implementação: `use_cases/enviar_lembretes.py` (portas `Clock`, `AccountRepository` e
    `EmailSender`); modelo do e-mail em `adapters/email/`, montado só com idioma e link; registro do
    último ciclo lembrado para não repetir.
  - Bloqueio: Q-12-1 (quando e quantas vezes enviar) e Q-12-2 (qual link e se há link de descadastro).
  - Pronto quando: os testes passam; revisão do `guardiao-privacidade` sem achados.

- [ ] **12.12 Disparo periódico dos lembretes** · RN-702 · Tamanho P · Depende de: 12.11
  - Teste primeiro: `test_rn702_comando_de_lembretes_roda_uma_vez_e_sai` (com portas falsas; a segunda
    execução no mesmo ciclo não envia nada).
  - Implementação: comando `uv run python -m gradus.api.lembretes` (a composição fica na `api/`); ADR
    `0003-tarefas-periodicas.md` com as opções de agendamento, reaproveitando o mecanismo da RN-805 se
    a etapa 8 já tiver um; variável `LEMBRETES_ATIVOS` (desligada por padrão) que esconde o opt-in
    enquanto nenhum agendador estiver configurado.
  - Pronto quando: o comando existe, é idempotente e o teste passa; o ADR está no PR. A escolha do
    agendador em produção é do autor.

- [ ] **12.13 Frontend: fluxo de check-in** · RN-701, RN-703, RN-704, RN-705, RN-707, RN-407, RN-812, RN-813 · Tamanho M · Depende de: 12.4, 12.5, 11.12, etapa 9
  - Teste primeiro: `test_rn701_api_devolve_data_sugerida_do_proximo_checkin` (FastAPI);
    `test_rn707_textos_de_checkin_sem_termos_de_culpa_ou_urgencia` (lê `pt-BR.json` e `en.json` e
    aplica a seção nova de `dados/termos_proibidos.yaml`); testes de componente "RN-407: rótulo de
    rascunho no check-in" e "RN-704: pedido de exemplo após FEITO em PROVA ou ESTUDO".
  - Implementação: telas de status, evidência nova, perguntas e encerramento; chaves pt-BR e en.
  - Pronto quando: os testes, o lint e o build do frontend passam; checagem de acessibilidade passa.

- [ ] **12.14 Frontend: histórico de versões e preferências** · RN-706, RN-701, RN-702, RN-410 · Tamanho M · Depende de: 12.9, 12.10, 12.13
  - Teste primeiro: `test_rn706_api_lista_versoes_anteriores_do_plano`; testes de componente
    "RN-702: opt-in desligado por padrão e desligável" e "RN-410: aviso de matriz nova".
  - Implementação: tela de histórico (versões anteriores só leitura) e de preferências.
  - Pronto quando: os testes, o lint e o build do frontend passam; checagem de acessibilidade passa.

## Decisões técnicas

- **Módulo novo `domain/checkin.py`** para data sugerida, status e decisão de nova versão; a
  entrevista do check-in reaproveita `domain/interview.py` com parâmetros.
- **E-mail montado só com idioma e link.** A função não recebe perfil, plano nem nome: a garantia da
  RN-702 é estrutural, e o teste de propriedade confere.
- **Idempotência do lembrete** por um registro do último ciclo lembrado na conta. É um campo a mais
  sobre o contrato mínimo da seção 4, sem conteúdo da pessoa; passa pelo `guardiao-privacidade`.
- **Agendador:** o envio é um caso de uso idempotente chamado por um comando. Como o projeto ainda não
  definiu hospedagem, a 12.12 propõe o ADR com as opções e não ativa nada em produção; o opt-in fica
  escondido (`LEMBRETES_ATIVOS`) até o autor configurar o agendador, para a interface não prometer
  lembrete que não sai.
- **Termos de culpa e urgência** em seção própria de `dados/termos_proibidos.yaml` (pt e en), em PR
  próprio com revisão do autor; aplicados por teste aos textos fixos do check-in e do e-mail, e pelo
  filtro da RN-808 aos textos gerados durante o check-in.
- **Textos do e-mail** no mesmo lugar que a etapa 8 escolheu para o e-mail do link mágico.

## Riscos

- **Vazamento no e-mail** (assunto, prévia, nome). Mitigação: função que só recebe idioma e link,
  teste de propriedade e `guardiao-privacidade`.
- **Envio duplicado** se o comando rodar duas vezes. Mitigação: idempotência por ciclo e teste.
- **Lembrete virar cobrança** (RN-707). Mitigação: Q-12-1 e lista de termos de culpa e urgência.
- **Nenhum agendador em produção.** Mitigação: opt-in escondido até o autor configurar.
- **Reclassificação no check-in subir nível sem evidência.** Mitigação: propriedade da RN-704 na 12.2.
- **Muitas versões de plano.** Mitigação: só há nova versão com mudança (12.3).

## Questões abertas sobre as regras

> Respostas do autor na issue #13 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

- **Q-12-1** (RN-701, RN-702, RN-707): de que data se conta o intervalo para a "data sugerida do
  próximo check-in" e quantos lembretes saem por ciclo? Opções para a base: (a) data do último
  check-in ou, sem nenhum, do primeiro plano; (b) data da versão mais recente do plano; (c) último
  acesso. Opções para o envio: (i) um único e-mail na data sugerida, sem repetição; (ii) um por
  intervalo até haver check-in; (iii) um na data e outro depois de um prazo, e mais nenhum. Repetir
  sem limite pode contrariar a RN-707. Tarefas bloqueadas: 12.1 (só a base no caso de uso) e 12.11.
- **Q-12-2** (RN-702, RN-801): "O e-mail traz só o link para entrar." É (a) o endereço da página de
  entrada (`URL_BASE_APP`), onde a pessoa pede o link mágico; (b) um link mágico, que pela RN-801
  vale só `VALIDADE_LINK_MAGICO_MIN` minutos e expiraria antes de ser lido; (c) um link mágico com
  validade própria, o que muda a RN-801? E o e-mail pode ter link de descadastro (desligar o lembrete
  em um clique), ou "só o link para entrar" proíbe isso e o desligamento fica só na conta? Tarefas
  bloqueadas: 12.11.
- **Q-12-3** (RN-706, RN-704, RN-612): como a nova versão do plano nasce da anterior? (1) Itens
  NAO_INICIADO e EM_ANDAMENTO passam com o mesmo id, texto e status, ou o plano é refeito? (2) "Itens
  FEITO e DESCARTADO ficam no histórico": saem da versão nova? (3) Marcar FEITO não sobe nível
  (RN-704), então a lacuna continua: a versão nova cria outro item para ela, deixa a lacuna sem item
  ou a manda para "a confirmar"? (4) Mudança só de status gera também nova versão do *perfil*, que
  não mudou? Opções para (3): (a) a lacuna fica sem item novo enquanto o FEITO não for revisto;
  (b) gera item novo (por exemplo, uma prova da aplicação); (c) vai para "a confirmar". Tarefas
  bloqueadas: 12.3 (só o teste do perfil) e 12.6.
- **Q-12-4** (RN-603, RN-610, RN-401, RN-707): na versão gerada no check-in, o horizonte recomeça?
  Opções: (a) cada versão recomeça com `min(HORIZONTE_SEMANAS, prazo_meses × 4)` a partir da data do
  check-in, com o prazo inalterado; (b) o prazo é descontado do tempo já passado desde o objetivo, e o
  horizonte encolhe (o que pode chegar a zero e fazer um check-in atrasado mudar o plano, em atrito
  com a RN-707); (c) mantém o calendário da versão anterior e só redistribui as semanas restantes.
  Tarefas bloqueadas: 12.6 (só `test_rn603_horizonte_da_nova_versao`) e a parte de datas da
  propriedade da RN-707 na 12.2.
- **Q-12-5** (RN-705, RN-507, RN-511): no check-in, qual a ordem entre lacunas PENDENTE e
  NAO_CLASSIFICADA (a RN-507 escolhe só NAO_CLASSIFICADA)? E o limite de `MAX_APROFUNDAMENTOS` vale
  por lacuna para sempre ou por sessão (uma lacuna que ficou PENDENTE depois de um aprofundamento pode
  ser aprofundada de novo no check-in)? Opções: (a) ordem da RN-505 sobre as duas juntas, e
  aprofundamentos zerados a cada sessão; (b) NAO_CLASSIFICADA antes de PENDENTE, e aprofundamentos
  acumulados; (c) só NAO_CLASSIFICADA, e PENDENTE só se a pessoa pedir. Tarefas bloqueadas: 12.5.
- **Q-12-6** (RN-704, RN-510, RN-512, RN-705): evidência nova aceita no check-in (exemplo pedido
  depois de FEITO, ou dado espontaneamente) reclassifica a lacuna pela RN-510 (por exemplo, EVIDENCIA
  para INFORMACAO) e gera AJUSTE_CURRICULO pela RN-512? E o pedido de exemplo depois de FEITO conta
  no `TETO_PERGUNTAS_CHECKIN` e admite aprofundamento? Opções: (a) aplica as RN-510 e RN-512 como na
  etapa 3, e o pedido conta no teto; (b) só atualiza o nível, sem mudar o tipo nem gerar ajuste, e o
  pedido não conta no teto; (c) aplica a RN-510, mas o pedido de exemplo tem limite próprio. Tarefas
  bloqueadas: 12.4 (só a reclassificação) e 12.6.
- **Q-12-7** (RN-410, RN-706, RN-501, RN-208, RN-407): no check-in em que a matriz mudou de versão,
  (1) a troca é automática ou a pessoa pode ficar na versão antiga? (2) A avaliação contra a matriz
  (RN-501) é refeita, agora só com as evidências guardadas (o currículo já foi descartado)? (3) Para
  competências renomeadas, removidas ou novas, valem as regras da RN-514? (4) Edição do rascunho pela
  pessoa (RN-407) conta como "mudança de matriz" para a RN-706? (5) Mudança só de matriz gera nova
  versão do perfil? Opções para (1) e (2): (a) troca automática com aviso e reavaliação pela RN-501
  com as evidências da conta; (b) a pessoa escolhe trocar ou manter; (c) troca automática sem
  reavaliação, recalculando só as lacunas com os níveis já aceitos. Tarefas bloqueadas: 12.7.
