"""The person's name anywhere in the text (RN-204, RN-803, RN-804, RN-901; task 04.12).

Synthetic data only (RN-901): every name, email and handle comes from `evaluation.synthetic`,
and the companies and institutions are fictitious. Answers of the author in issue #5, which
count as decisions until RN-204 is updated:

- Q-04-1, option (b): every recognized person's name is replaced, a third party's included;
- Q-04-2, option (c): the full name, the first name and sequences of parts of the person's name
  are replaced anywhere; an isolated part (a surname alone) only when entity recognition marks
  a person; plus handles and joined-up forms derived from the person's own name parts.
"""

import logging
import pickle
import re
import unicodedata
import warnings
from collections.abc import Iterable

import pytest
from evaluation.synthetic import SyntheticPersonalData, generate, strip_accents
from hypothesis import given
from hypothesis import strategies as st

from gradus.adapters.anonymization import name
from gradus.adapters.anonymization.presidio_anonymizer import PresidioAnonymizer
from gradus.domain.models import ContentLanguage
from gradus.domain.resume import MarkerType
from gradus.ports.anonymizer import AnonymizationContext

PT = ContentLanguage.PT
EN = ContentLanguage.EN
EMPTY = AnonymizationContext()
NOME = MarkerType.NAME.marker()


@pytest.fixture(scope="module")
def anonymizer() -> PresidioAnonymizer:
    return PresidioAnonymizer()


def _lang(language: ContentLanguage) -> str:
    return "pt" if language is PT else "en"


def _resume(person: SyntheticPersonalData, *, header: str | None = None, body: str = "") -> str:
    """A resume in the layout of the stage 3 cases: the name, the contact line, then sections."""
    top = person.full_name if header is None else header
    if person.language == "pt":
        return f"""\
{top}
São Paulo, SP | {person.email}

Resumo
Desenvolvedora de software com seis anos de experiência em sistemas web e APIs REST.

Experiência
Empresa Fictícia de Logística Ltda. (03/2021 a 06/2026)
Atuei no time de pagamentos, com Python e PostgreSQL, em Campinas.
{body}
Formação
Bacharelado em Sistemas de Informação, Faculdade Exemplo do Interior (2014 a 2018).
"""
    return f"""\
{top}
Denver, Colorado | {person.email}

Summary
Software developer with six years of experience in web systems and REST APIs.

Experience
Example Logistics Inc. (March 2021 to June 2026)
I worked on the payments team, with Python and PostgreSQL, in Chicago.
{body}
Education
B.Sc. in Information Systems, Fictional State College (2014 to 2018).
"""


def _folded(text: str) -> str:
    return strip_accents(unicodedata.normalize("NFC", text)).casefold()


def _has_word(text: str, word: str) -> bool:
    """Whether `word` is in `text` as a whole word, ignoring case and accents."""
    pattern = r"(?<!\w)" + re.escape(_folded(word)) + r"(?!\w)"
    return re.search(pattern, _folded(text)) is not None


def _parts(person: SyntheticPersonalData) -> tuple[str, str, str]:
    return (person.first_name, person.middle_name, person.last_name)


def _assert_no_part(output: str, parts: Iterable[str]) -> None:
    for part in parts:
        assert not _has_word(output, part)


# Seeds the header tests use: in en, seeds 1 and 5 are names en_core_web_sm tags as ORG, not as
# a person, so only the email confirms them (ADR 0006).
SEEDS = (1, 5, 21, 22)


# ---------------------------------------------------------------- RN-204: the header


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_name_in_header_becomes_marker(
    anonymizer: PresidioAnonymizer, language: ContentLanguage, seed: int
) -> None:
    person = generate(seed, _lang(language))
    result = anonymizer.anonymize(_resume(person), EMPTY, language=language)

    assert result.text.text.startswith(NOME + "\n")
    assert result.context.name_parts == _parts(person)
    _assert_no_part(result.text.text, _parts(person))


