# Glossário: regras ↔ código

[English](glossary.md)

As regras de negócio têm a fonte em inglês, em [`docs/business-rules.md`](business-rules.md), que já usa os nomes do código, e uma tradução em português, [`docs/regras-de-negocio.md`](regras-de-negocio.md), que usa nomes em português. Este glossário liga cada nome que a versão em português define ao nome usado no código (e na versão em inglês): entidades e campos (seção 4), valores de enum (seções 2 e 4) e parâmetros (seção 13). IDs de regra (`RN-xxx`), IDs de dados (`TEC_DEV`, `GEN_1`) e os marcadores do anonimizador (`[NOME]`, `[LINK_n]`, seção 5) não são traduzidos.

As tabelas de identificadores são iguais nas duas versões deste arquivo, e os testes as conferem contra as regras e o código (`backend/tests/test_glossary.py`). Quando uma regra ganhar um nome, acrescente a linha nas duas versões. Nomes criados pelo código que as regras não citam (por exemplo `Event` ou `MatrixErrorCode`) não entram aqui.

## Termos

| Regras (pt-BR) | Código (en) |
| --- | --- |
| Cargo | role |
| Degrau | rung |
| Matriz | matrix |
| Competência | competency |
| Nível | level |
| Indicador | indicator |
| Dimensões transversais | cross-cutting dimensions |
| Evidência | evidence |
| Trecho | excerpt |
| Prova pública | public proof |
| Lacuna | gap |
| Distância | distance |
| Requisito formal | formal requirement |
| Transição | transition |
| Texto anonimizado | anonymized text |
| Sessão | session |
| Etapa | stage |
| Currículo | resume |
| Objetivo | goal |
| Entrevista | interview |
| Aprofundamento | follow-up |
| Plano | plan |
| Ponto forte | strength |
| Autopercepção | self-perception |
| Curadoria, curada | curation, curated |
| Rascunho | draft |
| Check-in | check-in |

## Entidades e campos (seção 4)

