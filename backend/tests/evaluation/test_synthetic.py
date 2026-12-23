"""Synthetic personal data generator (RN-901; task 03.1).

Every value is random and only shaped like real data: the generator runs on the standard
library, with the seed, and e-mails, sites and proof links use the RFC 2606 example domains.
"""

import datetime
import re
from urllib.parse import urlsplit

import pytest
from evaluation.synthetic import (
    FIELDS,
    LANGUAGES,
    MARKER_OF_FIELD,
    PROOF_PATH_PREFIX,
    RESERVED_DOMAINS,
    Language,
    cpf_check_digits,
    cpf_is_valid,
    generate,
    main,
    strip_accents,
)

SEEDS = range(200)


def _host_is_reserved(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    return any(host == domain or host.endswith("." + domain) for domain in RESERVED_DOMAINS)


# ---------------------------------------------------------------- determinism


@pytest.mark.parametrize("language", LANGUAGES)
def test_rn901_generator_same_seed_same_data(language: Language) -> None:
    for seed in (0, 1, 42, 10**12):
        assert generate(seed, language) == generate(seed, language)
        assert generate(seed, language).as_dict() == generate(seed, language).as_dict()


def test_rn901_different_seeds_give_different_people() -> None:
    people = {generate(seed).cpf for seed in SEEDS}
    assert len(people) == len(SEEDS)
    assert generate(1, "pt") != generate(1, "en")


def test_rn901_age_comes_from_the_reference_date_not_the_clock() -> None:
    data = generate(7, reference_date=datetime.date(2030, 1, 1))
    birthday_passed = (data.birth_date.month, data.birth_date.day) <= (1, 1)
    assert data.age == 2030 - data.birth_date.year - (not birthday_passed)
    for seed in SEEDS:
        assert 21 <= generate(seed).age <= 60


@pytest.mark.parametrize("seed", [True, 1.0, "1", None])
def test_rn901_seed_must_be_an_integer(seed: object) -> None:
    with pytest.raises(ValueError, match="seed"):
        generate(seed)  # type: ignore[arg-type]


def test_rn901_unknown_language_is_refused() -> None:
    with pytest.raises(ValueError, match="language"):
        generate(1, "es")  # type: ignore[arg-type]


# ---------------------------------------------------------------- documents


def test_rn901_generated_cpf_has_valid_check_digits() -> None:
    for language in LANGUAGES:
        for seed in SEEDS:
            data = generate(seed, language)
            assert re.fullmatch(r"\d{3}\.\d{3}\.\d{3}-\d{2}", data.value("cpf"))
            assert cpf_is_valid(data.value("cpf"))
            assert cpf_is_valid(data.value("cpf", "no_punctuation"))


def test_rn901_cpf_check_digit_oracle() -> None:
    """Known values of the module 11 rule, worked by hand: 111.444.777-35 is valid."""
    assert cpf_check_digits("111444777") == "35"
    assert cpf_is_valid("111.444.777-35")
    assert not cpf_is_valid("111.444.777-36")
    assert not cpf_is_valid("111.111.111-11")  # all equal digits
    assert not cpf_is_valid("1114447773")  # ten digits
    with pytest.raises(ValueError, match="CPF"):
        cpf_check_digits("12345678")


def test_rn901_documents_follow_their_usual_layout() -> None:
    for seed in SEEDS:
        data = generate(seed)
        assert re.fullmatch(r"\d{2}\.\d{3}\.\d{3}-\d", data.value("rg"))
        assert re.fullmatch(r"\d{11}", data.value("cnh"))
        assert re.fullmatch(r"[A-Z]{2}\d{6}", data.value("passport"))
        assert re.fullmatch(r"\d{5}-\d{3}", data.value("cep"))
        assert re.fullmatch(r"\(\d{2}\) 9\d{4}-\d{4}", data.value("phone"))
        assert re.fullmatch(r"\(\d{2}\) [2-5]\d{3}-\d{4}", data.value("landline"))
        assert re.fullmatch(r"\d{2}/\d{2}/\d{4}", data.value("birth_date"))
        assert re.fullmatch(r".+, \d+", data.value("street_address"))


# ---------------------------------------------------------------- domains and links


def test_rn901_email_and_site_use_reserved_example_domain() -> None:
    for language in LANGUAGES:
        for seed in SEEDS:
            data = generate(seed, language)
            assert data.email.rsplit("@", 1)[1] in RESERVED_DOMAINS
            assert _host_is_reserved(data.personal_url)
            for url in data.proof_urls:
                assert _host_is_reserved(url)


def test_rn901_proof_link_has_synthetic_path() -> None:
    suffixes = set()
    for seed in SEEDS:
        data = generate(seed)
        assert len(data.proof_urls) == 2
        for url in data.proof_urls:
            parts = urlsplit(url)
            assert parts.scheme == "https"
            last = parts.path.rsplit("/", 1)[1]
            assert last.startswith(PROOF_PATH_PREFIX)
            assert re.fullmatch(r"[0-9a-f]{8}", last.removeprefix(PROOF_PATH_PREFIX))
            suffixes.add(last)
    assert len(suffixes) > len(SEEDS)  # random suffixes, not a fixed path


# ---------------------------------------------------------------- formats


def test_rn901_varied_formats_of_each_value() -> None:
    accented = next(
        data for data in map(generate, SEEDS) if strip_accents(data.full_name) != data.full_name
    )
    assert accented.value("cpf", "no_punctuation") == accented.cpf
    assert accented.value("cpf") != accented.cpf
    assert accented.value("rg", "no_punctuation") == accented.rg
    assert accented.value("cep", "no_punctuation") == accented.cep
    assert accented.value("phone", "no_punctuation") == accented.phone
    assert accented.value("phone", "international").startswith("+55 ")
    assert accented.value("phone", "international").endswith(accented.value("phone")[-10:])
    assert not accented.value("phone").startswith("+")
    assert accented.value("full_name", "uppercase") == accented.full_name.upper()
    no_accents = accented.value("full_name", "no_accents")
    assert no_accents != accented.full_name
    assert no_accents.isascii()
    assert accented.value("birth_date", "iso") == accented.birth_date.isoformat()


def test_rn901_the_name_shows_up_inside_the_email() -> None:
    """RN-204 replaces the name anywhere, including inside e-mails and links."""
    for language in LANGUAGES:
        for seed in SEEDS:
            data = generate(seed, language)
            local_part = data.email.split("@")[0]
            last = strip_accents(data.last_name).lower()
            assert last in local_part
            assert last in data.personal_url
            assert all(last in url for url in data.proof_urls)


def test_rn901_portuguese_names_have_accents_to_exercise_the_anonymizer() -> None:
    names = {generate(seed, "pt").full_name for seed in SEEDS}
    assert any(strip_accents(name) != name for name in names)


@pytest.mark.parametrize(
    ("field", "modifier"),
    [
        ("cpf", "uppercase"),
        ("full_name", "no_punctuation"),
        ("email", "international"),
        ("cpf", "iso"),
        ("phone", "no_accents"),
        ("nickname", None),
        ("cpf", "lowercase"),
    ],
)
def test_rn901_a_modifier_that_does_not_apply_is_an_error(field: str, modifier: str | None) -> None:
    with pytest.raises(ValueError, match=r"field|modifier"):
        generate(1).value(field, modifier)


def test_rn901_every_field_maps_to_an_rn204_marker() -> None:
    assert set(MARKER_OF_FIELD.values()) == {
        "[NOME]",
        "[EMAIL]",
        "[TELEFONE]",
        "[ENDERECO]",
        "[DOCUMENTO]",
        "[NASCIMENTO]",
        "[LINK_n]",
    }
    assert tuple(generate(3).as_dict()) == FIELDS


def test_rn901_command_prints_a_sample(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--seed", "1"]) == 0
    output = capsys.readouterr().out
    data = generate(1)
    assert f"cpf: {data.value('cpf')}\n" in output
    assert f"email: {data.email}\n" in output
    assert len(output.splitlines()) == len(FIELDS)
