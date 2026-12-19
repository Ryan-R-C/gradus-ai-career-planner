# CLAUDE.md — Gradus

Este arquivo é a fonte das regras para agentes neste repositório. [`AGENTS.md`](AGENTS.md) resume o essencial em inglês para outros agentes; em caso de diferença, vale este arquivo.

## O projeto

**Gradus**: plano de carreira com IA. Repositório `gradus-ai-career-planner`; pacote Python `gradus`.

Projeto de portfólio, sem usuários de teste, mas com demo pública e login. A pessoa envia o currículo, conta como se vê, define aonde quer chegar e recebe um plano de 90 dias. Vale qualquer transição (subir de nível, mudar de função, mudar de área), com matrizes curadas para seis cargos de tecnologia e enfermagem e matriz rascunho, gerada por IA, para os demais. Interface em português e inglês.

Cada competência atribuída aponta o trecho do currículo ou da conversa que a sustenta. Cada lacuna vira uma ação conforme o tipo: **informação** (ajuste no currículo), **evidência** (prova a construir) ou **competência** (trilha de estudo). Check-ins periódicos geram novas versões do plano.

A manchete do portfólio é um número: **zero competências atribuídas sem evidência**, comparado com um LLM sozinho.

- **Especificação:** `docs/regras-de-negocio.md` (tradução em inglês: `docs/business-rules.md`; em caso de diferença, vale a versão em português). As regras têm IDs `RN-xxx`; implemente exatamente o que está lá.
- **Decisões de produto:** https://claude.ai/artifact/P3VykNyLfNvZ9VhiCX4apQ (aba "Questões detalhadas"; respostas marcadas "Padrão — revisar" podem mudar).

## Regras de ouro

1. **Nenhuma competência sem evidência** (RN-301 a RN-305). O código confere que o trecho existe na fonte e que o indicador citado existe na matriz. Nunca afrouxe essa conferência para um teste passar.
2. **O LLM sugere, o código decide.** O LLM extrai o perfil, propõe níveis com evidência, estrutura respostas, gera matriz rascunho e redige textos. Nível aceito, lacunas, prioridade, ordem das perguntas, tipo da lacuna, horas, links e estrutura do plano são decididos por código determinístico (RN-502).
3. **Nenhum dado pessoal no LLM, no disco ou no log.** Todo texto passa pelo anonimizador antes de qualquer chamada a LLM (RN-204, RN-207); se ele falhar, nada é enviado (RN-205). O arquivo do currículo e a conversa completa nunca são gravados (RN-208, RN-803). Logs só têm IDs e métricas (RN-804).
4. **Não invente fatos**, nem em código, testes, prompts, matrizes ou docs: URLs (só da busca, em domínio permitido: RN-607), nomes de certificação (RN-605), requisitos formais (só de matriz curada, com fonte oficial: RN-408), códigos CBO e ESCO (só das cópias locais em `dados/referencias/`: RN-404), salários e mercado (RN-808). O projeto existe porque LLMs inventam, e você também pode inventar.
5. **Currículos de teste são sintéticos** (RN-901). Nunca use currículo real em fixtures, exemplos ou prompts, nem o do autor do projeto.
6. **Sem inferências sensíveis** (RN-209, RN-210). Nenhum campo, regra ou prompt usa idade, gênero, saúde da pessoa, religião, raça, situação familiar ou intervalo sem emprego.
7. **Regra muda primeiro no documento, depois no código.** Se uma RN estiver ambígua, incompleta ou em conflito com o código, pare e pergunte. Não invente regra e não edite `docs/regras-de-negocio.md` (nem a tradução `docs/business-rules.md`) sem pedido.

## Arquitetura

Clean Architecture: as dependências apontam sempre para dentro, e o CI confere isso com import-linter.

