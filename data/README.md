# data/

Versioned files that the code reads. None of them is written from memory: each content has a
recorded source, and changes go in their own PR.

| Path | What it is | Who changes it | Rule |
| --- | --- | --- | --- |
| `matrices/` | Curated YAML matrices, one folder per role and one file per version (`<ID>/<version>.yaml`), never deleted; curation material in `matrices/curation/` | A PR with the source of each change and human review | RN-403, RN-404, RN-410 |
| `references/` | Local copies of ESCO (pt, en) and CBO | Only `backend/scripts/download_references.py`; never by hand | RN-405 |
| `allowed_domains.yaml` | Domains accepted in web search, with area and languages | By hand, in its own PR | RN-607 |
| `proof_domains.yaml` | Proof link type by domain | By hand, in its own PR | RN-206 |
| `default_proof_types.yaml` | Proof types for draft matrices | By hand, in its own PR | RN-605 |
| `forbidden_terms.yaml` | Forbidden terms in generated text (pt and en) | By hand, in its own PR | RN-808 |

The `.yaml` files are created in the plan stages that need them. The Portuguese stage files in
`docs/plano/` still call this folder `dados/` and use the old file names (`matrizes/`,
`referencias/`, `curadoria/`, `dominios_permitidos.yaml`, `dominios_prova.yaml`,
`tipos_prova_padrao.yaml`, `termos_proibidos.yaml`); `CLAUDE.md`, "The plan", maps them.
