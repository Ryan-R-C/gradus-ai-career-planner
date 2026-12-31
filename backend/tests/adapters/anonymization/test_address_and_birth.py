"""Address, CEP, birth date and age in the anonymizer (RN-204, RN-205, RN-210, RN-804, RN-901;
task 04.9).

Synthetic data only (RN-901): every street, street number, CEP, birth date and age comes from
`evaluation.synthetic.generate`; no value is written by hand. The month names, the labels
("CEP", "Data de nascimento", "Idade"...), the cities and the neighbourhood "Jardim Exemplo" are
resume-like context around a generated value, not personal data. The stage 3 cases (tasks 03.3
to 03.5) do not exist yet, so the texts below are resume-like texts built from the generator (the
layout of `test_phone_and_documents.py`); once the cases exist, the property and the log check
can run over them too.

RN-204: street, number and postal code become `[ENDERECO]` (city and state stay), the date of
birth and the age become `[NASCIMENTO]`; dates of experience and education stay, and so do
"years of experience" (RN-210: age is removed, never used).
"""

import datetime
import logging
import re
import unicodedata
import warnings

import pytest
from evaluation.synthetic import SyntheticPersonalData, generate
from hypothesis import given
from hypothesis import strategies as st

from gradus.adapters.anonymization import presidio_anonymizer
from gradus.adapters.anonymization.presidio_anonymizer import (
    PresidioAnonymizer,
    has_personal_data_left,
)
from gradus.domain.models import ContentLanguage
from gradus.domain.resume import MarkerType
from gradus.ports.anonymizer import AnonymizationContext

PT = ContentLanguage.PT
EN = ContentLanguage.EN
EMPTY = AnonymizationContext()
ADDRESS = MarkerType.ADDRESS.marker()
BIRTH = MarkerType.BIRTH.marker()

SEEDS = range(10)

DASHES = ("-", "\u2010", "\u2011", "\u2013", "\u2014", "\u2212")
SPACES = (" ", "\u00a0", "\u202f", "\u2009")

MONTHS_PT = (
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
)
MONTHS_EN = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


@pytest.fixture(scope="module")
def anonymizer() -> PresidioAnonymizer:
    return PresidioAnonymizer()


def _language(person: SyntheticPersonalData) -> ContentLanguage:
    return PT if person.language == "pt" else EN


