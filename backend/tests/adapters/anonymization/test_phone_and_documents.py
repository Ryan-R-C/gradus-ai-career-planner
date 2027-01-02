"""Phone numbers and documents in the anonymizer (RN-204, RN-205, RN-804, RN-901; task 04.8).

Synthetic data only (RN-901): every phone number, CPF, RG, CNH, passport and registration number
comes from `evaluation.synthetic.generate`; no value is written by hand. The stage 3 cases
(tasks 03.3 to 03.5) do not exist yet, so "inside texts of the cases" is done with resume-like
texts built here from the generator (the layout of `test_presidio_anonymizer.py`); once the cases
exist, the property and the log check can run over them too.

The council acronyms below ("COREN-SP", "CRM/RJ", "OAB/MG") are only resume-like labels around a
generated number: the recognizer has no list of councils (see `recognizers.py`).
"""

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
from gradus.ports.anonymizer import AnonymizationContext, AnonymizationFailure

PT = ContentLanguage.PT
EN = ContentLanguage.EN
EMPTY = AnonymizationContext()
PHONE = MarkerType.PHONE.marker()
DOCUMENT = MarkerType.DOCUMENT.marker()

SEEDS = range(10)


@pytest.fixture(scope="module")
def anonymizer() -> PresidioAnonymizer:
    return PresidioAnonymizer()


DASHES = ("-", "\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015", "\u2212")
"""ASCII hyphen, hyphen, non-breaking hyphen, figure dash, en dash, em dash, horizontal bar and
minus sign (H1)."""
SPACES = (" ", "\u00a0", "\u202f", "\u2009")
"""ASCII space, no-break, narrow no-break and thin space (H1)."""

_CANONICAL = str.maketrans({**dict.fromkeys(DASHES, "-"), **dict.fromkeys(SPACES, " ")})


def _canonical(text: str) -> str:
    """The test's own normalization, independent of the adapter's: NFKC (fullwidth digits and
    forms become ASCII), then Unicode dashes and spaces made ASCII."""
    return unicodedata.normalize("NFKC", text).translate(_CANONICAL)


def _digits_pattern(value: str) -> re.Pattern[str]:
    """Decision 12: the value's digits, in order, with any separators between them."""
    digits = [c for c in _canonical(value) if c.isdigit()]
    return re.compile(r"[\s.,()+/\-]*".join(digits))


def _survives(value: str, output: str) -> bool:
    return _digits_pattern(value).search(_canonical(output)) is not None


def _with_en_dash(layout: str) -> str:
    return layout.replace("-", "\u2013")


def _fullwidth(text: str) -> str:
    return "".join(chr(ord(c) + 0xFEE0) if c.isascii() and c.isdigit() else c for c in text)


def _phone_layouts(person: SyntheticPersonalData) -> tuple[str, ...]:
    """The generator's layouts and the other ways people write the same numbers (the layouts of
    the 04.7 final-check tests)."""
    mobile = person.phone
    area, nine, first, last = mobile[:2], mobile[2], mobile[3:7], mobile[7:]
    return (
        person.value("phone"),
        person.value("phone", "international"),
        person.value("phone", "no_punctuation"),
        person.value("landline"),
        person.value("landline", "international"),
        person.value("landline", "no_punctuation"),
        f"({area}) {nine} {first}-{last}",
        f"+55 {area} {nine} {first} {last}",
        f"+55 ({area}) {nine}{first}.{last}",
        f"{area}.{nine}{first}.{last}",
        f"+55{mobile}",
        f"{nine}{first}-{last}",  # mobile without area code
        f"0800 {mobile[3:6]} {mobile[6:10]}",  # toll-free layout
    )


