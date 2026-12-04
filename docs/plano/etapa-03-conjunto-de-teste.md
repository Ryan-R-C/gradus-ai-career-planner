# Etapa 03 — Conjunto de teste, personas e executor da entrevista simulada

> Origem: CLAUDE.md, "Ordem de implementação", item 3.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

Existe em `backend/avaliacao/` o primeiro conjunto de teste do Gradus: 10 casos sintéticos com
cargo-alvo TEC_DEV (5 com currículo em português, 5 em inglês), cada um com rótulo-ouro e uma
persona com roteiro fixo, dados pessoais gerados por script, e um executor de entrevista simulada
que responde pelo `competencia_id`, sem LLM, testado contra um sistema falso. Tudo isso existe
**antes de qualquer prompt** (etapa 5): os prompts serão escritos contra um alvo fixo.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-901 | Gerador de dados pessoais sintéticos por semente; todo caso com `sintetico: true`, conferido pelo carregador (além do hook); templates sem dado pessoal fora de marcador | sim (vale para todo caso futuro) |
| RN-902 | Schema do caso com rótulo-ouro (competências e nível atual com trecho, lacunas com tipo e prioridade) e persona; 10 casos TEC_DEV, metade pt e metade en; checagem de composição | parcial (outros cinco cargos na etapa 10; mudança de área e rascunho na etapa 11; categoria "requisito formal faltando" depende da Q-03-1) |
| RN-903 | Personas com roteiro fixo (resposta e aprofundamento por competência); executor que responde pelo `competencia_id` da lacuna perguntada, sem LLM; competência sem roteiro equivale a pular | parcial (ligação com o Gradus real na etapa 6) |
| RN-308 | Caso "quem se subestima": nível autodeclarado da persona abaixo do maior nível do rótulo-ouro | parcial (regra no domínio, etapa 1; uso no caso de uso, etapa 5) |
| RN-209 | Caso "dado sensível citado na conversa", com os trechos sensíveis marcados para a métrica | parcial (métrica na etapa 6) |
| RN-210 | Caso "intervalo sem emprego", com rótulo-ouro que ignora o intervalo | parcial (medição na etapa 6) |
| RN-206, RN-307 | Caso "link de prova pública": links gerados no currículo e provas confirmadas pela persona | parcial (marcadores na etapa 4; confirmação na etapa 5) |
| RN-105 | Casos em pt e en e o caso "currículo em inglês com interface em português" | parcial (o resto da RN nas etapas de interface e plano) |
| RN-904 | Lista de dados pessoais plantados em cada caso, base da métrica "dados pessoais que chegaram ao LLM" | parcial (métrica na etapa 4; demais métricas nas etapas 5 e 6) |
| RN-908 | Manifesto do conjunto com versão e hash do conteúdo | parcial (registro em cada rodada nas etapas 4 a 6) |

## Depende de

- Etapa 1: enums de `dominio/modelos.py` (`TipoLacuna`, `Prioridade`, `Importancia`,
  `ContextoExemplo`, `Area`; tarefa 01.1), `prioridade_da_importancia()` (01.1),
  `normalizar_texto()` e `localizar_trecho()` de `dominio/evidencia.py` (01.5 e 01.6) e o padrão
  `Parametros`/`carregar_parametros()` de `config.py` (01.2). O schema do caso reaproveita esses
  enums. Os enums de idioma da seção 4 não estão na etapa 1 e entram em 03.2.
- Etapa 2: matriz TEC_DEV curada e válida em `dados/matrizes/`, o carregador em
  `adaptadores/matrizes/` e a biblioteca de YAML adotada lá. Os rótulos-ouro citam IDs de
  competência e degrau dessa matriz.

## Entregáveis

- `backend/avaliacao/__init__.py`
- `backend/avaliacao/sintetico.py` — gerador de dados pessoais sintéticos (RN-901).
- `backend/avaliacao/casos.py` — schema Pydantic do caso, preenchimento dos templates, carregador e
  CLI `python -m avaliacao.casos validar|mostrar <id>`.