def _canonical(text: str) -> str:
    """The test's own normalization, independent of the adapter's `fold`: NFKC, then Unicode
    dashes and spaces made ASCII, then lowercase without accents."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join("-" if c in DASHES else " " if c in SPACES else c for c in text)
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _digits_pattern(digits: str) -> re.Pattern[str]:
    """Decision 12: the digits in order, with any separators between them."""
    return re.compile(r"(?<!\d)" + r"[\s.,()+/\-]*".join(digits) + r"(?!\d)")


def _numbers(text: str) -> list[str]:
    return re.findall(r"\d+", _canonical(text))


def _fullwidth(text: str) -> str:
    return "".join(chr(ord(c) + 0xFEE0) if c.isascii() and c.isdigit() else c for c in text)


def _cep_layouts(person: SyntheticPersonalData) -> tuple[str, ...]:
    cep = person.cep
    return (person.value("cep"), f"{cep[:2]}.{cep[2:5]}-{cep[5:]}")


def _long_dates(birth: datetime.date) -> dict[str, str]:
    """The birth date in the long forms of each language and the other numeric layouts."""
    pt_month, en_month = MONTHS_PT[birth.month - 1], MONTHS_EN[birth.month - 1]
    return {
        "pt_long": f"{birth.day} de {pt_month} de {birth.year}",
        "pt_long_first": f"{birth.day}º de {pt_month} de {birth.year}",
        "pt_short_year": birth.strftime("%d/%m/%y"),
        "dots": birth.strftime("%d.%m.%Y"),
        "dashes": birth.strftime("%d-%m-%Y"),
        "en_long": f"{en_month} {birth.day}, {birth.year}",
        "en_long_day_first": f"{birth.day} {en_month} {birth.year}",
        "en_abbreviated": f"{en_month[:3]}. {birth.day}, {birth.year}",
        "us": birth.strftime("%m/%d/%Y"),
    }


# ---------------------------------------------------------------- RN-204: address


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_street_number_and_cep_become_address_and_city_stays(
    anonymizer: PresidioAnonymizer, seed: int
) -> None:
    person = generate(seed, "pt")
    street, number = person.street, person.street_number
    cep, cep_bare = person.value("cep"), person.value("cep", "no_punctuation")
    cases = {
        f"Endereço: {person.value('street_address')} - São Paulo, SP": (
            f"Endereço: {ADDRESS} - São Paulo, SP"
        ),
        f"{street}, {number}, apto 12 - Campinas/SP - CEP {cep}": (
            f"{ADDRESS} - Campinas/SP - CEP {ADDRESS}"
        ),
        f"{street}, nº {number}, bloco B, apto 31 | Recife - PE": f"{ADDRESS} | Recife - PE",
        f"{street} {number} casa 2, Curitiba - PR": f"{ADDRESS}, Curitiba - PR",
        f"{street}, s/n - Belo Horizonte, MG": f"{ADDRESS} - Belo Horizonte, MG",
        f"Belo Horizonte, MG | CEP: {cep_bare}": f"Belo Horizonte, MG | CEP: {ADDRESS}",
        f"Porto Alegre - RS, {cep}": f"Porto Alegre - RS, {ADDRESS}",
        f"Recife, PE, CEP {person.cep[:2]}.{person.cep[2:5]}-{person.cep[5:]}": (
            f"Recife, PE, CEP {ADDRESS}"
        ),
    }
    abbreviations = {"Rua ": "R. ", "Avenida ": "Av. ", "Travessa ": "Tv. ", "Alameda ": "Al. "}
    for full, short in abbreviations.items():
        if street.startswith(full):
            abbreviated = street.replace(full, short, 1)
            cases[f"{abbreviated}, {number} - Salvador, BA"] = f"{ADDRESS} - Salvador, BA"
    for text, expected in cases.items():
        result = anonymizer.anonymize(text, EMPTY, language=PT)

        assert result.text.text == expected, text
        assert set(result.marker_counts) == {MarkerType.ADDRESS}, text


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_neighbourhood_stays_and_complement_goes_with_the_number(
    anonymizer: PresidioAnonymizer, seed: int
) -> None:
    """Choice of this task (docs/adr/0006): RN-204 lists street, number and postal code, so the
    neighbourhood stays like the city; the complement ("apto 12") locates the door and goes."""
    person = generate(seed, "pt")
    text = (
        f"{person.value('street_address')}, apto 12 - Jardim Exemplo, Campinas - SP, "
        f"CEP {person.value('cep')}"
    )
    output = anonymizer.anonymize(text, EMPTY, language=PT).text.text

    assert output.startswith(f"{ADDRESS} - ")
    assert output.endswith(f"Campinas - SP, CEP {ADDRESS}")
    assert "apto" not in output
    assert person.street not in output


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_english_address_becomes_marker(anonymizer: PresidioAnonymizer, seed: int) -> None:
    person = generate(seed, "en")
    street, number = person.street, person.street_number
    zip_code = person.cep[:5]
    cases = {
        f"Address: {person.value('street_address')}, Denver, CO": f"Address: {ADDRESS}, Denver, CO",
        f"{number} {street}, Apt 4B, Dallas, TX": f"{ADDRESS}, Dallas, TX",
        f"{number} {street} Suite 210 | Boston, MA": f"{ADDRESS} | Boston, MA",
        f"{number} {street}, Unit 7, Portland, OR, ZIP code {zip_code}": (
            f"{ADDRESS}, Portland, OR, ZIP code {ADDRESS}"
        ),
        f"Based in Seattle, WA | Postal code: {person.value('cep')}": (
            f"Based in Seattle, WA | Postal code: {ADDRESS}"
        ),
        f"Curitiba, Brazil, CEP {person.value('cep')}": f"Curitiba, Brazil, CEP {ADDRESS}",
    }
    abbreviations = {"Street": "St.", "Avenue": "Ave", "Road": "Rd", "Lane": "Ln", "Drive": "Dr"}
    for full, short in abbreviations.items():
        if street.endswith(full):
            cases[f"{number} {street.replace(full, short)}, Chicago, IL"] = (
                f"{ADDRESS}, Chicago, IL"
            )
    for text, expected in cases.items():
        result = anonymizer.anonymize(text, EMPTY, language=EN)

        assert result.text.text == expected, text
        assert set(result.marker_counts) == {MarkerType.ADDRESS}, text


# ---------------------------------------------------------------- RN-204: birth date and age


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_birth_date_becomes_marker(anonymizer: PresidioAnonymizer, seed: int) -> None:
    pt, en = generate(seed, "pt"), generate(seed, "en")
    pt_dates, en_dates = _long_dates(pt.birth_date), _long_dates(en.birth_date)
    pt_birth, pt_iso = pt.value("birth_date"), pt.value("birth_date", "iso")
    cases = {
        PT: {
            f"Data de nascimento: {pt_birth}": f"Data de nascimento: {BIRTH}",
            f"Nascimento: {pt_iso}": f"Nascimento: {BIRTH}",
            f"Data de nasc.: {pt_birth}": f"Data de nasc.: {BIRTH}",
            f"DN: {pt_birth} | São Paulo, SP": f"DN: {BIRTH} | São Paulo, SP",
            f"Nascida em {pt_dates['pt_long']}": f"Nascida em {BIRTH}",
            f"Nascido em {pt_dates['pt_long_first']}": f"Nascido em {BIRTH}",
            f"Nascimento: {pt_dates['pt_short_year']}": f"Nascimento: {BIRTH}",
            f"Data de nascimento {pt_dates['dots']}": f"Data de nascimento {BIRTH}",
            f"Data de nascimento - {pt_dates['dashes']}": f"Data de nascimento - {BIRTH}",
            f"Nascida em Campinas, SP, em {pt_birth}.": f"Nascida em Campinas, SP, em {BIRTH}.",
            f"Data de nascimento:\n{pt_birth}": f"Data de nascimento:\n{BIRTH}",
            f"Ano de nascimento: {pt.birth_date.year}": f"Ano de nascimento: {BIRTH}",
            f"Nascida em {MONTHS_PT[pt.birth_date.month - 1]} de {pt.birth_date.year}": (
                f"Nascida em {BIRTH}"
            ),
        },
        EN: {
            f"Date of birth: {en.value('birth_date')}": f"Date of birth: {BIRTH}",
            f"DOB: {en.value('birth_date', 'iso')}": f"DOB: {BIRTH}",
            f"Born {en_dates['en_long']}": f"Born {BIRTH}",
            f"Born on {en_dates['en_long_day_first']}": f"Born on {BIRTH}",
            f"Birth date: {en_dates['en_abbreviated']}": f"Birth date: {BIRTH}",
            f"D.O.B. {en_dates['us']}": f"D.O.B. {BIRTH}",
            f"Born in {en.birth_date.year}": f"Born in {BIRTH}",
        },
    }
    for language, language_cases in cases.items():
        for text, expected in language_cases.items():
            result = anonymizer.anonymize(text, EMPTY, language=language)

            assert result.text.text == expected, text
            assert dict(result.marker_counts) == {MarkerType.BIRTH: 1}, text


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_age_becomes_marker(anonymizer: PresidioAnonymizer, seed: int) -> None:
    """RN-204 and RN-210: the age is removed (number and unit); the label stays as context."""
    age = generate(seed, "pt").value("age")
    cases = {
        PT: {
            f"Idade: {age} anos": f"Idade: {BIRTH}",
            f"Idade: {age}": f"Idade: {BIRTH}",
            f"{age} anos de idade, São Paulo - SP": f"{BIRTH}, São Paulo - SP",
            f"Sou analista e tenho {age} anos.": f"Sou analista e tenho {BIRTH}.",
            f"Sou analista, tenho {age} anos e moro em Recife.": (
                f"Sou analista, tenho {BIRTH} e moro em Recife."
            ),
            f"Idade\n{age} anos": f"Idade\n{BIRTH}",
        },
        EN: {
            f"Age: {age}": f"Age: {BIRTH}",
            f"{age} years old, based in Denver": f"{BIRTH}, based in Denver",
            f"I am {age} years old.": f"I am {BIRTH}.",
            f"Aged {age}, Dallas, TX": f"Aged {BIRTH}, Dallas, TX",
            f"Age: {age} years": f"Age: {BIRTH}",
        },
    }
    for language, language_cases in cases.items():
        for text, expected in language_cases.items():
            result = anonymizer.anonymize(text, EMPTY, language=language)

            assert result.text.text == expected, text
            assert dict(result.marker_counts) == {MarkerType.BIRTH: 1}, text


# ---------------------------------------------------------------- RN-204 and RN-210: what stays

EXPERIENCE_TIME = {
    PT: (
        "5 anos de experiência com Python.",
        "Tenho 5 anos de experiência em backend.",
        "Atuo há 3 anos com dados e há 2 anos como líder técnica.",
        "Mais de 10 anos de carreira, 8 anos na área e 2 anos e meio como gestora.",
        "Projeto de 18 meses; contrato de 2 anos; 4 anos de mercado.",
        "Equipe de 12 pessoas, idade média do sistema legado de 15 anos de uso.",
    ),
    EN: (
        "5 years of experience with Python.",
        "I have 5 years of experience in backend development.",
        "Worked 3 years on data and 2 years as a tech lead.",
        "Over 10 years in the industry, 8 years in the field, an 18-month project.",
        "Led a team of 12 for 4 years in the age of cloud computing.",
    ),
}


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_years_of_experience_are_not_age(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    """RN-210: time of experience is context, not age; it stays word for word."""
    for text in EXPERIENCE_TIME[language]:
        result = anonymizer.anonymize(text, EMPTY, language=language)

        assert MarkerType.BIRTH not in result.marker_counts, text
        for number in _numbers(text):
            assert number in result.text.text, (text, number)


EDUCATION_AND_EXPERIENCE_DATES = {
    PT: (
        "Bacharelado em Sistemas de Informação, Faculdade Exemplo do Interior (2014 a 2018).",
        "Empresa Fictícia de Logística Ltda. (03/2021 a 06/2026)",
        "Conclusão em dezembro de 2018; início em 1º de março de 2014.",
        "Certificado em 15/03/2020 e em 15.03.2020; formada em 12/2018.",
        "Período de 01/2020 - 03/2023 e 2019\u20132022; desde janeiro de 2021.",
        "Mestrado de 10 de fevereiro de 2019 a 20 de dezembro de 2020.",
        "Pós-graduação concluída em 2020-06-30, turma 2018/2019.",
    ),
    EN: (
        "B.Sc. in Information Systems, Fictional State College (2014 to 2018).",
        "Example Logistics Inc. (March 2021 to June 2026)",
        "Graduated on May 15, 2018; started on March 1, 2014.",
        "Certified on 2020-03-15 and 03/15/2020; class of 2018/2019.",
        "From 01/2020 - 03/2023 and 2019\u20132022; since January 2021.",
        "Master's degree from 10 February 2019 to 20 December 2020.",
    ),
}


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_education_dates_stay(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    """RN-204: dates of experience and education stay (months, years and full dates without a
    birth word), and the final check accepts them."""
    for text in EDUCATION_AND_EXPERIENCE_DATES[language]:
        result = anonymizer.anonymize(text, EMPTY, language=language)

        assert MarkerType.BIRTH not in result.marker_counts, text
        assert MarkerType.ADDRESS not in result.marker_counts, text
        for number in _numbers(text):
            assert number in _canonical(result.text.text), (text, number)
        assert not has_personal_data_left(text), text


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_birth_word_takes_only_its_own_date(
    anonymizer: PresidioAnonymizer, seed: int
) -> None:
    """A date with other digits between it and the birth word is not the birth date."""
    person = generate(seed, "pt")
    text = f"DN: {person.value('birth_date')}, formada em 2018 e certificada em 15/03/2020."
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.text.text == f"DN: {BIRTH}, formada em 2018 e certificada em 15/03/2020."


# ---------------------------------------------------------------- resume and property


def _resume(person: SyntheticPersonalData) -> list[str]:
    if person.language == "pt":
        return [
            "São Paulo, SP",
            "",
            "Experiência",
            "Empresa Fictícia de Logística Ltda. (03/2021 a 06/2026)",
            "Desenvolvedora pleno no time de pagamentos, equipe de 8 pessoas, Python 3.12.",
            "5 anos de experiência com backend; há 3 anos com dados.",
            "",
            "Formação",
            "Bacharelado em Sistemas de Informação, Faculdade Exemplo do Interior (2014 a 2018).",
        ]
    return [
        "Denver, Colorado",
        "",
        "Experience",
        "Example Logistics Inc. (March 2021 to June 2026)",
        "Backend developer on the payments team, team of 8, Python 3.12.",
        "5 years of experience in backend; 3 years with data.",
        "",
        "Education",
        "B.Sc. in Information Systems, Fictional State College (2014 to 2018).",
    ]


def _with_address_and_birth(person: SyntheticPersonalData) -> str:
    lines = _resume(person)
    if person.language == "pt":
        lines[1:1] = [
            f"{person.value('street_address')}, apto 12 - CEP {person.value('cep')}",
            f"Data de nascimento: {person.value('birth_date')} | Idade: {person.age} anos",
        ]
    else:
        lines[1:1] = [
            f"{person.street_number} {person.street}, Apt 4 | CEP {person.value('cep')}",
            f"Date of birth: {person.value('birth_date')} | {person.age} years old",
        ]
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_resume_with_address_and_birth_keeps_city_and_dates(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    person = generate(41, "pt" if language is PT else "en")
    text = _with_address_and_birth(person)
    output = anonymizer.anonymize(text, EMPTY, language=language).text.text

    assert person.street not in output
    assert not _digits_pattern(person.cep).search(_canonical(output))
    assert str(person.birth_date.year) not in output
    assert output.count(ADDRESS) == 2
    assert output.count(BIRTH) == 2
    assert _resume(person)[0] in output
    assert _resume(person)[3] in output
    assert _resume(person)[-1] in output
    assert _resume(person)[5] in output


PT_LABELS = {
    "street_address": ("", "Endereço: ", "Residência: "),
    "cep": ("CEP ", "CEP: ", "", "Código postal: "),
    "cep_bare": ("CEP ", "CEP: ", "CEP nº "),
    "birth_date": ("Data de nascimento: ", "Nascimento: ", "Nascida em ", "DN: ", "Nasc. "),
    "birth_iso": ("Data de nascimento: ", "Nascimento: "),
    "birth_long": ("Nascido em ", "Data de nascimento: "),
    "age": ("Idade: ", "Tenho "),
}
EN_LABELS = {
    "street_address": ("", "Address: ", "Home: "),
    "street_address_us": ("", "Address: "),
    "cep": ("CEP ", "Postal code: ", "", "ZIP: "),
    "cep_bare": ("CEP ", "Postal code: ", "ZIP code "),
    "birth_date": ("Date of birth: ", "DOB: ", "Born ", "Birth date: "),
    "birth_iso": ("Date of birth: ", "DOB "),
    "birth_long": ("Born on ", "Date of birth: "),
    "age": ("Age: ", "Aged "),
}


def _planted(person: SyntheticPersonalData, kind: str, label: str) -> str:
    if kind == "street_address":
        return f"{label}{person.value('street_address')}"
    if kind == "street_address_us":
        return f"{label}{person.street_number} {person.street}"
    if kind == "cep":
        return f"{label}{person.value('cep')}"
    if kind == "cep_bare":
        return f"{label}{person.value('cep', 'no_punctuation')}"
    if kind == "birth_date":
        return f"{label}{person.value('birth_date')}"
    if kind == "birth_iso":
        return f"{label}{person.value('birth_date', 'iso')}"
    if kind == "birth_long":
        dates = _long_dates(person.birth_date)
        return f"{label}{dates['pt_long' if person.language == 'pt' else 'en_long']}"
    if person.language == "pt":
        return f"{label}{person.age} anos"
    return f"{label}{person.age}" if label.startswith("Age") else f"{label}{person.age} years old"


def _survives(person: SyntheticPersonalData, kind: str, base: str, output: str) -> bool:
    """Whether a part of the planted value is left: the street's name or its number (more times
    than in the output of the resume without it), the CEP's digits, the birth year, or the age."""
    canonical = _canonical(output)
    if kind.startswith("street_address"):
        number = str(person.street_number)
        street_left = _canonical(person.street) in canonical
        return street_left or _numbers(output).count(number) > _numbers(base).count(number)
    if kind.startswith("cep"):
        return _digits_pattern(person.cep).search(canonical) is not None
    if kind.startswith("birth"):
        return str(person.birth_date.year) in canonical
    return _numbers(output).count(str(person.age)) > _numbers(base).count(str(person.age))


