# CLAUDE.md — Gradus

## O projeto

**Gradus**: plano de carreira com IA. Repositório `gradus-ai-career-planner`; pacote Python `gradus`.

Projeto de portfólio, sem usuários de teste, mas com demo pública e login. A pessoa envia o currículo, conta como se vê, define aonde quer chegar e recebe um plano de 90 dias. Vale qualquer transição (subir de nível, mudar de função, mudar de área), com matrizes curadas para seis cargos de tecnologia e enfermagem e matriz rascunho, gerada por IA, para os demais. Interface em português e inglês.

Cada competência atribuída aponta o trecho do currículo ou da conversa que a sustenta. Cada lacuna vira uma ação conforme o tipo: **informação** (ajuste no currículo), **evidência** (prova a construir) ou **competência** (trilha de estudo). Check-ins periódicos geram novas versões do plano.

A manchete do portfólio é um número: **zero competências atribuídas sem evidência**, comparado com um LLM sozinho.

- **Especificação:** `docs/regras-de-negocio.md`. As regras têm IDs `RN-xxx`; implemente exatamente o que está lá.
- **Decisões de produto:** https://claude.ai/artifact/P3VykNyLfNvZ9VhiCX4apQ (aba "Questões detalhadas"; respostas marcadas "Padrão — revisar" podem mudar).

## Regras de ouro

1. **Nenhuma competência sem evidência** (RN-301 a RN-305). O código confere que o trecho existe na fonte e que o indicador citado existe na matriz. Nunca afrouxe essa conferência para um teste passar.
2. **O LLM sugere, o código decide.** O LLM extrai o perfil, propõe níveis com evidência, estrutura respostas, gera matriz rascunho e redige textos. Nível aceito, lacunas, prioridade, ordem das perguntas, tipo da lacuna, horas, links e estrutura do plano são decididos por código determinístico (RN-502).
3. **Nenhum dado pessoal no LLM, no disco ou no log.** Todo texto passa pelo anonimizador antes de qualquer chamada a LLM (RN-204, RN-207); se ele falhar, nada é enviado (RN-205). O arquivo do currículo e a conversa completa nunca são gravados (RN-208, RN-803). Logs só têm IDs e métricas (RN-804).
4. **Não invente fatos**, nem em código, testes, prompts, matrizes ou docs: URLs (só da busca, em domínio permitido: RN-607), nomes de certificação (RN-605), requisitos formais (só de matriz curada, com fonte oficial: RN-408), códigos CBO e ESCO (só das cópias locais em `dados/referencias/`: RN-404), salários e mercado (RN-808). O projeto existe porque LLMs inventam, e você também pode inventar.
5. **Currículos de teste são sintéticos** (RN-901). Nunca use currículo real em fixtures, exemplos ou prompts, nem o do autor do projeto.
6. **Sem inferências sensíveis** (RN-209, RN-210). Nenhum campo, regra ou prompt usa idade, gênero, saúde da pessoa, religião, raça, situação familiar ou intervalo sem emprego.
7. **Regra muda primeiro no documento, depois no código.** Se uma RN estiver ambígua, incompleta ou em conflito com o código, pare e pergunte. Não invente regra e não edite `docs/regras-de-negocio.md` sem pedido.

## Arquitetura

Clean Architecture: as dependências apontam sempre para dentro, e o CI confere isso com import-linter.

| Camada | Pasta | Pode importar | Contém |
| --- | --- | --- | --- |
| Domínio | `dominio/` | só a biblioteca padrão | Entidades, enums e regras puras: evidência, nível aceito, autopercepção, validação de matriz, lacunas, prioridade, classificação, alocação de horas, máquina de estados da sessão |
| Casos de uso | `casos_de_uso/` | domínio, portas | `analisar_curriculo`, `definir_objetivo`, `conduzir_entrevista`, `gerar_plano`, `fazer_checkin`, `exportar_plano`, `baixar_meus_dados`, `excluir_conta` |
| Portas | `portas/` | domínio | Interfaces (`Protocol`): `LLM`, `LeitorCurriculo`, `Anonimizador`, `DetectorIdioma`, `RepositorioMatrizes`, `Referencias`, `RepositorioContas`, `BuscaWeb`, `VerificadorLink`, `EnvioEmail`, `Relogio` |
| Adaptadores | `adaptadores/` | domínio, portas | Implementações das portas |
| Entrada | `api/` | tudo (é onde se monta a composição) | FastAPI, login, limites de uso |

