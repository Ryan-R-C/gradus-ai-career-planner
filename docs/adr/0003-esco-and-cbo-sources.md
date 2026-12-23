# ADR 0003 — Official ESCO and CBO sources

[Português](0003-esco-and-cbo-sources.pt-BR.md)

- Status: proposed. The choice of source is the author's and takes effect when this ADR is
  merged. How ESCO is obtained depends on the answer to Q-02-1 (issue #3).
- Date: 2026-12-02
- Task: 02.3 (`docs/plano/etapa-02-matrizes-e-referencias.md`)

## Context

RN-404 checks that the ESCO and CBO codes of every matrix exist in local copies. RN-405 requires
these copies to be downloaded by a script, with the collection date, and versioned in
`data/references/` without manual edits. RN-402 runs a lexical search on them, and RN-406
generates the draft matrix from the occupation's description and skills. Golden rule 4 forbids
writing codes, URLs and requirements from memory.

**Method.** All pages below were opened on 2026-12-02 with a web reading tool. Each fact comes
with the page it was taken from. Whatever no page that was read says is marked **not
confirmed**, and was not filled in from memory. Some passages of long pages arrived summarized by
the tool and are marked **(to be checked)**.

**Environment network.** The shell of the cloud development environment cannot reach the
sources: the outbound proxy refuses the connection (`CONNECT tunnel failed, response 403`) to
`esco.ec.europa.eu`, `ec.europa.eu`, `cbo.mte.gov.br` and `www.gov.br`. That is why task 02.7
needs network access, or another place to run the script (see "Consequences").

## ESCO

| Item | What the source says | Page |
| --- | --- | --- |
| Official source | ESCO portal, from the European Commission | [download][esco-download] |
| Current version | "Current version: ESCO v1.2.1 (Last update 10/12/2025)". The last major version, v1.2.0, was "released in May 2024". | [download][esco-download] |
| How to obtain it | Free. Steps: choose the package; go to the privacy statement; accept it and give an email address; receive the package link by email. There is no login. The form also requires "Organization type" and "Intended use", three acceptance boxes and a **CAPTCHA**. | [download][esco-download] |
| What the email is for | Name and email are collected "to identify persons downloading the ESCO classification and thus accepting the license agreement", and kept for up to two years. | [privacy][esco-privacidade] |
| Formats and languages | RDF, TTL, ODS, CSV, XML and JSON-LD, in ESCO's 28 languages, pt and en among them. The CSV package is chosen per language. | [download][esco-download] |
| Files in the CSV package | 19 per language, among them `occupations`, `skills`, `occupationSkillRelations`, `skillSkillRelations`, `skillsHierarchy`, `ISCOGroups` and `broaderRelationsOccPillar` (e.g.: `skills_en`). | [structure][esco-estrutura] |
| Fields described | Occupations: Concept URI, Concept type, ISCO code, Concept PT, Definition, Parent Concept URI, Parent ISCO code. Skills: Concept URI, Concept type, Concept PT, Definition. "Concept PT" is the "Preferred term of the concept in the selected language". The page also mentions relations with qualifications and EURES tables that are not among the 19 files; it seems out of date. | [CSV][esco-csv] |
| Literal column names, separator and encoding | **Not confirmed.** The pages describe the fields, but do not show the literal header. The same goes for the columns of `occupationSkillRelations` and the essential/optional mark. | — |
| Identifier | The concept's URI. Example from the source itself: `http://data.europa.eu/esco/occupation/528f90ed-e250-48bd-aacc-ffb7b1de5654`. "In ESCO, each occupation is mapped to exactly one ISCO-08 code." The URI pattern of skills is **not confirmed**. | [web API][esco-api-web], [structure][esco-estrutura] |
| Skills and the occupation–skill link | Yes: `skills`, `occupationSkillRelations` and `skillSkillRelations` are part of the package. | [structure][esco-estrutura] |
| Web services API | "Currently, the default ESCO version is v1.0.9. The latest version, v1.2.0, is also available." The versions (v 1.0.9, v 1.1.2 and v 1.2.0) are chosen by `selectedVersion`, and the page does not announce v1.2.1. The public search (`https://ec.europa.eu/esco/api/search`) answered without registration in the 2026-12-02 review. API license, limits and terms of use: **not confirmed**. | [web API][esco-api-web] |
| ESCO Local API | Distributed as a zip. "The current local API version is provided for reference only and will be replaced shortly." | [download][esco-download] |
| Data license | ESCO "can be downloaded, used, reproduced and reused for any purpose", under Commission Decision 2011/833/EU. "Any modified or adapted version of ESCO must be clearly indicated as such." Attribution required in services: "This service uses the ESCO classification of the European Commission." | [privacy][esco-privacidade], section B |
| Variant of Portuguese | **Not confirmed** whether European or Brazilian. | — |
| Package size | **Not confirmed.** | — |
| Page not to use | `https://ec.europa.eu/esco/download` has the title "ESCO - European Commission" and the header "PRD Esco Files - Download", and lists only versions v1.0.3 and v1.1.0. | [old download][esco-download-antigo] |

## CBO

| Item | What the source says | Page |
| --- | --- | --- |
| Official source | The CBO "Downloads" page, from the Brazilian Ministry of Labour and Employment (MTE), on gov.br. `mtecbo.gov.br` goes into a redirect loop, and `cbo.mte.gov.br` did not answer the reading. **To be checked by the author:** the CBO "Informações Gerais" page on gov.br says to consult `cbo.mte.gov.br`, and third-party PRs on GitHub (not an official source) say there is a "Estrutura CBO (CSV)" there dated 2026-07-10, with 2,725 occupations (the gov.br CSV has 2,694), with the download behind a reCAPTCHA. See Consequences. | [downloads][cbo-downloads], [list][cbo-downloads-lista] |
| Version | CBO 2002 (the files' name). The list shows "Publicado em 31/10/2023 10h35" (published on 2023-10-31) and "Atualizado em 06/06/2025 14h20" (updated on 2025-06-06). | [list][cbo-downloads-lista] |
| How to obtain it | Direct download, without login or form. | [list][cbo-downloads-lista] |
| Files | 16 items, among them `cbo2002-ocupacao.csv`, `cbo2002-sinonimo.csv`, `cbo2002-familia.csv`, `cbo2002-subgrupo.csv`, `cbo2002-subgrupo-principal.csv`, `cbo2002-grande-grupo.csv`, `cbo2002-perfilocupacional.csv` and `estrutura-cbo.zip`, besides PDFs and installers of the lookup program. | [list][cbo-downloads-lista] |
| Format | CSV separated by `;`. `cbo2002-ocupacao.csv` has the header `CODIGO;TITULO` (e.g.: `010105;Oficial general da aeronáutica`). `cbo2002-sinonimo.csv` also has `CODIGO;TITULO`, with several synonyms per code. `cbo2002-perfilocupacional.csv` has the header `COD_GRANDE_GRUPO;COD_SUBGRUPO_PRINCIPAL;COD_SUBGRUPO;COD_FAMILIA;COD_OCUPACAO;SGL_GRANDE_AREA;NOME_GRANDE_AREA;COD_ATIVIDADE;NOME_ATIVIDADE`. | [occupation][cbo-ocupacao], [synonym][cbo-sinonimo], [list][cbo-downloads-lista] |
| Encoding | **Mixed (to be checked in bytes).** `cbo2002-familia.csv` shows up with replacement characters ("for�as armadas"), a sign of Latin-1 or Windows-1252, while the other files that were read show correct accents. | [list][cbo-downloads-lista] |
| Codes | From the data, not from the page's text: an occupation has 6 digits (`010105`), a family 4 (`0101`), a subgroup 3, a main subgroup 2 and a major group 1. | [occupation][cbo-ocupacao], [list][cbo-downloads-lista] |
| License | The site's footer says: "Todo o conteúdo deste site está publicado sob a licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada" (all content on this site is published under the Creative Commons Attribution-NoDerivs 3.0 Unported license). The sentence covers the whole site. No license specific to the data files was found. The gov.br terms of use and dados.gov.br were not read. | [GBO guide][gbo-servico] |
| Brazilian Occupations Guide (GBO) | The MTE offers the service "Consultar Guia Brasileiro de Ocupações (GBO)", and the guide's page cites the CBO as the source of its information. Whether the GBO replaces the CBO: **not confirmed**. The CBO downloads page does not mention the GBO. | [GBO service][gbo-servico], [GBO page][gbo-pagina] |

## Decision (proposed to the author)

1. **ESCO.** The source is the official CSV package of the current version (v1.2.1), in pt and
   en, obtained from the ESCO portal. Since the portal requires an email and accepting the
   license, the agent cannot do the download, and how it is obtained is up to Q-02-1.
   Recommendation: option (A), in which the author downloads the package once and the script
   processes the local file. Three reasons: accepting the license is an act of the author; the
   web services API does not announce v1.2.1, and the pages that were read do not show its terms
   of use; and the Local API declares itself provisional.
2. **CBO.** The source is the CBO 2002 CSVs on the MTE downloads page on gov.br, downloaded by
   the script itself (with no manual step), as soon as the network allows. *Superseded on
   2026-12-20: see "Update on 2026-12-20".*
3. **How the matrix cites the references** (section 4, `Matrix.references` and
   `Competency.esco_reference`):
   - ESCO occupation: `{system: ESCO, code_or_url: <URI of the occupation concept>}`. The URI is
     ESCO's own identifier; the ISCO code belongs to another classification;
   - CBO occupation: `{system: CBO, code_or_url: <6-digit code from the CODIGO column of cbo2002-ocupacao.csv>}`;
   - a competency's `esco_reference`: the URI of the skill concept,
     `http://data.europa.eu/esco/skill/<uuid>` (checked in the public API in the 2026-12-02
     review: `.../skill/ccd0a1d9-afda-43d9-b901-96344886e14d` is "Python (computer
     programming)"). Skill groups use another pattern (`.../skill/S5.1.0`); the downloaded
     package confirms both;
   - no code enters a matrix without being in the local copy (RN-404). TEC_DEV's codes come from
     the copy, in task 02.11.
4. **What goes into the subset** (task 02.4). ESCO: occupations and skills, in pt and en (URI, the
   occupation's ISCO code, label, definition and, if the package has them, the alternative
   labels, which help RN-402's search), and the occupation–skill link. CBO:
   `cbo2002-ocupacao.csv`, `cbo2002-sinonimo.csv` and `cbo2002-familia.csv`. The CBO's
   occupational profile (activities and personal competencies) is left out, because no RN uses
   it.
5. **Size limit.** Proposal: up to 10 MB per file in `data/references/`, already subset. The
   script fails, without writing anything, if any file goes over that.
6. **Modified version and attribution.** Each source's `metadata.json` records that the copy is a
   subset, of which version and of which files ("modified or adapted version … clearly
   indicated"). ESCO's attribution sentence goes into the fixed texts of the interface and of the
   exports, in stage 09 (RN-812).

### What is left for the author to decide

- **Q-02-1** (issue #3): how to obtain ESCO.
- **CBO license for the subset.** The site's license is "SemDerivações" (NoDerivs), and subsetting columns may be
  read as a derivative work. This record is not legal advice. The practical options: (i) version
  the subset, as planned; (ii) version the whole CBO CSVs, unchanged, and subset only when
  reading; (iii) do not version the CBO and download it at build time.
- **GBO.** If the MTE treats the GBO as the CBO's successor, RN-404 and RN-405 need to change
  first (golden rule 7).

## Consequences

- **02.4** uses the formats recorded here in the synthetic fixtures: `;` and the `CODIGO;TITULO`
  header in the CBO, with encoding detection (UTF-8 or Latin-1), and a clear failure if the
  header is different. ESCO's literal columns stay a parameter of the reader until the first real
  collection.
- **02.7** depends on Q-02-1 and on the network. `www.gov.br` (CBO) has to be allowed in the
  environment where the script runs and, if the answer to Q-02-1 is (B) or (C), the ESCO domains
  too. An alternative is to run the script in a GitHub Actions workflow, which opens a PR with
  the copies. The request is in issue #18. *Superseded on 2026-12-20: see "Update on
  2026-12-20".*
- On the first real collection, the 02.7 PR checks and records the **not confirmed** points:
  ESCO's literal columns, the essential/optional mark, the variant of Portuguese and the size of
  the files.
- **Before the CBO part of 02.7** (*partly done on 2026-12-20: see "Update on 2026-12-20"*): the
  author opens `cbo.mte.gov.br/cbosite/pages/downloads.jsf`
  in the browser and records here the date and the names of the files there. If that version is
  newer than gov.br's, it becomes the official source: since its download has a reCAPTCHA, which
  neither a script nor an agent can solve, the CBO gets a manual step, like ESCO's option (A),
  and the script reads the local directory (`--cbo-source DIRECTORY`). The header of
  `cbo2002-familia.csv` was never recorded either: the script fails with a clear message if it is
  not `CODIGO;TITULO`.
- **Stage 09:** ESCO's attribution sentence in the fixed texts (pt and en) and in the exports.
- **Stage 11:** RN-402's lexical search and RN-406's draft may receive ESCO labels in European
  Portuguese. This is checked in the copy.

## Sources consulted on 2026-12-02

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
- Copyright notice of the skills and competences pillar (not of the whole portal): CC BY 4.0 for
  EU content "unless otherwise indicated"; it credits O*NET (CC BY 4.0), a checklist from the
  government of Canada and sources of the transversal skills, one of them under CC BY-SA 4.0.
  https://esco.ec.europa.eu/en/copyright-notice-esco-skills-competences
- Could not be read: https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/legislacao/cbo,
  https://concla.ibge.gov.br/classificacoes/por-tema/ocupacao/classificacao-brasileira-de-ocupacoes,
  http://www.mtecbo.gov.br/cbosite/pages/downloads.jsf (redirect) and
  https://ck.govdata.gov.br/dataset/cbo (the site did not answer the reading).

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

## Review of the facts on 2026-12-02

A reviewer opened each source again. The 13 cited pages exist and no URL was invented. They
corrected five inexact citations (how ESCO is obtained, "Concept PT", API versions, title of the
old page and scope of the copyright notice). They also confirmed the date of the CBO list and the
URI pattern of skills, and recorded the suspicion about `cbo.mte.gov.br`, which remains to be
checked. New sources:

- <https://ec.europa.eu/esco/api/search?text=python&type=skill> (URI pattern of skills)
- <https://esco.ec.europa.eu/en/about-esco/escopedia/escopedia/esco-languages> ("Portuguese (pt)", without a variant)
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/informacoes-gerais> (says to consult `cbo.mte.gov.br`)
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/cbo2002-perfilocupacional.csv> (codes with 1, 2, 3, 4 and 6 digits)
- Unofficial, only as a hint of the version at `cbo.mte.gov.br`:
  <https://github.com/brazilian-utils/javascript/pull/599>,
  <https://github.com/OCA/l10n-brazil/pull/5816>,
  <https://github.com/basedosdados/pipelines/pull/2248>.

## Update on 2026-12-20: the CBO comes from `cbo.mte.gov.br`, by hand

**Answer in #18 (author, 2026-12-20):** the CBO gets a manual step, like ESCO's option (A). The
author downloads the CSVs from `cbo.mte.gov.br` and the script reads the local directory
(`--cbo-source DIRECTORY`). Task 02.12, the manual GitHub Actions workflow, left the plan.

**What was checked, on 2026-12-20, from the cloud environment:**

- `cbo.mte.gov.br/cbosite/pages/downloads.jsf` could not be opened: the fetch tool could not
  read the site, and a cloud browser got a connection failure on the page and on the site's home.
  So the date, the names of the files there and the reCAPTCHA were **not confirmed**; 02.7
  records them on the first collection.
- The gov.br downloads list says "Atualizado em 06/06/2025" and lists the same `cbo2002-*.csv`
  files as before.
- News sites (not official sources) report that the MTE added six occupations to the CBO in
  March 2026: "motorista de transporte por aplicativos", "produtor de arte (audiovisual)",
  "artista visual de jogos eletrônicos", "designer de jogos eletrônicos", "designer de narrativa
  de jogos eletrônicos" and "mestre das culturas populares e tradicionais".
- The gov.br `cbo2002-ocupacao.csv`, read up to the 8417xx codes, has no title with "aplicativo"
  or "jogos eletrônicos"; the drivers' family is there (for example 782315, "Motorista de táxi").

This indicates that the gov.br copy predates the 2026 update, which matches the hint recorded above (2,725
occupations at `cbo.mte.gov.br` against 2,694 on gov.br). The license above was read on the
gov.br site; the terms of use of `cbo.mte.gov.br` were not read, and 02.7 records them. Task
02.13 makes the metadata name `cbo.mte.gov.br` as the origin, since the script records gov.br
today (done in 02.13).

Sources read on 2026-12-20:

- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/downloads>
- <https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/cbo/servicos/downloads/cbo2002-ocupacao.csv>
- <https://www.contabeis.com.br/noticias/75591/mte-atualiza-classificacao-brasileira-de-ocupacoes-e-inclui-seis-novas-atividades/> (2026-03-13)
- <https://agenciasebrae.com.br/economia-e-politica/motorista-por-aplicativos-entra-na-classificacao-brasileira-de-ocupacoes/> (2026-04-16)
