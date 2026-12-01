---
name: proxima-tarefa
description: Pega a próxima tarefa livre do plano em docs/plano/, implementa com TDD num branch próprio, passa pelas checagens e pelos revisores e abre o PR. Use para seguir o desenvolvimento do Gradus de forma autônoma, uma tarefa por vez.
argument-hint: "[id da tarefa, ex.: 01.3; vazio = a próxima livre]"
---

# /proxima-tarefa

## 1. Escolher

Se `$ARGUMENTS` traz um id, use essa tarefa. Senão, em `docs/plano/README.md` e nos arquivos
`etapa-*.md`, pegue a **primeira tarefa `- [ ]`** que:

- pertence à etapa em andamento (ou à próxima, se a atual acabou);
- tem as dependências concluídas (`- [x]`);
- não está bloqueada por issue `duvida-rn` aberta;
- não tem PR aberto (`gh pr list --search "<id>"`).

Se nenhuma estiver livre, pare e diga quais issues `duvida-rn` estão travando o trabalho.

## 2. Preparar

```bash
git fetch origin && git switch -c etapa-NN/<id>-<slug> origin/main
```

Leia a tarefa, as RN que ela cita (texto completo em `docs/regras-de-negocio.md`) e o código
que ela toca.

## 3. TDD

1. Escreva os testes nomeados na tarefa (`test_rnXXX_...`), cobrindo o caminho feliz, as bordas
   da RN e, quando a regra for numérica ou de alocação, uma propriedade com Hypothesis.
2. Rode e veja falhar pelo motivo certo.
3. Implemente o mínimo para passar, com a RN na docstring.
4. Refatore com os testes verdes.

Se, no meio, a RN se mostrar ambígua ou em conflito: **não invente**. Abra uma issue com o
template "Dúvida de regra" (`gh issue create --label duvida-rn`), marque a tarefa no plano com
`(bloqueada por #N)`, faça commit do que for independente e volte ao passo 1.

## 4. Verificar e revisar

1. Rode `/verificar` até tudo passar.
2. Peça revisão, em paralelo, aos subagentes `revisor-rn` e, se a tarefa mexer em texto da
   pessoa, LLM, persistência, logs ou API, `guardiao-privacidade`.
3. Corrija os achados procedentes. Achado que depende de decisão do autor vira issue `duvida-rn`.

## 5. Entregar

1. Marque a tarefa como `- [x]` no arquivo da etapa. Se a etapa inteira acabou, mude o status
   dela e atualize "Estado atual" no `CLAUDE.md`.
2. Commit no padrão `tipo(escopo): resumo (RN-xxx)`, por exemplo
   `feat(dominio): nível aceito pelo menor teto (RN-304)`.
3. `git push -u origin HEAD` e `gh pr create` com o template do repositório preenchido.
   Nunca faça merge: o autor revisa e faz o merge.
4. Responda em poucas linhas: tarefa, PR, o que ficou de fora e a próxima tarefa livre.