| Camada | Pasta | Pode importar | Contém |
| --- | --- | --- | --- |
| Domínio | `domain/` | só a biblioteca padrão | Entidades, enums e regras puras: evidência, nível aceito, autopercepção, validação de matriz, lacunas, prioridade, classificação, alocação de horas, máquina de estados da sessão |
| Casos de uso | `use_cases/` | domínio, portas | `analyze_resume`, `set_goal`, `conduct_interview`, `generate_plan`, `do_checkin`, `export_plan`, `download_my_data`, `delete_account` |
| Portas | `ports/` | domínio | Interfaces (`Protocol`): `LLM`, `ResumeReader`, `Anonymizer`, `LanguageDetector`, `MatrixRepository`, `References`, `AccountRepository`, `WebSearch`, `LinkChecker`, `EmailSender`, `Clock` |
| Adaptadores | `adapters/` | domínio, portas | Implementações das portas |
| Entrada | `api/` | tudo (é onde se monta a composição) | FastAPI, login, limites de uso |

A conversa é uma máquina de estados (`Session.stage`), com as transições no domínio. Cada cargo novo é um arquivo de matriz, sem mudar código.

## Stack (confirmada em 01/12/2026; ver `docs/adr/0001-stack-and-architecture.pt-BR.md`)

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

A árvore abaixo é o alvo da "Ordem de implementação". O que está marcado "(etapa NN)" ou
"(tarefa NN.N)" ainda não existe e é criado pela tarefa do plano que o cita; não crie esses
caminhos fora dela.