A conversa é uma máquina de estados (`Sessao.etapa`), com as transições no domínio. Cada cargo novo é um arquivo de matriz, sem mudar código.

## Stack (confirmada em 01/12/2026; ver `docs/adr/0001-stack-e-arquitetura.md`)

| Parte | Escolha |
| --- | --- |
| Linguagem | Python 3.12 |
| Pacotes e ambiente | uv |
| API | FastAPI |
| Banco | PostgreSQL, com SQLAlchemy 2 e Alembic |
| Schemas | Pydantic v2; toda saída de LLM é validada por schema |
| Leitura do currículo | pypdf (ou pdfplumber) e python-docx |
| Anonimização | Presidio com spaCy (pt e en) e reconhecedores próprios para CPF, RG, telefone e CEP |
| Detecção de idioma | lingua (lingua-language-detector) |
| LLM, busca na web e e-mail | provedores por API, atrás das portas; provedor e modelo em variáveis de ambiente |
| Exportação em PDF | WeasyPrint, a partir do HTML do plano |
| Testes e qualidade | pytest, Hypothesis (propriedades do domínio), ruff (lint e format), mypy (strict no domínio), import-linter |
| Frontend | React + Vite + TypeScript, react-i18next (pt-BR e en); etapas 1 a 4, check-ins e conta |

## Estrutura

```text
gradus-ai-career-planner/
├── CLAUDE.md
├── .claude/
│   ├── settings.json               # permissões e hooks (ver "Fluxo autônomo")
│   ├── hooks/                      # scripts dos hooks
│   ├── skills/                     # /planejar, /proxima-tarefa, /verificar, /implementar-rn
│   └── agents/                     # planejador-etapa, revisor-rn, guardiao-privacidade
├── .github/                        # CI, @claude, templates de issue e PR, CODEOWNERS
├── docs/
│   ├── regras-de-negocio.md
│   ├── plano/                      # plano de desenvolvimento por etapa (gerado por /planejar)
│   └── adr/                        # uma decisão de arquitetura por arquivo
├── scripts/
│   └── rastreabilidade_rn.py       # RN x plano e RN x código
├── dados/
│   ├── matrizes/                   # matrizes curadas em YAML, uma por cargo (RN-403); revisão humana obrigatória
│   ├── referencias/                # cópias locais da ESCO (pt, en) e da CBO, geradas por script (RN-405); não editar
│   ├── dominios_permitidos.yaml    # busca na web (RN-607)
│   ├── dominios_prova.yaml         # tipo de link por domínio (RN-206)
│   ├── tipos_prova_padrao.yaml     # tipos de prova para rascunhos (RN-605)
│   └── termos_proibidos.yaml       # pt e en (RN-808)
├── backend/
│   ├── pyproject.toml
│   ├── src/gradus/
│   │   ├── dominio/
│   │   │   ├── modelos.py          # RN seção 4
│   │   │   ├── evidencia.py        # RN-301 a RN-305
│   │   │   ├── autopercepcao.py    # RN-308
│   │   │   ├── matriz.py           # invariantes da matriz (RN-403, RN-404)
│   │   │   ├── lacunas.py          # RN-502 a RN-506
│   │   │   ├── entrevista.py       # RN-507 a RN-514
│   │   │   ├── plano.py            # RN-601 a RN-612
│   │   │   ├── alocacao.py         # RN-610
│   │   │   └── sessao.py           # máquina de estados
│   │   ├── casos_de_uso/
│   │   ├── portas/
│   │   ├── adaptadores/
│   │   │   ├── llm/                # único ponto de acesso a LLM; prompts versionados em prompts/
│   │   │   ├── leitura/            # PDF, DOCX e texto
│   │   │   ├── anonimizacao/
│   │   │   ├── persistencia/       # SQLAlchemy e migrações Alembic
│   │   │   ├── matrizes/           # leitura dos YAML
│   │   │   ├── referencias/        # ESCO e CBO locais
│   │   │   ├── busca_web/
│   │   │   └── email/
│   │   ├── api/
│   │   └── config.py               # parâmetros da RN seção 13
│   ├── scripts/
│   │   └── baixar_referencias.py   # ESCO e CBO (RN-405)
│   ├── avaliacao/
│   │   ├── dados/                  # currículos sintéticos, rótulos e personas (RN-901 a RN-903)
│   │   ├── executor.py             # entrevista simulada
│   │   ├── linha_de_base.py        # RN-906
│   │   ├── juiz/                   # RN-907
│   │   ├── rodar.py                # métricas (RN-904)
│   │   └── relatorios/
│   └── tests/
│       ├── dominio/
│       ├── casos_de_uso/           # com portas falsas
│       ├── adaptadores/
│       └── arquitetura/
├── frontend/
│   └── src/i18n/                   # pt-BR.json e en.json (RN-812)
└── docker-compose.yml              # PostgreSQL local
```