| Regras (pt-BR) | Código (en) |
| --- | --- |
| `Conta` | `Account` |
| `Conta.idioma_interface` | `Account.interface_language` |
| `Conta.consentimento_em` | `Account.consented_at` |
| `Conta.lembrete_email` | `Account.email_reminder` |
| `Conta.intervalo_checkin_semanas` | `Account.checkin_interval_weeks` |
| `Conta.criada_em` | `Account.created_at` |
| `Conta.ultimo_acesso_em` | `Account.last_access_at` |
| `Perfil` | `Profile` |
| `Perfil.conta_id` | `Profile.account_id` |
| `Perfil.versao` | `Profile.version` |
| `Perfil.idioma_curriculo` | `Profile.resume_language` |
| `Perfil.cargo_atual` | `Profile.current_role` |
| `Perfil.experiencias` | `Profile.experiences` |
| `Perfil.competencias_observadas` | `Profile.observed_competencies` |
| `Perfil.provas_publicas` | `Profile.public_proofs` |
| `Perfil.nivel_autodeclarado` | `Profile.self_reported_level` |
| `Perfil.nivel_evidenciado` | `Profile.evidenced_level` |
| `Perfil.autopercepcao` | `Profile.self_perception` |
| `CargoAtual` | `CurrentRole` |
| `CargoAtual.matriz_id` | `CurrentRole.matrix_id` |
| `CargoAtual.degrau_id` | `CurrentRole.rung_id` |
| `CargoAtual.texto` | `CurrentRole.text` |
| `Experiencia` | `Experience` |
| `Experiencia.cargo` | `Experience.role` |
| `Experiencia.organizacao` | `Experience.organization` |
| `Experiencia.inicio` | `Experience.start` |
| `Experiencia.fim` | `Experience.end` |
| `Experiencia.evidencia_id` | `Experience.evidence_id` |
| `Evidencia` | `Evidence` |
| `Evidencia.origem` | `Evidence.origin` |
| `Evidencia.trecho` | `Evidence.excerpt` |
| `Evidencia.fonte_id` | `Evidence.source_id` |
| `Evidencia.inicio` | `Evidence.start` |
| `Evidencia.fim` | `Evidence.end` |
| `Evidencia.exemplo` | `Evidence.example` |
| `ExemploConcreto` | `ConcreteExample` |
| `ExemploConcreto.situacao` | `ConcreteExample.situation` |
| `ExemploConcreto.acao` | `ConcreteExample.action` |
| `ExemploConcreto.resultado` | `ConcreteExample.result` |
| `ExemploConcreto.contexto` | `ConcreteExample.context` |
| `CompetenciaObservada` | `ObservedCompetency` |
| `CompetenciaObservada.rotulo` | `ObservedCompetency.label` |
| `CompetenciaObservada.nivel` | `ObservedCompetency.level` |
| `CompetenciaObservada.evidencia_ids` | `ObservedCompetency.evidence_ids` |
| `CompetenciaObservada.indicador_id` | `ObservedCompetency.indicator_id` |
| `CompetenciaObservada.editada_pela_pessoa` | `ObservedCompetency.edited_by_person` |
| `ProvaPublica` | `PublicProof` |
| `ProvaPublica.tipo` | `PublicProof.kind` |
| `ProvaPublica.competencia_ids` | `PublicProof.competency_ids` |
| `Matriz` | `Matrix` |
| `Matriz.versao` | `Matrix.version` |
| `Matriz.fonte` | `Matrix.source` |
| `Matriz.cargo` | `Matrix.role` |
| `Matriz.referencias` | `Matrix.references` |
| `Matriz.referencias.sistema` | `ExternalReference.system` |
| `Matriz.referencias.codigo_ou_url` | `ExternalReference.code_or_url` |
| `Matriz.degraus` | `Matrix.rungs` |
| `Matriz.competencias` | `Matrix.competencies` |
| `Matriz.requisitos_formais` | `Matrix.formal_requirements` |
| `Matriz.tipos_prova` | `Matrix.proof_types` |
| `Matriz.curadoria` | `Matrix.curation` |
| `Matriz.curadoria.autor` | `Curation.author` |
| `Matriz.curadoria.data` | `Curation.reviewed_on` |
| `Matriz.curadoria.fontes` | `Curation.sources` |
| `Competencia` | `Competency` |
| `Competencia.nome` | `Competency.name` |
| `Competencia.descricao` | `Competency.description` |
| `Competencia.importancia` | `Competency.importance` |
| `Competencia.indicadores` | `Competency.indicators` |
| `Competencia.referencia_esco` | `Competency.esco_reference` |
| `Competencia.adicionada_pela_pessoa` | `Competency.added_by_person` |
| `Indicador` | `Indicator` |
| `Indicador.texto` | `Indicator.text` |
| `Degrau` | `Rung` |
| `Degrau.nome` | `Rung.name` |
| `Degrau.ordem` | `Rung.order` |
| `Degrau.nivel_esperado` | `Rung.expected_level` |
| `RequisitoFormal` | `FormalRequirement` |
| `RequisitoFormal.tipo` | `FormalRequirement.kind` |
| `RequisitoFormal.descricao` | `FormalRequirement.description` |
| `RequisitoFormal.fonte_oficial` | `FormalRequirement.official_source` |
| `TipoProva` | `ProofType` |
| `TipoProva.nome` | `ProofType.name` |
| `TipoProva.descricao` | `ProofType.description` |
| `Objetivo` | `Goal` |
| `Objetivo.matriz_id` | `Goal.matrix_id` |
| `Objetivo.matriz_versao` | `Goal.matrix_version` |
| `Objetivo.degrau_id` | `Goal.rung_id` |
| `Objetivo.prazo_meses` | `Goal.deadline_months` |
| `Objetivo.horas_semana` | `Goal.weekly_hours` |
| `Objetivo.tipo_empresa` | `Goal.company_type` |
| `Objetivo.tipo_transicao` | `Goal.transition_type` |
| `AvaliacaoCompetencia` | `CompetencyAssessment` |
| `AvaliacaoCompetencia.competencia_id` | `CompetencyAssessment.competency_id` |
| `AvaliacaoCompetencia.nivel_atual` | `CompetencyAssessment.current_level` |
| `AvaliacaoCompetencia.evidencia_ids` | `CompetencyAssessment.evidence_ids` |
| `AvaliacaoCompetencia.indicador_id` | `CompetencyAssessment.indicator_id` |
| `AvaliacaoCompetencia.com_prova_publica` | `CompetencyAssessment.has_public_proof` |
| `AvaliacaoCompetencia.editada_pela_pessoa` | `CompetencyAssessment.edited_by_person` |
| `Lacuna` | `Gap` |
| `Lacuna.competencia_id` | `Gap.competency_id` |
| `Lacuna.nivel_atual` | `Gap.current_level` |
| `Lacuna.nivel_esperado` | `Gap.expected_level` |
| `Lacuna.distancia` | `Gap.distance` |
| `Lacuna.importancia` | `Gap.importance` |
| `Lacuna.prioridade` | `Gap.priority` |
| `Lacuna.ordem` | `Gap.order` |
| `Lacuna.tipo` | `Gap.kind` |
| `Lacuna.aprofundamentos` | `Gap.follow_ups` |
| `RespostaEstruturada` | `StructuredAnswer` |
| `RespostaEstruturada.competencia_id` | `StructuredAnswer.competency_id` |
| `RespostaEstruturada.trecho` | `StructuredAnswer.excerpt` |
| `RespostaEstruturada.tem_exemplo` | `StructuredAnswer.has_example` |
| `RespostaEstruturada.exemplo` | `StructuredAnswer.example` |
| `RespostaEstruturada.nivel_proposto` | `StructuredAnswer.proposed_level` |
| `RespostaEstruturada.indicador_id` | `StructuredAnswer.indicator_id` |
| `RespostaEstruturada.declara_saber` | `StructuredAnswer.knowledge_claim` |
| `Plano` | `Plan` |
| `Plano.conta_id` | `Plan.account_id` |
| `Plano.versao` | `Plan.version` |
| `Plano.criado_em` | `Plan.created_at` |
| `Plano.objetivo` | `Plan.goal` |
| `Plano.matriz_id` | `Plan.matrix_id` |
| `Plano.matriz_versao` | `Plan.matrix_version` |
| `Plano.perfil_versao` | `Plan.profile_version` |
| `Plano.horizonte_semanas` | `Plan.horizon_weeks` |
| `Plano.requisitos` | `Plan.requirements` |
| `Plano.requisitos.requisito_id` | `PlanRequirement.requirement_id` |
| `Plano.requisitos.situacao` | `PlanRequirement.status` |
| `Plano.pontos_fortes` | `Plan.strengths` |
| `Plano.itens` | `Plan.items` |
| `Plano.a_confirmar` | `Plan.to_confirm` |
| `Plano.visao_geral` | `Plan.overview` |
| `Plano.matriz_rascunho` | `Plan.draft_matrix` |
| `Plano.idioma` | `Plan.language` |
| `Plano.versoes_prompts` | `Plan.prompt_versions` |
| `ItemPlano` | `PlanItem` |
| `ItemPlano.tipo` | `PlanItem.kind` |
| `ItemPlano.competencia_id` | `PlanItem.competency_id` |
| `ItemPlano.evidencia_ids` | `PlanItem.evidence_ids` |
| `ItemPlano.texto` | `PlanItem.text` |
| `ItemPlano.criterio_pronto` | `PlanItem.done_criterion` |
| `ItemPlano.horas_semana` | `PlanItem.weekly_hours` |
| `ItemPlano.semana_inicio` | `PlanItem.start_week` |
| `ItemPlano.semana_fim` | `PlanItem.end_week` |
| `ItemPlano.recursos` | `PlanItem.resources` |
| `ItemPlano.status` | `PlanItem.status` |
| `ItemPlano.tipo_prova_id` | `PlanItem.proof_type_id` |
| `ItemPlano.texto_neutro` | `PlanItem.neutral_text` |
| `Recurso` | `Resource` |
| `Recurso.titulo` | `Resource.title` |
| `Recurso.dominio` | `Resource.domain` |
| `Recurso.idioma` | `Resource.language` |
| `Recurso.consultado_em` | `Resource.accessed_on` |
| `CheckIn` | `CheckIn` |
| `CheckIn.plano_id` | `CheckIn.plan_id` |
| `CheckIn.data` | `CheckIn.held_on` |
| `CheckIn.status_itens` | `CheckIn.item_statuses` |
| `CheckIn.evidencia_ids_novas` | `CheckIn.new_evidence_ids` |
| `CheckIn.plano_gerado_id` | `CheckIn.generated_plan_id` |
| `Sessao` | `Session` |
| `Sessao.conta_id` | `Session.account_id` |
| `Sessao.etapa` | `Session.stage` |
| `Sessao.perguntas_feitas` | `Session.questions_asked` |