@pytest.mark.parametrize("modifier", ["uppercase", "no_accents"])
@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_name_in_uppercase_or_without_accents_becomes_marker(
    anonymizer: PresidioAnonymizer, language: ContentLanguage, seed: int, modifier: str
) -> None:
    person = generate(seed, _lang(language))
    header = person.value("full_name", modifier)
    body = (
        f"Projeto apresentado por {person.value('full_name', modifier)} à diretoria.\n"
        f"{person.value('first_name', modifier)} coordenou a migração.\n"
        if language is PT
        else f"Project presented by {person.value('full_name', modifier)} to the board.\n"
        f"{person.value('first_name', modifier)} led the migration.\n"
    )
    output = anonymizer.anonymize(
        _resume(person, header=header, body=body), EMPTY, language=language
    ).text.text

    assert output.startswith(NOME + "\n")
    _assert_no_part(output, _parts(person))


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_full_name_repeated_in_body_becomes_marker(
    anonymizer: PresidioAnonymizer, language: ContentLanguage, seed: int
) -> None:
    person = generate(seed, _lang(language))
    body = (
        f"Prêmio de destaque do ano entregue a {person.full_name} pela diretoria.\n"
        if language is PT
        else f"Employee of the year award given to {person.full_name} by the board.\n"
    )
    result = anonymizer.anonymize(_resume(person, body=body), EMPTY, language=language)

    assert person.full_name not in result.text.text
    _assert_no_part(result.text.text, _parts(person))
    assert result.count(MarkerType.NAME) >= 2


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_first_name_alone_in_body_becomes_marker(
    anonymizer: PresidioAnonymizer, language: ContentLanguage, seed: int
) -> None:
    person = generate(seed, _lang(language))
    first = person.first_name
    body = (
        f"Nas avaliações, {first.lower()} recebeu nota máxima; a equipe de {first} cresceu.\n"
        if language is PT
        else f"In reviews, {first.lower()} got the top grade; {first}'s team grew.\n"
    )
    output = anonymizer.anonymize(_resume(person, body=body), EMPTY, language=language).text.text

    assert not _has_word(output, first)
    if language is EN:
        assert f"{NOME}'s team grew" in output


@pytest.mark.parametrize(
    ("language", "text"),
    [
        (
            PT,
            "Desenvolvedora de software com seis anos de experiência em sistemas web.\n\n"
            "Experiência\nEmpresa Fictícia de Logística Ltda. (03/2021 a 06/2026)\n",
        ),
        (
            EN,
            "Summary\nSoftware developer with six years of experience in web systems.\n\n"
            "Experience\nExample Logistics Inc. (March 2021 to June 2026)\n",
        ),
    ],
)
def test_rn204_resume_without_name_does_not_fail(
    anonymizer: PresidioAnonymizer, language: ContentLanguage, text: str
) -> None:
    result = anonymizer.anonymize(text, EMPTY, language=language)

    assert result.text.text == text
    assert result.context.name_parts == ()
    assert result.count(MarkerType.NAME) == 0


def test_rn204_job_title_in_header_without_email_is_not_learned(
    anonymizer: PresidioAnonymizer,
) -> None:
    """Without the email or a person entity, a title-cased line is not taken as the name, so
    a job title never becomes a name part replaced everywhere."""
    text = "Senior Software Engineer\nDenver, Colorado\n\nSummary\nSoftware Engineer since 2019.\n"
    result = anonymizer.anonymize(text, EMPTY, language=EN)

    assert result.context.name_parts == ()
    assert "Software Engineer since 2019." in result.text.text


