"""Reading and validating `data/allowed_domains.yaml` (RN-607, step 2; RN-908; task 07.18).

Each case writes a changed copy of a valid document to `tmp_path`. Only reserved names
(RFC 2606: `example.org`, `.test`, `.invalid`) appear in the fixtures.
"""

import copy
import datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from gradus.adapters.lists import __main__ as command
from gradus.adapters.lists.allowed_domains import (
    DEFAULT_FILE,
    AreaValue,
    YamlAllowedDomains,
    read_allowed_domains,
)
from gradus.domain.models import Area, ContentLanguage
from gradus.ports.allowed_domains import InvalidAllowedDomains

VALID: dict[str, Any] = {
    "version": "1.0",
    "domains": [
        {
            "domain": "docs.example.org",
            "areas": ["TECHNOLOGY"],
            "languages": ["PT", "EN"],
            "justification": "Reserved name used only in tests.",
            "checked_on": datetime.date(2026, 12, 1),
        },
        {
            "domain": "learn.test",
            "areas": ["NURSING", "OTHER"],
            "languages": ["EN"],
            "justification": "Reserved name used only in tests.",
            "checked_on": datetime.date(2026, 12, 2),
        },
    ],
}


def _write(tmp_path: Path, document: Any) -> Path:
    path = tmp_path / "allowed_domains.yaml"
    path.write_text(yaml.safe_dump(document, allow_unicode=True), encoding="utf-8")
    return path


def _changed(**changes: Any) -> dict[str, Any]:
    document = copy.deepcopy(VALID)
    document["domains"][0].update(changes)
    return document


def _codes(path: Path) -> set[tuple[tuple[str, ...], str]]:
    result = read_allowed_domains(path)
    assert result.allowed is None
    return {(error.path, error.code) for error in result.errors}


# ---------------------------------------------------------------- valid file


def test_rn607_2_valid_list_loads_with_version(tmp_path: Path) -> None:
    result = read_allowed_domains(_write(tmp_path, VALID))

    assert result.errors == ()
    assert result.allowed is not None
    assert result.allowed.version == "1.0"
    first, second = result.allowed.domains
    assert first.domain == "docs.example.org"
    assert first.areas == frozenset({Area.TECHNOLOGY})
    assert first.languages == frozenset({ContentLanguage.PT, ContentLanguage.EN})
    assert first.checked_on == datetime.date(2026, 12, 1)
    assert second.areas == frozenset({Area.NURSING, Area.OTHER})


def test_rn607_2_empty_domain_list_is_valid(tmp_path: Path) -> None:
    result = read_allowed_domains(_write(tmp_path, {"version": "1.0", "domains": []}))

    assert result.errors == ()
    assert result.allowed is not None
    assert result.allowed.domains == ()


def test_rn908_list_version_available_for_the_evaluation(tmp_path: Path) -> None:
    document = copy.deepcopy(VALID)
    document["version"] = "2.3"

    assert YamlAllowedDomains(_write(tmp_path, document)).load().version == "2.3"


def test_rn607_2_repository_file_is_valid() -> None:
    """The versioned `data/allowed_domains.yaml` validates."""
    result = read_allowed_domains(DEFAULT_FILE)

    assert result.errors == ()


def test_rn607_2_area_technology_has_domains_in_pt_and_en() -> None:
    """Task 07.19: a TECHNOLOGY plan in either language can find a verified resource."""
    allowed = YamlAllowedDomains().load()
    technology = [entry for entry in allowed.domains if Area.TECHNOLOGY in entry.areas]

    for language in ContentLanguage:
        assert any(language in entry.languages for entry in technology), language


# ---------------------------------------------------------------- invalid file


def test_rn607_2_every_domain_has_area_and_languages(tmp_path: Path) -> None:
    missing = copy.deepcopy(VALID)
    del missing["domains"][0]["areas"]
    del missing["domains"][1]["languages"]

    assert _codes(_write(tmp_path, missing)) == {
        (("domains", "[0]", "areas"), "missing"),
        (("domains", "[1]", "languages"), "missing"),
    }
    assert _codes(_write(tmp_path, _changed(areas=[], languages=[]))) == {
        (("domains", "[0]", "areas"), "too_short"),
        (("domains", "[0]", "languages"), "too_short"),
    }


@pytest.mark.parametrize(
    "domain",
    [
        "https://docs.example.org",
        "docs.example.org/guide",
        "docs.example.org:8080",
        "Docs.Example.org",
        "*.example.org",
    ],
)
def test_rn607_2_entry_with_scheme_path_or_port_is_refused(tmp_path: Path, domain: str) -> None:
    assert _codes(_write(tmp_path, _changed(domain=domain))) == {
        (("domains", "[0]", "domain"), "invalid_host")
    }


def test_rn607_2_duplicate_domain_is_refused(tmp_path: Path) -> None:
    document = copy.deepcopy(VALID)
    document["domains"][1]["domain"] = "docs.example.org"

    assert _codes(_write(tmp_path, document)) == {
        (("domains", "[1]", "domain"), "duplicate_domain")
    }


