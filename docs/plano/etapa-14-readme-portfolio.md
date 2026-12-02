# Etapa 14 — README de portfólio com os números da avaliação

> Origem: CLAUDE.md, "Ordem de implementação", item 14.
> Status: PENDENTE

## Objetivo

O `README.md` apresenta o Gradus como portfólio: a manchete (competências atribuídas sem evidência,
Gradus contra um LLM sozinho) e os demais números vêm, por script, de um relatório de avaliação
versionado, com data e versões. O CI falha se o README divergir desse relatório. Nenhum número da
avaliação é digitado à mão.

**Esta etapa depende do autor** em dois pontos: autorizar o custo da rodada de referência (14.3) e,
para que a nota do juiz apareça, ter concluído a rotulação da etapa 13 (13.8). Sem a 13.8, o README
sai sem a nota do juiz e diz que ele ainda não foi validado.

## Regras cobertas

| RN | O que esta etapa entrega | Completa? |
| --- | --- | --- |
| RN-904 | Métricas do relatório de referência no README, geradas por script e conferidas no CI | parcial (cálculo nas etapas 4, 6, 10, 11 e 13) |
| RN-906 | Comparação com a linha de base nos mesmos casos, com o prompt da linha de base citado | parcial (etapa 13) |
| RN-907 | Nota do juiz só se validado; senão, "juiz ainda não validado" | parcial (etapa 13) |
| RN-908 | Data, versões dos prompts, do modelo, das matrizes, da lista de domínios e do conjunto de teste ao lado dos números | parcial (etapas 6 e 13) |
| RN-901 | O README diz que todos os casos são sintéticos | parcial (etapa 3) |
| RN-902 | Composição do conjunto (casos por cargo, idioma, mudança de área e rascunho) tirada do relatório | parcial (etapas 3, 10 e 11) |
| RN-905 | Checagem do README no CI | parcial (etapa 6) |
| RN-808 | Texto do README sem promessa, sem afirmação de mercado e sem termos proibidos | parcial (etapa 7) |
| RN-101 | Link da demo pública, só se o autor fornecer o endereço | parcial (hospedagem fora do plano) |

## Depende de

- Etapa 13: linha de base (13.3), juiz validado ou marcado como não validado (13.10), workflow da
  rodada completa (13.11).
- Etapas 10 e 11: conjunto completo de casos.
- Etapa 6: formato do relatório em `backend/avaliacao/relatorios/`.
- Etapa 7: `dados/termos_proibidos.yaml`.

## Entregáveis

- `backend/avaliacao/relatorios/<data>.json`, ao lado do `<data>.md`, com todas as métricas, a
  composição, as versões e a situação do juiz.
- `scripts/numeros_readme.py` (só biblioteca padrão, como `rastreabilidade_rn.py`), com os modos
  `--relatorio <arquivo>` e `--verificar`.
- Relatório de referência commitado em `backend/avaliacao/relatorios/`.
- `README.md` (e `README.en.md`, se o autor confirmar; ver "Decisões técnicas").
- `.github/workflows/ci.yml`: passo que roda `python3 scripts/numeros_readme.py --verificar`.

## Tarefas

Cada tarefa vira um branch `etapa-14/<slug>` e um PR. Ordem de execução de cima para baixo.

- [ ] **14.1 Relatório estruturado** · RN-904, RN-906, RN-907, RN-908 · Tamanho P · Depende de: 13.3, 13.10
  - Teste primeiro: `test_rn904_relatorio_json_tem_todas_as_metricas` (as da RN-904, para o Gradus e,
    quando houver, para a linha de base); `test_rn908_relatorio_json_tem_data_e_versoes`;
    `test_rn907_relatorio_json_marca_se_o_juiz_foi_validado`;
    `test_rn902_relatorio_json_tem_a_composicao_do_conjunto`.
  - Implementação: `avaliacao/rodar.py` grava o JSON ao lado do Markdown, a partir dos mesmos dados
    (se a etapa 6 já grava JSON, a tarefa só acrescenta os campos que faltam e os testes).
  - Pronto quando: `uv run python -m avaliacao.rodar --linha-de-base` grava `<data>.md` e `<data>.json`
    com os mesmos números; os testes passam.

- [ ] **14.2 Gerador do bloco de números do README** · RN-904, RN-906, RN-907, RN-908 · Tamanho M · Depende de: 14.1
  - Teste primeiro: `test_rn904_bloco_do_readme_vem_so_do_relatorio` (gera a partir de um relatório
    de exemplo e compara com o esperado); `test_rn904_manchete_mostra_o_numero_do_relatorio` (escreve
    "zero" só se o valor for 0; senão, o número); `test_rn907_bloco_sem_nota_do_juiz_quando_nao_validado`;
    `test_rn908_bloco_cita_arquivo_data_e_versoes_do_relatorio`;
    `test_rn904_verificar_falha_quando_o_readme_diverge_do_relatorio`.
  - Implementação: `scripts/numeros_readme.py`. Escreve, entre os marcadores
    `<!-- numeros:inicio -->` e `<!-- numeros:fim -->`, a manchete, a tabela Gradus × linha de base
    (só as métricas que a Q-13-2 tornar comparáveis), a composição do conjunto, a nota do juiz quando
    validado, a data e as versões, e o caminho do relatório usado. `--verificar` lê esse caminho no
    próprio bloco, regenera e sai com 1 se houver diferença.
  - Bloqueio: Q-13-2 (só quais métricas entram na tabela comparativa e em que unidade).
  - Pronto quando: os testes passam; `python3 scripts/numeros_readme.py --help` funciona sem dependências.

