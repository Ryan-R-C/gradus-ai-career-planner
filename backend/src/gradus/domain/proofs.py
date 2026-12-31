"""Kind of a public proof link by its domain (RN-206; section 4, `PublicProof.kind`; task 04.10;
stage 4, decision 10).

The table comes from `data/proof_domains.yaml`, read and validated in the anonymization adapter
(no new port). Here it is only data: each entry is a bare host, its kind, the source that shows
what the service hosts and the date a person checked it. The classification is pure: a host equal
to a listed domain, or below it by whole labels, takes that domain's kind; anything else is OTHER.
"""

from dataclasses import dataclass
from datetime import date, datetime

from gradus.domain.models import PublicProofKind, is_valid_host

__all__ = ["ProofDomain", "ProofDomainTable", "classify_link"]


@dataclass(frozen=True, kw_only=True)
class ProofDomain:
    """RN-206: one entry of the table. `domain` is a bare lowercase host; `kind` is never OTHER,
    which is the kind of every host outside the table."""

    domain: str
    kind: PublicProofKind
    source: str
    checked_on: date

    def __post_init__(self) -> None:
        if not isinstance(self.domain, str) or not is_valid_host(self.domain):
            raise ValueError(f"domain must be a bare lowercase host: {self.domain!r}")
        kind = PublicProofKind(self.kind)
        if kind is PublicProofKind.OTHER:
            raise ValueError("a listed domain needs a kind other than OTHER (RN-206)")
        object.__setattr__(self, "kind", kind)
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("source must be non-blank text")
        if isinstance(self.checked_on, datetime) or not isinstance(self.checked_on, date):
            raise ValueError(f"checked_on must be a date: {self.checked_on!r}")


@dataclass(frozen=True, kw_only=True)
class ProofDomainTable:
    """RN-206: the versioned table of `data/proof_domains.yaml`; each domain appears once."""

    version: str
    domains: tuple[ProofDomain, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.version, str) or not self.version.strip():
            raise ValueError("version must be non-blank text")
        object.__setattr__(self, "domains", tuple(self.domains))
        names = [entry.domain for entry in self.domains]
        if len(set(names)) != len(names):
            raise ValueError("a domain appears only once in the table")


def classify_link(host: str, table: ProofDomainTable) -> PublicProofKind:
    """RN-206 (decision 10): the kind of a link by its host.

    A host equal to a listed domain, or a subdomain of it by whole labels (`team.code.example.org`
    for `code.example.org`, never `notcode.example.org`), takes that domain's kind; when more than
    one listed domain covers the host, the longest (most specific) one decides. Anything else is
    OTHER. Host names are case-insensitive, so an ASCII host is compared in lowercase; a string
    that is not a valid host once lowercased (port, trailing dot, path, empty, `*`) is OTHER. A
    non-ASCII host is OTHER before lowercasing, because Unicode case folding would turn some
    letters into ASCII ones (the Kelvin sign becomes `k`); internationalized names come in their
    ASCII (punycode) form.
    """
    if not host.isascii():
        return PublicProofKind.OTHER
    normalized = host.lower()
    if not is_valid_host(normalized):
        return PublicProofKind.OTHER
    covering = [
        entry
        for entry in table.domains
        if normalized == entry.domain or normalized.endswith("." + entry.domain)
    ]
    if not covering:
        return PublicProofKind.OTHER
    return max(covering, key=lambda entry: len(entry.domain)).kind