# ---------------------------------------------------------------- RN-803: the context only


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_name_parts_stay_only_in_the_session_context(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    person = generate(21, _lang(language))
    result = anonymizer.anonymize(_resume(person), EMPTY, language=language)

    assert result.context.name_parts == _parts(person)
    shown = "\n".join(
        (repr(result), str(result), repr(result.context), repr(result.text), str(result.text))
    )
    for part in _parts(person):
        assert part not in shown
        assert part not in repr(dict(result.marker_counts))
    _assert_no_part(result.text.text, _parts(person))
    with pytest.raises(TypeError):
        pickle.dumps(result.context)
    # the anonymizer keeps nothing between calls: a new session does not know the old name
    other = anonymizer.anonymize(f"thanks, {person.first_name.lower()}!", EMPTY, language=EN)
    assert other.context.name_parts == ()
    assert vars(anonymizer) == {"_models": anonymizer._models}


def test_rn204_name_parts_of_the_context_replace_the_name_in_a_text_without_header(
    anonymizer: PresidioAnonymizer,
) -> None:
    person = generate(22, "en")
    context = AnonymizationContext(name_parts=_parts(person))
    message = f"thanks, {person.first_name.lower()}! say hi to {person.middle_name}"
    result = anonymizer.anonymize(message, context, language=EN)

    assert result.text.text.startswith(f"thanks, {NOME}! say hi to ")
    assert not _has_word(result.text.text, person.first_name)
    assert result.context.name_parts == _parts(person)


# ---------------------------------------------------------------- RN-204: property


_FORMS = st.sampled_from(["full_name", "first_name"])
_CASES = st.sampled_from(["as_is", "upper", "lower", "title"])


def _render(person: SyntheticPersonalData, form: str, case: str, accents: bool) -> str:
    text = person.value(form) if accents else person.value(form, "no_accents")
    if case == "upper":
        return text.upper()
    if case == "lower":
        return text.lower()
    if case == "title":
        return text.title()
    return text


_BODY = {
    "pt": (
        "Atuei no time de pagamentos com Python.",
        "Liderei a migração para PostgreSQL em Campinas.",
        "Mentoria de três pessoas desenvolvedoras júnior.",
        "Reduzi o tempo de resposta da API em 40%.",
    ),
    "en": (
        "I worked on the payments team with Python.",
        "Led the migration to PostgreSQL in Chicago.",
        "Mentored three junior developers.",
        "Cut the API response time by 40%.",
    ),
}


@given(
    seed=st.integers(min_value=0, max_value=10_000),
    language=st.sampled_from([PT, EN]),
    header_modifier=st.sampled_from([None, "uppercase", "no_accents"]),
    occurrences=st.lists(
        st.tuples(st.integers(0, 3), _FORMS, _CASES, st.booleans(), st.booleans()),
        min_size=1,
        max_size=4,
    ),
)
def test_rn204_property_generated_name_never_survives(
    anonymizer: PresidioAnonymizer,
    seed: int,
    language: ContentLanguage,
    header_modifier: str | None,
    occurrences: list[tuple[int, str, str, bool, bool]],
) -> None:
    person = generate(seed, _lang(language))
    sentences = list(_BODY[person.language])
    for index, form, case, accents, at_start in occurrences:
        rendered = _render(person, form, case, accents)
        sentence = sentences[index]
        sentences[index] = f"{rendered} {sentence}" if at_start else f"{sentence} {rendered}."
    header = (
        person.full_name if header_modifier is None else person.value("full_name", header_modifier)
    )
    resume = _resume(person, header=header, body="\n".join(sentences) + "\n")

    output = anonymizer.anonymize(resume, EMPTY, language=language).text.text

    _assert_no_part(output, _parts(person))


# ---------------------------------------------------------------- Q-04-2 (c): parts and forms


def _seed_with_part(language: str, part: str) -> SyntheticPersonalData:
    for seed in range(1_000):
        person = generate(seed, language)  # type: ignore[arg-type]
        if part in (person.middle_name, person.last_name) and part != person.first_name:
            return person
    raise AssertionError(part)


@pytest.mark.parametrize(
    ("language", "part", "place"),
    [
        # Assunção is a surname of the generator and the capital of Paraguay; Sutton is a
        # surname of the generator and a town of London
        (PT, "Assunção", "Escritório em Assunção, Paraguai (2019 a 2021)."),
        (EN, "Sutton", "Office in Sutton, London (2019 to 2021)."),
    ],
)
def test_rn204_surname_homonymous_with_city(
    anonymizer: PresidioAnonymizer, language: ContentLanguage, part: str, place: str
) -> None:
    """Q-04-2 (c), #5: an isolated part of the name stays unless entity recognition marks a
    person; here spaCy marks a place, so the city stays (RN-204 keeps cities)."""
    person = _seed_with_part(_lang(language), part)
    output = anonymizer.anonymize(
        _resume(person, body=place + "\n"), EMPTY, language=language
    ).text.text

    assert output.startswith(NOME + "\n")
    assert place in output


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_third_party_name(anonymizer: PresidioAnonymizer, language: ContentLanguage) -> None:
    """Q-04-1 (b), #5: a third party's recognized name is replaced too, and is not learned as
    the person's name."""
    person = generate(21, _lang(language))
    third = generate(107, _lang(language))
    body = (
        f"Referência: {third.full_name}, gerente na Empresa Fictícia de Logística Ltda.\n"
        if language is PT
        else f"Reference: {third.full_name}, manager at Example Logistics Inc.\n"
    )
    result = anonymizer.anonymize(_resume(person, body=body), EMPTY, language=language)

    _assert_no_part(result.text.text, _parts(third))
    assert result.context.name_parts == _parts(person)


@pytest.mark.xfail(
    strict=True,
    reason=(
        "known limit: Q-04-1 (b) (#5) also asks for a person's name inside an institution's "
        "name, but pt_core_news_sm tags the whole institution as a place, so no person is "
        "recognized there; follow-up task 04.18 in docs/plan/stage-04-reading-and-anonymization.md "
        "(docs/adr/0006)"
    ),
)
def test_rn204_third_party_name_inside_institution(anonymizer: PresidioAnonymizer) -> None:
    person = generate(21, "pt")
    third = generate(107, "pt")
    body = f"Ensino médio na Escola Estadual {third.full_name} (2010 a 2013).\n"
    output = anonymizer.anonymize(_resume(person, body=body), EMPTY, language=PT).text.text

    _assert_no_part(output, _parts(third))


def _slug(text: str) -> str:
    return strip_accents(text).lower()


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_handle_and_joined_forms_derived_from_the_name_become_marker(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    person = generate(21, _lang(language))
    first, middle, last = (_slug(p) for p in _parts(person))
    forms = (
        f"@{first}{last}",
        f"@{first}de{last}",
        strip_accents(person.first_name) + "De" + strip_accents(person.last_name),
        f"{first}.{last}",
        f"{first}_{middle}_{last}",
        f"{first[0]}{last}",
        f"@{first}{last}92",
    )
    body = "".join(f"Perfil: {form} (fórum)\n" for form in forms)
    output = anonymizer.anonymize(_resume(person, body=body), EMPTY, language=language).text.text

    for _ in forms:
        assert f"Perfil: {NOME} (fórum)\n" in output
    assert output.count(f"Perfil: {NOME} (fórum)\n") == len(forms)


def test_rn204_handle_not_derived_from_the_person_name_stays(
    anonymizer: PresidioAnonymizer,
) -> None:
    """Q-04-2 (c): only forms derived from the person's own name parts; another handle is
    not the person's name (a third party's handle is not a recognized person either)."""
    person = generate(21, "en")
    other = generate(107, "en")
    handle = f"@{_slug(other.middle_name)}{_slug(other.last_name)}"
    output = anonymizer.anonymize(
        _resume(person, body=f"Forum: {handle}\n"), EMPTY, language=EN
    ).text.text

    assert f"Forum: {handle}\n" in output


def test_rn204_particles_are_not_name_parts(anonymizer: PresidioAnonymizer) -> None:
    person = generate(21, "pt")
    header = f"{person.first_name} da {person.middle_name} dos {person.last_name}"
    body = "Formação da equipe de dados e dos times de produto.\n"
    result = anonymizer.anonymize(_resume(person, header=header, body=body), EMPTY, language=PT)

    assert result.context.name_parts == _parts(person)
    assert result.text.text.startswith(NOME + "\n")
    assert "Formação da equipe de dados e dos times de produto." in result.text.text


def test_rn204_sequence_of_parts_with_particle_becomes_one_marker(
    anonymizer: PresidioAnonymizer,
) -> None:
    person = generate(21, "pt")
    body = f"Orientação de {person.middle_name} de {person.last_name.upper()} no projeto.\n"
    output = anonymizer.anonymize(_resume(person, body=body), EMPTY, language=PT).text.text

    assert f"Orientação de {NOME} no projeto." in output


# ---------------------------------------------------------------- name.py on its own (no spaCy)


def _no_person(_line: str) -> list[tuple[int, int]]:
    return []


def test_rn204_name_is_confirmed_by_the_email_without_entity_recognition() -> None:
    person = generate(22, "en")
    text = f"{person.full_name.upper()}\n{person.email}\n\nSummary\nDeveloper.\n"

    assert name.learn_name_parts(text, _no_person) == tuple(p.upper() for p in _parts(person))


def test_rn204_name_after_the_first_section_is_not_learned() -> None:
    person = generate(22, "en")
    text = f"Summary\n{person.full_name}\n{person.email}\n"

    assert name.learn_name_parts(text, _no_person) == ()


def test_rn204_replacement_keeps_offsets_of_decomposed_accents() -> None:
    person = generate(21, "pt")
    decomposed = unicodedata.normalize("NFD", person.full_name)
    text, markers, count = name.replace_learned_name(f"Por {decomposed}.", [], _parts(person))

    assert text == f"Por {NOME}."
    assert markers == [(4, 4 + len(NOME))]
    assert count == 1


def test_rn204_replacement_skips_existing_markers_and_moves_them() -> None:
    person = generate(21, "pt")
    before = f"{MarkerType.EMAIL.marker()} {person.first_name} "
    text, markers, count = name.replace_learned_name(
        before + MarkerType.PHONE.marker(),
        [(0, 7), (len(before), len(before) + 10)],
        _parts(person),
    )

    assert text == f"[EMAIL] {NOME} [TELEFONE]"
    assert markers == [(0, 7), (8, 14), (15, 25)]
    assert count == 1


def test_rn204_same_text_same_name_parts() -> None:
    person = generate(5, "en")
    text = _resume(person)

    assert name.learn_name_parts(text, _no_person) == name.learn_name_parts(text, _no_person)


# ---------------------------------------------------------------- RN-804


@pytest.mark.parametrize("language", [PT, EN])
def test_rn804_no_planted_data_in_logs_at_debug(
    caplog: pytest.LogCaptureFixture, language: ContentLanguage
) -> None:
    person = generate(5, _lang(language))
    third = generate(107, _lang(language))
    caplog.set_level(logging.DEBUG)
    for logger in ("presidio-analyzer", "presidio-anonymizer", "spacy"):
        caplog.set_level(logging.DEBUG, logger=logger)
    handle = f"@{_slug(person.first_name)}{_slug(person.last_name)}"
    body = f"{person.first_name} e {third.full_name}; {handle}\n"

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        anonymizer = PresidioAnonymizer()
        result = anonymizer.anonymize(
            _resume(person, header=person.value("full_name", "uppercase"), body=body),
            EMPTY,
            language=language,
        )
        anonymizer.anonymize(f"thanks, {person.first_name}", result.context, language=language)

    logged = "\n".join(
        f"{record.getMessage()} {record.args!r} {record.exc_text or ''}"
        for record in caplog.records
    )
    warned = "\n".join(str(warning.message) for warning in caught)
    for value in (*_parts(person), *_parts(third), person.email):
        for form in (value, value.upper(), strip_accents(value)):
            assert form not in logged
            assert form not in warned


# ---------------------------------------------------------------- privacy review of 04.12


def _person_pt() -> SyntheticPersonalData:
    return generate(21, "pt")


def _upper_parts(person: SyntheticPersonalData) -> tuple[str, ...]:
    return tuple(part.upper() for part in _parts(person))


def test_rn204_unconfirming_email_falls_back_to_the_header_name(
    anonymizer: PresidioAnonymizer,
) -> None:
    """The email only breaks ties: a generic address confirms nothing, and the name in the
    header is still learned."""
    person = _person_pt()
    text = (
        f"{person.full_name.upper()}\ncontato@example.com\n\nResumo\n"
        f"{person.first_name} liderou a equipe.\n"
    )
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.context.name_parts == _upper_parts(person)
    _assert_no_part(result.text.text, _parts(person))


def test_rn204_job_title_line_does_not_win_over_the_name_below(
    anonymizer: PresidioAnonymizer,
) -> None:
    person = _person_pt()
    text = (
        f"Engenheira de Software\n{person.full_name.upper()}\nSão Paulo, SP\n\nResumo\n"
        f"Engenheira de Software com foco em APIs. {person.first_name} liderou.\n"
    )
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.context.name_parts == _upper_parts(person)
    _assert_no_part(result.text.text, _parts(person))
    # the learned name does not take the job title: only the first name is replaced in the body
    # line (spaCy's own pass 3 tags this title as a person, the known limit of #131)
    body = f"Engenheira de Software com foco em APIs. {person.first_name} liderou."
    replaced, _, count = name.replace_learned_name(body, [], result.context.name_parts)
    assert replaced == f"Engenheira de Software com foco em APIs. {NOME} liderou."
    assert count == 1


@pytest.mark.parametrize("label", ["Nome:", "Nome completo:", "Name:", "Full name:"])
@pytest.mark.parametrize("upper", [False, True])
def test_rn204_label_before_the_name_is_ignored(
    anonymizer: PresidioAnonymizer, label: str, upper: bool
) -> None:
    person = _person_pt()
    written = person.full_name.upper() if upper else person.full_name
    text = f"{label} {written}\nE-mail: {person.email}\n\nResumo\n{person.first_name} liderou.\n"
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.context.name_parts == tuple(written.split())
    assert result.text.text.startswith(f"{label} {NOME}\n")
    _assert_no_part(result.text.text, _parts(person))


@pytest.mark.parametrize("split", [1, 2])
@pytest.mark.parametrize("with_email", [True, False])
def test_rn204_name_split_across_header_lines(
    anonymizer: PresidioAnonymizer, split: int, with_email: bool
) -> None:
    person = _person_pt()
    words = person.full_name.upper().split()
    contact = person.email if with_email else "São Paulo, SP"
    text = (
        f"{' '.join(words[:split])}\n{' '.join(words[split:])}\n{contact}\n\nResumo\n"
        f"{person.first_name} liderou o time; {person.middle_name} {person.last_name} revisou.\n"
    )
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.context.name_parts == _upper_parts(person)
    _assert_no_part(result.text.text, _parts(person))
    assert result.text.text.count("\n") == text.count("\n")


@pytest.mark.parametrize("space", ["\u00a0", "\u202f"])
def test_rn204_name_with_unicode_spaces_becomes_marker(
    anonymizer: PresidioAnonymizer, space: str
) -> None:
    person = _person_pt()
    header = space.join(_parts(person))
    body = f"Prêmio entregue a {person.middle_name}{space}{person.last_name} em 2024.\n"
    for contact in (person.email, "São Paulo, SP"):
        text = f"{header}\n{contact}\n\nResumo\n{body}"
        output = anonymizer.anonymize(text, EMPTY, language=PT).text.text

        assert f"Prêmio entregue a {NOME} em 2024." in output
        _assert_no_part(output, _parts(person))


@pytest.mark.parametrize("suffix", ["Neto", "Filho", "Sobrinho", "Júnior"])
def test_rn204_suffix_is_a_part_when_it_is_the_only_other_word(
    anonymizer: PresidioAnonymizer, suffix: str
) -> None:
    person = _person_pt()
    name_written = f"{person.first_name} {suffix}"
    text = f"{name_written}\n{person.email}\n\nResumo\nProjeto de {name_written} em 2024.\n"
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.context.name_parts == (person.first_name, suffix)
    assert f"Projeto de {NOME} em 2024." in result.text.text


def _second_first_name(person: SyntheticPersonalData) -> str:
    for seed in range(100):
        other = generate(seed, "pt").first_name
        if other != person.first_name:
            return other
    raise AssertionError


def test_rn204_hyphenated_first_name_and_its_halves_become_marker(
    anonymizer: PresidioAnonymizer,
) -> None:
    person = _person_pt()
    first, second = person.first_name, _second_first_name(person)
    text = (
        f"{first}-{second} {person.last_name}\nSão Paulo, SP\n\nResumo\n"
        f"Projeto de {first} {second}; revisão de {first}; apoio de {second}.\n"
    )
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.context.name_parts == (f"{first}-{second}", person.last_name)
    assert f"Projeto de {NOME}; revisão de {NOME}; apoio de {NOME}." in result.text.text


def test_rn204_name_with_apostrophe_becomes_marker(anonymizer: PresidioAnonymizer) -> None:
    person = _person_pt()
    middle = f"D'{person.middle_name}"
    text = (
        f"{person.first_name} {middle} {person.last_name}\n{person.email}\n\nResumo\n"
        f"Revisão de {person.first_name} D’{person.middle_name} {person.last_name} em 2024.\n"
    )
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.context.name_parts == (person.first_name, middle, person.last_name)
    assert f"Revisão de {NOME} em 2024." in result.text.text


def test_rn204_name_shaped_first_line_is_learned_without_email_or_person_entity() -> None:
    person = _person_pt()
    text = f"{person.full_name.upper()}\nSão Paulo, SP\n\nResumo\nDev.\n"

    assert name.learn_name_parts(text, _no_person) == _upper_parts(person)


def test_rn204_fold_handles_fullwidth_letters_and_ligatures() -> None:
    assert name.fold("ﬁ") == "fi"
    person = _person_pt()
    fullwidth = "".join(
        chr(ord(c) + 0xFEE0) if c.isascii() and c.isalpha() else c
        for c in strip_accents(person.first_name).upper()
    )
    text, _, count = name.replace_learned_name(f"Por {fullwidth}.", [], _parts(person))

    assert text == f"Por {NOME}."
    assert count == 1


def test_rn204_name_parts_of_the_context_are_not_relearned(
    anonymizer: PresidioAnonymizer,
) -> None:
    """A message is anonymized with the resume's context: a name at its start is not learned
    over the person's (decision for 04.14: a message result's name parts are never adopted)."""
    person = _person_pt()
    third = generate(107, "pt")
    context = AnonymizationContext(name_parts=_parts(person))
    message = f"{third.full_name}\n{third.email}\nfoi meu gestor."
    result = anonymizer.anonymize(message, context, language=PT)

    assert result.context.name_parts == _parts(person)


@pytest.mark.parametrize(
    "written",
    [
        lambda p: f"{p.last_name.upper()}, {p.first_name[0]}. {p.middle_name[0]}.",
        lambda p: f"{p.last_name}, {p.first_name[0]}.",
        lambda p: f"{p.last_name}, {p.first_name} {p.middle_name}",
        lambda p: f"{p.last_name.upper()}, {p.first_name}",
    ],
)
def test_rn204_inverted_name_with_given_names_or_initials_becomes_marker(
    anonymizer: PresidioAnonymizer, written: object
) -> None:
    person = _person_pt()
    citation = written(person)  # type: ignore[operator]
    text = f"{person.full_name}\n{person.email}\n\nResumo\nPublicação: {citation}; Título, 2024.\n"
    output = anonymizer.anonymize(text, EMPTY, language=PT).text.text

    assert f"Publicação: {NOME}; Título, 2024." in output


def test_rn204_initials_not_of_the_person_stay() -> None:
    person = _person_pt()
    letters = {p[0].upper() for p in _parts(person)}
    other = next(c for c in "KXYWZQ" if c not in letters)
    text = f"{person.last_name.upper()}, {other}. {other}."

    assert name.find_name_spans(text, _parts(person)) == []


def test_rn205_learned_name_left_in_the_output_fails(
    anonymizer: PresidioAnonymizer, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Safety net of the final check: if the learned first name, a sequence of parts or a joined
    form is left in the output, nothing goes on."""
    from gradus.adapters.anonymization import presidio_anonymizer
    from gradus.ports.anonymizer import AnonymizationFailure

    person = generate(22, "en")
    context = AnonymizationContext(name_parts=_parts(person))
    monkeypatch.setattr(
        presidio_anonymizer,
        "replace_learned_name",
        lambda text, markers, _parts: (text, list(markers), 0),
    )
    with pytest.raises(AnonymizationFailure):
        anonymizer.anonymize(f"thanks, {person.first_name.lower()}!", context, language=EN)


def test_rn205_learned_name_check_ignores_isolated_parts_and_markers() -> None:
    person = _person_pt()
    parts = _parts(person)

    assert name.has_learned_name_left(f"Escritório em {person.last_name}. {NOME}", parts) is False
    assert name.has_learned_name_left(f"por {person.first_name.upper()}", parts) is True
    sequence = f"{person.middle_name}\u00a0{person.last_name}"
    assert name.has_learned_name_left(sequence, parts) is True
    handle = f"@{_slug(person.first_name)}{_slug(person.last_name)}"
    assert name.has_learned_name_left(handle, parts) is True