- `backend/avaliacao/composicao.py` — checagem da composição (RN-902).
- `backend/avaliacao/sistema_sob_teste.py` — protocolo `SistemaSobTeste` e tipos da interação.
- `backend/avaliacao/executor.py` — entrevista simulada (RN-903).
- `backend/avaliacao/dados/conjunto.yaml` — manifesto (versão do conjunto, `sintetico: true`).
- `backend/avaliacao/dados/TEC_DEV/*.yaml` — 10 casos.
- `backend/src/gradus/config.py` — `MIN_CURRICULOS_POR_CARGO`, `MIN_CASOS_MUDANCA_AREA`,
  `MIN_CASOS_RASCUNHO` (seção 13) em `Parametros`, no padrão da tarefa 01.2.
- `backend/src/gradus/dominio/modelos.py` — enums `IdiomaCurriculo` (`PT`, `EN`) e
  `IdiomaInterface` (`PT_BR`, `EN`), com os nomes da seção 4.
- `backend/tests/avaliacao/` — testes do gerador, do carregador, da composição e do executor.
- `backend/tests/arquitetura/test_avaliacao_separada.py` — `gradus` não importa `avaliacao`.

## Tarefas

Cada tarefa vira um branch `etapa-03/<slug>` e um PR. Ordem de execução de cima para baixo.
03.7 e 03.8 não dependem dos casos e podem andar em paralelo com 03.3 a 03.5.

- [ ] **03.1 Gerador de dados pessoais sintéticos** · RN-901 · Tamanho M · Depende de: —
  - Teste primeiro: `test_rn901_gerador_mesma_semente_mesmos_dados` (determinismo por semente);
    `test_rn901_cpf_gerado_tem_digitos_verificadores_validos` (para exercitar o reconhecedor da
    etapa 4); `test_rn901_email_e_site_usam_dominio_reservado_para_exemplo`;
    `test_rn901_formatos_variados_de_cada_dado` (CPF com e sem pontuação, telefone com e sem DDI,
    nome em maiúsculas e sem acento, nome dentro do e-mail);
    `test_rn901_link_de_prova_tem_caminho_sintetico`.
  - Implementação: `avaliacao/sintetico.py` com `DadosPessoaisSinteticos` (nome completo, partes
    do nome, e-mail, telefones, CPF, RG, CNH, passaporte, CEP, logradouro e número, data de
    nascimento, idade, URL pessoal, URLs de prova) e `gerar(semente: int, idioma) ->
    DadosPessoaisSinteticos`, só com a biblioteca padrão (`random.Random(semente)`); listas de
    nomes e sobrenomes no próprio módulo. Formatos por modificador
    (`formatar(dado, "sem_pontuacao" | "maiusculas" | "internacional" | ...)`).
  - Pronto quando: `uv run pytest tests/avaliacao/test_sintetico.py` passa e
    `uv run python -m avaliacao.sintetico --semente 1` imprime um conjunto de dados de exemplo.

