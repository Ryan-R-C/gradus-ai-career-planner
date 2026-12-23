"""Allowed domains for web search (RN-607, steps 2 and 3; task 07.18).

Only reserved names (RFC 2606: `example.org`, `.test`, `.invalid`) appear here, so no test
asserts anything about a real site.
"""

import dataclasses
import datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.domain.models import Area, ContentLanguage
from gradus.domain.resources import (
    AllowedDomain,
    AllowedDomainList,
    domain_allowed,
    is_valid_host,
)

CHECKED_ON = datetime.date(2026, 12, 1)


def _entry(
    domain: str = "docs.example.org",
    *,
    areas: frozenset[Area] = frozenset({Area.TECHNOLOGY}),
    languages: frozenset[ContentLanguage] = frozenset({ContentLanguage.PT, ContentLanguage.EN}),
) -> AllowedDomain:
    return AllowedDomain(
        domain=domain,
        areas=areas,
        languages=languages,
        justification="Reserved name used only in tests.",
        checked_on=CHECKED_ON,
    )


def _list(*entries: AllowedDomain) -> AllowedDomainList:
    return AllowedDomainList(version="1.0", domains=entries)


# ---------------------------------------------------------------- the list's structure


def test_rn607_2_valid_list_keeps_its_version_and_entries() -> None:
    allowed = _list(_entry(), _entry("learn.test"))

    assert allowed.version == "1.0"
    assert [entry.domain for entry in allowed.domains] == ["docs.example.org", "learn.test"]


def test_rn607_2_empty_list_is_valid() -> None:
    assert _list().domains == ()


def test_rn607_2_every_domain_has_area_and_languages() -> None:
    with pytest.raises(ValueError, match="area"):
        _entry(areas=frozenset())
    with pytest.raises(ValueError, match="language"):
        _entry(languages=frozenset())


def test_rn607_2_entry_needs_a_justification() -> None:
    with pytest.raises(ValueError, match="justification"):
        dataclasses.replace(_entry(), justification="  ")


@pytest.mark.parametrize(
    "domain",
    [
        "https://docs.example.org",
        "docs.example.org/guide",
        "docs.example.org:8080",
        "Docs.Example.org",
        "docs.example.org.",
        "*.example.org",
        "example",
        "-docs.example.org",
        "docs..example.org",
        " docs.example.org",
        "docs_example.org",
        "",
    ],
)
def test_rn607_2_entry_with_scheme_path_or_port_is_refused(domain: str) -> None:
    assert not is_valid_host(domain)
    with pytest.raises(ValueError, match="host"):
        _entry(domain)


def test_rn607_2_duplicate_domain_is_refused() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        _list(_entry(), _entry(areas=frozenset({Area.NURSING})))


def test_rn607_2_blank_version_is_refused() -> None:
    with pytest.raises(ValueError, match="version"):
        AllowedDomainList(version=" ", domains=())


# ---------------------------------------------------------------- matching


def test_rn607_2_listed_host_with_the_plans_area_and_language_is_accepted() -> None:
    allowed = _list(_entry())

    assert domain_allowed(
        "docs.example.org", allowed, area=Area.TECHNOLOGY, language=ContentLanguage.EN
    )


def test_rn607_2_host_case_does_not_matter() -> None:
    """Host names are case-insensitive; the comparison is still on the identical host."""
    assert domain_allowed(
        "DOCS.Example.ORG", _list(_entry()), area=Area.TECHNOLOGY, language=ContentLanguage.PT
    )


@pytest.mark.parametrize(
    "host",
    [
        "other.example.org",
        "example.org",
        "www.docs.example.org",
        "docs.example.org.invalid",
        "docs.example.org:443",
        "",
    ],
)
def test_rn607_2_host_outside_the_list_is_refused(host: str) -> None:
    """Provisional, strictest reading of Q-07-9 (i): only the identical host (task 07.20)."""
    assert not domain_allowed(
        host, _list(_entry()), area=Area.TECHNOLOGY, language=ContentLanguage.EN
    )


def test_rn607_2_non_ascii_host_is_refused() -> None:
    """The Kelvin sign (U+212A) lowercases to an ASCII `k`; the host is still not identical."""
    allowed = _list(_entry("kit.test"))

    assert not domain_allowed(
        "\u212ait.test", allowed, area=Area.TECHNOLOGY, language=ContentLanguage.EN
    )


def test_rn607_2_area_or_language_not_listed_are_refused() -> None:
    allowed = _list(_entry(languages=frozenset({ContentLanguage.EN})))

    assert not domain_allowed(
        "docs.example.org", allowed, area=Area.NURSING, language=ContentLanguage.EN
    )
    assert not domain_allowed(
        "docs.example.org", allowed, area=Area.TECHNOLOGY, language=ContentLanguage.PT
    )


def test_rn607_2_empty_list_accepts_nothing() -> None:
    assert not domain_allowed(
        "docs.example.org", _list(), area=Area.TECHNOLOGY, language=ContentLanguage.EN
    )


_LABEL = st.from_regex(r"[a-z0-9]([a-z0-9-]{0,10}[a-z0-9])?", fullmatch=True)


@given(
    labels=st.lists(_LABEL, min_size=1, max_size=3),
    area=st.sampled_from(Area),
    language=st.sampled_from(ContentLanguage),
)
def test_rn607_2_only_a_listed_host_is_ever_accepted(
    labels: list[str], area: Area, language: ContentLanguage
) -> None:
    host = ".".join([*labels, "test"])
    allowed = _list(
        _entry("learn.test", areas=frozenset(Area), languages=frozenset(ContentLanguage))
    )

    assert domain_allowed(host, allowed, area=area, language=language) == (host == "learn.test")
