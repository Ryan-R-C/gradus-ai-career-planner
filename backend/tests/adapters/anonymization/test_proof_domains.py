"""Reading and validating `data/proof_domains.yaml` (RN-206; task 04.10).

Each case writes a changed copy of a valid document to `tmp_path`. Only reserved names
(RFC 2606: subdomains of `example.org` and `example.net`) appear in the fixtures. The real file
is created in this task with an empty list; task 04.11 fills it, with human review.
"""

import copy
import datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from gradus.adapters.anonymization.proof_domains import (
    DEFAULT_FILE,
    InvalidProofDomains,
    load_proof_domains,
    read_proof_domains,
)
from gradus.domain.models import PublicProofKind

VALID: dict[str, Any] = {
    "version": "1.0",
    "domains": [
        {
            "domain": "code.example.org",
            "kind": "REPOSITORY",
            "source": "https://code.example.org/about",
            "checked_on": datetime.date(2026, 12, 1),
        },
        {
            "domain": "papers.example.net",
            "kind": "PUBLICATION",
            "source": "https://papers.example.net/help/what-we-host",
            "checked_on": datetime.date(2026, 12, 2),
        },
    ],
}


def _write(tmp_path: Path, document: object) -> Path:
    path = tmp_path / "proof_domains.yaml"
    path.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")
    return path


def _changed(**changes: Any) -> dict[str, Any]:
    document = copy.deepcopy(VALID)
    for key, value in changes.items():
        if key.startswith("entry_"):
            document["domains"][0][key.removeprefix("entry_")] = value
        else:
            document[key] = value
    return document


def test_rn206_proof_domains_validates_schema(tmp_path: Path) -> None:
    result = read_proof_domains(_write(tmp_path, VALID))

    assert result.errors == ()
    assert result.table is not None
    assert result.table.version == "1.0"
    assert [(e.domain, e.kind) for e in result.table.domains] == [
        ("code.example.org", PublicProofKind.REPOSITORY),
        ("papers.example.net", PublicProofKind.PUBLICATION),
    ]
    assert result.table.domains[0].checked_on == datetime.date(2026, 12, 1)


def test_rn206_proof_domains_file_of_the_repository_is_valid() -> None:
    """The versioned file passes its own schema (its entries come with human review, 04.11)."""
    result = read_proof_domains(DEFAULT_FILE)

    assert result.errors == ()
    assert result.table is not None


INVALID = {
    "no version": ({k: v for k, v in VALID.items() if k != "version"}, "missing"),
    "blank version": (_changed(version=" "), "blank_text"),
    "numeric version": (_changed(version=1.0), "string_type"),
    "unknown top key": (_changed(extra="x"), "extra_forbidden"),
    "domains not a list": (_changed(domains={"code.example.org": "REPOSITORY"}), "list_type"),
    "uppercase host": (_changed(entry_domain="Code.example.org"), "invalid_host"),
    "host with scheme": (_changed(entry_domain="https://code.example.org"), "invalid_host"),
    "host with path": (_changed(entry_domain="code.example.org/x"), "invalid_host"),
    "unknown kind": (_changed(entry_kind="REPO"), "enum"),
    "kind OTHER": (_changed(entry_kind="OTHER"), "other_kind"),
    "blank source": (_changed(entry_source=" "), "blank_text"),
    "source not a URL": (_changed(entry_source="the service's help page"), "invalid_source"),
    "checked_on as text": (_changed(entry_checked_on="2026-12-01"), "date_type"),
    "unknown entry key": (_changed(entry_note="x"), "extra_forbidden"),
}


@pytest.mark.parametrize(("document", "code"), INVALID.values(), ids=INVALID.keys())
def test_rn206_proof_domains_refuses_invalid_document(
    tmp_path: Path, document: object, code: str
) -> None:
    result = read_proof_domains(_write(tmp_path, document))

    assert result.table is None
    assert code in {error.code for error in result.errors}


def test_rn206_proof_domains_refuses_a_repeated_domain(tmp_path: Path) -> None:
    document = copy.deepcopy(VALID)
    document["domains"][1]["domain"] = "code.example.org"

    result = read_proof_domains(_write(tmp_path, document))

    assert result.table is None
    assert [(e.code, e.path) for e in result.errors] == [
        ("duplicate_domain", ("domains", "[1]", "domain"))
    ]


@pytest.mark.parametrize(
    ("content", "code"),
    [
        ("version: '1.0'\nversion: '1.1'\ndomains: []\n", "duplicate_key"),
        ("version: '1.0'\ndomains: [\n", "invalid_yaml"),
    ],
    ids=["repeated key", "broken yaml"],
)
def test_rn206_proof_domains_refuses_unreadable_yaml(
    tmp_path: Path, content: str, code: str
) -> None:
    path = tmp_path / "proof_domains.yaml"
    path.write_text(content, encoding="utf-8")

    result = read_proof_domains(path)

    assert result.table is None
    assert [error.code for error in result.errors] == [code]


def test_rn206_proof_domains_missing_file_is_an_error(tmp_path: Path) -> None:
    result = read_proof_domains(tmp_path / "absent.yaml")

    assert [error.code for error in result.errors] == ["missing_file"]


def test_rn206_load_proof_domains_raises_on_an_invalid_file(tmp_path: Path) -> None:
    path = _write(tmp_path, _changed(entry_kind="REPO"))

    with pytest.raises(InvalidProofDomains):
        load_proof_domains(path)


def test_rn206_load_proof_domains_returns_the_table(tmp_path: Path) -> None:
    table = load_proof_domains(_write(tmp_path, VALID))

    assert len(table.domains) == 2