# ---------------------------------------------------------------- RN-204: phone


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize(
    ("language", "label"), [(PT, "Telefone: "), (PT, "Celular "), (EN, "Phone: "), (EN, "Mobile: ")]
)
def test_rn204_phone_in_several_formats_becomes_marker(
    anonymizer: PresidioAnonymizer, seed: int, language: ContentLanguage, label: str
) -> None:
    """Each layout also with an en dash in place of the hyphen (H1)."""
    person = generate(seed, "pt" if language is PT else "en")
    layouts = _phone_layouts(person)
    for layout in (*layouts, *(_with_en_dash(x) for x in layouts if "-" in x)):
        result = anonymizer.anonymize(f"{label}{layout}", EMPTY, language=language)

        assert result.text.text == f"{label}{PHONE}", layout
        assert dict(result.marker_counts) == {MarkerType.PHONE: 1}, layout


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_landline_without_area_code_becomes_marker_after_a_phone_word(
    anonymizer: PresidioAnonymizer, seed: int
) -> None:
    """Eight digits ("3123-4567") look like a period ("2019-2022"), so only a phone word before
    them makes them a phone number."""
    local = generate(seed, "pt").landline[2:]
    layout = f"{local[:4]}-{local[4:]}"
    result = anonymizer.anonymize(f"Tel.: {layout}", EMPTY, language=PT)

    assert result.text.text == f"Tel.: {PHONE}"


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_phone_without_label_in_a_contact_line_becomes_marker(
    anonymizer: PresidioAnonymizer, seed: int
) -> None:
    person = generate(seed, "pt")
    text = f"São Paulo, SP | {person.value('phone')} | {person.value('landline', 'international')}"
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.text.text == f"São Paulo, SP | {PHONE} | {PHONE}"


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("dash", DASHES)
@pytest.mark.parametrize("space", SPACES)
def test_rn204_phone_and_cpf_with_unicode_dashes_and_spaces_become_markers(
    anonymizer: PresidioAnonymizer, seed: int, dash: str, space: str
) -> None:
    """H1: Unicode dashes and spaces between the groups, in the recognizers and the final
    check."""
    person = generate(seed, "pt")
    phone = person.value("phone").replace("-", dash).replace(" ", space)
    cpf = person.value("cpf").replace("-", dash)
    result = anonymizer.anonymize(f"Celular: {phone} | CPF: {cpf}", EMPTY, language=PT)

    assert result.text.text == f"Celular: {PHONE} | CPF: {DOCUMENT}"
    assert has_personal_data_left(f"Celular: {phone}")
    assert has_personal_data_left(f"CPF: {cpf}")


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_fullwidth_digits_become_markers(anonymizer: PresidioAnonymizer, seed: int) -> None:
    """H1: fullwidth digits are matched on a folded copy, with the offsets of the original."""
    person = generate(seed, "pt")
    phone, cpf = _fullwidth(person.value("phone")), _fullwidth(person.value("cpf"))
    result = anonymizer.anonymize(f"Tel: {phone} e CPF {cpf}.", EMPTY, language=PT)

    assert result.text.text == f"Tel: {PHONE} e CPF {DOCUMENT}."
    assert has_personal_data_left(f"Tel: {phone}")


def _line_break_cases(person: SyntheticPersonalData) -> dict[str, str]:
    """M2: the context word on the line before its number."""
    local = person.landline[2:]
    return {
        f"Passaporte\n{person.value('passport')}": f"Passaporte\n{DOCUMENT}",
        f"Passport\n{person.value('passport')}": f"Passport\n{DOCUMENT}",
        f"Registro profissional\n{person.rg[:6]}": f"Registro profissional\n{DOCUMENT}",
        f"Tel\n{local[:4]}-{local[4:]}": f"Tel\n{PHONE}",
        f"CNH:\n{person.cnh[:8]}": f"CNH:\n{DOCUMENT}",
    }


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_context_word_on_the_line_before_the_number(
    anonymizer: PresidioAnonymizer, seed: int
) -> None:
    person = generate(seed, "pt")
    for text, expected in _line_break_cases(person).items():
        language = EN if text.startswith("Passport\n") else PT
        result = anonymizer.anonymize(text, EMPTY, language=language)

        assert result.text.text == expected, text