## Comandos

São os comandos previstos; ajuste esta seção quando eles existirem.

```bash
docker compose up -d db

cd backend
uv sync
uv run alembic upgrade head
uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run lint-imports
uv run python scripts/baixar_referencias.py     # atualiza dados/referencias/
uv run python -m gradus.adaptadores.matrizes    # valida todas as matrizes de dados/matrizes/
uv run python -m avaliacao.rodar                # grava avaliacao/relatorios/<data>.md
uv run python -m avaliacao.rodar --linha-de-base
uv run fastapi dev src/gradus/api/main.py

cd ../frontend && npm install && npm run dev

cd ..
python3 scripts/rastreabilidade_rn.py           # toda RN está em alguma etapa do plano?
python3 scripts/rastreabilidade_rn.py --codigo  # quais RN já têm teste e implementação
```

## Convenções

- **Domínio em português**, com identificadores sem acento: `Lacuna`, `TipoLacuna.INFORMACAO`, `classificar_lacuna()`. Infraestrutura genérica pode ficar em inglês.
- **Nomes iguais aos das RN.** Enums como `INFORMACAO`, `EVIDENCIA`, `COMPETENCIA`, `PENDENTE`, `NAO_CLASSIFICADA`, `ALTA`, `MEDIA`, `BAIXA`, `CURADA` e `RASCUNHO` usam exatamente os nomes da especificação.
- **Domínio puro.** Sem I/O, sem relógio do sistema (use a porta `Relogio`) e sem aleatoriedade.
- **Saída de LLM sempre por schema.** Saída inválida tem uma nova tentativa; se falhar de novo, segue o caminho seguro da RN (nada é atribuído). Cada prompt tem versão, e a versão fica registrada no resultado (RN-501, RN-908).
- **Rastreabilidade.** A função que implementa uma regra cita o ID na docstring (`"""RN-510, passo 3."""`), e o teste também, no nome: `test_rn510_3_exemplo_abaixo_do_esperado_vira_competencia`. Teste que só confere um valor de parâmetro ou o nome de um enum usa a seção no nome (`test_secao13_...`, `test_secao22_...`), não o ID da regra: `scripts/rastreabilidade_rn.py --codigo` conta `test_rnXXX_` como regra testada.
- **Parâmetros** (RN seção 13) vêm de `config.py` e de variáveis de ambiente, nunca fixos no código.
- **Textos fixos** (avisos, rótulos, RN-807) ficam nos arquivos de tradução, nunca no código dos componentes.
- **Matrizes** mudam em PR próprio, com a fonte de cada mudança.
- **Segredos** ficam só em `.env`, fora do git.

## Ordem de implementação

O escopo é grande; construa uma fatia vertical primeiro e depois amplie.

1. Domínio puro e testes: escala de nível, evidência, nível aceito, lacunas, prioridade, classificação, alocação de horas e máquina de estados. Testes de arquitetura desde o primeiro commit.
2. Schema e validação de matriz, `baixar_referencias.py` e a primeira matriz curada (TEC_DEV, em pt e en).
3. Primeiro conjunto de teste (TEC_DEV, sintético, pt e en), personas e executor da entrevista simulada. Isso vem **antes** de qualquer prompt.
4. Leitura do currículo e anonimização, já com a métrica de dado pessoal no LLM.
5. Adaptador de LLM: extração da etapa 1 e avaliação contra a matriz; primeira medição da manchete.
6. Entrevista de ponta a ponta com as personas, script de avaliação e CI (RN-905).
7. Plano: template, ajustes, provas, trilha, alocação e busca na web com lista de domínios.
8. Persistência, login por link mágico, consentimento, exclusão e "baixar meus dados".
9. API e frontend do fluxo completo, em pt-BR e en.
10. As outras cinco matrizes curadas e os casos de teste de cada uma.
11. Matriz rascunho e mudança de área.
12. Check-ins e lembrete por e-mail.
13. Linha de base e LLM juiz validado.
14. README de portfólio com os números da avaliação.

