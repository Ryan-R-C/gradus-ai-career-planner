"""Port for the local reference copies (ESCO and CBO)."""

from typing import Protocol

from gradus.domain.models import ReferenceSystem


class MissingLocalCopy(RuntimeError):
    """A system's local copy is missing or incomplete; the message says how to generate it.

    It lives in the port, not in the adapter, so use cases can handle it.
    """


class References(Protocol):
    """Lookup in the local copies in `dados/referencias/`.

    Codes are compared in the canonical form of ADR 0003, without normalization: the 6 digits of
    the occupation in the CBO and the concept's full URI in ESCO. ESCO occupations and skills are
    not interchangeable: `Matrix.references` cites occupations, and a competency's
    `esco_reference` cites a skill. The role search from stage 11 joins this port later.

    Both methods raise `MissingLocalCopy` when the queried system's copy is missing.
    """

    def exists(self, system: ReferenceSystem, identifier: str) -> bool:
        """RN-404: the occupation exists in the local copy. ESCO and CBO only; another system is
        a ValueError."""
        ...

    def esco_skill_exists(self, uri: str) -> bool:
        """RN-404: the ESCO skill exists in the local copy."""
        ...
