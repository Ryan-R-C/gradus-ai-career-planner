# ADR 0004 — Textos fixos do backend

[English](0004-backend-fixed-texts.md)

- Status: proposta. Vale com o merge deste ADR.
- Data: 23/12/2026
- Tarefa: 07.7 (`docs/plano/etapa-07-plano.md`)

## Contexto

A RN-812 diz que todo texto fixo vem de arquivos de tradução, em pt-BR e en. A RN-807 exige o
aviso fixo exatamente como está escrito, junto ao plano e nas exportações (RN-613). O frontend
(etapa 09) lê seus textos com react-i18next de `frontend/src/i18n/pt-BR.json` e
`frontend/src/i18n/en.json` (ADR 0001). O backend também escreve textos fixos que não passam pelo
frontend: as exportações em Markdown, HTML e PDF (tarefas 07.31 e 07.32), os templates neutros
que substituem um texto gerado depois de uma segunda violação (RN-808, tarefa 07.11), as
indicações e marcadores dentro do plano (RN-604, RN-605, RN-607 passo 7, RN-610) e, depois, os
e-mails da etapa 08.

Uma segunda cópia desses textos no backend poderia se afastar da do frontend, e a RN-807 não
admite diferença nenhuma entre o aviso na tela e o da exportação.

## Decisão

- **Uma fonte.** O backend lê os arquivos de tradução do frontend pela porta `TextCatalog`
  (`backend/src/gradus/ports/text_catalog.py`): `text(key, language, **params) -> str`, com os
  idiomas `pt-BR` e `en`, com o nome dos arquivos.
- **Adaptador.** `JsonTextCatalog` (`backend/src/gradus/adapters/texts/json_catalog.py`), só com
  o `json` da biblioteca padrão. O formato é o padrão do react-i18next: objetos aninhados cujos
  nomes se juntam com `.` na chave, e marcadores `{{nome}}`. Um texto do backend não usa mais
  nada (sem plurais, formatadores ou aninhamento); um que use falha quando é pedido. Os
  parâmetros têm de corresponder exatamente aos marcadores: um faltando ou desconhecido é erro. O
  texto volta como está, sem escape; a exportação em HTML faz o escape.
- **Chaves** em inglês: `plan.*` (títulos das seções, indicações, marcadores e os avisos das
  RN-407, RN-408 e RN-807), `plan.neutral_item.<tipo do item>.*` e `export.*`.
- **Textos citados.** Todo texto que uma regra cita é copiado do documento de regras do seu
  idioma (`docs/regras-de-negocio.md` para pt-BR, `docs/business-rules.md` para en, como os dois
  documentos dizem no topo), e os testes os comparam caractere por caractere. Para mudar um, a
  regra muda primeiro, nos dois documentos.
- **Diretório.** O padrão é o `frontend/src/i18n/` do repositório, encontrado a partir do
  próprio arquivo do adaptador. Ele não fica em `config.py`, que guarda só os parâmetros da seção
  13, cada um com sua linha no glossário (`backend/tests/test_glossary.py`): o diretório é um
  detalhe de implantação, e quem compõe a aplicação pode passar outro.
- **Textos que as regras não dão**, propostos no PR da tarefa para revisão do autor:
  - `plan.fill_in` em inglês, `[fill in]`: a Q-07-12 (issue #8) decidiu que o marcador
    `[preencher]` é traduzido no plano em inglês, com a tradução aprovada no PR;
  - os títulos das seções (RN-601) e os rótulos da exportação (RN-613) são as palavras das
    próprias regras com a primeira letra maiúscula, inclusive `A confirmar` (a RN-609 cita
    "a confirmar");
  - os templates neutros (`plan.neutral_item.*`) são textos novos nos dois idiomas. Eles não
    afirmam número, URL, nome de certificação, duração nem promessa.

## Consequências

- A implantação do backend tem de levar `frontend/src/i18n/`, ou passar o diretório onde os
  arquivos estão.
- O frontend e o backend compartilham as chaves: renomear uma chave que o backend lê quebra o
  backend. `backend/tests/adapters/texts/test_json_catalog.py` lista essas chaves, confere que
  existem nos dois idiomas e que os dois arquivos têm as mesmas chaves.
- A tarefa 07.10 confere os arquivos de tradução contra a lista de termos proibidos (RN-808).
- A contagem da RN-904 de números trocados por `[preencher]` (tarefa 07.33) também conta o
  marcador em inglês, como a Q-07-12 decidiu.