# ---------------------------------------------------------------- RN-204: documents


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_cpf_with_and_without_punctuation_becomes_document(
    anonymizer: PresidioAnonymizer, seed: int
) -> None:
    person = generate(seed, "pt")
    cpf, bare = person.value("cpf"), person.value("cpf", "no_punctuation")
    cases = {
        f"CPF: {cpf}": f"CPF: {DOCUMENT}",
        f"CPF: {bare}": f"CPF: {DOCUMENT}",
        f"CPF nº {cpf}": f"CPF nº {DOCUMENT}",
        f"CPF.{cpf}": f"CPF.{DOCUMENT}",
        f"CPF:{cpf.replace('.', ' ')}": f"CPF:{DOCUMENT}",
        f"Documento {cpf}, emitido em 2010.": f"Documento {DOCUMENT}, emitido em 2010.",
        f"Dados: {bare}.": f"Dados: {DOCUMENT}.",
        f"CPF {cpf.replace('.', ',')}": f"CPF {DOCUMENT}",
        f"CPF {cpf.replace('.', '/')}": f"CPF {DOCUMENT}",
        f"CPF {cpf.replace('.', '_').replace('-', '_')}": f"CPF {DOCUMENT}",
    }
    cases.update({_with_en_dash(text): expected for text, expected in list(cases.items())})
    for text, expected in cases.items():
        result = anonymizer.anonymize(text, EMPTY, language=PT)

        assert result.text.text == expected, text
        assert dict(result.marker_counts) == {MarkerType.DOCUMENT: 1}, text


def test_rn204_cpf_with_wrong_check_digits_is_still_a_document(
    anonymizer: PresidioAnonymizer,
) -> None:
    """A mistyped CPF is still personal data: the check digits raise the score, never gate."""
    cpf = generate(4, "pt").cpf
    wrong = cpf[:9] + str((int(cpf[9]) + 1) % 10) + cpf[10]
    text = f"CPF: {wrong[:3]}.{wrong[3:6]}.{wrong[6:9]}-{wrong[9:]}"
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.text.text == f"CPF: {DOCUMENT}"


_ENGLISH_LABEL = re.compile(r"Driver|Passport |Professional|Registration ")
"""The cases with an English label run on the English engine (spaCy pt tags "Passport" as a
person)."""


def _document_cases(person: SyntheticPersonalData) -> dict[str, str]:
    """Each document behind the labels a resume uses, and the expected output."""
    registration = person.rg[:6]
    return {
        f"RG: {person.value('rg')}": f"RG: {DOCUMENT}",
        f"RG {person.value('rg', 'no_punctuation')}": f"RG {DOCUMENT}",
        f"RG: {person.value('rg')} SSP/SP": f"RG: {DOCUMENT} SSP/SP",
        f"Carteira de identidade nº {person.rg[:8]}": f"Carteira de identidade nº {DOCUMENT}",
        f"RG {person.value('rg', 'no_punctuation')} 2019-2022": f"RG {DOCUMENT} 2019-2022",
        f"CNH: {person.cnh[:9]}": f"CNH: {DOCUMENT}",
        f"CNH: {person.cnh[:10]}": f"CNH: {DOCUMENT}",
        f"CNH {person.cnh[:8]}": f"CNH {DOCUMENT}",
        f"Passaporte brasileiro {person.value('passport')}": (f"Passaporte brasileiro {DOCUMENT}"),
        f"Passaporte: {person.passport[:2]}-{person.passport[2:]}": f"Passaporte: {DOCUMENT}",
        f"{person.value('rg')}": DOCUMENT,
        f"CNH: {person.value('cnh')}": f"CNH: {DOCUMENT}",
        f"CNH nº {person.value('cnh')}, categoria B": f"CNH nº {DOCUMENT}, categoria B",
        f"Carteira de habilitação: {person.value('cnh')}": f"Carteira de habilitação: {DOCUMENT}",
        f"Driver's license: {person.value('cnh')}": f"Driver's license: {DOCUMENT}",
        f"Passaporte: {person.value('passport')}": f"Passaporte: {DOCUMENT}",
        f"Passport No. {person.value('passport')}": f"Passport No. {DOCUMENT}",
        f"Passport number: {person.value('passport')}": f"Passport number: {DOCUMENT}",
        f"Inscrita no COREN-SP {registration}": f"Inscrita no COREN-SP {DOCUMENT}",
        f"CRM/RJ nº {registration}": f"CRM/RJ nº {DOCUMENT}",
        f"OAB/MG {registration[:3]}.{registration[3:]}": f"OAB/MG {DOCUMENT}",
        f"Registro profissional: CRP 06/{registration}": (
            f"Registro profissional: CRP 06/{DOCUMENT}"
        ),
        f"Inscrita no CRP 06/{registration}": f"Inscrita no CRP 06/{DOCUMENT}",
        f"Inscrita no CRM SP {registration}": f"Inscrita no CRM SP {DOCUMENT}",
        f"Registro: {registration}": f"Registro: {DOCUMENT}",
        f"Registration {registration}": f"Registration {DOCUMENT}",
        f"Registro profissional: {registration}": f"Registro profissional: {DOCUMENT}",
        f"Registro no conselho: {registration}": f"Registro no conselho: {DOCUMENT}",
        f"Professional registration number: {registration}": (
            f"Professional registration number: {DOCUMENT}"
        ),
    }