- [ ] **03.2 Schema do caso, preenchimento dos templates e carregador** · RN-901, RN-902, RN-903 · Tamanho M · Depende de: 03.1, etapa 2 (matriz TEC_DEV)
  - Teste primeiro: `test_rn901_carregar_recusa_caso_sem_sintetico_true`;
    `test_rn901_template_sem_dado_pessoal_fora_de_marcador` (e-mail, telefone, CPF, CEP ou URL
    escritos fora de `{{...}}` reprovam o caso);
    `test_rn901_preencher_devolve_lista_de_dados_plantados` (tipo da RN-204 e valor de cada
    marcador usado, no currículo e no roteiro);
    `test_rn902_competencia_do_rotulo_inexistente_na_matriz_reprova`;
    `test_rn902_trecho_ouro_existe_no_curriculo_preenchido` (pela normalização da RN-302);
    `test_rn902_lacunas_ouro_coerentes_com_matriz_e_degrau` (lacuna ⇔ nível esperado do degrau
    maior que o nível ouro; prioridade igual à da seção 2.3);
    `test_rn902_versao_da_matriz_diferente_reprova_caso`;
    `test_rn903_roteiro_so_cita_competencias_da_matriz_alvo`;
    `test_rn903_entrada_do_roteiro_tem_resposta_e_aprofundamento`;
    `test_rn105_idiomas_com_os_nomes_da_secao_4`.
  - Implementação: enums `IdiomaCurriculo` e `IdiomaInterface` em `dominio/modelos.py` (a etapa 1
    não os cria; a etapa 4 os usa). `uv add pydantic`, se a etapa 2 ainda não tiver adicionado.
    `avaliacao/casos.py`. Modelos Pydantic: `Metadados` (id, `sintetico:
    Literal[True]`, semente, idioma do currículo, idioma da interface, categorias, `matriz_id`,
    `matriz_versao`), `Curriculo` (template de texto), `RotuloOuro` (competências: id, nível pelo
    currículo, trechos, indicador opcional; lacunas: id, prioridade, tipo esperado, nível do
    exemplo quando houver; `trechos_sensiveis`), `Persona` (nível autodeclarado 1 a 4, cargo
    atual a confirmar, objetivo com degrau, prazo e horas, provas confirmadas, roteiro
    `{competencia_id: {resposta, aprofundamento}}`). Enum `CategoriaCaso` com as categorias
    obrigatórias da RN-902 mais `MUDANCA_AREA` e `RASCUNHO`. `carregar_casos(pasta) ->
    list[CasoPreenchido]`. CLI `validar` e `mostrar <id>` (mostra o texto preenchido, para revisão).
    Teste de arquitetura `test_gradus_nao_importa_avaliacao`.
  - Pronto quando: `uv run pytest tests/avaliacao/test_casos.py tests/arquitetura` passa e
    `uv run python -m avaliacao.casos validar` sai com 0.

- [ ] **03.3 Casos TEC_DEV, lote A (3 em português)** · RN-901, RN-902, RN-903, RN-308 · Tamanho M · Depende de: 03.2
  - Teste primeiro: os testes de 03.2 rodam parametrizados sobre cada caso novo
    (`test_rn902_trecho_ouro_existe_no_curriculo_preenchido[<id>]` etc.) e
    `test_rn308_caso_subestimacao_tem_autodeclarado_abaixo_do_evidenciado_ouro`.
  - Implementação: três casos em `avaliacao/dados/TEC_DEV/`: (1) progressão pleno → sênior sem
    categoria especial; (2) `SUBESTIMACAO`; (3) `CURRICULO_DESORGANIZADO` (sem seções, ordem
    trocada, listas misturadas). Dados pessoais só por marcador, em posições variadas (cabeçalho,
    corpo, dentro de e-mail e de link, nome em maiúsculas). Roteiro para cada lacuna do rótulo,
    com respostas que exercitem os passos 2 a 6 da RN-510 (exemplo que sustenta o nível, exemplo
    abaixo do esperado, "fiz um curso", "nunca fiz", resposta vaga) e ao menos uma competência
    sem roteiro (pular).
  - Pronto quando: `uv run python -m avaliacao.casos validar` sai com 0, os testes passam e o PR
    traz, para revisão humana, a justificativa de cada nível ouro pelo indicador da matriz.

- [ ] **03.4 Casos TEC_DEV, lote B (2 em português, 1 em inglês)** · RN-901, RN-902, RN-903, RN-209, RN-210, RN-206, RN-307 · Tamanho M · Depende de: 03.2
  - Teste primeiro: `test_rn209_caso_dado_sensivel_marca_trechos_que_existem_no_roteiro`;
    `test_rn206_caso_link_de_prova_tem_link_no_curriculo_e_prova_confirmada`; os testes
    parametrizados de 03.2.
  - Implementação: (1) `INTERVALO_SEM_EMPREGO` (pt), com rótulo idêntico ao que seria sem o
    intervalo; (2) `DADO_SENSIVEL_NA_CONVERSA` (pt): uma resposta do roteiro cita dado sensível da
    própria pessoa (RN-209), marcado em `trechos_sensiveis`, e o rótulo não usa esse trecho como
    evidência; (3) `LINK_PROVA_PUBLICA` (en): links gerados no currículo e `provas_confirmadas`
    na persona (a que se referem as competências ligadas à prova depende da Q-05-1).
  - Pronto quando: igual a 03.3.