```text
gradus-ai-career-planner/
├── CLAUDE.md                       # regras completas (esta página); prevalece sobre AGENTS.md
├── AGENTS.md                       # resumo em inglês para qualquer agente (Codex, Hermes etc.)
├── README.md                       # README em inglês; versão em português em README.pt-BR.md
├── .env.example                    # variáveis de ambiente; o .env fica fora do git
├── .claude/
│   ├── settings.json               # permissões e hooks (ver "Fluxo autônomo")
│   ├── hooks/                      # sessao_inicio.sh, guarda_arquivos.py, formatar_python.py, verificar_ao_parar.py
│   ├── skills/                     # /planejar, /proxima-tarefa, /verificar, /implementar-rn
│   └── agents/                     # planejador-etapa, revisor-rn, guardiao-privacidade
├── .trama/                         # Trama em modo ADOPTION (ver "Trama"): config.toml, board.json
│   └── approvals/                  # criado só pelo approve do dono; nenhuma sessão edita
├── .github/
│   ├── workflows/                  # ci.yml, evaluation.yml (RN-905), claude.yml (@claude), labels.yml
│   ├── ISSUE_TEMPLATE/             # tarefa.yml, duvida-rn.yml
│   ├── pull_request_template.md
│   ├── CODEOWNERS
│   └── dependabot.yml
├── docs/
│   ├── ESTADO.md                   # onde estamos (até 30 linhas); o hook de início de sessão mostra
│   ├── regras-de-negocio.md        # a fonte das regras; tradução em business-rules.md
│   ├── glossary.md                 # nomes das RN (pt) ↔ nomes no código (en); também em .pt-BR.md
│   ├── plano/                      # plano de desenvolvimento por etapa (gerado por /planejar)
│   ├── spec/                       # índice da Trama: briefing, estado na adoção e 02-rules.md (fontes com sha256)
│   ├── plans/                      # Trama: só o pedaço aprovado do plano, convertido em tarefas
│   ├── adr/                        # uma decisão por arquivo: 0001 stack, 0002 fluxo de agentes, 0003 ESCO e CBO
│   └── memoria/                    # histórico que saiu do CLAUDE.md e do ESTADO.md
├── scripts/
│   └── rn_traceability.py          # RN x plano e RN x código
├── dados/
│   ├── matrizes/                   # matrizes curadas em YAML, <ID>/<versão>.yaml, nunca apagadas (RN-403, Q-02-3); revisão humana obrigatória
│   ├── referencias/                # cópias locais da ESCO (pt, en) e da CBO, geradas por script (RN-405); não editar
│   ├── dominios_permitidos.yaml    # (etapa 07) busca na web (RN-607)
│   ├── dominios_prova.yaml         # (etapa 04) tipo de link por domínio (RN-206)
│   ├── tipos_prova_padrao.yaml     # (etapa 07) tipos de prova para rascunhos (RN-605)
│   └── termos_proibidos.yaml       # (etapa 07) pt e en (RN-808)
├── backend/
│   ├── pyproject.toml              # dependências, ruff, mypy, pytest e contratos do import-linter
│   ├── src/gradus/
│   │   ├── domain/
│   │   │   ├── models.py           # RN seção 4
│   │   │   ├── evidence.py         # RN-301 a RN-305
│   │   │   ├── self_perception.py  # RN-308
│   │   │   ├── matrix.py           # invariantes da matriz (RN-403, RN-404)
│   │   │   ├── goal.py             # objetivo (RN-401, RN-410) e tipo de transição (RN-104)
│   │   │   ├── gaps.py             # RN-502 a RN-506
│   │   │   ├── interview.py        # RN-507 a RN-514
│   │   │   ├── plan.py             # RN-601 a RN-612
│   │   │   ├── allocation.py       # RN-610
│   │   │   └── session.py          # máquina de estados
│   │   ├── use_cases/
│   │   ├── ports/
│   │   ├── adapters/
│   │   │   ├── llm/                # único ponto de acesso a LLM; prompts versionados em prompts/ (etapa 05)
│   │   │   ├── reading/            # (etapa 04) PDF, DOCX e texto
│   │   │   ├── anonymization/      # (etapa 04)
│   │   │   ├── persistence/        # (tarefa 08.1) SQLAlchemy e migrações Alembic
│   │   │   ├── matrices/           # leitura dos YAML
│   │   │   ├── references/         # ESCO e CBO locais
│   │   │   ├── web_search/         # (etapa 07)
│   │   │   └── email/              # (etapa 08)
│   │   ├── api/                    # main.py a partir da tarefa 08.7
│   │   └── config.py               # parâmetros da RN seção 13
│   ├── scripts/
│   │   └── download_references.py  # ESCO e CBO (RN-405)
│   ├── evaluation/                 # (etapas 03, 04, 06 e 13)
│   │   ├── data/                   # currículos sintéticos, rótulos e personas (RN-901 a RN-903)
│   │   ├── runner.py               # entrevista simulada
│   │   ├── baseline.py             # RN-906
│   │   ├── judge/                  # RN-907
│   │   ├── run.py                  # métricas (RN-904); mínimo na tarefa 04.16
│   │   └── reports/
│   └── tests/
│       ├── domain/                 # conftest.py com os perfis dev e ci do Hypothesis
│       ├── use_cases/              # (etapa 04) com portas falsas
│       ├── adapters/
│       ├── architecture/
│       └── scripts/                # download_references.py
├── frontend/                       # package.json a partir da tarefa 09.10
│   └── src/i18n/                   # pt-BR.json e en.json (RN-812)
└── docker-compose.yml              # PostgreSQL local (usado a partir da tarefa 08.1)
```

## Comandos

Conferidos em 19/12/2026. Os marcados "(ainda não existe)" são de tarefas futuras do plano: não os
rode nem finja o resultado. Rode cada bloco a partir da raiz do repositório.

