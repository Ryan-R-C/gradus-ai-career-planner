# Regras de negócio — Gradus (plano de carreira com IA)

[English](business-rules.md)

Versão 1.0 · 30/11/2026 · Origem: [documento de questões de produto](https://claude.ai/artifact/P3VykNyLfNvZ9VhiCX4apQ) (10 decisões bloqueantes e aba "Questões detalhadas", fechadas em 30/11/2026).

> Esta é a tradução em português de [`docs/business-rules.md`](business-rules.md), que é a fonte das regras: quem muda uma versão muda a outra no mesmo PR e, se as duas divergirem, vale a versão em inglês. Até 19/12/2026 este arquivo era a fonte. Aqui as regras usam os nomes em português; [`docs/glossary.pt-BR.md`](glossary.pt-BR.md) dá o nome de cada um no código, que é o mesmo da versão em inglês. Os textos de interface citados nas regras (rótulos, avisos e mensagens) são, nesta versão, a referência do texto em pt-BR (RN-812).

Este arquivo é a especificação do comportamento do sistema. Cada regra tem um ID estável (`RN-xxx`), e o código e os testes que a implementam citam esse ID. Mudar uma regra é uma decisão de produto: primeiro se atualiza este arquivo, depois o código.

- **DEVE** = obrigatório · **NÃO DEVE** = proibido · **PODE** = opcional.
- Valores em `MAIUSCULAS` são parâmetros configuráveis (seção 13) e nunca ficam fixos no código.
- `[Q 5.6]` aponta a questão de origem na aba "Questões detalhadas". Questões marcadas lá como "Padrão — revisar" estão valendo, mas são as primeiras candidatas a mudar.

---

## 1. Glossário

| Termo | Definição |
| --- | --- |
| Cargo | Ocupação descrita por uma matriz. Ex.: Desenvolvedor(a) de software. |
| Degrau | Posição dentro de um cargo (ex.: júnior, pleno, sênior). Cargo sem escada tem degrau único. |
| Matriz | Competências de um cargo, com importância, indicadores por nível e nível esperado por degrau. É CURADA (revisada por uma pessoa e versionada no repositório) ou RASCUNHO (gerada pelo LLM para cargo sem matriz curada). |
| Competência | Capacidade descrita numa matriz. Ex.: "Modelagem de dados", "Gestão de escala de enfermagem". |
| Nível | Grau de domínio de uma competência, de 0 a 4 (seção 2.1). |
| Indicador | Comportamento observável que a matriz associa a um nível de uma competência. |
| Dimensões transversais | Complexidade, amplitude, responsabilidade, autonomia e influência. Base da escala de nível e da matriz rascunho. |
| Evidência | Trecho literal do currículo ou da conversa que sustenta uma competência num nível. |
| Prova pública | Link confirmado pela pessoa (repositório, publicação, currículo acadêmico, portfólio). É um extra: nunca é exigida e não sustenta nível sozinha. |
| Lacuna | Competência da matriz-alvo cujo nível atual é menor que o esperado no degrau-alvo. |
| Distância | Nível esperado − nível atual. |
| Requisito formal | Exigência que não é competência: formação, registro profissional ou certificação obrigatória. |
| Transição | Mudança pretendida: subir de nível, mudar de função ou mudar de área (RN-104). |
| Texto anonimizado | Texto do currículo ou de uma mensagem depois do anonimizador (RN-204). É o único texto que chega ao LLM. |
| Sessão | Uma execução das etapas 1 a 4 (ou de um check-in) para uma conta. |
| Check-in | Retorno periódico da pessoa para registrar avanço e gerar nova versão do plano. |

## 2. Escalas, tipos e estados

### 2.1 Escala de nível [Q 3.4]

| Nível | Nome | Descrição genérica (vale para qualquer área) |
| --- | --- | --- |
| 0 | Sem evidência | Nenhuma evidência válida. |
| 1 | Com orientação | Executa tarefas definidas por outras pessoas, com revisão ou supervisão. |
| 2 | Sozinho | Resolve problemas conhecidos do início ao fim, sem supervisão. |
| 3 | Casos complexos e orienta outros | Resolve problemas sem solução conhecida ou que cruzam áreas; orienta ou revisa o trabalho de outras pessoas. |
| 4 | Define a direção | Define padrões, prioridades ou estratégia para um time, uma área ou a organização. |

As descrições genéricas também são indicadores, com IDs `GEN_1` a `GEN_4`, usados na etapa 1 (antes de existir matriz-alvo). Os indicadores de cada competência na matriz especializam essas descrições (RN-403).

### 2.2 Tipos de lacuna

| Tipo | Quando (RN-510) | Ação no plano |
| --- | --- | --- |
| INFORMACAO | A pessoa trouxe exemplo concreto que sustenta o nível esperado, e ele não estava no currículo. | Ajuste no currículo |
| EVIDENCIA | Diz que sabe (curso, estudo), mas não tem exemplo de aplicação real. | Prova a construir |
| COMPETENCIA | Nunca fez, não sabe, ou o exemplo sustenta um nível abaixo do esperado. | Trilha de estudo |
| PENDENTE | A pessoa pulou, ou a resposta não foi útil depois do aprofundamento. | "A confirmar" |
| NAO_CLASSIFICADA | Ainda não perguntada. | "A confirmar" |

### 2.3 Prioridade [Q 5.2]

| Prioridade | Importância da competência na matriz | Peso (RN-610) |
| --- | --- | --- |
| ALTA | ESSENCIAL | 3 |
| MEDIA | IMPORTANTE | 2 |
| BAIXA | DESEJAVEL | 1 |

### 2.4 Origem da evidência

| Origem | Rótulo na interface | Sustenta nível? |
| --- | --- | --- |
| CURRICULO | Documentada | Sim |
| CONVERSA | Declarada na conversa | Sim, só com exemplo concreto (RN-305) |
| Prova pública | Com prova pública | Não; só reforça (RN-307) |

---

## 3. Escopo

**RN-101 — Portfólio com demo pública.** [Q 1.1] O Gradus não tem usuários de teste, mas a demo é pública e qualquer pessoa pode criar conta. Por isso todas as regras de privacidade (seção 11) valem integralmente.

**RN-102 — Cargos com matriz curada.** [Q 1.4, 1.6, 1.7] O MVP DEVE ter matriz curada para estes seis cargos:

| ID | Cargo (pt-BR / en) | Área | Degraus (proposta, confirmada na curadoria) |
| --- | --- | --- | --- |
| TEC_DEV | Desenvolvedor(a) de software / Software developer | TECNOLOGIA | Júnior, Pleno, Sênior, Especialista |
| TEC_TECH_LEAD | Tech lead / Tech lead | TECNOLOGIA | Único |
| TEC_DADOS | Analista de dados / Data analyst | TECNOLOGIA | Júnior, Pleno, Sênior |
| ENF_TECNICO | Técnico(a) de enfermagem / Nursing technician | ENFERMAGEM | Único |
| ENF_ENFERMEIRO | Enfermeiro(a) assistencial / Staff nurse | ENFERMAGEM | Júnior, Pleno, Sênior |
| ENF_COORDENADOR | Coordenador(a) de enfermagem / Nursing coordinator | ENFERMAGEM | Único |

Os códigos CBO e ESCO ficam fora desta tabela de propósito: entram no arquivo da matriz na curadoria e são conferidos pelo código (RN-404). Os nomes dos degraus de enfermagem DEVEM seguir os usados em vagas ou planos de carreira reais, registrados como fonte na matriz.

**RN-103 — Outros cargos.** [Q 1.6, 4.5] Cargo-alvo sem matriz curada usa matriz rascunho (RN-406).

**RN-104 — Transições.** [Q 1.5] Toda transição é aceita. O código deriva o tipo comparando o cargo atual confirmado (RN-310) com o cargo-alvo:

| Tipo | Condição |
| --- | --- |
| SUBIR_NIVEL | Mesmo cargo |
| MUDANCA_FUNCAO | Cargo diferente, mesma área |
| MUDANCA_AREA | Área diferente, ou cargo atual na área OUTRA |

O tipo só muda textos e métricas; nenhuma regra de cálculo depende dele.

**RN-105 — Idiomas.** [Q 1.8, 2.3] A interface existe em pt-BR e en, à escolha da pessoa. O currículo pode estar em português ou inglês. Matrizes têm textos nos dois idiomas. O plano sai no idioma da interface; trechos de evidência ficam no idioma original.

**RN-106 — Canal.** [Q 1.9] Só web.

**RN-107 — Check-ins.** [Q 1.10] Entram no MVP (seção 10).

---

## 4. Modelo de dados (contrato mínimo)

```text
Conta
  id: uuid
  email: str
  idioma_interface: PT_BR | EN
  consentimento_em: datetime
  lembrete_email: bool                    # RN-702
  intervalo_checkin_semanas: int          # RN-701
  criada_em, ultimo_acesso_em: datetime

Perfil                                    # nova versão a cada análise ou check-in
  conta_id: uuid
  versao: int
  idioma_curriculo: PT | EN
  cargo_atual: CargoAtual
  experiencias: list[Experiencia]
  competencias_observadas: list[CompetenciaObservada]   # etapa 1, rótulos livres
  provas_publicas: list[ProvaPublica]
  nivel_autodeclarado: 1..4
  nivel_evidenciado: 0..4                 # RN-308
  autopercepcao: ALINHADA | SUBESTIMACAO | SEM_EVIDENCIA_DO_NIVEL_DECLARADO

CargoAtual
  matriz_id: str | None                   # quando é um cargo curado
  degrau_id: str | None
  texto: str
  area: TECNOLOGIA | ENFERMAGEM | OUTRA

Experiencia
  id, cargo: str, organizacao: str
  inicio: date | None, fim: date | None
  evidencia_id: str                       # trecho com a descrição da experiência

Evidencia
  id: str
  origem: CURRICULO | CONVERSA
  trecho: str                             # literal, do texto anonimizado
  fonte_id: str                           # currículo da sessão ou mensagem
  inicio, fim: int                        # posição na fonte
  exemplo: ExemploConcreto | None         # só CONVERSA

ExemploConcreto
  situacao: str, acao: str, resultado: str
  contexto: TRABALHO | ESTAGIO | VOLUNTARIADO | PROJETO_PROPRIO | CURSO | OUTRO

CompetenciaObservada                      # etapa 1, antes da matriz
  rotulo: str
  nivel: 0..4                             # nível aceito pelo código (RN-304)
  evidencia_ids: list[str]
  indicador_id: GEN_1 | GEN_2 | GEN_3 | GEN_4 | None
  editada_pela_pessoa: bool

ProvaPublica
  id, url: str
  tipo: REPOSITORIO | PUBLICACAO | CURRICULO_ACADEMICO | PORTFOLIO | OUTRO
  competencia_ids: list[str]              # indicadas pela pessoa

Matriz
  id: str, versao: str
  fonte: CURADA | RASCUNHO
  cargo: {pt, en}
  area: TECNOLOGIA | ENFERMAGEM | OUTRA
  referencias: list[{sistema: ESCO | CBO | QBQ | ESCADA_PUBLICADA, codigo_ou_url: str}]
  degraus: list[Degrau]
  competencias: list[Competencia]
  requisitos_formais: list[RequisitoFormal]   # sempre vazio em RASCUNHO (RN-408)
  tipos_prova: list[TipoProva]
  curadoria: {autor, data, fontes: list[url]} | None   # None em RASCUNHO

Competencia
  id: str, nome: {pt, en}, descricao: {pt, en}
  importancia: ESSENCIAL | IMPORTANTE | DESEJAVEL
  indicadores: {1: list[Indicador], 2: …, 3: …, 4: …}
  referencia_esco: str | None
  adicionada_pela_pessoa: bool            # só em RASCUNHO (RN-407)

Indicador
  id: str, texto: {pt, en}

Degrau
  id: str, nome: {pt, en}, ordem: int
  nivel_esperado: {competencia_id: 1..4}

RequisitoFormal
  id: str
  tipo: FORMACAO | REGISTRO_PROFISSIONAL | CERTIFICACAO_OBRIGATORIA
  descricao: {pt, en}
  fonte_oficial: url

TipoProva
  id: str, nome: {pt, en}, descricao: {pt, en}

Objetivo
  matriz_id, matriz_versao, degrau_id
  prazo_meses: int, horas_semana: int
  tipo_empresa: str | None
  tipo_transicao: SUBIR_NIVEL | MUDANCA_FUNCAO | MUDANCA_AREA   # RN-104

AvaliacaoCompetencia                      # nível atual contra a matriz-alvo
  competencia_id
  nivel_atual: 0..4
  evidencia_ids: list[str]
  indicador_id: str | None
  com_prova_publica: bool
  editada_pela_pessoa: bool

Lacuna
  competencia_id
  nivel_atual, nivel_esperado, distancia
  importancia, prioridade: ALTA | MEDIA | BAIXA
  ordem: int
  tipo: INFORMACAO | EVIDENCIA | COMPETENCIA | PENDENTE | NAO_CLASSIFICADA
  aprofundamentos: int

RespostaEstruturada                       # saída do LLM para uma resposta da etapa 3
  competencia_id
  trecho: str                             # literal, da mensagem anonimizada
  tem_exemplo: bool
  exemplo: ExemploConcreto | None
  nivel_proposto: 0..4
  indicador_id: str | None
  declara_saber: SIM | NAO | INDEFINIDO

Plano
  id, conta_id, versao: int, criado_em
  objetivo: Objetivo
  matriz_id, matriz_versao, perfil_versao
  horizonte_semanas: int
  requisitos: list[{requisito_id, situacao: TENHO | NAO_TENHO | EM_ANDAMENTO | NAO_INFORMADO}]
  pontos_fortes: list[competencia_id]
  itens: list[ItemPlano]
  a_confirmar: list[competencia_id]
  visao_geral: list[competencia_id]
  matriz_rascunho: bool
  idioma: PT | EN                         # RN-105: o idioma em que foi gerado
  versoes_prompts: {prompt: versao}       # RN-908: os prompts que escreveram os textos

ItemPlano
  id
  tipo: AJUSTE_CURRICULO | PROVA | ESTUDO
  competencia_id, evidencia_ids: list[str]
  texto: str
  criterio_pronto: str | None
  horas_semana: float | None, semana_inicio: int | None, semana_fim: int | None
  recursos: list[Recurso]
  status: NAO_INICIADO | EM_ANDAMENTO | FEITO | DESCARTADO
  tipo_prova_id: str | None               # só PROVA: o TipoProva.id escolhido (RN-605)
  texto_neutro: bool                      # o texto é o template neutro do item (RN-808)

Recurso
  url, titulo, dominio, idioma
  consultado_em: date

CheckIn
  id, plano_id, data
  status_itens: {item_id: status}
  evidencia_ids_novas: list[str]
  plano_gerado_id: str | None

Sessao
  id, conta_id
  etapa: CURRICULO | OBJETIVO | LACUNAS | PLANO | CHECKIN | CONCLUIDA
  perguntas_feitas: int
```

`Plano.idioma`, `Plano.versoes_prompts`, `ItemPlano.tipo_prova_id` e `ItemPlano.texto_neutro` registram como o plano foi gerado; nenhum deles guarda texto da pessoa.

---

## 5. Currículo e anonimização

**RN-201 — Formatos.** [Q 2.1] São aceitos PDF com camada de texto, DOCX e texto colado. PDF sem texto extraível (escaneado) DEVE ser recusado com mensagem pedindo DOCX ou texto colado. Não há OCR no MVP.

**RN-202 — Tamanho.** [Q 2.2] Até `MAX_PAGINAS_CURRICULO` páginas e `MAX_CARACTERES_CURRICULO` caracteres de texto extraído. Acima disso, recusa com mensagem.

**RN-203 — Idioma do currículo.** [Q 2.3] O código detecta o idioma do texto extraído. Português ou inglês seguem; outro idioma, ou confiança abaixo de `CONFIANCA_MIN_IDIOMA`, é recusado com mensagem.

**RN-204 — Anonimização antes do LLM.** [Q 2.4] Nenhum texto do currículo chega ao LLM sem passar pelo anonimizador, que roda no código (padrões e reconhecimento de entidades), sem LLM. Ele DEVE trocar:

| Dado | Marcador |
| --- | --- |
| Nome da pessoa, em qualquer lugar do texto (inclusive dentro de e-mails e links) | `[NOME]` |
| E-mail | `[EMAIL]` |
| Telefone | `[TELEFONE]` |
| Logradouro, número e CEP (cidade e estado ficam) | `[ENDERECO]` |
| Números de CPF, RG, CNH, passaporte e registro profissional | `[DOCUMENTO]` |
| Data de nascimento e idade | `[NASCIMENTO]` |
| URL | `[LINK_n]`, numerado (RN-206) |

Ficam no texto empresas, instituições de ensino, cargos, cidades e datas de experiência e formação, que dão contexto às competências. Fotos e imagens são descartadas na extração.

**RN-205 — Falha do anonimizador.** Se o anonimizador falhar, nada é enviado ao LLM e a pessoa recebe uma mensagem de erro. NÃO DEVE existir caminho que envie o texto original.

**RN-206 — Links.** [Q 2.5] Cada URL vira `[LINK_n]` antes do LLM. O código guarda o mapa `n → url` só durante a sessão e classifica o tipo pelo domínio, usando `data/proof_domains.yaml`. A pessoa confirma quais links são prova pública e de quais competências (RN-307); só os confirmados ficam na conta.

**RN-207 — Mensagens.** [Q 2.6] Toda mensagem da pessoa passa pelo mesmo anonimizador antes do LLM. Evidências da conversa são trechos do texto anonimizado.

**RN-208 — Arquivo e texto do currículo.** [Q 2.7] O arquivo NÃO DEVE ser gravado em disco, banco ou log; ele é lido em memória. O texto anonimizado do currículo fica disponível só até o plano da sessão ser gerado, para a avaliação contra a matriz (RN-501), e depois é descartado. Na conta ficam apenas as experiências e as evidências (trechos). Uma nova análise completa exige enviar o currículo de novo.

**RN-209 — Dados sensíveis.** [Q 2.9] O assistente NÃO DEVE perguntar nem inferir dados sensíveis da LGPD (origem racial ou étnica, convicção religiosa, opinião política, filiação a sindicato ou a organização religiosa, filosófica ou política, saúde, vida sexual, dado genético ou biométrico), nem idade, gênero, gravidez ou situação familiar. Os schemas de saída do LLM não têm campo para nada disso, e um trecho com esse tipo de dado da própria pessoa NÃO DEVE virar evidência (medido pela RN-904). Saúde como área de trabalho, na enfermagem, não é dado sensível da pessoa.

**RN-210 — Datas e intervalos.** [Q 3.10] Nenhuma regra usa intervalo entre empregos, idade, ano de formação ou tempo desde uma experiência para definir nível, prioridade ou texto. Intervalo sem emprego nunca é tratado como problema.

---

## 6. Evidências e perfil — etapa 1

**RN-301 — Nenhuma competência sem evidência.** [Q 3.1] Toda competência com nível ≥ 1, observada (etapa 1) ou avaliada contra a matriz (RN-501), DEVE ter ao menos uma evidência válida (RN-302). Sem evidência válida, o nível é 0.

**RN-302 — Evidência válida.** Uma evidência é válida quando, depois de normalizar os dois textos (Unicode NFC, minúsculas, espaços colapsados, aspas e travessões unificados), o trecho é um pedaço contínuo do texto anonimizado da fonte indicada (`fonte_id`) e as posições `inicio` e `fim` conferem. Quem confere é o código, nunca o LLM, no momento em que a evidência é criada; depois disso, o trecho guardado é a própria evidência.

**RN-303 — Trecho curto.** Evidência com menos de `MIN_PALAVRAS_EVIDENCIA_NIVEL` palavras (ex.: um item numa lista de habilidades) sustenta no máximo nível 1.

**RN-304 — Nível aceito.** [Q 3.5] O LLM propõe um nível com as evidências e o indicador que o justificam. O código aceita:

```text
nivel_aceito = min(nivel_proposto, nivel_do_indicador, teto_da_RN-303)
```

- `nivel_do_indicador` é o nível em que o indicador citado aparece na matriz (na etapa 1, `GEN_n` vale n).
- Indicador inexistente ou de outra competência → nível 0.
- Evidência inválida é descartada; sem nenhuma evidência válida, o nível é 0 (RN-301).
- Descartes são contados nas métricas, sem texto.

**RN-305 — Evidência da conversa.** [Q 3.2] Uma evidência de origem CONVERSA só sustenta nível quando: o trecho é válido na mensagem da pessoa; o `exemplo` tem `situacao`, `acao` e `resultado` preenchidos; e o `contexto` é TRABALHO, ESTAGIO, VOLUNTARIADO ou PROJETO_PROPRIO. Exemplos de CURSO ou OUTRO não sustentam nível. Os campos do exemplo DEVEM resumir o trecho, sem acrescentar fatos; o conjunto de teste mede exemplos com fatos inventados (RN-904).

**RN-306 — Extração da etapa 1.** O LLM recebe o currículo anonimizado e devolve, por schema: experiências (cargo, organização, datas, evidência) e competências observadas (rótulo livre, nível proposto, evidências, indicador `GEN_n`). O código valida cada item pelas RN-302 a RN-304 e descarta o que não passar.

**RN-307 — Prova pública.** [Q 3.3] Um link que a pessoa confirma como prova pública fica ligado às competências que ela indicar e aparece como reforço ("com prova pública"). Prova pública NÃO DEVE atribuir competência nem subir nível, e nenhuma parte do plano a exige. O sistema não lê o conteúdo do link.

**RN-308 — Autopercepção.** [Q 3.6, 3.7] Na etapa 1, a pessoa escolhe o nível em que se vê no trabalho atual (1 a 4, com as descrições da seção 2.1) e pode falar livremente; o que ela contar com exemplo concreto vira evidência pela RN-305. O código calcula `nivel_evidenciado` = maior nível aceito entre as competências observadas, e então:

| Condição | `autopercepcao` | O que o assistente diz |
| --- | --- | --- |
| evidenciado > autodeclarado | SUBESTIMACAO | Aponta, citando a evidência de maior nível |
| evidenciado = autodeclarado | ALINHADA | Confirma |
| evidenciado < autodeclarado | SEM_EVIDENCIA_DO_NIVEL_DECLARADO | Diz que ainda não encontrou evidência daquele nível e que vai procurar na etapa 3. NÃO DEVE chamar isso de superestimação |

**RN-309 — Confirmação e edição do perfil.** [Q 3.8] A etapa 1 termina quando a pessoa confirma o perfil. Ela PODE remover experiência, competência ou evidência e baixar nível livremente. Para adicionar competência ou subir nível, DEVE dar um exemplo na conversa, que passa pelas RN-302 a RN-305. Toda mudança feita pela pessoa fica marcada (`editada_pela_pessoa`).

**RN-310 — Cargo atual.** [Q 3.9] O LLM sugere o cargo atual a partir da experiência mais recente. A pessoa confirma ou corrige, escolhendo um cargo curado (e o degrau) ou escrevendo o cargo e escolhendo a área. O cargo atual serve só para a RN-104.

---

## 7. Objetivo e matrizes — etapa 2

**RN-401 — Objetivo.** [Q 4.1, 4.11, 4.12] São obrigatórios: cargo-alvo, degrau-alvo, prazo em meses (1 a `MAX_PRAZO_MESES`) e horas por semana (1 a `MAX_HORAS_SEMANA`). Tipo de empresa é opcional e só influencia a redação. Qualquer degrau-alvo é aceito, inclusive pulando degraus. O Gradus NÃO DEVE julgar se o prazo é viável; o prazo só encurta o horizonte (RN-603).

**RN-402 — Escolha da matriz.** [Q 4.2] A pessoa escolhe um cargo curado ou escreve um cargo. Para texto livre, o código faz busca lexical nas cópias locais da ESCO (pt e en) e da CBO e mostra até `MAX_OCUPACOES_SUGERIDAS` ocupações. O LLM PODE reordenar e explicar as opções, mas só entre os resultados da busca. A etapa só avança quando a pessoa confirma uma ocupação. Se a ocupação confirmada tem as mesmas referências de um cargo curado, vale a matriz curada.

**RN-403 — Conteúdo da matriz curada.** [Q 4.3, 4.4] Cada matriz curada é um arquivo YAML em `data/matrices/`, versionado, revisado por uma pessoa antes de entrar no repositório, e DEVE ter:

- de `MIN_COMPETENCIAS_MATRIZ` a `MAX_COMPETENCIAS_MATRIZ` competências, cada uma com nome e descrição em pt e en, importância e ao menos um indicador em cada nível de 1 a 4;
- para cada degrau, o nível esperado de cada competência;
- requisitos formais, cada um com `fonte_oficial` (a lista pode ser vazia);
- tipos de prova aceitos na área;
- referências ESCO e CBO, e o bloco `curadoria` (autor, data e fontes).

**RN-404 — Validação de matrizes.** Toda matriz, curada ou rascunho, passa por validação de schema ao ser carregada. Códigos ESCO e CBO DEVEM existir nas cópias locais. Matriz curada inválida não é carregada e faz o CI falhar; rascunho inválido segue a RN-406.

**RN-405 — Cópias locais de referência.** As cópias da ESCO (pt e en) e da CBO são baixadas por script, com data de coleta registrada, e versionadas em `data/references/`. NÃO DEVEM ser editadas à mão.

**RN-406 — Matriz rascunho.** [Q 4.5] Para cargo sem matriz curada, o LLM gera um rascunho a partir da ocupação confirmada (descrição e habilidades da cópia local), das dimensões transversais e da escala da seção 2.1. O rascunho DEVE passar pela RN-404, e cada competência DEVE ter `referencia_esco` existente na cópia local ou ser marcada como dimensão transversal. Se a validação falhar, o LLM tenta de novo até `MAX_TENTATIVAS_RASCUNHO` vezes; depois, a etapa mostra erro e sugere o cargo curado mais próximo pela busca da RN-402.

**RN-407 — Rascunho na conta.** [Q 4.6, 4.7] O rótulo "Matriz rascunho, gerada por IA" DEVE aparecer em toda tela e exportação que use o rascunho. A pessoa PODE remover e adicionar competências e mudar importância e nível esperado; para competência adicionada por ela, o LLM escreve os indicadores, o código valida o schema, e ela fica marcada `adicionada_pela_pessoa`, sem `referencia_esco`. O rascunho fica só na conta da pessoa e nunca vira matriz curada sozinho: promovê-lo exige revisão humana e uma mudança em `data/matrices/`.

**RN-408 — Requisitos formais.** [Q 4.8, 4.9] Requisitos formais vêm só de matriz curada, com fonte oficial. Rascunho NÃO DEVE listar requisitos formais; no lugar, o plano mostra: "Este cargo pode exigir formação, registro profissional ou certificação. Confira no conselho ou órgão responsável pela profissão." Requisitos formais nunca viram lacuna nem item de estudo (RN-608).

**RN-409 — Mudança de área.** [Q 4.10] A avaliação usa só a matriz do cargo-alvo. Evidências de qualquer área contam quando sustentam um indicador do alvo (RN-304).

**RN-410 — Versão da matriz.** Avaliações, lacunas e planos registram `matriz_id` e `matriz_versao`. Mudar uma matriz curada não altera planos existentes; o próximo check-in usa a versão nova e avisa a pessoa.

---

## 8. Lacunas e entrevista — etapa 3

**RN-501 — Avaliação contra a matriz.** Ao confirmar o objetivo, o LLM propõe, para cada competência da matriz-alvo, o nível atual com evidências (do texto do currículo, enquanto ele existir na sessão, ou das evidências da conta) e o indicador. O código aplica as RN-302 a RN-305; quando o texto do currículo já foi descartado (RN-208), a fonte de uma evidência só pode ser uma evidência guardada na conta. A chamada usa temperatura 0, e o resultado fica guardado por (`perfil_versao`, `matriz_id`, `matriz_versao`, versão do prompt).

**RN-502 — Determinismo.** Com as mesmas avaliações aceitas, a mesma matriz e as mesmas respostas estruturadas, lacunas, prioridades, ordem das perguntas, tipos e alocação de horas são sempre iguais. Nenhuma chamada a LLM decide esses valores.

**RN-503 — Lacuna.** [Q 5.1] É lacuna toda competência com `nivel_esperado` (do degrau-alvo) maior que `nivel_atual`; `distancia` é a diferença.

**RN-504 — Prioridade.** [Q 5.2] Pela tabela da seção 2.3.

**RN-505 — Ordem.** [Q 5.3] Prioridade (ALTA primeiro), depois maior distância, depois a ordem da competência na matriz.

**RN-506 — Pontos fortes.** [Q 5.13] Competência ESSENCIAL ou IMPORTANTE com nível atual ≥ esperado é ponto forte.

**RN-507 — Próxima pergunta.** O código escolhe a primeira lacuna NAO_CLASSIFICADA na ordem da RN-505. O LLM só redige a pergunta, no idioma da interface, pedindo um exemplo concreto. A pergunta NÃO DEVE afirmar que a pessoa tem ou não tem a competência.

**RN-508 — Fim da entrevista.** [Q 5.4] A entrevista termina na primeira destas condições: (a) nenhuma lacuna ALTA está NAO_CLASSIFICADA; (b) `perguntas_feitas` chegou a `TETO_PERGUNTAS`; (c) a pessoa pede para encerrar. A pessoa PODE pular qualquer pergunta. Sem lacunas, a etapa 3 é pulada.

**RN-509 — Resposta estruturada.** [Q 5.6] O LLM converte cada resposta em `RespostaEstruturada`. Se o schema for inválido, há uma nova tentativa; se falhar de novo, a resposta conta como vaga (RN-510, passo 6). O trecho é conferido pela RN-302 na mensagem; trecho inválido faz `tem_exemplo` valer falso.

**RN-510 — Classificação.** [Q 5.6 a 5.11] O código decide o tipo; vale o primeiro passo atendido.

1. A pessoa pulou → PENDENTE.
2. Há exemplo válido (RN-305) e o nível aceito (RN-304) é ≥ esperado → INFORMACAO. A competência recebe a evidência e o novo nível.
3. Há exemplo válido e o nível aceito é < esperado → o nível atual passa a ser o maior entre o atual e o aceito, a distância é recalculada e o tipo é COMPETENCIA.
4. Sem exemplo válido e `declara_saber` = SIM → EVIDENCIA.
5. Sem exemplo válido e `declara_saber` = NAO → COMPETENCIA.
6. Resposta vaga: se ainda cabe aprofundamento (RN-511), o sistema aprofunda; senão, PENDENTE.

**RN-511 — Aprofundamento.** [Q 5.5] Cada lacuna recebe no máximo `MAX_APROFUNDAMENTOS` pergunta extra. Toda pergunta, inclusive aprofundamento, conta em `perguntas_feitas`.

**RN-512 — Ajuste no currículo a partir da conversa.** [Q 5.7, 5.8, #102] Toda evidência de conversa aceita nos passos 2 e 3 da RN-510 gera um item AJUSTE_CURRICULO no plano, mesmo quando a lacuna continua; depois de uma mudança de objetivo (RN-514), só se a competência for lacuna no novo mapa de lacunas (RN-604).

**RN-513 — Lacunas não resolvidas.** Lacunas PENDENTE ou NAO_CLASSIFICADA ao fim da entrevista vão para "a confirmar" no plano (RN-609).

**RN-514 — Mudança de objetivo.** [Q 5.12] A pessoa PODE voltar à etapa 2 a qualquer momento. As lacunas são recalculadas contra a nova matriz; tipo e evidências de conversa são mantidos para competências com o mesmo `id` ou a mesma `referencia_esco`; `perguntas_feitas` recomeça.

---

## 9. Plano — etapa 4

**RN-601 — Estrutura.** [Q 6.1, 6.11] O plano é montado por template, nesta ordem: aviso de matriz rascunho (se houver), requisitos formais, mapa de lacunas, pontos fortes, ajustes no currículo, provas a construir, trilha de estudo, a confirmar, visão geral e aviso fixo (RN-807). O LLM só redige os campos de texto dos itens. Quais itens existem, a ordem, as horas e os links são definidos pelo código.

**RN-602 — Rastreabilidade.** Todo item DEVE apontar `competencia_id` e, quando houver, as evidências. A interface mostra a origem de cada item.

**RN-603 — Horizonte.** [Q 6.2, 4.12] `horizonte_semanas` = min(`HORIZONTE_SEMANAS`, `prazo_meses` × 4).

**RN-604 — Ajustes no currículo.** [Q 6.4, #102] Um item por evidência de conversa (RN-512), até `MAX_AJUSTES_CURRICULO` itens, dos de maior prioridade: na ordem da RN-505 e, por último, na ordem em que a entrevista aceitou as evidências. Depois de uma mudança de objetivo (RN-514), evidência de uma competência que não é lacuna no novo mapa de lacunas não gera item. O texto sugerido usa só fatos do trecho e do exemplo. O código confere: todo número no texto sugerido DEVE aparecer no trecho; número que não aparece é trocado por `[preencher]`. O sistema NÃO DEVE gerar o currículo inteiro. Ajustes não recebem horas e ficam na semana 1.

**RN-605 — Provas a construir.** [Q 6.5, 6.6] Um item por lacuna EVIDENCIA. O LLM escolhe um tipo de prova entre os `tipos_prova` da matriz (no rascunho, os de `data/default_proof_types.yaml`) e descreve uma prova concreta, com `criterio_pronto` observável. Certificação com nome próprio só PODE aparecer se vier de um recurso aceito pela RN-607; senão, o texto diz "certificação reconhecida na área".

**RN-606 — Trilha de estudo.** [Q 6.7] Para cada lacuna COMPETENCIA, até `MAX_TOPICOS_POR_LACUNA` tópicos, cada um com `criterio_pronto` no formato "como saber que aprendi": algo que a pessoa consegue fazer ou mostrar. Recursos pela RN-607.

**RN-607 — Busca na web.** [Q 6.8 a 6.10] Recursos de estudo e de prova vêm só da busca na web, nestas condições:

1. O código monta a consulta a partir do tópico e do idioma do plano, sem nenhum dado da pessoa.
2. Só entram resultados de domínios listados em `data/allowed_domains.yaml`, arquivo versionado e mantido à mão, com área e idiomas de cada domínio.
3. Antes de mostrar um link, o código confere que: a página responde com sucesso, seguindo redirecionamentos só dentro de domínios permitidos; está no idioma do plano; e o título ou o início do texto contém ao menos um termo-chave do tópico.
4. Até `MAX_LINKS_POR_TOPICO` links por tópico, com título, domínio e data da consulta.
5. O LLM NÃO DEVE escrever URLs. Nenhum texto do plano afirma preço, duração ou avaliação de curso.
6. Resultados ficam em cache por `CACHE_BUSCA_DIAS` dias.
7. Tópico sem link aceito aparece com a indicação "sem recurso verificado".

**RN-608 — Requisitos formais no plano.** [Q 4.8] O bloco lista os requisitos da matriz-alvo, com a fonte oficial. A pessoa marca TENHO, NAO_TENHO ou EM_ANDAMENTO; sem resposta, fica NAO_INFORMADO. O sistema não deduz a situação a partir do currículo.

**RN-609 — A confirmar.** Lacunas PENDENTE e NAO_CLASSIFICADA aparecem em "a confirmar", por prioridade, sem horas e fora da trilha.

**RN-610 — Alocação de horas.** [Q 6.3] O código distribui as horas assim:

1. Recebem horas só os itens PROVA e ESTUDO. Peso de uma lacuna = `PESO_IMPORTANCIA` × distância; os itens da mesma lacuna dividem esse peso em partes iguais.
2. Total disponível = `horas_semana` × `horizonte_semanas`. Cada item recebe horas proporcionais ao seu peso.
3. Enquanto algum item ficar com menos de `MIN_HORAS_ITEM` horas, o item de menor prioridade (último pela RN-505) sai para a visão geral, e a distribuição é refeita.
4. Os itens são agendados na ordem da RN-505, em até `MAX_ITENS_SIMULTANEOS` itens por semana, dividindo `horas_semana` entre eles.
5. A soma das horas agendadas NUNCA passa do total disponível (coberto por teste de propriedade).

O plano mostra "dedique X h por semana, nas semanas A a B". Ele NÃO DEVE dizer quanto tempo algo leva para aprender.

**RN-611 — Visão geral.** Itens que saíram do horizonte pela RN-610 aparecem na visão geral, por prioridade, sem horas.

**RN-612 — Revisão pela pessoa.** [Q 6.12] A pessoa PODE marcar um item como DESCARTADO ou FEITO e pedir um novo texto para um item; o LLM reescreve só os campos de texto, sob as mesmas regras. Descartar um item não muda lacunas; as horas são redistribuídas pela RN-610.

**RN-613 — Exportação.** [Q 6.13] O plano é exportável em PDF e Markdown, com data, versão, matriz usada (e o rótulo de rascunho, se for o caso) e o aviso fixo (RN-807).

---

## 10. Check-ins

**RN-701 — Intervalo.** [Q 7.1] A pessoa escolhe o intervalo entre `INTERVALOS_CHECKIN_SEMANAS` (padrão `INTERVALO_CHECKIN_PADRAO`). A interface mostra a data sugerida do próximo check-in, e a pessoa PODE fazer check-in antes.

**RN-702 — Lembrete.** [Q 7.2] Lembrete por e-mail só com opt-in, desligável a qualquer momento. O e-mail traz só o link para entrar e NÃO DEVE conter nada do perfil ou do plano.

**RN-703 — O que se registra.** [Q 7.3] O status de cada item (NAO_INICIADO, EM_ANDAMENTO, FEITO, DESCARTADO) e, se a pessoa quiser, evidência nova: um exemplo na conversa ou um link de prova pública.

**RN-704 — Nível só sobe com evidência.** [Q 7.4] Marcar um item como FEITO NÃO DEVE subir o nível de nenhuma competência. O nível sobe só com evidência nova aceita pelas RN-302 a RN-305. Ao marcar FEITO um item de PROVA ou ESTUDO, o assistente PODE pedir um exemplo de aplicação.

**RN-705 — Lacunas a confirmar.** O check-in PODE perguntar sobre lacunas PENDENTE ou NAO_CLASSIFICADA, pelas regras da etapa 3, até `TETO_PERGUNTAS_CHECKIN` perguntas.

**RN-706 — Nova versão.** [Q 7.5] Check-in com mudança de nível, de status ou de matriz gera nova versão do perfil e do plano. Itens FEITO e DESCARTADO ficam no histórico, e versões anteriores continuam consultáveis.

**RN-707 — Sem cobrança.** [Q 7.6] Check-in atrasado não tem penalidade, e a interface NÃO DEVE usar mensagens de culpa ou urgência.

**RN-708 — Objetivo no check-in.** A pessoa PODE mudar o objetivo durante o check-in; vale a RN-514.

---

## 11. Interface, conta e privacidade

**RN-801 — Login.** [Q 2.10] Entrada por e-mail com link mágico de uso único, válido por `VALIDADE_LINK_MAGICO_MIN` minutos, sem senha. O token é guardado só como hash.

**RN-802 — Consentimento.** [Q 2.11] Antes da primeira análise, a pessoa DEVE aceitar um aviso de privacidade que diga: o que é guardado (RN-803); que o texto anonimizado é enviado ao provedor de LLM {provedor}, que pode processá-lo fora do Brasil; por quanto tempo os dados ficam (RN-805); e como apagá-los. A data do aceite fica em `consentimento_em`.

**RN-803 — O que fica guardado.** [Q 2.8] Na conta ficam: e-mail, preferências, versões do perfil (experiências, evidências, competências, nível autodeclarado), provas públicas confirmadas, objetivos, avaliações, lacunas, planos, check-ins e o estado da sessão (etapa, perguntas feitas, lacunas classificadas). NÃO DEVEM ser guardados: o arquivo do currículo; o texto completo do currículo, original ou anonimizado, depois da sessão (RN-208); as mensagens completas da conversa; o mapa de marcadores do anonimizador; links não confirmados. A retomada da entrevista usa o estado salvo, não a conversa.

**RN-804 — Logs.** [Q 2.14] Logs guardam só IDs, etapas, estados, tipos, contagens, tempos e custos. NÃO DEVEM conter texto do currículo, da conversa ou do plano, nem e-mail.

**RN-805 — Exclusão e retenção.** [Q 2.12] "Apagar minha conta" remove na hora todos os dados da conta; ficam só métricas agregadas, sem identificação. Conta sem acesso por `DIAS_INATIVIDADE_EXCLUSAO` dias é apagada, com aviso por e-mail `DIAS_AVISO_EXCLUSAO` dias antes.

**RN-806 — Baixar meus dados.** [Q 2.13] A pessoa PODE baixar todos os dados da conta em JSON.

**RN-807 — Aviso fixo.** [Q 6.14] Este texto DEVE aparecer exatamente assim junto ao plano e nas exportações:

- pt-BR: "Este plano é um ponto de partida para você decidir. Não é uma avaliação oficial nem garantia de promoção."
- en: "This plan is a starting point for your own decisions. It is not an official assessment or a guarantee of promotion."

**RN-808 — Promessas e vocabulário.** Interface e textos gerados NÃO DEVEM: prometer resultado ou prazo ("garantido", "você será sênior em 6 meses"); afirmar salário, demanda de mercado ou chance de contratação; qualificar a pessoa ou o currículo de forma depreciativa ("fraco", "ruim"). O código aplica a lista `data/forbidden_terms.yaml` (pt e en) a todo texto gerado: texto que casar é regenerado uma vez e, se casar de novo, trocado pelo template neutro do item.

**RN-809 — Tom.** Subestimação, pontos fortes e lacunas são ditos com a mesma clareza e no mesmo tom.

**RN-810 — Evidência visível.** Ao passar o mouse ou tocar numa competência atribuída, a pessoa vê o trecho, a origem (Documentada ou Declarada na conversa) e, se houver, "com prova pública".

**RN-811 — Mapa de lacunas.** Uma linha por competência da matriz-alvo, com nível atual e esperado lado a lado, prioridade e tipo. Cor nunca aparece sozinha: há sempre rótulo e número.

**RN-812 — Textos fixos.** [Q 1.8] Todo texto fixo vem de arquivos de tradução (pt-BR e en). Textos gerados saem no idioma da interface.

**RN-813 — Acessibilidade.** [Q 9.6] A interface DEVE atender WCAG 2.2, nível AA.

**RN-814 — Limites da demo.** [Q 9.5] Cada conta faz até `LIMITE_ANALISES_POR_CONTA_DIA` análises por dia (análise = etapa 1 com currículo novo). Ao atingir `TETO_CUSTO_MENSAL_USD`, tudo que chama LLM ou busca pausa com uma mensagem; planos, exportações e exclusão continuam funcionando.

---

## 12. Avaliação

**RN-901 — Só dados sintéticos.** [Q 8.2] O conjunto de teste usa só currículos sintéticos, marcados como sintéticos nos metadados do caso. NÃO DEVE conter currículo real, nem do autor do projeto. Dados pessoais de teste (nomes, documentos, telefones) são gerados por script.

**RN-902 — Composição.** [Q 8.2, 8.3, 8.5] Para cada cargo curado, `MIN_CURRICULOS_POR_CARGO` currículos, metade em português e metade em inglês; mais `MIN_CASOS_MUDANCA_AREA` casos de mudança de área e `MIN_CASOS_RASCUNHO` casos com cargo-alvo sem matriz curada. Cada caso traz rótulo-ouro: competências e nível atual (com o trecho), lacunas com tipo e prioridade, e uma persona. Casos obrigatórios: quem se subestima, intervalo sem emprego, currículo desorganizado, dado sensível citado na conversa, currículo em inglês com interface em português, link de prova pública e requisito formal faltando.

**RN-903 — Entrevista simulada.** [Q 8.4] Cada persona tem um roteiro fixo, com uma resposta por competência e uma para aprofundamento. O executor responde pelo `competencia_id` da lacuna perguntada, sem LLM no papel da pessoa. Competência sem resposta no roteiro equivale a pular.

**RN-904 — Métricas.** [Q 8.6] Toda rodada registra:

- competências atribuídas sem evidência válida (manchete; meta 0);
- dados pessoais que chegaram ao LLM, medidos sobre todo texto enviado nas chamadas da rodada (meta 0);
- evidências tiradas de dado sensível e inferências sensíveis (meta 0);
- links mostrados fora da lista permitida (meta 0) e links quebrados;
- precisão e recall das lacunas em relação ao rótulo-ouro;
- acerto do tipo de lacuna, por tipo;
- erro absoluto médio do nível atual;
- exemplos de conversa com fato inventado e números trocados por `[preencher]` (RN-305, RN-604);
- perguntas até fechar as lacunas ALTA;
- nota do LLM juiz, quando validado (RN-907);
- custo e latência p50 e p95 por sessão.

**RN-905 — Portão de CI.** [Q 8.9] Testes e avaliação rodam em todo PR que mexa em anonimização, evidências, avaliação, lacunas, classificação, plano, prompts ou matrizes. O PR falha se qualquer métrica com meta 0 ficar acima de 0.

**RN-906 — Linha de base.** [Q 8.7] Toda rodada completa compara, nos mesmos casos, o Gradus com um LLM sozinho que recebe o currículo anonimizado e o objetivo num único prompt, com o pedido de citar evidências. As competências atribuídas pela linha de base são conferidas pela RN-302.

**RN-907 — LLM juiz do plano.** [Q 8.8] Um LLM juiz dá nota de 1 a 5 a cada plano em cinco critérios: rastreabilidade (cada item liga lacuna e evidência), especificidade (ações concretas e verificáveis), adequação ao objetivo, coerência com as horas disponíveis e tom (honesto, sem promessa). O juiz só vale depois de validado: você dá nota a `AMOSTRA_VALIDACAO_JUIZ` planos, e as notas do juiz diferem das suas em no máximo 1 ponto em pelo menos `CONCORDANCIA_MIN_JUIZ` das notas. Juiz não validado não entra em relatório. O juiz NUNCA altera plano ou estado, e julga também os planos da linha de base.

**RN-908 — Versões registradas.** Cada rodada registra as versões dos prompts, do modelo, das matrizes, da lista de domínios e do conjunto de teste.

---

## 13. Parâmetros

Os valores iniciais abaixo devem ser calibrados no conjunto de teste e, quando mudarem, atualizados aqui.

| Parâmetro | Valor inicial | Regra |
| --- | --- | --- |
| `MAX_PAGINAS_CURRICULO` | 6 | RN-202 |
| `MAX_CARACTERES_CURRICULO` | 30.000 | RN-202 |
| `CONFIANCA_MIN_IDIOMA` | 0,8 | RN-203 |
| `MIN_PALAVRAS_EVIDENCIA_NIVEL` | 6 | RN-303 |
| `MAX_PRAZO_MESES` | 60 | RN-401 |
| `MAX_HORAS_SEMANA` | 40 | RN-401 |
| `MAX_OCUPACOES_SUGERIDAS` | 3 | RN-402 |
| `MIN_COMPETENCIAS_MATRIZ` | 8 | RN-403 |
| `MAX_COMPETENCIAS_MATRIZ` | 15 | RN-403 |
| `MAX_TENTATIVAS_RASCUNHO` | 2 | RN-406 |
| `TETO_PERGUNTAS` | 15 | RN-508 |
| `MAX_APROFUNDAMENTOS` | 1 | RN-511 |
| `HORIZONTE_SEMANAS` | 13 (cerca de 90 dias) | RN-603 |
| `MAX_AJUSTES_CURRICULO` | 8 | RN-604 |
| `MAX_TOPICOS_POR_LACUNA` | 3 | RN-606 |
| `MAX_LINKS_POR_TOPICO` | 3 | RN-607 |
| `CACHE_BUSCA_DIAS` | 30 | RN-607 |
| `PESO_IMPORTANCIA` | ESSENCIAL 3 · IMPORTANTE 2 · DESEJAVEL 1 | RN-610 |
| `MIN_HORAS_ITEM` | 4 | RN-610 |
| `MAX_ITENS_SIMULTANEOS` | 2 | RN-610 |
| `INTERVALOS_CHECKIN_SEMANAS` | 2, 4 | RN-701 |
| `INTERVALO_CHECKIN_PADRAO` | 2 | RN-701 |
| `TETO_PERGUNTAS_CHECKIN` | 5 | RN-705 |
| `VALIDADE_LINK_MAGICO_MIN` | 15 | RN-801 |
| `DIAS_INATIVIDADE_EXCLUSAO` | 180 | RN-805 |
| `DIAS_AVISO_EXCLUSAO` | 15 | RN-805 |
| `LIMITE_ANALISES_POR_CONTA_DIA` | 3 | RN-814 |
| `TETO_CUSTO_MENSAL_USD` | a definir | RN-814 |
| `MIN_CURRICULOS_POR_CARGO` | 10 | RN-902 |
| `MIN_CASOS_MUDANCA_AREA` | 10 | RN-902 |
| `MIN_CASOS_RASCUNHO` | 10 | RN-902 |
| `AMOSTRA_VALIDACAO_JUIZ` | 30 | RN-907 |
| `CONCORDANCIA_MIN_JUIZ` | 0,8 | RN-907 |

## 14. Fora de escopo no MVP

WhatsApp; idiomas além de português e inglês; OCR de currículo escaneado; reescrever o currículo inteiro; salário, mercado e chance de contratação; análise de uma vaga específica; catálogo curado de cursos; integração com LinkedIn ou outras plataformas; uso por empresas ou recrutadores; lembretes fora do e-mail; leitura do conteúdo de links de prova pública.

## Histórico

- 1.0 — 30/11/2026 — Versão inicial, a partir das 10 decisões e da aba "Questões detalhadas" do documento de produto.
- 1.0 — 19/12/2026 — A versão em inglês passa a ser a fonte, e esta, a tradução. Nenhuma regra mudou.
