"""Anonymizer base with Presidio and spaCy (RN-204, RN-205, RN-804, RN-901; task 04.7).

Synthetic data only (RN-901): the personal values come from `evaluation.synthetic.generate`, and
the companies and institutions are fictitious. The stage 3 cases (tasks 03.3 to 03.5) do not
exist yet, so the resume pieces are written here in the layout a resume uses; once the cases
exist, the planted-data checks can run over them too.

This task covers the person's name as spaCy recognizes it (PERSON), the email and the URL, and
the final check of the output (stage 4, decisions 6 to 9). Phone and documents (04.8), address
and birth (04.9), the link map and kind (04.10) and the name learned from the resume (04.12) are
later tasks.
"""

import builtins
import io
import logging
import re
import tempfile
import threading
import warnings
from collections.abc import Iterator
from typing import Any

import pytest
from evaluation.synthetic import SyntheticPersonalData, generate

from gradus.adapters.anonymization import presidio_anonymizer
from gradus.adapters.anonymization.presidio_anonymizer import (
    SPACY_MODELS,
    PresidioAnonymizer,
    has_personal_data_left,
)
from gradus.domain.models import ContentLanguage
from gradus.domain.resume import MarkerType
from gradus.ports.anonymizer import (
    AnonymizationContext,
    AnonymizationFailure,
    AnonymizationResult,
)

PT = ContentLanguage.PT
EN = ContentLanguage.EN
EMPTY = AnonymizationContext()

PERSON_PT = generate(21, "pt")
PERSON_EN = generate(22, "en")


def _resume_pt(person: SyntheticPersonalData) -> str:
    return f"""\
{person.full_name}
São Paulo, SP | {person.email} | {person.proof_urls[0]}

Resumo
Desenvolvedora de software com seis anos de experiência em sistemas web e APIs REST.

Experiência
Empresa Fictícia de Logística Ltda. (03/2021 a 06/2026)
Atuei como desenvolvedora pleno no time de pagamentos, com Python e PostgreSQL, em Campinas.

Formação
Bacharelado em Sistemas de Informação, Faculdade Exemplo do Interior (2014 a 2018).
"""


def _resume_en(person: SyntheticPersonalData) -> str:
    return f"""\
{person.full_name}
Denver, Colorado | {person.email} | {person.proof_urls[0]}

Summary
Software developer with six years of experience in web systems and REST APIs.

Experience
Example Logistics Inc. (March 2021 to June 2026)
I worked as a backend developer on the payments team, with Python and PostgreSQL, in Chicago.

Education
B.Sc. in Information Systems, Fictional State College (2014 to 2018).
"""


RESUMES = {
    PT: (PERSON_PT, _resume_pt(PERSON_PT)),
    EN: (PERSON_EN, _resume_en(PERSON_EN)),
}


@pytest.fixture(scope="module")
def anonymizer() -> PresidioAnonymizer:
    return PresidioAnonymizer()


def _planted(person: SyntheticPersonalData) -> tuple[str, ...]:
    """The planted values this task must remove: the name parts, the email and the URL."""
    return (
        person.first_name,
        person.middle_name,
        person.last_name,
        person.email,
        person.proof_urls[0],
    )