## Como trabalhar aqui

- Antes de mexer em `dominio/`, leia a seção correspondente das RN.
- Escreva o teste primeiro, citando a RN.
- Antes de dar uma tarefa por concluída, rode `pytest`, o lint, o mypy e o `lint-imports`. Se mexeu em anonimização, evidência, lacunas, classificação, plano, prompts ou matrizes, rode também `avaliacao.rodar`: nenhuma métrica com meta 0 pode passar de 0.
- Precisa de um currículo de exemplo? Use os sintéticos de `avaliacao/dados/` ou crie um sintético novo. Nunca cole um real.
- Precisa de código CBO ou ESCO, ou de um requisito formal? Consulte `dados/referencias/` e a matriz curada. Não escreva de memória.
- Ao concluir uma etapa da ordem acima, atualize "Estado atual".

## Fluxo autônomo

O trabalho segue o plano em `docs/plano/` e anda sem supervisão. Detalhes em `docs/adr/0002-desenvolvimento-por-agentes.md`.

- **Sem plano, não há código.** Se `docs/plano/README.md` não existir, rode `/planejar` antes de tudo.
- **Uma tarefa, um branch, um PR.** Use `/proxima-tarefa`. Branch `etapa-NN/<id>-<slug>` a partir de `origin/main`. Nunca faça push na `main` nem merge de PR: o autor revisa e faz o merge.
- **Antes do PR:** `/verificar` passando e revisão pelos subagentes `revisor-rn` e, quando houver texto da pessoa, LLM, persistência, logs ou API, `guardiao-privacidade`.
- **Dúvida de regra:** não invente e não espere parado. Abra uma issue com o template "Dúvida de regra" (rótulo `duvida-rn`), marque a tarefa como `(bloqueada por #N)` no plano e siga com outra tarefa independente. Resposta do autor numa issue `duvida-rn` vale como decisão até a RN ser atualizada.
- **Commits:** `tipo(escopo): resumo (RN-xxx)`, por exemplo `feat(dominio): nível aceito pelo menor teto (RN-304)`.
- **Conflito com a `main`:** prefira `git merge origin/main` no seu branch; `--force-with-lease` só no seu próprio branch.
- **GitHub só por REST.** Nas sessões na nuvem o GraphQL do GitHub não está disponível: `gh pr create`, `gh pr list`, `gh issue create` e `gh issue list` falham. Use `gh api` (exemplos no topo de `.claude/skills/proxima-tarefa/SKILL.md`).
- **Hooks** (`.claude/settings.json`): no início da sessão, instala dependências na nuvem e mostra o estado e as dúvidas abertas; antes de cada gravação, bloqueia segredos, edição manual de `dados/referencias/` (RN-405) e caso de avaliação sem `sintetico: true` (RN-901); depois de editar `.py` do backend, roda o ruff; ao encerrar, roda as checagens do backend e devolve os erros se algo falhar. Editar `docs/regras-de-negocio.md` sempre pede aprovação.

## Estado atual

- 30/11/2026: decisões de produto e regras de negócio (v1.0) fechadas.
- 01/12/2026: repositório criado e configurado para desenvolvimento por agentes (stack confirmada, contratos de arquitetura no CI, hooks, skills e subagentes). Plano de desenvolvimento em `docs/plano/`, em revisão no PR. Ainda não há código de domínio. Próximo passo: etapa 1, depois do merge do plano.

## Fora de escopo agora

WhatsApp, idiomas além de português e inglês, OCR, reescrever o currículo inteiro, salários e mercado, análise de vaga específica, catálogo curado de cursos, integrações com LinkedIn e outras plataformas, uso por empresas ou recrutadores.