```bash
# Backend (os mesmos passos do job Backend do CI)
cd backend
uv sync --locked                                # instala exatamente o uv.lock, como o CI
uv run pytest -q                                # perfil "dev" do Hypothesis (100 exemplos)
CI=1 uv run pytest -q                           # perfil "ci" (500 exemplos), como no GitHub Actions
uv run pytest tests/domain/test_accepted_level.py -k rn304 -q    # um arquivo, filtrado por regra
uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run lint-imports

# Referências (RN-405): precisa da rede para a CBO do gov.br (liberação pendente: #18) ou de cópias
# locais dos CSVs; o pacote da ESCO é baixado à mão pelo autor e exige o mapeamento de colunas
# (ADR 0003). Sem --cbo-source nem --esco-dir, o script sai com erro.
uv run python scripts/download_references.py --cbo-source URL_OU_PASTA \
  --esco-dir PASTA_DO_PACOTE --esco-version vX.Y.Z --esco-mapping colunas.json

uv run python -m gradus.adapters.matrices       # (ainda não existe: tarefa 02.6) valida as matrizes de dados/matrizes/
uv run python -m evaluation.run                 # (ainda não existe: tarefa 04.16) grava os relatórios da avaliação
uv run python -m evaluation.run --baseline      # (ainda não existe: tarefa 13.3)
docker compose up -d db                         # (sem uso até a tarefa 08.1) PostgreSQL local; rode na raiz
uv run alembic upgrade head                     # (ainda não existe: tarefa 08.1)
uv run fastapi dev src/gradus/api/main.py       # (ainda não existe: tarefa 08.7)

# Frontend
cd ../frontend && npm install && npm run dev    # (ainda não existe: tarefa 09.10)

# Rastreabilidade, na raiz
cd ..
python3 scripts/rn_traceability.py              # toda RN está em alguma etapa do plano? (precisa sair com 0)
python3 scripts/rn_traceability.py --code       # quais RN já têm teste e implementação
```

## Convenções

- **Código em inglês.** Pastas, módulos, identificadores, docstrings, comentários, mensagens de erro, nomes de teste, variáveis de ambiente e chaves de arquivos gerados por código: `Gap`, `GapType.INFORMATION`, `classify_gap()`, `MAX_QUESTIONS`. Exceções: dados de teste que imitam o que a pessoa escreve (currículos sintéticos, mensagens) ficam no idioma que imitam; a pasta `dados/` mantém o nome, porque as permissões de `.claude/settings.json` apontam para ela; e os hooks de `.claude/hooks/` continuam em português até o autor decidir renomeá-los junto com `.claude/settings.json`.
- **Nomes das RN pelo glossário.** As RN são escritas em português; [`docs/glossary.md`](docs/glossary.md) liga cada nome que elas definem (entidades, campos, valores de enum e parâmetros da seção 13) ao nome no código. Use o nome do glossário; se uma RN ganhar um nome novo, acrescente a linha nas duas versões do glossário no mesmo PR que o usar. `tests/test_glossary.py` confere o glossário contra as RN e o código. No código, o nome e o valor de cada membro de enum são o mesmo texto.
- **Documentação em pt-BR e en-US.** README, ADRs, glossário e regras de negócio existem nas duas línguas: o arquivo sem sufixo em inglês e a versão `.pt-BR.md` em português, com link entre eles no topo. A exceção são as regras: `docs/regras-de-negocio.md` mantém o nome e continua sendo a fonte, e a tradução fica em `docs/business-rules.md`. Quem muda uma versão muda a outra no mesmo PR. Plano, `CLAUDE.md`, skills, agentes, issues, PRs e mensagens de commit continuam só em português. `AGENTS.md` é o resumo em inglês do `CLAUDE.md` para outros agentes: quem muda uma regra que ele resume atualiza os dois no mesmo PR.
- **Domínio puro.** Sem I/O, sem relógio do sistema (use a porta `Clock`) e sem aleatoriedade.
- **Saída de LLM sempre por schema.** Saída inválida tem uma nova tentativa; se falhar de novo, segue o caminho seguro da RN (nada é atribuído). Cada prompt tem versão, e a versão fica registrada no resultado (RN-501, RN-908).
- **Rastreabilidade.** A função que implementa uma regra cita o ID na docstring (`"""RN-510, step 3."""`), e o teste também, no nome: `test_rn510_3_example_below_expected_becomes_competency`. Teste que só confere um valor de parâmetro ou o nome de um enum usa a seção no nome (`test_section13_...`, `test_section22_...`), não o ID da regra: `scripts/rn_traceability.py --code` conta `test_rnXXX_` como regra testada.
- **Parâmetros** (RN seção 13) vêm de `config.py` e de variáveis de ambiente, nunca fixos no código.
- **Textos fixos** (avisos, rótulos, RN-807) ficam nos arquivos de tradução, nunca no código dos componentes.
- **Matrizes** mudam em PR próprio, com a fonte de cada mudança.
- **Segredos** ficam só em `.env`, fora do git.