@pytest.fixture
def fresh_engines(monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty engine cache, so the test sees the engine being built (and its logs)."""
    monkeypatch.setattr(presidio_anonymizer, "_engines", {})


# ---------------------------------------------------------------- RN-204: what is replaced


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_email_becomes_marker(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    person, _ = RESUMES[language]
    lead = "Contato" if language is PT else "Contact"
    result = anonymizer.anonymize(f"{lead}: {person.email}.", EMPTY, language=language)

    assert result.text.text == f"{lead}: {MarkerType.EMAIL.marker()}."
    assert result.count(MarkerType.EMAIL) == 1


def test_rn204_name_inside_email_disappears_with_the_email(anonymizer: PresidioAnonymizer) -> None:
    person = generate(5, "pt")
    email = f"{person.value('first_name', 'no_accents').lower()}.dados@example.org"
    result = anonymizer.anonymize(f"E-mail: {email}", EMPTY, language=PT)

    assert result.text.text == "E-mail: [EMAIL]"


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_url_is_replaced_whole_before_anything_else(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    person, _ = RESUMES[language]
    url = person.proof_urls[0]
    text = f"Portfolio: {url}, {person.personal_url}."
    result = anonymizer.anonymize(text, EMPTY, language=language)

    assert result.text.text == "Portfolio: [LINK_1], [LINK_2]."
    assert result.context.links == (url, person.personal_url)
    assert result.count(MarkerType.LINK) == 2


def test_rn204_url_numbering_continues_the_session_context(anonymizer: PresidioAnonymizer) -> None:
    person = generate(8, "en")
    first, second = person.proof_urls
    context = AnonymizationContext(links=(first,))
    result = anonymizer.anonymize(f"See {second} and {first}", context, language=EN)

    assert result.text.text == "See [LINK_2] and [LINK_1]"
    assert result.context.links == (first, second)


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_person_name_recognized_in_the_header_becomes_marker(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    _, resume = RESUMES[language]
    result = anonymizer.anonymize(resume, EMPTY, language=language)

    assert result.text.text.startswith(MarkerType.NAME.marker() + "\n")
    assert result.count(MarkerType.NAME) >= 1


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_planted_name_email_and_url_do_not_survive(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    person, resume = RESUMES[language]
    output = anonymizer.anonymize(resume, EMPTY, language=language).text.text

    for value in _planted(person):
        assert value not in output


STAYS = {
    PT: (
        "Empresa Fictícia de Logística Ltda.",
        "Faculdade Exemplo do Interior",
        "desenvolvedora pleno",
        "Desenvolvedora de software",
        "São Paulo, SP",
        "Campinas",
        "03/2021 a 06/2026",
        "2014 a 2018",
        "Bacharelado em Sistemas de Informação",
    ),
    EN: (
        "Example Logistics Inc.",
        "Fictional State College",
        "backend developer",
        "Software developer",
        "Denver, Colorado",
        "Chicago",
        "March 2021 to June 2026",
        "2014 to 2018",
        "B.Sc. in Information Systems",
    ),
}


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_company_institution_role_city_and_dates_stay(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    _, resume = RESUMES[language]
    output = anonymizer.anonymize(resume, EMPTY, language=language).text.text

    for piece in STAYS[language]:
        assert piece in output


TITLE_CASED_ROLES = (
    (PT, "Engenheiro de Software Sênior"),
    (EN, "Senior Software Engineer"),
    (EN, "Backend Developer"),
    pytest.param(
        PT,
        "Desenvolvedora Pleno",
        marks=pytest.mark.xfail(
            strict=True,
            reason=(
                "known limit of pt_core_news_sm: it tags this title-cased job title on its own "
                "line as PER, so it becomes [NOME] (RN-204 says job titles stay); recorded in "
                "docs/adr/0006 as a question for the author"
            ),
        ),
    ),
)


@pytest.mark.parametrize(("language", "role"), TITLE_CASED_ROLES)
def test_rn204_title_cased_job_title_line_stays(
    anonymizer: PresidioAnonymizer, language: ContentLanguage, role: str
) -> None:
    company = "Empresa Fictícia de Logística Ltda." if language is PT else "Example Logistics Inc."
    text = f"{company}\n{role}\n2021 - 2026\n"
    output = anonymizer.anonymize(text, EMPTY, language=language).text.text

    assert role in output


def test_rn204_line_break_is_kept_when_a_name_is_replaced(anonymizer: PresidioAnonymizer) -> None:
    _, resume = RESUMES[PT]
    output = anonymizer.anonymize(resume, EMPTY, language=PT).text.text

    assert output.count("\n") == resume.count("\n")


def test_rn204_text_without_personal_data_is_unchanged(anonymizer: PresidioAnonymizer) -> None:
    text = "Experiência com Python, PostgreSQL e integração contínua desde 2019."
    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.text.text == text
    assert dict(result.marker_counts) == {}
    assert result.context.links == ()


def test_rn204_name_parts_of_the_context_are_kept(anonymizer: PresidioAnonymizer) -> None:
    context = AnonymizationContext(name_parts=("Exemplo",))
    result = anonymizer.anonymize("Python desde 2019.", context, language=PT)

    assert result.context.name_parts == ("Exemplo",)


# ---------------------------------------------------------------- RN-204 / RN-501: determinism


@pytest.mark.parametrize("language", [PT, EN])
def test_rn204_same_input_same_output(
    anonymizer: PresidioAnonymizer, language: ContentLanguage
) -> None:
    _, resume = RESUMES[language]
    context = AnonymizationContext(links=("https://www.example.com/anterior",))

    first = anonymizer.anonymize(resume, context, language=language)
    again = anonymizer.anonymize(resume, context, language=language)
    other_instance = PresidioAnonymizer().anonymize(resume, context, language=language)

    for result in (again, other_instance):
        assert result.text.text == first.text.text
        assert result.context.links == first.context.links
        assert dict(result.marker_counts) == dict(first.marker_counts)


# ---------------------------------------------------------------- RN-205: failures


def test_rn205_missing_spacy_model_becomes_anonymization_failure(
    monkeypatch: pytest.MonkeyPatch, fresh_engines: None
) -> None:
    import spacy.cli

    def no_download(*_: object, **__: object) -> None:
        raise AssertionError("the anonymizer must never download a model at runtime")

    monkeypatch.setattr(spacy.cli, "download", no_download)
    missing = PresidioAnonymizer(models={**SPACY_MODELS, PT: "xx_gradus_missing_model"})
    person, resume = RESUMES[PT]

    with pytest.raises(AnonymizationFailure) as raised:
        missing.anonymize(resume, EMPTY, language=PT)

    assert raised.value.__context__ is None
    assert raised.value.__cause__ is None
    assert person.first_name not in str(raised.value)
    assert presidio_anonymizer._engines == {}  # a failed load is not cached


def test_rn205_unexpected_presidio_error_becomes_anonymization_failure(
    anonymizer: PresidioAnonymizer, monkeypatch: pytest.MonkeyPatch
) -> None:
    person, resume = RESUMES[EN]

    def broken(self: object, text: str, **_: object) -> list[object]:
        raise RuntimeError(f"cannot analyze {text!r}")

    monkeypatch.setattr(presidio_anonymizer.AnalyzerEngine, "analyze", broken)

    with pytest.raises(AnonymizationFailure) as raised:
        anonymizer.anonymize(resume, EMPTY, language=EN)

    assert raised.value.__context__ is None
    assert raised.value.__cause__ is None
    assert person.first_name not in str(raised.value)
    assert raised.value.__traceback__ is not None
    assert all(
        person.first_name not in repr(value)
        for frame in _frames(raised.value)
        for value in frame.f_locals.values()
        if isinstance(value, BaseException)
    )


def _frames(error: BaseException) -> Iterator[Any]:
    traceback = error.__traceback__
    while traceback is not None:
        yield traceback.tb_frame
        traceback = traceback.tb_next


def test_rn205_language_without_engine_becomes_failure(anonymizer: PresidioAnonymizer) -> None:
    only_pt = PresidioAnonymizer(models={PT: SPACY_MODELS[PT]})

    with pytest.raises(AnonymizationFailure) as raised:
        only_pt.anonymize("Python desde 2019.", EMPTY, language=EN)

    assert raised.value.__context__ is None


LEFTOVERS = {
    "email": "Contato: {email}",
    "url with scheme": "Portfólio em {url}",
    "url with www": "Site: www.example.org/portfolio",
}


@pytest.mark.parametrize("template", LEFTOVERS.values(), ids=LEFTOVERS.keys())
def test_rn205_leftover_email_or_url_in_output_becomes_failure(
    anonymizer: PresidioAnonymizer, monkeypatch: pytest.MonkeyPatch, template: str
) -> None:
    person = generate(31, "pt")
    text = template.format(email=person.email, url=person.proof_urls[0])
    monkeypatch.setattr(presidio_anonymizer, "_find_direct_identifiers", lambda _text: [])

    with pytest.raises(AnonymizationFailure) as raised:
        anonymizer.anonymize(text, EMPTY, language=PT)

    assert raised.value.__context__ is None
    assert person.email not in str(raised.value)


@pytest.mark.parametrize(
    "field_modifier",
    [
        ("email", None),
        ("personal_url", None),
        ("proof_url_1", None),
        ("cpf", None),
        ("cpf", "no_punctuation"),
        ("phone", None),
        ("phone", "international"),
        ("landline", None),
    ],
)
def test_rn205_final_check_finds_email_url_cpf_and_phone(
    field_modifier: tuple[str, str | None],
) -> None:
    field, modifier = field_modifier
    for seed in range(20):
        value = generate(seed, "pt").value(field, modifier)
        assert has_personal_data_left(f"Dado: {value}.")


@pytest.mark.parametrize(
    "text",
    [
        "[NOME]\nSão Paulo, SP | [EMAIL] | [LINK_1] | [LINK_12]",
        "Experiência de 2019-2022 e 03/2021 a 06/2026, Python 3.12, equipe de 8 pessoas.",
        "Node.js, ASP.NET, Vue.js e C# em 2018 - 2020; 1.500 pedidos por dia.",
        "B.Sc. in Information Systems (2014 to 2018), GPA 3.8.",
    ],
)
def test_rn205_final_check_accepts_markers_and_experience_numbers(text: str) -> None:
    assert not has_personal_data_left(text)


def test_rn205_cpf_or_phone_left_in_output_becomes_failure(anonymizer: PresidioAnonymizer) -> None:
    """Phone and documents are replaced from task 04.8; until then the final check refuses them."""
    person = generate(32, "pt")

    with pytest.raises(AnonymizationFailure):
        anonymizer.anonymize(f"CPF {person.value('cpf')}", EMPTY, language=PT)
    with pytest.raises(AnonymizationFailure):
        anonymizer.anonymize(f"Telefone {person.value('phone')}", EMPTY, language=PT)


# ---------------------------------------------------------------- RN-804 and RN-208


@pytest.mark.parametrize("language", [PT, EN])
def test_rn804_no_planted_data_in_logs_at_debug(
    caplog: pytest.LogCaptureFixture, fresh_engines: None, language: ContentLanguage
) -> None:
    person, resume = RESUMES[language]
    caplog.set_level(logging.DEBUG)
    for name in ("presidio-analyzer", "presidio-anonymizer", "spacy"):
        caplog.set_level(logging.DEBUG, logger=name)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        anonymizer = PresidioAnonymizer()
        anonymizer.anonymize(resume, EMPTY, language=language)
        anonymizer.anonymize(f"Mensagem de {person.full_name}", EMPTY, language=language)

    logged = "\n".join(
        f"{record.getMessage()} {record.args!r} {record.exc_text or ''}"
        for record in caplog.records
    )
    warned = "\n".join(str(warning.message) for warning in caught)
    for value in (*_planted(person), person.full_name, "Logística", "Logistics", "Campinas"):
        assert value not in logged
        assert value not in warned


def test_rn208_anonymizer_does_not_write_to_disk(
    monkeypatch: pytest.MonkeyPatch, fresh_engines: None
) -> None:
    real_open = builtins.open
    writes: list[str] = []

    def guarded_open(file: Any, mode: str = "r", *args: Any, **kwargs: Any) -> Any:
        if any(flag in mode for flag in "wax+"):
            writes.append(str(file))
        return real_open(file, mode, *args, **kwargs)

    def no_temp(*_: object, **__: object) -> None:
        raise AssertionError("the anonymizer must not create temporary files")

    monkeypatch.setattr(builtins, "open", guarded_open)
    monkeypatch.setattr(io, "open", guarded_open)
    for name in ("TemporaryFile", "NamedTemporaryFile", "mkstemp", "mkdtemp"):
        monkeypatch.setattr(tempfile, name, no_temp)

    _, resume = RESUMES[PT]
    PresidioAnonymizer().anonymize(resume, EMPTY, language=PT)

    assert writes == []


# ---------------------------------------------------------------- engine lifetime


def test_engine_is_built_once_per_model_even_with_concurrent_first_calls(
    monkeypatch: pytest.MonkeyPatch, fresh_engines: None
) -> None:
    real_build = presidio_anonymizer._build_engine
    builds: list[str] = []
    lock = threading.Lock()

    def counted(language: str, model: str) -> Any:
        with lock:
            builds.append(model)
        return real_build(language, model)

    monkeypatch.setattr(presidio_anonymizer, "_build_engine", counted)
    results: list[AnonymizationResult] = []
    barrier = threading.Barrier(4)

    def call() -> None:
        barrier.wait()
        results.append(PresidioAnonymizer().anonymize("Python desde 2019.", EMPTY, language=PT))

    threads = [threading.Thread(target=call) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert builds == [SPACY_MODELS[PT]]
    assert len(results) == 4


def test_spacy_models_are_the_small_pt_and_en_pipelines() -> None:
    assert set(SPACY_MODELS) == set(ContentLanguage)
    assert all(re.fullmatch(r"[a-z]{2}_core_(news|web)_sm", name) for name in SPACY_MODELS.values())


def test_anonymizer_satisfies_the_port() -> None:
    from gradus.ports.anonymizer import Anonymizer

    port: Anonymizer = PresidioAnonymizer()
    assert callable(port.anonymize)
