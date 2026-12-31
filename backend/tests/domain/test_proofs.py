"""Kind of a link by its domain (RN-206; section 4, `PublicProof.kind`; task 04.10).

The tables are built here with reserved, obviously fictitious names (RFC 2606: subdomains of
`example.org`, `example.net`, `example.com`). The real table, `data/proof_domains.yaml`, is
filled with human review in task 04.11.
"""

import datetime

import pytest

from gradus.domain.models import PublicProofKind
from gradus.domain.proofs import (
    ProofDomain,
    ProofDomainTable,
    classify_link,
    classify_url,
    link_host,
)

CHECKED_ON = datetime.date(2026, 12, 1)
SOURCE = "https://www.example.org/about"


def _entry(domain: str, kind: PublicProofKind) -> ProofDomain:
    return ProofDomain(domain=domain, kind=kind, source=SOURCE, checked_on=CHECKED_ON)


TABLE = ProofDomainTable(
    version="1.0",
    domains=(
        _entry("code.example.org", PublicProofKind.REPOSITORY),
        _entry("papers.example.net", PublicProofKind.PUBLICATION),
        _entry("cv.example.com", PublicProofKind.ACADEMIC_CV),
        _entry("folio.example.org", PublicProofKind.PORTFOLIO),
    ),
)


@pytest.mark.parametrize(
    ("host", "kind"),
    [
        ("code.example.org", PublicProofKind.REPOSITORY),
        ("papers.example.net", PublicProofKind.PUBLICATION),
        ("cv.example.com", PublicProofKind.ACADEMIC_CV),
        ("folio.example.org", PublicProofKind.PORTFOLIO),
    ],
)
def test_rn206_kind_by_domain_per_table(host: str, kind: PublicProofKind) -> None:
    assert classify_link(host, TABLE) is kind


def test_rn206_kind_by_domain_ignores_host_case() -> None:
    assert classify_link("Code.EXAMPLE.org", TABLE) is PublicProofKind.REPOSITORY


@pytest.mark.parametrize(
    ("host", "kind"),
    [
        ("team.code.example.org", PublicProofKind.REPOSITORY),
        ("www.code.example.org", PublicProofKind.REPOSITORY),
        ("a.b.papers.example.net", PublicProofKind.PUBLICATION),
        ("someone.folio.example.org", PublicProofKind.PORTFOLIO),
    ],
)
def test_rn206_subdomain_of_listed_domain_inherits_the_kind(
    host: str, kind: PublicProofKind
) -> None:
    assert classify_link(host, TABLE) is kind


def test_rn206_subdomain_takes_the_kind_of_the_most_specific_listed_domain() -> None:
    table = ProofDomainTable(
        version="1.0",
        domains=(
            _entry("example.org", PublicProofKind.PORTFOLIO),
            _entry("code.example.org", PublicProofKind.REPOSITORY),
        ),
    )

    assert classify_link("team.code.example.org", table) is PublicProofKind.REPOSITORY
    assert classify_link("blog.example.org", table) is PublicProofKind.PORTFOLIO


@pytest.mark.parametrize(
    "host",
    [
        "example.org",  # the parent of a listed domain does not inherit
        "notcode.example.org",  # not a whole label: not a subdomain of code.example.org
        "code.example.org.example.net",  # the listed domain in the middle
        "other.example.com",
        "code-example.org",
    ],
)
def test_rn206_domain_outside_the_table_is_other(host: str) -> None:
    assert classify_link(host, TABLE) is PublicProofKind.OTHER


@pytest.mark.parametrize(
    "host",
    [
        "",
        "code.example.org:8080",
        "code.example.org.",
        "*.code.example.org",
        "c\u212aode.example.org",
    ],
    ids=["empty", "port", "trailing dot", "wildcard", "non-ascii"],
)
def test_rn206_invalid_host_is_other(host: str) -> None:
    assert classify_link(host, TABLE) is PublicProofKind.OTHER


def test_rn206_empty_table_makes_every_link_other() -> None:
    empty = ProofDomainTable(version="1.0", domains=())

    assert classify_link("code.example.org", empty) is PublicProofKind.OTHER


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"domain": "Code.example.org"}, "domain must be"),
        ({"domain": "https://code.example.org"}, "domain must be"),
        ({"domain": "code.example.org/path"}, "domain must be"),
        ({"domain": "localhost"}, "domain must be"),
        ({"kind": "REPO"}, "not a valid PublicProofKind"),
        ({"kind": PublicProofKind.OTHER}, "other than OTHER"),
        ({"source": "  "}, "source must be"),
        ({"checked_on": datetime.datetime(2026, 12, 1, 10, 0, tzinfo=datetime.UTC)}, "checked_on"),
        ({"checked_on": "2026-12-01"}, "checked_on must be"),
    ],
)
def test_rn206_proof_domain_refuses_invalid_entry(changes: dict[str, object], message: str) -> None:
    fields: dict[str, object] = {
        "domain": "code.example.org",
        "kind": PublicProofKind.REPOSITORY,
        "source": SOURCE,
        "checked_on": CHECKED_ON,
        **changes,
    }

    with pytest.raises(ValueError, match=message):
        ProofDomain(**fields)  # type: ignore[arg-type]


def test_rn206_proof_domain_table_refuses_a_repeated_domain() -> None:
    with pytest.raises(ValueError, match="only once"):
        ProofDomainTable(
            version="1.0",
            domains=(
                _entry("code.example.org", PublicProofKind.REPOSITORY),
                _entry("code.example.org", PublicProofKind.PORTFOLIO),
            ),
        )


def test_rn206_proof_domain_table_refuses_a_blank_version() -> None:
    with pytest.raises(ValueError, match="version must be"):
        ProofDomainTable(version=" ", domains=())


def test_rn206_proof_domain_kind_accepts_the_enum_value_text() -> None:
    entry = ProofDomain(
        domain="code.example.org",
        kind="REPOSITORY",  # type: ignore[arg-type]
        source=SOURCE,
        checked_on=CHECKED_ON,
    )

    assert entry.kind is PublicProofKind.REPOSITORY


@pytest.mark.parametrize(
    ("url", "host"),
    [
        ("https://code.example.org/x", "code.example.org"),
        ("HTTPS://User:secret@Team.Code.Example.org:8443/x?y=1#z", "team.code.example.org"),
        ("https://code.example.org?tab=1", "code.example.org"),
        ("www.Example.net/x", "www.example.net"),
        ("code.example.org/x/y", "code.example.org"),
        ("code.example.org#top", "code.example.org"),
        ("code.example.org:8080", "code.example.org"),
        ("Jo\u00e3o.example.org/x", "Jo\u00e3o.example.org"),
    ],
)
def test_rn206_link_host_is_the_lowercase_host_without_user_or_port(url: str, host: str) -> None:
    assert link_host(url) == host


@pytest.mark.parametrize(
    ("url", "kind"),
    [
        ("https://code.example.org/projeto", PublicProofKind.REPOSITORY),
        ("https://team.code.example.org/projeto", PublicProofKind.REPOSITORY),
        ("www.code.example.org/projeto", PublicProofKind.REPOSITORY),
        ("papers.example.net/artigo-1", PublicProofKind.PUBLICATION),
        ("https://notcode.example.org/projeto", PublicProofKind.OTHER),
        ("https://other.example.com/projeto", PublicProofKind.OTHER),
        ("https://c\u00f3de.example.org/projeto", PublicProofKind.OTHER),
    ],
)
def test_rn206_kind_of_a_url_by_its_host(url: str, kind: PublicProofKind) -> None:
    assert classify_url(url, TABLE) is kind
