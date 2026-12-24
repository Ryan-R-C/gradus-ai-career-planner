"""Allowed domains for web search (RN-607, steps 2 and 3; task 07.18).

Study and proof resources only come from domains listed in `data/allowed_domains.yaml`, a
versioned file maintained by hand, with the areas and languages of each domain. This module
holds the list's entities, their invariants and the match of a result's host against the list.
Reading and validating the file is the job of `adapters/lists/`. Standard library only.
"""

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Final

from gradus.domain.models import Area, ContentLanguage

_LABEL: Final = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_MAX_HOST_LENGTH: Final = 253


def is_valid_host(text: str) -> bool:
    """RN-607, step 2: a bare host name in lowercase, as an entry of the list must be written.

    At least two labels of letters, digits and hyphens (no leading or trailing hyphen, up to 63
    characters each), separated by single dots. No scheme, path, port, wildcard, trailing dot,
    space or uppercase letter.
    """
    if not text or len(text) > _MAX_HOST_LENGTH:
        return False
    labels = text.split(".")
    return len(labels) >= 2 and all(_LABEL.fullmatch(label) for label in labels)


@dataclass(frozen=True, kw_only=True)
class AllowedDomain:
    """RN-607, step 2: one entry of the list, with its areas and the languages of its pages.

    `justification` says who maintains the site and why it is trustworthy; `checked_on` is the
    date a person last checked that. Both come from whoever curates the list, never from an LLM.

    Answer to Q-07-9 (issue #8), task 07.20: `subdomains` says whether the entry also covers the
    hosts below it (option (c) of part (i)); `any_area` marks an entry that holds for every
    area, OTHER included, in place of a list of areas (option (b) of part (ii)).
    """

    domain: str
    areas: frozenset[Area]
    languages: frozenset[ContentLanguage]
    justification: str
    checked_on: date
    subdomains: bool = False
    any_area: bool = False

    def __post_init__(self) -> None:
        if not is_valid_host(self.domain):
            raise ValueError("domain must be a lowercase host, without scheme, path or port")
        if self.any_area and self.areas:
            raise ValueError("an entry for any area takes no list of areas")
        if not self.any_area and not self.areas:
            raise ValueError("an allowed domain needs at least one area, or any area")
        if not self.languages:
            raise ValueError("an allowed domain needs at least one language")
        if not self.justification.strip():
            raise ValueError("an allowed domain needs a justification")


@dataclass(frozen=True, kw_only=True)
class AllowedDomainList:
    """RN-607, step 2, and RN-908: the list with its version, which each evaluation run records.

    An empty list is valid: no result is accepted, and every topic shows "no verified resource"
    (RN-607, step 7).
    """

    version: str
    domains: tuple[AllowedDomain, ...]

    def __post_init__(self) -> None:
        if not self.version.strip():
            raise ValueError("the list needs a version")
        repeated = _repeated(entry.domain for entry in self.domains)
        if repeated:
            raise ValueError(f"duplicate domain in the list: {', '.join(repeated)}")


def _repeated(values: Iterable[str]) -> list[str]:
    return sorted(value for value, count in Counter(values).items() if count > 1)


def domain_allowed(
    host: str, allowed: AllowedDomainList, *, area: Area, language: ContentLanguage
) -> bool:
    """RN-607, steps 2 and 3: the host is listed for the plan's area and language.

    The identical host always counts; a host below the entry's domain (whole labels, so
    `docs.example.org` for `example.org`, never `badexample.org`) counts only when the entry
    accepts subdomains. An entry for any area holds for the plan's area, whatever it is
    (Q-07-9, issue #8; task 07.20). Host names are case-insensitive, so an ASCII host is
    compared in lowercase; a string that is not a valid host once lowercased (port, trailing
    dot, path, empty label, `*`) is refused. A non-ASCII host is refused before lowercasing,
    because Unicode case folding would turn some letters into ASCII ones (the Kelvin sign
    becomes `k`); the caller passes internationalized names in their ASCII (punycode) form.
    """
    if not host.isascii():
        return False
    normalized = host.lower()
    if not is_valid_host(normalized):
        return False
    return any(
        _covers(entry, normalized)
        and (entry.any_area or area in entry.areas)
        and language in entry.languages
        for entry in allowed.domains
    )


def _covers(entry: AllowedDomain, host: str) -> bool:
    return host == entry.domain or (entry.subdomains and host.endswith("." + entry.domain))