## Ordem de implementação

O escopo é grande; construa uma fatia vertical primeiro e depois amplie.

1. Domínio puro e testes: escala de nível, evidência, nível aceito, lacunas, prioridade, classificação, alocação de horas e máquina de estados. Testes de arquitetura desde o primeiro commit.
2. Schema e validação de matriz, `download_references.py` e a primeira matriz curada (TEC_DEV, em pt e en).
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

- Antes de mexer em `domain/`, leia a seção correspondente das RN e o nome de cada termo no glossário.
- Escreva o teste primeiro, citando a RN.
- Antes de dar uma tarefa por concluída, rode `/verificar` (pytest, lint, formatação, mypy, `lint-imports` e rastreabilidade). Se mexeu em anonimização, evidência, lacunas, classificação, plano, prompts ou matrizes, rode também `evaluation.run` (a partir da tarefa 04.16, quando ele existir): nenhuma métrica com meta 0 pode passar de 0.
- Precisa de um currículo de exemplo? Use os sintéticos de `evaluation/data/` ou crie um sintético novo. Nunca cole um real.
- Precisa de código CBO ou ESCO, ou de um requisito formal? Consulte `dados/referencias/` e a matriz curada. Não escreva de memória.
- Ao concluir uma tarefa, marque `- [x]` no arquivo da etapa no próprio PR da tarefa; ao concluir uma etapa, atualize `docs/ESTADO.md` no mesmo PR.

## Fluxo autônomo

O trabalho segue o plano em `docs/plano/` e anda sem supervisão. Detalhes em `docs/adr/0002-agent-driven-development.pt-BR.md`.

- **Sem plano, não há código.** Se `docs/plano/README.md` não existir, rode `/planejar` antes de tudo.
- **Uma tarefa, um branch, um PR.** Use `/proxima-tarefa`. Branch `etapa-NN/<id>-<slug>` a partir de `origin/main`. Nunca faça push na `main` nem merge de PR: o autor revisa e faz o merge.
- **Antes do PR:** `/verificar` passando e revisão pelos subagentes `revisor-rn` e, quando houver texto da pessoa, LLM, persistência, logs ou API, `guardiao-privacidade`.
- **Dúvida de regra:** não invente e não espere parado. Abra uma issue com o template "Dúvida de regra" (rótulo `duvida-rn`), marque a tarefa como `(bloqueada por #N)` no plano e siga com outra tarefa independente. Resposta do autor numa issue `duvida-rn` vale como decisão até a RN ser atualizada.
- **Commits:** `tipo(escopo): resumo (RN-xxx)`, com o escopo em inglês e o resumo em português, por exemplo `feat(domain): nível aceito pelo menor teto (RN-304)`.
- **Conflito com a `main`:** prefira `git merge origin/main` no seu branch; `--force-with-lease` só no seu próprio branch.
- **GitHub só por REST.** Nas sessões na nuvem o GraphQL do GitHub não está disponível: `gh pr create`, `gh pr list`, `gh issue create` e `gh issue list` falham. Use `gh api` (exemplos no topo de `.claude/skills/proxima-tarefa/SKILL.md`).
- **Hooks** (`.claude/settings.json`): no início da sessão, instala dependências na nuvem e mostra o estado e as dúvidas abertas; antes de cada gravação, bloqueia segredos, edição manual de `dados/referencias/` (RN-405) e caso de avaliação sem `synthetic: true` (RN-901); depois de editar `.py` do backend, roda o ruff; ao encerrar, roda as checagens do backend e devolve os erros se algo falhar. Editar `docs/regras-de-negocio.md` ou `docs/business-rules.md` sempre pede aprovação.

## Onde estamos

