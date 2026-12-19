---
name: proxima-tarefa
description: Pega a próxima tarefa livre do plano em docs/plano/, implementa com TDD num branch próprio, passa pelas checagens e pelos revisores e abre o PR. Use para seguir o desenvolvimento do Gradus de forma autônoma, uma tarefa por vez.
argument-hint: "[id da tarefa, ex.: 01.3; vazio = a próxima livre]"
---

# /proxima-tarefa

> **GitHub só por REST.** Nas sessões do Claude Code na nuvem o GraphQL do GitHub não está
> disponível, e `gh pr create`, `gh pr list`, `gh issue create` e `gh issue list` dependem dele.
> Use `gh api` com os comandos abaixo (funcionam também no GitHub Actions):
>
> ```bash
> # PRs abertos de um branch
> gh api 'repos/{owner}/{repo}/pulls?state=open&per_page=100' --jq '.[] | "#\(.number) \(.head.ref) \(.title)"'
> # Issues abertas de dúvida de regra
> gh api 'repos/{owner}/{repo}/issues?labels=duvida-rn&state=open' --jq '.[] | "#\(.number) \(.title)"'
> # Abrir issue de dúvida (corpo com as seções do template .github/ISSUE_TEMPLATE/duvida-rn.yml)
> gh api repos/{owner}/{repo}/issues -f title='[RN-xxx] ...' -F body=@/tmp/duvida.md -f 'labels[]=duvida-rn'
> # Abrir PR (corpo seguindo .github/pull_request_template.md)
> gh api repos/{owner}/{repo}/pulls -f title='...' -f head="$(git branch --show-current)" -f base=main -F body=@/tmp/pr.md
> # Situação do CI do último commit do branch
> gh api "repos/{owner}/{repo}/commits/$(git rev-parse HEAD)/check-runs" --jq '.check_runs[] | "\(.name): \(.status) \(.conclusion)"'
> ```

## 1. Escolher

Se `$ARGUMENTS` traz um id, use essa tarefa. Senão, em `docs/plano/README.md` e nos arquivos
`etapa-*.md`, pegue a **primeira tarefa `- [ ]`** que:

- pertence à etapa em andamento (ou à próxima, se a atual acabou);
- tem as dependências concluídas (`- [x]` na `origin/main`; PR aberto sem merge não conta);
- não está bloqueada por issue `duvida-rn` aberta;
- não tem PR aberto (procure o id no branch ou no título dos PRs abertos, com o comando acima).

Se nenhuma estiver livre, pare e diga quais issues `duvida-rn` estão travando o trabalho.

## 2. Preparar

```bash
git fetch origin && git switch -c etapa-NN/<id>-<slug> origin/main
```

Leia a tarefa, as RN que ela cita (texto completo em `docs/regras-de-negocio.md`) e o código
que ela toca.

## 3. TDD

1. Escreva os testes nomeados na tarefa (`test_rnXXX_...`, com o resto do nome em inglês; o
   plano descreve em português), cobrindo o caminho feliz, as bordas
   da RN e, quando a regra for numérica ou de alocação, uma propriedade com Hypothesis.
2. Rode e veja falhar pelo motivo certo.
3. Implemente o mínimo para passar, com a RN na docstring. O código é em inglês, com os nomes
   de `docs/glossary.md` para o que as RN definem.
4. Refatore com os testes verdes.

Se, no meio, a RN se mostrar ambígua ou em conflito: **não invente**. Abra uma issue com o
template "Dúvida de regra" (comando de issue acima), marque a tarefa no plano com
`(bloqueada por #N)`, faça commit do que for independente e volte ao passo 1.

## 4. Verificar e revisar

1. Rode `/verificar` até tudo passar.
2. Peça revisão, em paralelo, aos subagentes `revisor-rn` e, se a tarefa mexer em texto da
   pessoa, LLM, persistência, logs ou API, `guardiao-privacidade`.
3. Corrija os achados procedentes. Achado que depende de decisão do autor vira issue `duvida-rn`.

## 5. Entregar

1. Marque a tarefa como `- [x]` no arquivo da etapa, neste mesmo PR (a marca entra na `main` com
   o merge; não abra PR só para marcar e não marque tarefa de outro PR). Se a etapa inteira
   acabou, mude o status dela e atualize `docs/ESTADO.md` (até 30 linhas).
2. Commit no padrão `tipo(escopo): resumo (RN-xxx)`, por exemplo
   `feat(domain): nível aceito pelo menor teto (RN-304)`.
3. `git push -u origin HEAD` e abra o PR com o comando acima, corpo seguindo o template do
   repositório. Nunca faça merge: o autor revisa e faz o merge.
4. Acompanhe o CI (comando de check-runs acima) e corrija o que falhar no mesmo branch.
5. Responda em poucas linhas: tarefa, PR, o que ficou de fora e a próxima tarefa livre.
