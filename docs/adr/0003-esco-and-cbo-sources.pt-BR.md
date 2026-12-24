# ADR 0003 — Fontes oficiais da ESCO e da CBO

[English](0003-esco-and-cbo-sources.md)

- Status: proposta. A escolha da fonte é do autor e vale com o merge deste ADR. A forma de
  obter a ESCO depende da resposta à Q-02-1 (issue #3).
- Data: 02/12/2026
- Tarefa: 02.3 (`docs/plan/stage-02-matrices-and-references.md`)

## Contexto

A RN-404 confere que os códigos ESCO e CBO de toda matriz existem em cópias locais. A RN-405
manda baixar essas cópias por script, com data de coleta, e versioná-las em `data/references/`
sem edição manual. A RN-402 faz busca lexical nelas, e a RN-406 gera a matriz rascunho a partir
da descrição e das habilidades da ocupação. A regra de ouro 4 proíbe escrever de memória
códigos, URLs e requisitos.

**Método.** Todas as páginas abaixo foram abertas em 02/12/2026 por ferramenta de leitura da web.
Cada fato traz a página de onde saiu. O que nenhuma página lida diz está marcado **não
confirmado**, e não foi completado de memória. Alguns trechos de páginas longas chegaram
resumidos pela ferramenta e estão marcados **(a conferir)**.

**Rede do ambiente.** O shell do ambiente de desenvolvimento na nuvem não alcança as fontes: o
proxy de saída recusa a conexão (`CONNECT tunnel failed, response 403`) para
`esco.ec.europa.eu`, `ec.europa.eu`, `cbo.mte.gov.br` e `www.gov.br`. Por isso a tarefa 02.7
precisa de liberação de rede ou de outro lugar para rodar o script (ver "Consequências").

## ESCO

| Item | O que a fonte diz | Página |
| --- | --- | --- |
| Fonte oficial | Portal ESCO, da Comissão Europeia | [download][esco-download] |
| Versão vigente | "Current version: ESCO v1.2.1 (Last update 10/12/2025)". A última versão maior, v1.2.0, foi "released in May 2024". | [download][esco-download] |
| Obtenção | Gratuita. Passos: escolher o pacote; ir à declaração de privacidade; aceitá-la e informar um e-mail; receber por e-mail o link do pacote. Não há login. O formulário também exige "Organization type" e "Intended use", três caixas de aceite e um **CAPTCHA**. | [download][esco-download] |
| Para que o e-mail | Nome e e-mail são coletados "to identify persons downloading the ESCO classification and thus accepting the license agreement", e guardados por até dois anos. | [privacidade][esco-privacidade] |
| Formatos e idiomas | RDF, TTL, ODS, CSV, XML e JSON-LD, nas 28 línguas da ESCO, entre elas pt e en. O pacote CSV é escolhido por língua. | [download][esco-download] |
| Arquivos do pacote CSV | 19 por língua, entre eles `occupations`, `skills`, `occupationSkillRelations`, `skillSkillRelations`, `skillsHierarchy`, `ISCOGroups` e `broaderRelationsOccPillar` (ex.: `skills_en`). | [estrutura][esco-estrutura] |
| Campos descritos | Ocupações: Concept URI, Concept type, ISCO code, Concept PT, Definition, Parent Concept URI, Parent ISCO code. Habilidades: Concept URI, Concept type, Concept PT, Definition. "Concept PT" é o "Preferred term of the concept in the selected language". A página também cita relações com qualificações e tabelas EURES que não estão entre os 19 arquivos; parece desatualizada. | [CSV][esco-csv] |
| Nomes literais das colunas, separador e codificação | **Não confirmado.** As páginas descrevem os campos, mas não trazem o cabeçalho literal. Vale o mesmo para as colunas de `occupationSkillRelations` e a marca essencial/opcional. | — |
| Identificador | URI do conceito. Exemplo da própria fonte: `http://data.europa.eu/esco/occupation/528f90ed-e250-48bd-aacc-ffb7b1de5654`. "In ESCO, each occupation is mapped to exactly one ISCO-08 code." O padrão de URI das habilidades é **não confirmado**. | [API web][esco-api-web], [estrutura][esco-estrutura] |
| Habilidades e ligação ocupação–habilidade | Sim: `skills`, `occupationSkillRelations` e `skillSkillRelations` fazem parte do pacote. | [estrutura][esco-estrutura] |
| API de web services | "Currently, the default ESCO version is v1.0.9. The latest version, v1.2.0, is also available." As versões (v 1.0.9, v 1.1.2 e v 1.2.0) são escolhidas por `selectedVersion`, e a página não anuncia a v1.2.1. A busca pública (`https://ec.europa.eu/esco/api/search`) respondeu sem cadastro na revisão de 02/12/2026. Licença da API, limites e termos de uso: **não confirmados**. | [API web][esco-api-web] |
| ESCO Local API | Distribuída em zip. "The current local API version is provided for reference only and will be replaced shortly." | [download][esco-download] |
| Licença dos dados | A ESCO "can be downloaded, used, reproduced and reused for any purpose", nos termos da Decisão 2011/833/UE da Comissão. "Any modified or adapted version of ESCO must be clearly indicated as such." Atribuição exigida em serviços: "This service uses the ESCO classification of the European Commission." | [privacidade][esco-privacidade], seção B |
| Variante do português | **Não confirmado** se europeu ou brasileiro. | — |
| Tamanho do pacote | **Não confirmado.** | — |
| Página a não usar | `https://ec.europa.eu/esco/download` tem título "ESCO - European Commission" e cabeçalho "PRD Esco Files - Download", e lista só as versões v1.0.3 e v1.1.0. | [download antigo][esco-download-antigo] |

## CBO

| Item | O que a fonte diz | Página |
| --- | --- | --- |
| Fonte oficial | Página "Downloads" da CBO, do Ministério do Trabalho e Emprego, no gov.br. `mtecbo.gov.br` entra em laço de redirecionamento, e `cbo.mte.gov.br` não respondeu à leitura. **A conferir pelo autor:** a página "Informações Gerais" da CBO no gov.br manda consultar em `cbo.mte.gov.br`, e PRs de terceiros no GitHub (não é fonte oficial) dizem que lá há uma "Estrutura CBO (CSV)" de 10/07/2026, com 2.725 ocupações (o CSV do gov.br tem 2.694), com download atrás de reCAPTCHA. Ver Consequências. | [downloads][cbo-downloads], [lista][cbo-downloads-lista] |
| Versão | CBO 2002 (nome dos arquivos). A lista mostra "Publicado em 31/10/2023 10h35" e "Atualizado em 06/06/2025 14h20". | [lista][cbo-downloads-lista] |
| Obtenção | Download direto, sem login nem formulário. | [lista][cbo-downloads-lista] |
| Arquivos | 16 itens, entre eles `cbo2002-ocupacao.csv`, `cbo2002-sinonimo.csv`, `cbo2002-familia.csv`, `cbo2002-subgrupo.csv`, `cbo2002-subgrupo-principal.csv`, `cbo2002-grande-grupo.csv`, `cbo2002-perfilocupacional.csv` e `estrutura-cbo.zip`, além de PDFs e instaladores do programa de consulta. | [lista][cbo-downloads-lista] |
| Formato | CSV separado por `;`. `cbo2002-ocupacao.csv` tem cabeçalho `CODIGO;TITULO` (ex.: `010105;Oficial general da aeronáutica`). `cbo2002-sinonimo.csv` também tem `CODIGO;TITULO`, com vários sinônimos por código. `cbo2002-perfilocupacional.csv` tem cabeçalho `COD_GRANDE_GRUPO;COD_SUBGRUPO_PRINCIPAL;COD_SUBGRUPO;COD_FAMILIA;COD_OCUPACAO;SGL_GRANDE_AREA;NOME_GRANDE_AREA;COD_ATIVIDADE;NOME_ATIVIDADE`. | [ocupação][cbo-ocupacao], [sinônimo][cbo-sinonimo], [lista][cbo-downloads-lista] |
| Codificação | **Mista (a conferir em bytes).** `cbo2002-familia.csv` aparece com caracteres de substituição ("for�as armadas"), sinal de Latin-1 ou Windows-1252, enquanto os outros arquivos lidos mostram acentos corretos. | [lista][cbo-downloads-lista] |
| Códigos | Pelos dados, não por texto da página: ocupação com 6 dígitos (`010105`), família com 4 (`0101`), subgrupo com 3, subgrupo principal com 2 e grande grupo com 1. | [ocupação][cbo-ocupacao], [lista][cbo-downloads-lista] |
| Licença | O rodapé do site diz: "Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada". A frase vale para o site inteiro. Nenhuma licença específica dos arquivos de dados foi encontrada. Os termos de uso do gov.br e o dados.gov.br não foram lidos. | [guia GBO][gbo-servico] |
| Guia Brasileiro de Ocupações (GBO) | O MTE oferece o serviço "Consultar Guia Brasileiro de Ocupações (GBO)", e a página do guia cita a CBO como fonte das informações. Se o GBO substitui a CBO: **não confirmado**. A página de downloads da CBO não menciona o GBO. | [serviço GBO][gbo-servico], [página do GBO][gbo-pagina] |

## Decisão (proposta ao autor)

1. **ESCO.** A fonte é o pacote CSV oficial da versão vigente (v1.2.1), em pt e en, obtido no
   portal ESCO. Como o portal exige e-mail e o aceite da licença, o agente não pode fazer o
   download, e a forma de obtenção fica com a Q-02-1. Recomendação: opção (A), em que o autor
   baixa o pacote uma vez e o script processa o arquivo local. Três motivos: aceitar a licença é
   um ato do autor; a API de web services não anuncia a v1.2.1, e as páginas lidas não trazem
   os termos de uso dela; e a Local API se declara provisória.
2. **CBO.** A fonte são os CSV da CBO 2002 na página de downloads do MTE no gov.br, baixados
   pelo próprio script (sem passo manual), assim que a rede permitir. *Substituída em
   20/12/2026: ver "Atualização de 20/12/2026".*
3. **Como a matriz cita as referências** (seção 4, `Matriz.referencias` e
   `Competencia.referencia_esco`):
   - ocupação ESCO: `{sistema: ESCO, codigo_ou_url: <URI do conceito da ocupação>}`. O URI é o
     identificador da própria ESCO; o código ISCO pertence a outra classificação;
   - ocupação CBO: `{sistema: CBO, codigo_ou_url: <código de 6 dígitos da coluna CODIGO de cbo2002-ocupacao.csv>}`;
   - `referencia_esco` de uma competência: o URI do conceito de habilidade,
     `http://data.europa.eu/esco/skill/<uuid>` (conferido na API pública na revisão de
     02/12/2026: `.../skill/ccd0a1d9-afda-43d9-b901-96344886e14d` é "Python (computer
     programming)"). Grupos de habilidades usam outro padrão (`.../skill/S5.1.0`); o pacote
     baixado confirma os dois;
   - nenhum código entra numa matriz sem estar na cópia local (RN-404). Os códigos da TEC_DEV
     saem da cópia, na tarefa 02.11.
4. **O que entra no recorte** (tarefa 02.4). ESCO: ocupações e habilidades, em pt e en (URI,
   código ISCO da ocupação, rótulo, definição e, se o pacote trouxer, os rótulos alternativos,
   que ajudam a busca da RN-402), e a ligação ocupação–habilidade. CBO: `cbo2002-ocupacao.csv`, `cbo2002-sinonimo.csv` e
   `cbo2002-familia.csv`. O perfil ocupacional da CBO (atividades e competências pessoais) fica
   fora, porque nenhuma RN o usa.
5. **Limite de tamanho.** Proposta: até 10 MB por arquivo em `data/references/`, já recortado.
   O script falha, sem gravar nada, se algum arquivo passar disso.
6. **Versão modificada e atribuição.** O `metadata.json` de cada fonte registra que a cópia é um
   recorte, de qual versão e de quais arquivos ("modified or adapted version … clearly
   indicated"). A frase de atribuição da ESCO entra nos textos fixos da interface e das
   exportações, na etapa 09 (RN-812).

### O que fica para o autor decidir

- **Q-02-1** (issue #3): como obter a ESCO.
- **Licença da CBO para o recorte.** A licença do site é "SemDerivações", e recortar colunas pode
  ser lido como obra derivada. Este registro não é orientação jurídica. As opções
  práticas: (i) versionar o recorte, como planejado; (ii) versionar os CSV da CBO inteiros, sem
  alteração, e recortar só na leitura; (iii) não versionar a CBO e baixá-la no build.
- **GBO.** Se o MTE tratar o GBO como sucessor da CBO, as RN-404 e RN-405 precisam mudar
  primeiro (regra de ouro 7).

## Consequências

- **02.4** usa os formatos registrados aqui nas fixtures sintéticas: `;` e cabeçalho `CODIGO;TITULO`
  na CBO, com detecção de codificação (UTF-8 ou Latin-1), e falha clara se o cabeçalho for outro.
  As colunas literais da ESCO ficam como parâmetro do leitor até a primeira coleta real.
- **02.7** depende da Q-02-1 e de rede. É preciso liberar `www.gov.br` (CBO) no ambiente onde o
  script roda e, se a resposta da Q-02-1 for (B) ou (C), os domínios da ESCO. Uma alternativa é
  rodar o script num workflow do GitHub Actions, que abre um PR com as cópias. O pedido está na
  issue #18. *Substituído em 20/12/2026: ver "Atualização de 20/12/2026".*
- Na primeira coleta real, o PR de 02.7 confere e registra os pontos **não confirmados**: colunas
  literais da ESCO, marca essencial/opcional, variante do
  português e tamanho dos arquivos.
- **Antes da parte da CBO na 02.7** (*feito em parte em 20/12/2026: ver "Atualização de
  20/12/2026"*): o autor abre `cbo.mte.gov.br/cbosite/pages/downloads.jsf`
  no navegador e registra aqui a data e os nomes dos arquivos de lá. Se a versão for mais nova
  que a do gov.br, a fonte oficial passa a ser ela: como o download tem reCAPTCHA, que nem
  script nem agente podem resolver, a CBO ganha passo manual, como a opção (A) da ESCO, e o
  script lê o diretório local (`--cbo-source DIRETORIO`). O cabeçalho de `cbo2002-familia.csv`
  também nunca foi registrado: o script falha com mensagem clara se ele não for `CODIGO;TITULO`.
- **Etapa 09:** frase de atribuição da ESCO nos textos fixos (pt e en) e nas exportações.
- **Etapa 11:** a busca lexical da RN-402 e o rascunho da RN-406 podem receber rótulos ESCO em
  português europeu. Isso fica conferido na cópia.

## Fontes consultadas em 02/12/2026

- <https://esco.ec.europa.eu/en/use-esco/download>
- <https://esco.ec.europa.eu/en/use-esco/download/privacy-statement>
- <https://esco.ec.europa.eu/en/structure-esco-downloadable-datasets>
- <https://esco.ec.europa.eu/en/about-esco/escopedia/escopedia/comma-separated-values-csv?id=120>
- <https://esco.ec.europa.eu/en/use-esco/use-esco-services-api/esco-web-service-api>
- <https://esco.ec.europa.eu/en/about-esco/faq>
- <https://ec.europa.eu/esco/download>
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads>
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/downloads>
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/cbo2002-ocupacao.csv>
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/cbo2002-sinonimo.csv>
- <https://www.gov.br/pt-br/servicos/consultar-guia-brasileiro-de-ocupacoes>
- <https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/acoes-e-programas/programas-projetos-acoes-obras-e-atividades/estatisticas-trabalho/guia-brasileiro-de-ocupacoes>
- Aviso de direitos autorais do pilar de habilidades e competências (não do portal todo): CC BY 4.0 para conteúdo da UE "unless otherwise indicated"; credita O*NET (CC BY 4.0), um checklist do governo do Canadá e fontes das habilidades transversais, uma delas em CC BY-SA 4.0. https://esco.ec.europa.eu/en/copyright-notice-esco-skills-competences
- Não puderam ser lidas: https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/legislacao/cbo,
  https://concla.ibge.gov.br/classificacoes/por-tema/ocupacao/classificacao-brasileira-de-ocupacoes,
  http://www.mtecbo.gov.br/cbosite/pages/downloads.jsf (redirecionamento) e
  https://ck.govdata.gov.br/dataset/cbo (o site não respondeu à leitura).

[esco-download]: https://esco.ec.europa.eu/en/use-esco/download
[esco-privacidade]: https://esco.ec.europa.eu/en/use-esco/download/privacy-statement
[esco-estrutura]: https://esco.ec.europa.eu/en/structure-esco-downloadable-datasets
[esco-csv]: https://esco.ec.europa.eu/en/about-esco/escopedia/escopedia/comma-separated-values-csv?id=120
[esco-api-web]: https://esco.ec.europa.eu/en/use-esco/use-esco-services-api/esco-web-service-api
[esco-faq]: https://esco.ec.europa.eu/en/about-esco/faq
[esco-download-antigo]: https://ec.europa.eu/esco/download
[cbo-downloads]: https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads
[cbo-downloads-lista]: https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/downloads
[cbo-ocupacao]: https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/cbo2002-ocupacao.csv
[cbo-sinonimo]: https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/cbo2002-sinonimo.csv
[gbo-servico]: https://www.gov.br/pt-br/servicos/consultar-guia-brasileiro-de-ocupacoes
[gbo-pagina]: https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/acoes-e-programas/programas-projetos-acoes-obras-e-atividades/estatisticas-trabalho/guia-brasileiro-de-ocupacoes

## Revisão dos fatos em 02/12/2026

Um revisor abriu de novo cada fonte. As 13 páginas citadas existem e nenhuma URL foi inventada.
Ele corrigiu cinco citações inexatas (obtenção da ESCO, "Concept PT", versões da API, título da
página antiga e alcance do aviso de direitos autorais). Também confirmou a data da lista da CBO
e o padrão de URI das habilidades, e registrou a suspeita sobre `cbo.mte.gov.br`, que segue a
conferir. Fontes novas:

- <https://ec.europa.eu/esco/api/search?text=python&type=skill> (padrão de URI das habilidades)
- <https://esco.ec.europa.eu/en/about-esco/escopedia/escopedia/esco-languages> ("Portuguese (pt)", sem variante)
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/informacoes-gerais> (manda consultar `cbo.mte.gov.br`)
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/cbo2002-perfilocupacional.csv> (códigos de 1, 2, 3, 4 e 6 dígitos)
- Não oficiais, só como indício da versão em `cbo.mte.gov.br`:
  <https://github.com/brazilian-utils/javascript/pull/599>,
  <https://github.com/OCA/l10n-brazil/pull/5816>,
  <https://github.com/basedosdados/pipelines/pull/2248>.

## Atualização de 20/12/2026: a CBO vem de `cbo.mte.gov.br`, à mão

**Resposta na #18 (autor, 20/12/2026):** a CBO ganha passo manual, como a opção (A) da ESCO. O
autor baixa os CSV em `cbo.mte.gov.br` e o script lê o diretório local (`--cbo-source
DIRETORIO`). A tarefa 02.12, o workflow manual do GitHub Actions, saiu do plano.

**O que foi conferido em 20/12/2026, do ambiente na nuvem:**

- `cbo.mte.gov.br/cbosite/pages/downloads.jsf` não abriu: a ferramenta de leitura não conseguiu
  ler o site, e um navegador na nuvem teve falha de conexão na página e na página inicial. Por
  isso a data, os nomes dos arquivos de lá e o reCAPTCHA **não foram confirmados**; a 02.7
  registra isso na primeira coleta.
- A lista de downloads do gov.br diz "Atualizado em 06/06/2025" e mostra os mesmos arquivos
  `cbo2002-*.csv` de antes.
- Sites de notícias (não são fonte oficial) dizem que o MTE incluiu seis ocupações na CBO em
  março de 2026: "motorista de transporte por aplicativos", "produtor de arte (audiovisual)",
  "artista visual de jogos eletrônicos", "designer de jogos eletrônicos", "designer de narrativa
  de jogos eletrônicos" e "mestre das culturas populares e tradicionais".
- O `cbo2002-ocupacao.csv` do gov.br, lido até os códigos 8417xx, não tem título com "aplicativo"
  nem "jogos eletrônicos"; a família dos motoristas está lá (por exemplo 782315, "Motorista de
  táxi").

Isso indica que a cópia do gov.br é anterior à atualização de 2026, o que bate com o indício registrado
acima (2.725 ocupações em `cbo.mte.gov.br` contra 2.694 no gov.br). A licença acima foi lida no
site do gov.br; os termos de uso de `cbo.mte.gov.br` não foram lidos, e a 02.7 os registra. A
tarefa 02.13 faz os metadados apontarem `cbo.mte.gov.br` como origem, já que hoje o script
registra o gov.br (feito na 02.13).

Fontes lidas em 20/12/2026:

- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/downloads>
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/cbo2002-ocupacao.csv>
- <https://www.contabeis.com.br/noticias/75591/mte-atualiza-classificacao-brasileira-de-ocupacoes-e-inclui-seis-novas-atividades/> (13/03/2026)
- <https://agenciasebrae.com.br/economia-e-politica/motorista-por-aplicativos-entra-na-classificacao-brasileira-de-ocupacoes/> (16/04/2026)
