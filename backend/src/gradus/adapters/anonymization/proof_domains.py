"""Reads and validates `data/proof_domains.yaml`, the table of the link kind by domain (RN-206;
task 04.10; stage 4, decision 10: the reading stays in the anonymization adapter, with no new
port).

Schema (keys in the code's names; unknown keys are refused):

    version: "1.0"                # a YAML string
    domains:
      - domain: code.example.org  # bare host in lowercase: no scheme, path or port
        kind: REPOSITORY          # PublicProofKind other than OTHER (outside the table is OTHER)
        source: https://...       # a page of the service itself that shows what it hosts
        checked_on: 2026-12-01    # a YAML date: when a person checked the source

Each domain appears once. The file is created in task 04.10 with an empty list; task 04.11 fills
it, with human review (golden rule 4: no domain, source or date from memory).

`read_proof_domains` never raises because of the file's content: every problem becomes a
`ListFileError` with the file, the field path and a code. The YAML is read with the same strict
`yaml.SafeLoader` subclass as the other lists of `data/` (`adapters/lists/files.load_yaml`), which
also refuses a repeated key and the merge key `<<`. Reading only: nothing is written, nothing is
logged (RN-208, RN-804), and the file holds no personal data.
"""

import datetime
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Final

from pydantic import AfterValidator, BaseModel, ConfigDict, Strict, StrictStr, ValidationError
from pydantic_core import PydanticCustomError

from gradus.adapters.lists.files import ListFileError, load_yaml, location, non_blank
from gradus.domain.models import PublicProofKind, is_valid_host
from gradus.domain.proofs import ProofDomain, ProofDomainTable

DEFAULT_FILE: Final = Path(__file__).resolve().parents[5] / "data" / "proof_domains.yaml"

_SOURCE: Final = re.compile(r"https?://[^\s/?#]+\S*")


class InvalidProofDomains(ValueError):
    """RN-206: `data/proof_domains.yaml` is missing or does not pass its schema."""


@dataclass(frozen=True, kw_only=True)
class ProofDomainsResult:
    """The table, only when `errors` is empty."""

    table: ProofDomainTable | None
    errors: tuple[ListFileError, ...]


# ---------------------------------------------------------------- schema


def _host(value: str) -> str:
    if not is_valid_host(value):
        raise PydanticCustomError(
            "invalid_host", "must be a lowercase host, without scheme, path or port"
        )
    return value


def _not_other(value: PublicProofKind) -> PublicProofKind:
    if value is PublicProofKind.OTHER:
        raise PydanticCustomError("other_kind", "a listed domain needs a kind other than OTHER")
    return value


def _source(value: str) -> str:
    if _SOURCE.fullmatch(value) is None:
        raise PydanticCustomError("invalid_source", "must be an http(s) URL without spaces")
    return value


_Text = Annotated[StrictStr, AfterValidator(non_blank)]


class _Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    domain: Annotated[StrictStr, AfterValidator(_host)]
    kind: Annotated[PublicProofKind, AfterValidator(_not_other)]
    source: Annotated[_Text, AfterValidator(_source)]
    checked_on: Annotated[datetime.date, Strict()]


class _Document(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: _Text
    domains: list[_Entry]


# ---------------------------------------------------------------- reading


def read_proof_domains(path: Path) -> ProofDomainsResult:
    """RN-206: the validated table, or every problem found in the file."""

    def failure(*errors: ListFileError) -> ProofDomainsResult:
        return ProofDomainsResult(table=None, errors=errors)

    def error(code: str, where: tuple[str, ...] = ()) -> ListFileError:
        return ListFileError(file=path.name, path=where, code=code)

    raw, unreadable = load_yaml(path)
    if unreadable is not None:
        return failure(unreadable)

    try:
        document = _Document.model_validate(raw)
    except ValidationError as exc:
        return failure(*(error(item["type"], location(item["loc"])) for item in exc.errors()))

    seen: set[str] = set()
    duplicates: list[ListFileError] = []
    for position, entry in enumerate(document.domains):
        if entry.domain in seen:
            duplicates.append(error("duplicate_domain", ("domains", f"[{position}]", "domain")))
        seen.add(entry.domain)
    if duplicates:
        return failure(*duplicates)

    table = ProofDomainTable(
        version=document.version,
        domains=tuple(
            ProofDomain(
                domain=entry.domain,
                kind=entry.kind,
                source=entry.source,
                checked_on=entry.checked_on,
            )
            for entry in document.domains
        ),
    )
    return ProofDomainsResult(table=table, errors=())


def load_proof_domains(path: Path = DEFAULT_FILE) -> ProofDomainTable:
    """RN-206: the table of `path`; raises `InvalidProofDomains` listing every problem."""
    result = read_proof_domains(path)
    if result.table is None:
        problems = "; ".join(error.describe() for error in result.errors)
        raise InvalidProofDomains(f"invalid proof domains table: {problems}")
    return result.table