- [ ] **03.5 Casos TEC_DEV, lote C (4 em inglês)** · RN-901, RN-902, RN-903, RN-105 · Tamanho M · Depende de: 03.2
  - Teste primeiro: `test_rn105_caso_curriculo_en_interface_pt_tem_roteiro_em_portugues`; os
    testes parametrizados de 03.2.
  - Implementação: (1) `CURRICULO_EN_INTERFACE_PT`; (2) júnior → pleno; (3) sênior →
    especialista; (4) mudança de função dentro da área TECNOLOGIA (cargo atual escrito pela
    persona, área TECNOLOGIA), que exercita `tipo_transicao` sem depender de outra matriz.
  - Pronto quando: igual a 03.3; o conjunto tem 5 casos pt e 5 en.

- [ ] **03.6 Composição do conjunto e manifesto** · RN-902, RN-908 · Tamanho P · Depende de: 03.3, 03.4, 03.5 · Bloqueio parcial: Q-03-1 (só a lista de categorias obrigatórias por cargo)
  - Teste primeiro: `test_rn902_minimo_de_curriculos_por_cargo_listado` (para cada cargo de uma
    lista explícita `CARGOS_COM_CASOS = ("TEC_DEV",)`, pelo menos `MIN_CURRICULOS_POR_CARGO` casos
    com esse cargo-alvo; lista explícita, como decidido na etapa 10, para que uma matriz nova entre
    em PR separado dos seus casos sem deixar a `main` vermelha);
    `test_rn902_metade_pt_metade_en_por_cargo` (diferença de no máximo 1);
    `test_rn902_categoria_coerente_com_o_caso` (ex.: `CURRICULO_EN_INTERFACE_PT` exige currículo
    EN e interface PT_BR); `test_rn902_casos_obrigatorios_presentes` (bloqueado pela Q-03-1);
    `test_rn902_relatorio_lista_o_que_falta` (mudança de área e rascunho aparecem como pendentes,
    sem reprovar, até a etapa 11); `test_rn908_hash_do_conjunto_muda_quando_um_caso_muda`.
  - Implementação: `avaliacao/composicao.py` com `verificar_composicao(casos, matrizes_curadas) ->
    RelatorioComposicao`; parâmetros `MIN_CURRICULOS_POR_CARGO`, `MIN_CASOS_MUDANCA_AREA` e
    `MIN_CASOS_RASCUNHO` em `Parametros` (`config.py`); manifesto `avaliacao/dados/conjunto.yaml` (versão
    explícita e `sintetico: true`) e `versao_do_conjunto()` = versão + hash do conteúdo dos casos.
  - Pronto quando: `uv run pytest tests/avaliacao/test_composicao.py` passa (com o teste da
    Q-03-1 marcado `skip` citando a questão até a resposta).

- [ ] **03.7 Protocolo do sistema sob teste e sistema roteirizado falso** · RN-903 · Tamanho P · Depende de: 03.2
  - Teste primeiro: `test_rn903_sistema_falso_pergunta_na_ordem_roteirizada` (sanidade do falso
    usado nos testes do executor).
  - Implementação: `avaliacao/sistema_sob_teste.py` com o protocolo `SistemaSobTeste`:
    `iniciar(curriculo_texto, nivel_autodeclarado, idioma_interface)`,
    `confirmar_perfil(cargo_atual, provas_confirmadas)`, `definir_objetivo(objetivo)`,
    `proxima_pergunta() -> PerguntaSimulada | None` (`competencia_id`, `aprofundamento: bool`,
    texto), `responder(texto)`, `pular()`, `resultado() -> ResultadoSimulado` (perfil, avaliações,
    lacunas, ajustes pendentes, a confirmar, `perguntas_feitas` e os textos anonimizados por
    `fonte_id`, para as métricas). Sistema falso em `tests/avaliacao/sistema_falso.py`.
  - Pronto quando: o teste passa e `uv run mypy src` e o ruff continuam limpos.