@given(
    seed=st.integers(min_value=0, max_value=10**6),
    language=st.sampled_from([PT, EN]),
    kind_index=st.integers(min_value=0, max_value=7),
    label_index=st.integers(min_value=0, max_value=4),
    line=st.integers(min_value=0, max_value=9),
    inline=st.booleans(),
    dash=st.sampled_from(DASHES),
    space=st.sampled_from(SPACES),
    fullwidth=st.booleans(),
)
def test_rn204_property_generated_address_and_birth_never_survive(
    seed: int,
    language: ContentLanguage,
    kind_index: int,
    label_index: int,
    line: int,
    inline: bool,
    dash: str,
    space: str,
    fullwidth: bool,
) -> None:
    """Positions, labels, Unicode dashes and spaces and fullwidth digits drawn at random (the
    adapter matches on its folded copy, `fold`); the resume around it has the experience time
    and the education dates that must stay."""
    person = generate(seed, "pt" if language is PT else "en")
    labels = PT_LABELS if language is PT else EN_LABELS
    kind = sorted(labels)[kind_index % len(labels)]
    kind_labels = labels[kind]
    planted = _planted(person, kind, kind_labels[label_index % len(kind_labels)])
    planted = planted.replace("-", dash).replace(" ", space)
    if fullwidth:
        planted = _fullwidth(planted)
    lines = _resume(person)
    base_output = PresidioAnonymizer().anonymize("\n".join(lines) + "\n", EMPTY, language=language)
    position = line % len(lines)
    if inline and lines[position]:
        lines[position] = f"{lines[position]} | {planted}"
    else:
        lines.insert(position, planted)
    text = "\n".join(lines) + "\n"

    output = PresidioAnonymizer().anonymize(text, EMPTY, language=language).text.text

    assert not _survives(person, kind, base_output.text.text, output), (planted, output)


# ---------------------------------------------------------------- RN-804


@pytest.mark.parametrize("language", [PT, EN])
def test_rn804_no_planted_data_in_logs_at_debug(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, language: ContentLanguage
) -> None:
    monkeypatch.setattr(presidio_anonymizer, "_engines", {})
    caplog.set_level(logging.DEBUG)
    for name in ("presidio-analyzer", "presidio-anonymizer", "spacy"):
        caplog.set_level(logging.DEBUG, logger=name)
    person = generate(43, "pt" if language is PT else "en")
    labels = PT_LABELS if language is PT else EN_LABELS
    plants = {
        kind: [_planted(person, kind, label) for label in kind_labels]
        for kind, kind_labels in labels.items()
    }
    texts = [_with_address_and_birth(person), *(p for group in plants.values() for p in group)]

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        anonymizer = PresidioAnonymizer()
        for text in texts:
            anonymizer.anonymize(text, EMPTY, language=language)

    logged = "\n".join(
        f"{record.getMessage()} {record.args!r} {record.exc_text or ''}"
        for record in caplog.records
    )
    warned = "\n".join(str(warning.message) for warning in caught)
    for kind in plants:
        assert not _survives(person, kind, "", logged), kind
        assert not _survives(person, kind, "", warned), kind
