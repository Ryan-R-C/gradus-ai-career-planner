# Rules (index for Trama)

The Gradus rules existed before Trama and stay where they are. This file is what the owner approves at the spec gate, running `trama approve spec docs/spec/02-rules.md` in their own terminal.

| Source | What it has | sha256 at approval |
| --- | --- | --- |
| `docs/business-rules.md` | business rules (RN-xxx), the source | `94b608bb11313fe5dd129a75d8fa85ff17065313baa3d6071f6a824c50168d7b` |
| `docs/adr/0001-stack-and-architecture.md` | stack and architecture decision | `4031d775d8e4d02177d2306c3ec3829b5bfa7a84fcdfbfcdd85a1494971c5e90` |

The golden rules (the project's non-negotiables) are not in these sources: they live in the "Golden rules" section of `CLAUDE.md`, which cites the RN of each one. `CLAUDE.md` is not hashed because it changes along with the workflow; a change to the golden rules goes through the owner's review in the PR. The Portuguese translations (`docs/regras-de-negocio.md`, `docs/adr/0001-stack-and-architecture.pt-BR.md`) are not hashed either: they change in the same PR as their source.

Changed a source? Update its hash here in the same commit (`sha256sum <file>`). The spec approval stops counting until the owner approves again, which is the point: a new rule does not get in without the gate.