- [ ] **14.3 Rodada de referência** · RN-906, RN-907, RN-908, RN-905 · Tamanho P · Depende de: 14.1, 13.11 · O autor autoriza o custo antes da execução
  - Teste primeiro: `test_rn908_relatorio_de_referencia_tem_versoes_completas` (roda sobre o arquivo
    commitado: todas as versões da RN-908 presentes e nenhuma métrica de meta 0 acima de 0).
  - Implementação: rodar `avaliacao.rodar --linha-de-base` (pelo workflow da 13.11 ou localmente,
    com chave de LLM no ambiente) sobre o conjunto completo e commitar o `.md` e o `.json` em
    `backend/avaliacao/relatorios/`. Se a chave não estiver disponível, a tarefa para e pede ao autor.
  - Pronto quando: o relatório de referência está commitado e o teste passa.

- [ ] **14.4 Texto do README de portfólio** · RN-901, RN-902, RN-906, RN-907, RN-101, RN-808 · Tamanho M · Depende de: 14.2, 14.3
  - Teste primeiro: `test_rn808_readme_sem_termos_proibidos` (aplica `dados/termos_proibidos.yaml`,
    pt e en, ao README); `test_rn904_readme_tem_o_bloco_de_numeros_gerado`.
  - Implementação: reescrever `README.md`: o problema (LLM que atribui competência sem base); a
    manchete e a tabela (bloco gerado); como o Gradus garante evidência (o LLM sugere e o código
    decide, conferência de trecho e de indicador); privacidade (anonimização antes do LLM, nada de
    currículo guardado); método de avaliação (casos sintéticos, composição, rótulos-ouro revisados
    pelo autor, linha de base com link para o prompt, juiz e sua validação); limitações (conjunto
    sintético e pequeno, rótulos de uma pessoa, uma rodada); arquitetura; como rodar e reproduzir os
    números; links para `docs/`. Fora do bloco gerado, nenhum número da avaliação. Link da demo só
    se o autor fornecer o endereço.
  - Pronto quando: os testes passam; `python3 scripts/numeros_readme.py --verificar` sai com 0; o
    autor aprovou o texto no merge.

- [ ] **14.5 CI confere o README** · RN-904, RN-905 · Tamanho P · Depende de: 14.4
  - Teste primeiro: `test_rn904_verificar_passa_com_o_readme_atual`.
  - Implementação: passo `python3 scripts/numeros_readme.py --verificar` no job "Rastreabilidade" de
    `.github/workflows/ci.yml`.
  - Pronto quando: o CI roda o passo e passa na `main`; um README alterado à mão no bloco faz o CI falhar.

## Decisões técnicas

- **Números só por script.** O bloco do README cita o arquivo do relatório que o gerou; esse caminho
  é o "pino" da rodada de referência, e trocar de rodada é um PR que regenera o bloco.
- **Relatório de referência versionado** em `backend/avaliacao/relatorios/`, para o número do README
  ser reproduzível e auditável.
- **README conta como relatório para a RN-907:** com o juiz não validado, não aparece nota, só a frase
  de que ele ainda não foi validado.
- **Manchete fiel ao número.** A frase da manchete é montada pelo script a partir do valor; "zero" só
  aparece quando o relatório diz 0.
- **Lista de termos proibidos aplicada ao README**, embora a RN-808 fale de interface e de texto
  gerado: o README é a vitrine do projeto e não deve prometer nada.
- **Idioma:** `README.md` em pt-BR; uma versão `README.en.md`, com o mesmo bloco gerado, só se o autor
  confirmar no PR da 14.4 (a interface é bilíngue e o portfólio pode ter público de fora).
- **Sem URL inventada.** Demo, vídeo e capturas de tela só entram se o autor fornecer.

## Riscos

- **README desatualizado** depois de uma rodada nova. Mitigação: o bloco aponta para um relatório
  específico, e `--verificar` no CI barra edição à mão.
- **Afirmação além dos dados** (por exemplo, generalizar de casos sintéticos para currículos reais).
  Mitigação: seção de limitações obrigatória e revisão do autor.
- **Comparação injusta com a linha de base.** Mitigação: só métricas comparáveis (Q-13-2) e link
  para o prompt da linha de base.
- **Custo da rodada de referência.** Mitigação: autorização do autor antes da 14.3.

## Questões abertas sobre as regras

> Esta etapa não tem questões próprias; as que a afetam estão na issue da etapa 13 (#14).

Nenhuma própria. A etapa herda da etapa 13:

- **Q-13-2** bloqueia a tabela comparativa da 14.2 (quais métricas e em que unidade).
- **Q-13-4** define qual rodada é a "completa" que serve de referência (14.3).
- **Q-13-5** e **Q-13-6** decidem se o juiz chega validado ao README.