def test_rn607_2_area_or_language_outside_the_enums_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, _changed(areas=["TECNOLOGIA"], languages=["PT_BR"]))

    assert _codes(path) == {
        (("domains", "[0]", "areas", "[0]"), "enum"),
        (("domains", "[0]", "languages", "[0]"), "enum"),
    }


def test_rn607_2_repeated_area_or_language_is_refused(tmp_path: Path) -> None:
    path = _write(tmp_path, _changed(areas=["TECHNOLOGY", "TECHNOLOGY"], languages=["EN", "EN"]))

    assert _codes(path) == {
        (("domains", "[0]", "areas"), "duplicate_value"),
        (("domains", "[0]", "languages"), "duplicate_value"),
    }


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"justification": " "}, (("domains", "[0]", "justification"), "blank_text")),
        ({"checked_on": "2026-12-01"}, (("domains", "[0]", "checked_on"), "date_type")),
        ({"homepage": "x"}, (("domains", "[0]", "homepage"), "extra_forbidden")),
        ({"domain": 7}, (("domains", "[0]", "domain"), "string_type")),
    ],
)
def test_rn607_2_entry_fields_are_checked(
    tmp_path: Path, changes: dict[str, Any], expected: tuple[tuple[str, ...], str]
) -> None:
    assert _codes(_write(tmp_path, _changed(**changes))) == {expected}


@pytest.mark.parametrize(
    ("document", "expected"),
    [
        ({"domains": []}, {(("version",), "missing")}),
        ({"version": " ", "domains": []}, {(("version",), "blank_text")}),
        ({"version": 1.0, "domains": []}, {(("version",), "string_type")}),
        ({"version": "1.0"}, {(("domains",), "missing")}),
        (["not", "a", "mapping"], {((), "model_type")}),
    ],
)
def test_rn607_2_top_level_is_checked(
    tmp_path: Path, document: Any, expected: set[tuple[tuple[str, ...], str]]
) -> None:
    assert _codes(_write(tmp_path, document)) == expected


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("version: '1.0'\nversion: '1.1'\ndomains: []\n", "duplicate_key"),
        ("version: [\n", "invalid_yaml"),
    ],
)
def test_rn607_2_yaml_problems_are_errors(tmp_path: Path, text: str, code: str) -> None:
    path = tmp_path / "allowed_domains.yaml"
    path.write_text(text, encoding="utf-8")

    assert _codes(path) == {((), code)}


def test_rn607_2_missing_file_is_an_error(tmp_path: Path) -> None:
    assert _codes(tmp_path / "allowed_domains.yaml") == {((), "missing_file")}


def test_rn607_2_invalid_list_is_never_loaded_as_empty(tmp_path: Path) -> None:
    repository = YamlAllowedDomains(_write(tmp_path, _changed(domain="docs.example.org:80")))

    with pytest.raises(InvalidAllowedDomains, match=r"domains\.\[0\]\.domain: invalid_host"):
        repository.load()


# ---------------------------------------------------------------- command


def test_rn607_2_command_accepts_a_valid_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert command.main([str(_write(tmp_path, VALID))]) == 0
    assert "2 domains" in capsys.readouterr().out


def test_rn607_2_command_reports_errors_and_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(tmp_path, _changed(domain="https://docs.example.org"))

    assert command.main([str(path)]) == 1
    assert "domains.[0].domain: invalid_host" in capsys.readouterr().err


def test_rn607_2_command_checks_the_repository_file_by_default() -> None:
    assert command.main([]) == 0


# ---------------------------------------------------------------- Q-07-9 answer (task 07.20)


def test_rn607_2_subdomains_key_is_read_and_defaults_to_false(tmp_path: Path) -> None:
    result = read_allowed_domains(_write(tmp_path, _changed(subdomains=True)))

    assert result.allowed is not None
    first, second = result.allowed.domains
    assert first.subdomains is True
    assert second.subdomains is False


@pytest.mark.parametrize("value", ["yes", 1, None])
def test_rn607_2_subdomains_must_be_a_yaml_boolean(tmp_path: Path, value: object) -> None:
    codes = _codes(_write(tmp_path, _changed(subdomains=value)))

    assert {path for path, _ in codes} == {("domains", "[0]", "subdomains")}


def test_rn607_2_any_area_value_holds_for_every_area(tmp_path: Path) -> None:
    result = read_allowed_domains(_write(tmp_path, _changed(areas=["ANY"])))

    assert result.allowed is not None
    first = result.allowed.domains[0]
    assert first.any_area is True
    assert first.areas == frozenset()
    assert result.allowed.domains[1].any_area is False


def test_rn607_2_any_area_value_stands_alone(tmp_path: Path) -> None:
    codes = _codes(_write(tmp_path, _changed(areas=["ANY", "TECHNOLOGY"])))

    assert codes == {(("domains", "[0]", "areas"), "any_area_alone")}


def test_section4_file_area_values_are_the_areas_plus_any() -> None:
    assert {value.value for value in AreaValue} == {area.value for area in Area} | {"ANY"}
