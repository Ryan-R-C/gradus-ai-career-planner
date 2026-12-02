# Etapa NN — Título

> Origem: CLAUDE.md, "Ordem de implementação", item NN.
> Status: PENDENTE <!-- PENDENTE | EM_ANDAMENTO | CONCLUIDA -->

## Objetivo

Uma ou duas frases: o que existe ao fim da etapa que não existia antes.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-xxx | ... | sim / parcial (resto na etapa MM) |

## Depende de

- Etapa MM (motivo) · ou "nenhuma".

## Entregáveis

Arquivos e pastas criados ou alterados (caminhos da seção "Estrutura" do CLAUDE.md).

## Tarefas

Cada tarefa vira um branch `etapa-NN/<slug>` e um PR. Ordem de execução de cima para baixo.

- [ ] **NN.1 Título curto** · RN-xxx, RN-yyy · Tamanho P/M/G · Depende de: —
  - Teste primeiro: `test_rnxxx_<passo>_<comportamento>` (o que o teste prova).
  - Implementação: arquivos e funções.
  - Pronto quando: critério verificável (comando que passa, métrica, arquivo que existe).

## Decisões técnicas

Escolhas de implementação que esta etapa precisa fazer e que não estão nas RN.
As que forem difíceis de desfazer viram ADR em `docs/adr/`.

## Riscos

O que pode dar errado e como a etapa reduz o risco.

## Questões abertas sobre as regras

Ambiguidades, lacunas ou conflitos encontrados nas RN. **Não resolva aqui**: as questões da
etapa vão juntas, em checklist, para uma issue `duvida-rn` da etapa, e cada uma bloqueia só as
tarefas listadas.

- **Q-NN-1** (RN-xxx): pergunta objetiva. Opções possíveis. Tarefas bloqueadas: NN.k.
