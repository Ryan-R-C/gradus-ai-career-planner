## O que muda

<!-- Uma ou duas frases. -->

## Plano e regras

- Tarefa do plano: <!-- ex.: 01.3 (docs/plano/etapa-01-...md) -->
- Regras implementadas: <!-- ex.: RN-304, RN-303 -->
- Issues: <!-- Closes #N / Relacionada a #N -->

## Checagens

- [ ] Testes escritos antes, com o ID da regra no nome (`test_rnXXX_...`)
- [ ] `/verify` passou (pytest, ruff, mypy, lint-imports, rastreabilidade)
- [ ] Revisão do subagente `rule-reviewer` sem achados pendentes
- [ ] Revisão do `privacy-guardian` (se toca texto da pessoa, LLM, persistência, logs ou API)
- [ ] Avaliação sem métrica de meta 0 acima de 0 (se toca anonimização, evidência, lacunas, classificação, plano, prompts ou matrizes)
- [ ] Nenhum fato inventado (URL, certificação, CBO/ESCO, requisito formal, salário)
- [ ] Tarefa marcada `- [x]` no arquivo da etapa neste PR (só a deste PR) e `docs/STATUS.md` atualizado, se a etapa terminou

## O que ficou de fora

<!-- Dúvidas abertas como duvida-rn, limitações conhecidas. -->