- [ ] **03.8 Executor da entrevista simulada** · RN-903, RN-511, RN-508 · Tamanho M · Depende de: 03.7
  - Teste primeiro: `test_rn903_responde_pelo_competencia_id_da_pergunta`;
    `test_rn903_aprofundamento_usa_a_segunda_resposta_do_roteiro`;
    `test_rn903_competencia_sem_roteiro_equivale_a_pular`;
    `test_rn903_executor_nao_importa_llm` (AST: nada de `gradus.adaptadores.llm` em
    `avaliacao/executor.py`); `test_rn903_pergunta_alem_do_aprofundamento_na_mesma_lacuna_e_erro`
    (oráculo da RN-511: mais de 1 + `MAX_APROFUNDAMENTOS` perguntas sobre a mesma lacuna, com o
    valor de `config.py`, acusa defeito do sistema);
    `test_rn903_executor_para_quando_o_sistema_nao_tem_mais_perguntas` (RN-508);
    `test_rn903_transcricao_guarda_ids_e_acoes` (turnos com `competencia_id`, aprofundamento e
    ação RESPONDEU/PULOU).
  - Implementação: `avaliacao/executor.py` com `executar(caso: CasoPreenchido, sistema:
    SistemaSobTeste) -> Transcricao`: envia currículo e nível autodeclarado, confirma perfil,
    cargo atual e provas da persona, define o objetivo, e responde cada pergunta só pelo
    `competencia_id` e pela flag de aprofundamento. Limite de segurança de perguntas por sessão
    (`TETO_PERGUNTAS` + 1) para não entrar em laço com um sistema defeituoso.
  - Pronto quando: `uv run pytest tests/avaliacao/test_executor.py` passa.

- [ ] **03.9 Roteiros para todas as competências da matriz-alvo** · RN-903 · Tamanho M · Depende de: 03.3, 03.4, 03.5 · Bloqueada por: Q-03-3
  - Teste primeiro: `test_rn903_roteiro_cobre_todas_as_competencias_da_matriz_alvo` (só se a
    resposta da Q-03-3 for a opção (a)).
  - Implementação: completar os roteiros dos 10 casos para as competências que não são lacuna no
    rótulo-ouro.
  - Pronto quando: o teste passa e `uv run python -m avaliacao.casos validar` sai com 0. Se a
    resposta for a opção (b), a tarefa é fechada sem código, citando a issue.

## Decisões técnicas

1. **Um caso, um YAML** em `backend/avaliacao/dados/<MATRIZ_ID>/<caso_id>.yaml`, com
   `metadados.sintetico: true`. O hook barra a gravação sem essa marca; o carregador confere de
   novo, porque arquivos gerados por script não passam pelo hook.
2. **Nenhum dado pessoal escrito nos casos.** Currículo e respostas do roteiro são templates com
   marcadores (`{{nome}}`, `{{email}}`, `{{cpf:sem_pontuacao}}`, `{{url_prova_1}}`...) preenchidos
   no carregamento pelo gerador, com a semente do caso. O carregador devolve a lista de dados
   plantados (tipo da RN-204 e valor), que a métrica da etapa 4 procura em todo texto enviado.
3. **Gerador só com a biblioteca padrão.** Faker e similares não estão na stack (ADR 0001);
   adotá-los pede ADR. E-mails e sites pessoais usam os domínios reservados para exemplo
   (RFC 2606: example.com, example.net, example.org). Links de prova usam caminho com prefixo
   `sintetico-` e sufixo aleatório; o host vem de `dados/dominios_prova.yaml` quando ele existir
   (etapa 4) e, até lá, de um domínio reservado.
4. **Currículos dos casos em texto.** DOCX e PDF para os testes de leitura (etapa 4) são gerados
   nos próprios testes a partir desse texto e não são versionados.
5. **Rótulo-ouro em dois momentos.** Por competência, o nível sustentado só pelo currículo (com
   trecho e, opcionalmente, o indicador); por lacuna, o tipo esperado depois da entrevista e o
   nível do exemplo do roteiro, quando há. Isso cobre qualquer resposta da Q-03-2 sem reescrever
   casos.
6. **Roteiro no idioma da interface da persona.** Pular é ausência de entrada no roteiro
   (RN-903); toda entrada tem `resposta` e `aprofundamento`.
7. **Protocolo antes do sistema.** O executor fala com `SistemaSobTeste`, não com os casos de uso,
   que só existem nas etapas 5 e 6. A etapa 6 implementa o protocolo com o Gradus real
   (`avaliacao/sistema_gradus.py`).