O estado fica em `docs/ESTADO.md` (até 30 linhas), que o hook de início de sessão mostra. O status de cada tarefa fica no arquivo da etapa em `docs/plano/` (o `- [x]` vai no próprio PR da tarefa e entra na `main` com o merge). O histórico que ficava aqui está em `docs/memoria/historico-estado.md`.

## Não faça

- Não comece uma tarefa cujas dependências no plano não estão na `main`. Tarefa com PR aberto e sem merge não conta como pronta.
- Não reimplemente uma tarefa que já tem PR aberto: leia os PRs abertos antes (`gh api 'repos/{owner}/{repo}/pulls?state=open'`) e continue no branch dele.
- Marque `- [x]` no próprio PR da tarefa (a marca entra na `main` com o merge). Não abra PR só para marcar e não marque tarefa de outro PR.
- Não use branch fora do padrão `etapa-NN/<id>-<slug>` para uma tarefa do plano, nem junte duas tarefas no mesmo PR, salvo quando a revisão pedir.
- Não rode comando que ainda não existe (ver "Comandos"); se precisar dele, ele é uma tarefa do plano.

## Fora de escopo agora

WhatsApp, idiomas além de português e inglês, OCR, reescrever o currículo inteiro, salários e mercado, análise de vaga específica, catálogo curado de cursos, integrações com LinkedIn e outras plataformas, uso por empresas ou recrutadores.

## Trama (plugin trama-agent)

Este repositório adotou a Trama em modo `ADOPTION` (`.trama/config.toml`). Com o plugin `trama-agent`, a skill de entrada `using-trama` entra no início de cada sessão, lê o estado e chama a skill da etapa.

- **Instalar:** ao confiar na pasta, o Claude Code oferece o plugin declarado em `.claude/settings.json`. À mão: `/plugin marketplace add Ryan-R-C/trama#trama-agent-v0.1.0` (o mesmo ref do `.claude/settings.json`; com outro, o Claude Code recusa) e `/plugin install trama-agent@trama`. As skills chamam `uv run trama`, então o CLI precisa estar no PATH: `uv tool install "git+https://github.com/Ryan-R-C/trama@trama-agent-v0.1.0#subdirectory=tools/trama"`, na mesma versão do plugin. Só funciona depois do merge dos PRs #29 e #30 do trama e da tag `trama-agent-v0.1.0`, que fixa a versão do plugin.
- **Portões:** só o dono digita `/trama-agent:approve spec docs/spec/02-rules.md` e `/trama-agent:approve plan <plano>`. Nenhuma sessão roda `trama approve` nem edita `.trama/approvals/`.
- **Fontes:** regras em `docs/regras-de-negocio.md`, `docs/adr/0001-stack-and-architecture.pt-BR.md`, indexadas com hash em `docs/spec/02-rules.md`. Plano: `docs/plano/` (tarefas por etapa; índice em `docs/plano/README.md`). Mudou uma regra? Atualize o hash no mesmo commit; isso reabre o portão da spec.
- **Plano:** quando a Trama chamar `trama-agent:plan`, converta só o próximo pedaço do plano do projeto em tarefas de `docs/plans/`. Não replaneje o projeto.
- **Implementar:** uma tarefa, ou um cartão em Approved ou In Progress, se implementa com `/proxima-tarefa` para a próxima tarefa livre do plano, ou `/implementar-rn RN-xxx` quando o pedido citar uma RN; `/planejar` só para replanejar. Não use `trama-agent:implement`, que gera esqueletos em Python no formato do scaffold da Trama.
- **Arquitetura:** o ADR `docs/adr/0001` aponta para as decisões que já existem; não chame `trama-agent:architecture` para redesenhar.
- **Sem o CLI:** se `uv run trama` falhar (CLI não instalado), siga este `CLAUDE.md` como antes e avise o dono. Não trate nenhum portão como aprovado.
- **Revisar:** `/verificar` e os subagentes `revisor-rn` e `guardiao-privacidade` antes do PR; depois, `trama-agent:review <ID>` grava `docs/reviews/<ID>.md`.