@pytest.mark.parametrize("seed", SEEDS)
def test_rn204_rg_cnh_passport_and_professional_registration_become_document(
    anonymizer: PresidioAnonymizer, seed: int
) -> None:
    person = generate(seed, "pt")
    for text, expected in _document_cases(person).items():
        language = EN if _ENGLISH_LABEL.match(text) else PT
        result = anonymizer.anonymize(text, EMPTY, language=language)

        assert result.text.text == expected, text
        assert dict(result.marker_counts) == {MarkerType.DOCUMENT: 1}, text


@pytest.mark.xfail(
    strict=True,
    reason=(
        "known limit of pt_core_news_sm, of the same kind as rule question #131: it tags a "
        "council acronym on its own line ('COREN-SP') as PER, so the acronym becomes [NOME]; the "
        "number still becomes [DOCUMENTO]"
    ),
)
def test_rn204_council_acronym_on_its_own_line_stays(anonymizer: PresidioAnonymizer) -> None:
    registration = generate(2, "pt").rg[:6]
    result = anonymizer.anonymize(f"COREN-SP {registration}", EMPTY, language=PT)

    assert result.text.text == f"COREN-SP {DOCUMENT}"


def test_rn204_council_acronym_followed_only_by_the_number() -> None:
    pytest.skip(
        "rule question #134: is a council acronym followed directly by digits, with no state "
        "or region ('XXX 123456'), a professional registration? Not decided; see docs/adr/0006"
    )


# ---------------------------------------------------------------- RN-204: what stays

EXPERIENCE_NUMBERS = {
    PT: (
        "Empresa Fictícia de Logística Ltda. (03/2021 a 06/2026)\n"
        "Desenvolvedora de software, 2019-2022 e 2014 a 2018, (2014 - 2018).\n"
        "Python 3.12.1, Java 17, Java 21, Kubernetes 1.29, PostgreSQL 16.4 e .NET 8.\n"
        "Equipe de 12 pessoas, 3 squads, 8 anos de experiência, 99,9% de disponibilidade.\n"
        "1.500 pedidos por dia, 1.200.000 usuários, +30% de conversão, ISO 9001:2015.\n"
        "Implantação de CRM em 2021; turma 2018/2019; certificado em 15.03.2020.\n"
        "Desenvolvedor mobile 2019 2022; celular corporativo 2018 2020; mobile 2019.2022.\n"
        "Java 17 (2021-2023), Python 3.12 (2019 - 2022), Equipe de 12 (2019-2022).\n"
        "ISO 9001 (2019-2022), Sprint 12 2021-2023, Inscrição: 2019 a 2022.\n"
        "Período de 01/2020 - 03/2023 e 2019\u20132022.\n"
    ),
    EN: (
        "Example Logistics Inc. (March 2021 to June 2026)\n"
        "Software developer, 2019-2022 and 2014 to 2018, (2014 - 2018).\n"
        "Worked with Python 3.12.1, PostgreSQL 16.4 and .NET 8; Kubernetes 1.29.\n"
        "Team of 12 engineers, 3 squads, 8 years of experience, 99.9% uptime.\n"
        "1,500 orders a day, 1,200,000 users, +30% conversion and the ISO 9001:2015 audit.\n"
        "Rolled out a CRM in 2021; class of 2018/2019; certified on 2020-03-15.\n"
        "Mobile developer 2019 2022; cell team 2019.2022; mobile 2018-2020.\n"
        "Backend in Java 17 (2021-2023), Python 3.12 (2019 - 2022), team of 12 (2019-2022).\n"
        "ISO 9001 (2019-2022), Sprint 12 2021-2023, Registration number 2021.\n"
    ),
}
"""Periods, versions, team sizes, years and other numbers of experience (RN-204: they stay)."""

