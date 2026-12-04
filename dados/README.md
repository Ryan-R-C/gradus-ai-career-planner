# dados/

Arquivos versionados que o código lê. Nenhum deles é escrito de memória: cada conteúdo
tem fonte registrada, e as mudanças entram em PR próprio.

| Caminho | O que é | Quem muda | Regra |
| --- | --- | --- | --- |
| `matrizes/` | Matrizes curadas em YAML, uma por cargo | PR com fonte de cada mudança e revisão humana | RN-403, RN-404 |
| `referencias/` | Cópias locais da ESCO (pt, en) e da CBO | Só `backend/scripts/download_references.py`; nunca à mão | RN-405 |
| `dominios_permitidos.yaml` | Domínios aceitos na busca na web, com área e idiomas | À mão, em PR próprio | RN-607 |
| `dominios_prova.yaml` | Tipo de link de prova por domínio | À mão, em PR próprio | RN-206 |
| `tipos_prova_padrao.yaml` | Tipos de prova para matrizes rascunho | À mão, em PR próprio | RN-605 |
| `termos_proibidos.yaml` | Termos proibidos em texto gerado (pt e en) | À mão, em PR próprio | RN-808 |

Os arquivos `.yaml` são criados nas etapas do plano que precisam deles.
