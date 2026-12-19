# Regras (índice para a Trama)

As regras do Gradus já existiam antes da Trama e continuam onde estão. Este arquivo é o que o dono aprova no portão da spec (`/trama-agent:approve spec docs/spec/02-rules.md`).

| Fonte | O que tem | sha256 na aprovação |
| --- | --- | --- |
| `docs/regras-de-negocio.md` | regras de negócio (RN-xxx) | `175278f6b609f8668d1a73904d1bdf577e19246ccd7d96f19041c2b914d17ce5` |
| `docs/adr/0001-stack-and-architecture.pt-BR.md` | decisão de stack e arquitetura | `8317358333f8f9dce09d976d86d3751bbbb8397b7698fa7b7834ccab7ae13e7a` |

As regras de ouro (os não negociáveis do projeto) não estão nessas fontes: ficam na seção "Regras de ouro" do `CLAUDE.md`, que cita as RN de cada uma. O `CLAUDE.md` não entra no hash porque muda junto com o fluxo de trabalho; mudança nas regras de ouro passa pela revisão do dono no PR.

Mudou uma fonte? Atualize o hash dela aqui no mesmo commit (`sha256sum <arquivo>`). A aprovação da spec deixa de valer até o dono aprovar de novo, que é o objetivo: regra nova não entra sem portão.