## Valores de enum (seções 2 e 4)

Cada valor aparece uma vez por enum. No código, o nome e o valor do membro são o mesmo texto.

| Regras (pt-BR) | Código (en) |
| --- | --- |
| `PT_BR` | `PT_BR` |
| `EN` | `EN` |
| `PT` | `PT` |
| `TECNOLOGIA` | `TECHNOLOGY` |
| `ENFERMAGEM` | `NURSING` |
| `OUTRA` | `OTHER` |
| `ESSENCIAL` | `ESSENTIAL` |
| `IMPORTANTE` | `IMPORTANT` |
| `DESEJAVEL` | `DESIRABLE` |
| `ALTA` | `HIGH` |
| `MEDIA` | `MEDIUM` |
| `BAIXA` | `LOW` |
| `INFORMACAO` | `INFORMATION` |
| `EVIDENCIA` | `EVIDENCE` |
| `COMPETENCIA` | `COMPETENCY` |
| `PENDENTE` | `PENDING` |
| `NAO_CLASSIFICADA` | `UNCLASSIFIED` |
| `CURRICULO` | `RESUME` |
| `CONVERSA` | `CONVERSATION` |
| `TRABALHO` | `WORK` |
| `ESTAGIO` | `INTERNSHIP` |
| `VOLUNTARIADO` | `VOLUNTEERING` |
| `PROJETO_PROPRIO` | `PERSONAL_PROJECT` |
| `CURSO` | `COURSE` |
| `OUTRO` | `OTHER` |
| `SIM` | `YES` |
| `NAO` | `NO` |
| `INDEFINIDO` | `UNDETERMINED` |
| `ALINHADA` | `ALIGNED` |
| `SUBESTIMACAO` | `UNDERESTIMATION` |
| `SEM_EVIDENCIA_DO_NIVEL_DECLARADO` | `NO_EVIDENCE_OF_STATED_LEVEL` |
| `SUBIR_NIVEL` | `LEVEL_UP` |
| `MUDANCA_FUNCAO` | `ROLE_CHANGE` |
| `MUDANCA_AREA` | `AREA_CHANGE` |
| `OBJETIVO` | `GOAL` |
| `LACUNAS` | `GAPS` |
| `PLANO` | `PLAN` |
| `CHECKIN` | `CHECKIN` |
| `CONCLUIDA` | `COMPLETED` |
| `CURADA` | `CURATED` |
| `RASCUNHO` | `DRAFT` |
| `ESCO` | `ESCO` |
| `CBO` | `CBO` |
| `QBQ` | `QBQ` |
| `ESCADA_PUBLICADA` | `PUBLISHED_LADDER` |
| `FORMACAO` | `EDUCATION` |
| `REGISTRO_PROFISSIONAL` | `PROFESSIONAL_REGISTRATION` |
| `CERTIFICACAO_OBRIGATORIA` | `MANDATORY_CERTIFICATION` |
| `REPOSITORIO` | `REPOSITORY` |
| `PUBLICACAO` | `PUBLICATION` |
| `CURRICULO_ACADEMICO` | `ACADEMIC_CV` |
| `PORTFOLIO` | `PORTFOLIO` |
| `AJUSTE_CURRICULO` | `RESUME_ADJUSTMENT` |
| `PROVA` | `PROOF` |
| `ESTUDO` | `STUDY` |
| `TENHO` | `HAVE` |
| `NAO_TENHO` | `DO_NOT_HAVE` |
| `EM_ANDAMENTO` | `IN_PROGRESS` |
| `NAO_INFORMADO` | `NOT_PROVIDED` |
| `NAO_INICIADO` | `NOT_STARTED` |
| `FEITO` | `DONE` |
| `DESCARTADO` | `DISCARDED` |