_NUMBER = re.compile(r"[+(]?\d(?:[\d.,:/%\-]|\s[-a]\s)*")


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_experience_numbers_stay(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    """Every number of the text is still in the output. spaCy may still tag a technology next to
    a number as a person ("Kubernetes" in pt), which is task 04.7's known limit, not this one's:
    the check is on the numbers and on the absence of `[TELEFONE]` and `[DOCUMENTO]`."""
    text = EXPERIENCE_NUMBERS[language]
    result = anonymizer.anonymize(text, EMPTY, language=language)

    assert MarkerType.PHONE not in result.marker_counts
    assert MarkerType.DOCUMENT not in result.marker_counts
    for number in _NUMBER.findall(text):
        assert number in result.text.text, number


@pytest.mark.parametrize("language", [PT, EN])
def test_rn205_final_check_accepts_experience_numbers_and_year_ranges(
    language: ContentLanguage,
) -> None:
    """M5: year ranges are taken out before the digits are counted."""
    for line in EXPERIENCE_NUMBERS[language].splitlines():
        assert not has_personal_data_left(line), line


@pytest.mark.parametrize(
    "text",
    [
        "Vendas de R$ 1.200.000,00 em 2023.",
        "Orçamento de US$ 2,500,000 por ano.",
        "Adequação à Lei 13.709/2018 (LGPD).",
        "Auditoria ISO/IEC 27001:2013.",
        "Período de 01/2020 - 03/2023.",
    ],
)
def test_rn205_final_check_accepts_amounts_law_numbers_and_standards(text: str) -> None:
    """Commas and slashes are not separators of a digit run (only the CPF shape uses them)."""
    assert not has_personal_data_left(text)


@pytest.mark.parametrize("seed", SEEDS)
def test_rn205_cpf_with_commas_slashes_or_underscores_fails_the_final_check_if_left(
    seed: int,
) -> None:
    cpf = generate(seed, "pt").value("cpf")
    for separator in (",", "/", "_"):
        assert has_personal_data_left(f"CPF {cpf.replace('.', separator)}")
        assert has_personal_data_left(f"Dado {cpf.replace('.', separator).replace('-', separator)}")


@pytest.mark.parametrize("seed", SEEDS)
def test_rn205_phone_next_to_a_year_range_still_fails_the_final_check(seed: int) -> None:
    person = generate(seed, "pt")
    for phone in (person.value("phone"), person.value("phone", "no_punctuation")):
        for dash in ("-", "\u2013"):
            assert has_personal_data_left(f"Contato {phone} (2019{dash}2022)")
            assert has_personal_data_left(f"2019{dash}2022 {phone}")


# ---------------------------------------------------------------- RN-204: resume and property


def _resume(person: SyntheticPersonalData) -> list[str]:
    if person.language == "pt":
        return [
            person.full_name,
            f"São Paulo, SP | {person.email}",
            "",
            "Experiência",
            "Empresa Fictícia de Logística Ltda. (03/2021 a 06/2026)",
            "Desenvolvedora pleno no time de pagamentos, equipe de 8 pessoas, Python 3.12.",
            "",
            "Formação",
            "Bacharelado em Sistemas de Informação, Faculdade Exemplo do Interior (2014 a 2018).",
        ]
    return [
        person.full_name,
        f"Denver, Colorado | {person.email}",
        "",
        "Experience",
        "Example Logistics Inc. (March 2021 to June 2026)",
        "Backend developer on the payments team, team of 8, Python 3.12.",
        "",
        "Education",
        "B.Sc. in Information Systems, Fictional State College (2014 to 2018).",
    ]


def _with_documents(person: SyntheticPersonalData) -> str:
    lines = _resume(person)
    lines[1] += f" | {person.value('phone')} | {person.value('landline', 'international')}"
    lines[2:2] = [
        f"CPF: {person.value('cpf')} | RG: {person.value('rg')}",
        f"CNH: {person.value('cnh')} | Passaporte: {person.value('passport')}",
        f"Registro profissional: COREN-SP {person.rg[:6]}",
    ]
    return "\n".join(lines) + "\n"


def _planted_documents(person: SyntheticPersonalData) -> tuple[str, ...]:
    return (
        person.value("phone"),
        person.value("landline", "international"),
        person.value("cpf"),
        person.value("rg"),
        person.value("cnh"),
        person.value("passport"),
        person.rg[:6],
    )


@pytest.mark.parametrize("language", [PT, EN])
def test_rn205_resume_with_phone_and_documents_passes_the_final_check(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    person = generate(41, "pt" if language is PT else "en")
    result = anonymizer.anonymize(_with_documents(person), EMPTY, language=language)

    for value in _planted_documents(person):
        assert not _survives(value, result.text.text), value
    assert result.count(MarkerType.PHONE) == 2
    assert result.count(MarkerType.DOCUMENT) == 5
    assert "Empresa Fictícia de Logística Ltda." in result.text.text or language is EN
    assert "(2014 to 2018)" in result.text.text or language is PT


def test_rn205_phone_or_document_left_by_the_recognizers_still_fails(
    anonymizer: PresidioAnonymizer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The final check stays independent of the recognizers: with them switched off, the same
    data makes the anonymizer fail."""
    person = generate(32, "pt")
    monkeypatch.setattr(presidio_anonymizer, "_find_documents_and_phones", lambda *_: [])

    for text in (f"CPF {person.value('cpf')}", f"Telefone {person.value('phone')}"):
        with pytest.raises(AnonymizationFailure) as raised:
            anonymizer.anonymize(text, EMPTY, language=PT)
        assert raised.value.__context__ is None


FIELD_LABELS: dict[tuple[str, str | None], tuple[str, ...]] = {
    ("phone", None): ("", "Telefone: ", "Celular ", "Phone: ", "WhatsApp "),
    ("phone", "international"): ("", "Telefone: ", "Mobile: "),
    ("phone", "no_punctuation"): ("", "Tel. ", "Phone: "),
    ("landline", None): ("", "Telefone fixo: ", "Phone: "),
    ("landline", "international"): ("", "Tel: ", "Phone: "),
    ("landline", "no_punctuation"): ("", "Fone: ", "Phone "),
    ("cpf", None): ("", "CPF: ", "CPF "),
    ("cpf", "no_punctuation"): ("", "CPF: "),
    ("rg", None): ("", "RG: ", "RG "),
    ("rg", "no_punctuation"): ("", "RG: ", "RG nº "),
    # CNH and passport are only recognized after their word (stage 4, decision 6)
    ("cnh", None): ("CNH: ", "CNH nº ", "Driver's license: "),
    ("passport", None): ("Passaporte: ", "Passaporte nº ", "Passport: ", "Passport No. "),
}


@given(
    seed=st.integers(min_value=0, max_value=10**6),
    language=st.sampled_from([PT, EN]),
    field=st.sampled_from(sorted(FIELD_LABELS, key=str)),
    label_index=st.integers(min_value=0, max_value=4),
    line=st.integers(min_value=0, max_value=9),
    inline=st.booleans(),
    dash=st.sampled_from(DASHES),
    space=st.sampled_from(SPACES),
    fullwidth=st.booleans(),
)
def test_rn204_property_generated_phone_and_document_never_survive(
    seed: int,
    language: ContentLanguage,
    field: tuple[str, str | None],
    label_index: int,
    line: int,
    inline: bool,
    dash: str,
    space: str,
    fullwidth: bool,
) -> None:
    """Separators drawn among ASCII and Unicode dashes and spaces, digits optionally fullwidth
    (H1)."""
    person = generate(seed, "pt" if language is PT else "en")
    labels = FIELD_LABELS[field]
    value = person.value(*field).replace("-", dash).replace(" ", space)
    if fullwidth:
        value = _fullwidth(value)
    planted = f"{labels[label_index % len(labels)]}{value}"
    lines = _resume(person)
    position = line % len(lines)
    if inline:
        lines[position] = f"{lines[position]} | {planted}".lstrip(" |")
    else:
        lines.insert(position, planted)
    text = "\n".join(lines) + "\n"

    output = PresidioAnonymizer().anonymize(text, EMPTY, language=language).text.text

    assert not _survives(value, output)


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
    texts = [
        _with_documents(person),
        *(f"Telefone: {layout}" for layout in _phone_layouts(person)),
        *_document_cases(person),
    ]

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
    for value in (*_planted_documents(person), *_phone_layouts(person)):
        assert not _survives(value, logged), value
        assert not _survives(value, warned), value
    assert person.full_name not in logged
    assert person.full_name not in warned
