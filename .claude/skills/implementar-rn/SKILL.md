---
name: implementar-rn
description: Implementa uma regra de negócio específica do Gradus (RN-xxx) com teste primeiro e rastreabilidade. Use quando o pedido citar uma RN pelo ID, por exemplo "@claude /implementar-rn RN-510".
argument-hint: "RN-xxx [RN-yyy ...]"
---

# /implementar-rn $ARGUMENTS

1. Leia em `docs/regras-de-negocio.md` o texto completo de cada regra pedida, as regras que ela
   cita e os parâmetros da seção 13 que ela usa. Ache em `docs/plano/` a tarefa que cita a
   regra e anote o id dela (ex.: `01.9`) e a etapa (`NN`). Confira, como no passo 1 de
   `/proxima-tarefa`, que as dependências dela estão na `main` e que ela não tem PR aberto (se
   tiver, continue no branch dele). Se nenhuma tarefa do plano cobre a regra, pare e diga isso:
   sem tarefa no plano não há código.
2. Se a regra estiver ambígua, incompleta ou em conflito com outra ou com o código, pare:
   abra uma issue `duvida-rn` com as seções do template "Dúvida de regra" (via `gh api`, como
   em `/proxima-tarefa`) e responda com o link.
3. Crie o branch da tarefa no padrão do plano, `etapa-NN/<id-da-tarefa>-<slug>` (o id achado
   no passo 1, ex.: `etapa-01/01.9-nivel-aceito`), a partir de `origin/main`, se ainda não
   estiver nele:
   `git fetch origin && git switch -c etapa-NN/<id-da-tarefa>-<slug> origin/main`.
4. Escreva os testes primeiro, um por passo ou condição da regra, no formato
   `test_rnXXX_<step>_<behavior>`, em inglês, incluindo as bordas (igual, zero, máximo, vazio).
   Para regras numéricas, um teste de propriedade com Hypothesis.
5. Implemente na camada certa (regra pura no domínio), com a RN na docstring e os parâmetros
   vindos de `config.py`. O código é em inglês; os nomes que a RN define vêm de
   `docs/glossary.md` (se faltar algum, acrescente a linha nas duas versões do glossário).
6. Rode `/verificar` até tudo passar. Peça revisão, em paralelo, ao subagente `revisor-rn` e,
   se a mudança mexer em texto da pessoa, LLM, persistência, logs ou API, ao
   `guardiao-privacidade`. Corrija os achados procedentes (achado que depende do autor vira
   issue `duvida-rn`) e siga o passo 5 de `/proxima-tarefa` para entregar: o `- [x]` da tarefa
   vai no próprio PR.