`CURRICULO` é tanto origem de evidência (`EvidenceOrigin.RESUME`) quanto etapa da sessão (`SessionStage.RESUME`); `OUTRA` e `OUTRO` viram `OTHER`.

## Parâmetros (seção 13)

No código, o parâmetro é um campo de `Parameters` (`backend/src/gradus/config.py`) em minúsculas e uma variável de ambiente em maiúsculas.

| Regras (pt-BR) | Código (en) |
| --- | --- |
| `MAX_PAGINAS_CURRICULO` | `MAX_RESUME_PAGES` |
| `MAX_CARACTERES_CURRICULO` | `MAX_RESUME_CHARACTERS` |
| `CONFIANCA_MIN_IDIOMA` | `MIN_LANGUAGE_CONFIDENCE` |
| `MIN_PALAVRAS_EVIDENCIA_NIVEL` | `MIN_EVIDENCE_WORDS_FOR_LEVEL` |
| `MAX_PRAZO_MESES` | `MAX_DEADLINE_MONTHS` |
| `MAX_HORAS_SEMANA` | `MAX_WEEKLY_HOURS` |
| `MAX_OCUPACOES_SUGERIDAS` | `MAX_SUGGESTED_OCCUPATIONS` |
| `MIN_COMPETENCIAS_MATRIZ` | `MIN_MATRIX_COMPETENCIES` |
| `MAX_COMPETENCIAS_MATRIZ` | `MAX_MATRIX_COMPETENCIES` |
| `MAX_TENTATIVAS_RASCUNHO` | `MAX_DRAFT_ATTEMPTS` |
| `TETO_PERGUNTAS` | `MAX_QUESTIONS` |
| `MAX_APROFUNDAMENTOS` | `MAX_FOLLOW_UPS` |
| `HORIZONTE_SEMANAS` | `HORIZON_WEEKS` |
| `MAX_AJUSTES_CURRICULO` | `MAX_RESUME_ADJUSTMENTS` |
| `MAX_TOPICOS_POR_LACUNA` | `MAX_TOPICS_PER_GAP` |
| `MAX_LINKS_POR_TOPICO` | `MAX_LINKS_PER_TOPIC` |
| `CACHE_BUSCA_DIAS` | `SEARCH_CACHE_DAYS` |
| `PESO_IMPORTANCIA` | `IMPORTANCE_WEIGHT` |
| `MIN_HORAS_ITEM` | `MIN_ITEM_HOURS` |
| `MAX_ITENS_SIMULTANEOS` | `MAX_CONCURRENT_ITEMS` |
| `INTERVALOS_CHECKIN_SEMANAS` | `CHECKIN_INTERVALS_WEEKS` |
| `INTERVALO_CHECKIN_PADRAO` | `DEFAULT_CHECKIN_INTERVAL` |
| `TETO_PERGUNTAS_CHECKIN` | `MAX_CHECKIN_QUESTIONS` |
| `VALIDADE_LINK_MAGICO_MIN` | `MAGIC_LINK_VALIDITY_MINUTES` |
| `DIAS_INATIVIDADE_EXCLUSAO` | `INACTIVITY_DELETION_DAYS` |
| `DIAS_AVISO_EXCLUSAO` | `DELETION_NOTICE_DAYS` |
| `LIMITE_ANALISES_POR_CONTA_DIA` | `MAX_ANALYSES_PER_ACCOUNT_DAY` |
| `TETO_CUSTO_MENSAL_USD` | `MAX_MONTHLY_COST_USD` |
| `MIN_CURRICULOS_POR_CARGO` | `MIN_RESUMES_PER_ROLE` |
| `MIN_CASOS_MUDANCA_AREA` | `MIN_AREA_CHANGE_CASES` |
| `MIN_CASOS_RASCUNHO` | `MIN_DRAFT_CASES` |
| `AMOSTRA_VALIDACAO_JUIZ` | `JUDGE_VALIDATION_SAMPLE` |
| `CONCORDANCIA_MIN_JUIZ` | `MIN_JUDGE_AGREEMENT` |

Os pesos de `IMPORTANCE_WEIGHT` usam os nomes do código: `ESSENTIAL=3,IMPORTANT=2,DESIRABLE=1`.