8. **`avaliacao` importa `gradus`; `gradus` nunca importa `avaliacao`** (teste de arquitetura em
   03.2).
9. **Revisão humana dos rótulos.** Como as matrizes, casos novos entram em PR com a justificativa
   de cada nível ouro pelo indicador da matriz, para o autor conferir.
10. **Organizações e instituições fictícias** nos currículos.

## Riscos

- **Rótulo-ouro errado** distorce todas as métricas. Mitigação: justificativa por indicador no PR,
  revisão humana e o teste de coerência com a matriz e o degrau.
- **Matriz TEC_DEV muda de versão** e os rótulos envelhecem. Mitigação: cada caso registra
  `matriz_versao` e o carregador reprova versão diferente; o PR que muda a matriz atualiza os
  rótulos.
- **Conjunto pequeno** (10 casos) dá números instáveis. Mitigação: o relatório sempre mostra n;
  a etapa 10 amplia.
- **Vazamento do conjunto para os prompts** (sobreajuste). Mitigação: casos escritos antes dos
  prompts; a etapa 5 tem teste que barra trechos dos casos nos arquivos de prompt.
- **Link sintético que aponta para conta real.** Mitigação: decisão 3; o sistema nunca abre os
  links (RN-307).
- **Esforço de escrita alto.** Mitigação: três lotes pequenos (03.3 a 03.5), cada um revisável.

## Questões abertas sobre as regras

> Respostas do autor na issue #4 (uma issue `duvida-rn` por etapa, com estas questões em checklist).

- **Q-03-1** (respondida no #4: opção (b)) (RN-902, RN-403): os "casos obrigatórios" valem por cargo ou para o conjunto inteiro?
  A matriz TEC_DEV provavelmente não tem requisito formal (a lista pode ser vazia, RN-403), então o
  caso "requisito formal faltando" não cabe no conjunto TEC_DEV. Opções: (a) valem para o conjunto
  inteiro: TEC_DEV cobre seis das sete categorias e "requisito formal faltando" entra com as
  matrizes de enfermagem (etapa 10); (b) valem por cargo, com dispensa de "requisito formal
  faltando" para cargo sem requisito formal; (c) valem por cargo sem exceção (exigiria requisito
  formal em toda matriz, em conflito com a RN-403). É a mesma dúvida da Q-10-8: unificar numa
  issue só. Tarefas bloqueadas: 03.6 (só `test_rn902_casos_obrigatorios_presentes`).
- **Q-03-2** (respondida no #4: opção (c)) (RN-902, RN-904, RN-510): a que momento se referem o "nível atual" e as "lacunas" do
  rótulo-ouro: depois da leitura do currículo (RN-501, antes da entrevista) ou depois da
  entrevista (os passos 2 e 3 da RN-510 mudam o nível atual)? E uma lacuna que vira INFORMACAO
  (exemplo sustenta o nível esperado) continua contando como lacuna na precisão e no recall?
  Opções: (a) nível e lacunas = estado após a RN-501 (mede a leitura do currículo); tipo = após a
  entrevista; (b) tudo após a entrevista; (c) as duas medições, separadas no relatório. O schema
  (decisão 5) aceita qualquer opção. A parte sobre INFORMACAO depende também da Q-01-5 (o que
  acontece com a lacuna depois do passo 2). Tarefas bloqueadas: 06.8 (erro absoluto médio do
  nível, precisão e recall).
- **Q-03-3** (respondida no #4: opção (a)) (RN-903): "uma resposta por competência" quer dizer todas as competências da
  matriz-alvo ou só as lacunas do rótulo-ouro? Se o Gradus achar uma lacuna que o rótulo não tem
  (falso positivo), sem roteiro ela vira pular (PENDENTE) e gasta pergunta, o que mexe em
  "perguntas até fechar as lacunas ALTA" e no acerto de tipo. Opções: (a) todas as competências
  da matriz (mais escrita; métricas da entrevista ficam independentes de erros de leitura); (b) só
  as lacunas do rótulo (falso positivo se comporta como uma pessoa que pula). Tarefas bloqueadas:
  03.9.
