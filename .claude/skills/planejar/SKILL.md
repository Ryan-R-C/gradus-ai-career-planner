---
name: planejar
description: Cria ou refaz o plano de desenvolvimento do Gradus em docs/plano/, com subagentes planejador-etapa trabalhando em paralelo numa worktree, e abre um PR com o plano. Use quando docs/plano/README.md não existir, quando o autor pedir replanejamento ou depois de uma mudança grande nas regras.
argument-hint: "[etapas a (re)planejar, ex.: 7-9; vazio = todas as pendentes]"
---

# /planejar

Planeje as etapas pedidas em `$ARGUMENTS` (vazio: todas as etapas ainda não concluídas da
"Ordem de implementação" do CLAUDE.md). O plano é executado depois por `/proxima-tarefa`,
sem você por perto, então ele precisa ser concreto.

## 1. Preparar a worktree

```bash
git fetch origin
DATA=$(date +%Y-%m-%d)
git worktree add .worktrees/plano-$DATA -b plano/$DATA origin/main
```

Todo arquivo do plano é gravado em `.worktrees/plano-$DATA/docs/plano/`. A worktree isola o
planejamento do que estiver em andamento no checkout principal.

## 2. Ler o contexto

Leia `CLAUDE.md`, `docs/regras-de-negocio.md`, `docs/plano/_modelo.md`, o plano atual (se
houver), `docs/adr/` e as issues `duvida-rn` (abertas e fechadas: respostas do autor nos
comentários valem como decisão; não as contradiga):

```bash
gh api 'repos/{owner}/{repo}/issues?labels=duvida-rn&state=all&per_page=100' --jq '.[] | "#\(.number) [\(.state)] \(.title)"'
gh api repos/{owner}/{repo}/issues/N/comments --jq '.[].body'
```

Use sempre `gh api` (REST): o GraphQL do GitHub não está disponível nas sessões na nuvem, então
`gh issue ...` e `gh pr ...` falham lá.

## 3. Dividir e despachar em paralelo

Agrupe as etapas em 3 a 5 lotes de tamanho parecido, mantendo juntas as que dependem muito
uma da outra. Para as 14 etapas, um bom ponto de partida é: 1–2, 3–6, 7–9, 10–14.

Dispare **um subagente `planejador-etapa` por lote, todos na mesma mensagem**, para rodarem
em paralelo. Cada pedido diz: o caminho absoluto da worktree, as etapas do lote, o que já
existe no código e as decisões já tomadas em issues `duvida-rn`.

## 4. Consolidar

Quando todos voltarem:

1. Leia cada `etapa-NN-*.md` e corrija inconsistências entre lotes (dependências, nomes de
   arquivos, tarefas duplicadas ou órfãs).
2. Escreva `docs/plano/README.md` com: como o plano é executado (fluxo de `/proxima-tarefa`),
   tabela das etapas (número, título, status, dependências, arquivo), caminho crítico, e a
   lista consolidada de questões abertas.
3. Rode na worktree `python3 scripts/rn_traceability.py`. Toda RN precisa aparecer em
   alguma etapa; corrija até sair com código 0.

## 5. Publicar

Antes do PR, grave o corpo dele em `/tmp/resumo-plano.md`, seguindo
`.github/pull_request_template.md`: em "O que muda", as etapas (re)planejadas e o número de
tarefas de cada uma; em "Plano e regras", a saída de `python3 scripts/rn_traceability.py`; em
"O que ficou de fora", as questões abertas que bloqueiam o início (as da etapa 1 primeiro).

```bash
cd .worktrees/plano-$DATA
git add docs/plano && git commit -m "docs(plano): plano de desenvolvimento ($DATA)"
git push -u origin plano/$DATA
gh api repos/{owner}/{repo}/pulls -f title="Plano de desenvolvimento ($DATA)" \
  -f head=plano/$DATA -f base=main -F body=@/tmp/resumo-plano.md
```

Crie **uma issue `duvida-rn` por etapa** que tenha questões novas, com rótulos `duvida-rn` e
`etapa-NN`, o texto completo das questões em checklist (`- [ ] **Q-NN-k** ...`) e instruções
para o autor responder citando o ID; grave o corpo em `/tmp/duvidas-etapa-NN.md` antes do
comando abaixo. Cite o número da issue no topo da seção "Questões abertas"
de cada etapa e na tabela do README do plano. Questões que já têm issue não se repetem.

```bash
gh api repos/{owner}/{repo}/issues -f title='[etapa-NN] Dúvidas de regra: <título> (K questões)' \
  -F body=@/tmp/duvidas-etapa-NN.md -f 'labels[]=duvida-rn' -f 'labels[]=etapa-NN'
```
Depois: `git worktree remove .worktrees/plano-$DATA`.

## 6. Relatar

Resposta curta: link do PR, número de etapas e tarefas, as questões abertas que bloqueiam o
início (as da etapa 1 primeiro) e o próximo passo.
