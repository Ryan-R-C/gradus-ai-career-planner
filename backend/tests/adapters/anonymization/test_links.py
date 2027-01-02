"""Links: `[LINK_n]`, the session map and the kind by domain (RN-206, RN-204, RN-803, RN-804,
RN-901; task 04.10; stage 4, decisions 7 and 10).

Synthetic data only (RN-901): the personal values come from `evaluation.synthetic.generate`, and
every host is a reserved name (RFC 2606: `example.org`, `example.net`, `example.com` and their
subdomains). The kind tables are built here; the real `data/proof_domains.yaml` is filled in task
04.11.
"""

import dataclasses
import datetime
import logging
import warnings

import pytest
from evaluation.synthetic import SyntheticPersonalData, generate

from gradus.adapters.anonymization import presidio_anonymizer
from gradus.adapters.anonymization.links import find_links, link_number
from gradus.adapters.anonymization.presidio_anonymizer import (
    PresidioAnonymizer,
    has_personal_data_left,
)
from gradus.domain.models import ContentLanguage, PublicProofKind
from gradus.domain.proofs import ProofDomain, ProofDomainTable, classify_url
from gradus.domain.resume import MarkerType
from gradus.ports.anonymizer import AnonymizationContext, AnonymizationResult, AnonymizedText

PT = ContentLanguage.PT
EN = ContentLanguage.EN
EMPTY = AnonymizationContext()


@pytest.fixture(scope="module")
def anonymizer() -> PresidioAnonymizer:
    return PresidioAnonymizer()


def _handle(person: SyntheticPersonalData) -> str:
    """The person's name as it is usually written in a URL path."""
    first = person.value("first_name", "no_accents").lower()
    last = person.value("last_name", "no_accents").lower()
    return f"{first}-{last}"


# ---------------------------------------------------------------- RN-206: numbering


def test_rn206_each_url_becomes_link_numbered_in_order_of_appearance(
    anonymizer: PresidioAnonymizer,
) -> None:
    person = generate(41, "pt")
    first, second = person.proof_urls
    text = f"Projetos: {second}; site {person.personal_url}; artigo {first}."

    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.text.text == "Projetos: [LINK_1]; site [LINK_2]; artigo [LINK_3]."
    assert result.context.links == (second, person.personal_url, first)
    assert result.count(MarkerType.LINK) == 3


def test_rn206_numbering_continues_in_the_next_message(anonymizer: PresidioAnonymizer) -> None:
    person = generate(42, "en")
    first, second = person.proof_urls

    resume = anonymizer.anonymize(f"Code: {first}", EMPTY, language=EN)
    message = anonymizer.anonymize(f"Also {second}, besides {first}", resume.context, language=EN)

    assert message.text.text == "Also [LINK_2], besides [LINK_1]"
    assert message.context.links == (first, second)


SAME_URL = {
    "host case": ("https://code.example.org/{h}/x", "https://Code.EXAMPLE.org/{h}/x"),
    "scheme case": ("https://code.example.org/{h}", "HTTPS://code.example.org/{h}"),
    "trailing slash": ("https://code.example.org/{h}", "https://code.example.org/{h}/"),
    "root trailing slash": ("https://{h}.example.org", "https://{h}.example.org/"),
    "www host case": ("www.example.net/{h}", "WWW.Example.NET/{h}/"),
    "no scheme": ("code.example.org/{h}", "CODE.example.org/{h}/"),
}


@pytest.mark.parametrize(("seen", "again"), SAME_URL.values(), ids=SAME_URL.keys())
def test_rn206_same_url_same_number(anonymizer: PresidioAnonymizer, seen: str, again: str) -> None:
    handle = _handle(generate(43, "pt"))
    first, second = seen.format(h=handle), again.format(h=handle)

    result = anonymizer.anonymize(f"Veja {first} e {second} e {first}", EMPTY, language=PT)

    assert result.text.text == "Veja [LINK_1] e [LINK_1] e [LINK_1]"
    assert result.context.links == (first,)  # the form first seen is the one kept


def test_rn206_same_url_same_number_against_the_session_context(
    anonymizer: PresidioAnonymizer,
) -> None:
    handle = _handle(generate(44, "en"))
    context = AnonymizationContext(links=(f"https://code.example.org/{handle}/",))

    result = anonymizer.anonymize(f"Repo: https://CODE.example.org/{handle}", context, language=EN)

    assert result.text.text == "Repo: [LINK_1]"
    assert result.context.links == context.links


DIFFERENT_URLS = {
    "path case": ("https://code.example.org/{h}", "https://code.example.org/{H}"),
    "scheme and no scheme": ("https://code.example.org/{h}", "code.example.org/{h}"),
    "http and https": ("http://code.example.org/{h}", "https://code.example.org/{h}"),
    "www and no www": ("https://www.example.org/{h}", "https://example.org/{h}"),
    "query": ("https://code.example.org/{h}", "https://code.example.org/{h}?tab=1"),
}


@pytest.mark.parametrize(("one", "other"), DIFFERENT_URLS.values(), ids=DIFFERENT_URLS.keys())
def test_rn206_only_host_case_and_trailing_slash_are_normalized(one: str, other: str) -> None:
    handle = _handle(generate(45, "pt"))
    links: list[str] = []
    first = one.format(h=handle, H=handle.upper())
    second = other.format(h=handle, H=handle.upper())

    assert (link_number(first, links), link_number(second, links)) == (1, 2)
    assert links == [first, second]


# ---------------------------------------------------------------- RN-206: URL without a scheme


@pytest.mark.parametrize(
    "template",
    [
        "www.example.org/{h}",
        "www.{h}.example.net",
        "code.example.org/{h}",
        "linkedin.example.com/in/{h}",
        "code.example.org/{h}/projeto-1?tab=readme#topo",
    ],
)
def test_rn206_url_without_scheme_also_becomes_link(
    anonymizer: PresidioAnonymizer, template: str
) -> None:
    url = template.format(h=_handle(generate(46, "pt")))

    result = anonymizer.anonymize(f"Perfil: {url}.", EMPTY, language=PT)

    assert result.text.text == "Perfil: [LINK_1]."
    assert result.context.links == (url,)


@pytest.mark.parametrize(
    "text",
    [
        "Node.js, ASP.NET, Vue.js, Socket.IO e Next.js em produção.",
        "Python 3.12.1, Java 21, Kubernetes 1.29, PostgreSQL 16.4 e .NET 8.",
        "Versões 1.2/1.3 e 3.12/3.13, de 2019/2020; B.Sc. in Information Systems.",
        "Ferramentas: e.g. Node.js? Sim; ASP.NET: sim.",
    ],
)
def test_rn206_technology_names_and_versions_are_not_links(text: str) -> None:
    assert find_links(text) == []
    assert not has_personal_data_left(text)


def test_rn206_bare_domain_waits_for_rule_question_133() -> None:
    """A bare domain with nothing after the TLD ("name.example.com.br") is rule question #133:
    whether it is a URL is not decided, so nothing is asserted here."""
    pytest.skip("RN-206: is a bare domain a URL? waits for #133")


def test_rn206_known_false_positive_dotted_name_with_slash_becomes_link(
    anonymizer: PresidioAnonymizer,
) -> None:
    """Known false positive, on the safe side (stage 4 risks): a technology name with a slash
    after it has the shape `host.tld/path`, so it becomes a link like in the final check."""
    result = anonymizer.anonymize("Stack: Node.js/React e Python.", EMPTY, language=PT)

    assert result.text.text == "Stack: [LINK_1] e Python."
    assert result.context.links == ("Node.js/React",)


@pytest.mark.parametrize("language", [PT, EN])
@pytest.mark.parametrize(
    "template",
    [
        "Site: {first}.example.org/portfolio",
        "Site: {first}-{last}.example.org/portfolio",
        "Site: www.{first}.example.net",
        "Site: https://{first}.example.org",
    ],
)
def test_rn204_name_with_accents_in_schemeless_host_disappears_with_the_link(
    anonymizer: PresidioAnonymizer, language: ContentLanguage, template: str
) -> None:
    first, last = "joão", "conceição"  # accented labels as people write them in a host
    text = template.format(first=first, last=last)

    output = anonymizer.anonymize(text, EMPTY, language=language).text.text

    assert output == "Site: [LINK_1]"
    assert has_personal_data_left(text)  # the final check refuses it too


@pytest.mark.parametrize(
    "url",
    [
        "meu_site.example.org/portfolio",
        "dados.meu_site.example.org/x",
        "a_b-c.example.org/",
    ],
)
def test_rn204_host_label_with_underscore_disappears_with_the_link(
    anonymizer: PresidioAnonymizer, url: str
) -> None:
    output = anonymizer.anonymize(f"Site: {url} ok", EMPTY, language=PT).text.text

    assert output == "Site: [LINK_1] ok"
    assert has_personal_data_left(f"Site: {url} ok")


@pytest.mark.parametrize(
    "url",
    [
        "code.example.org:8080/x",
        "code.example.org:8080",
        "example.org?tab=1",
        "example.org#projetos",
        "code.example.org/x?tab=1#topo",
    ],
)
def test_rn206_schemeless_host_with_port_query_or_fragment_becomes_link(
    anonymizer: PresidioAnonymizer, url: str
) -> None:
    result = anonymizer.anonymize(f"Veja {url} hoje", EMPTY, language=PT)

    assert result.text.text == "Veja [LINK_1] hoje"
    assert result.context.links == (url,)
    assert has_personal_data_left(f"Veja {url} hoje")


@pytest.mark.parametrize(
    "text",
    ["Você conhece example.org? Sim.", "Linguagens: Node.js: 4 anos", "Na ASP.NET: 8 equipes"],
)
def test_rn206_question_mark_or_colon_after_a_dotted_name_alone_is_not_a_link(text: str) -> None:
    assert find_links(text) == []


def test_rn206_email_is_not_a_link(anonymizer: PresidioAnonymizer) -> None:
    person = generate(47, "pt")

    assert find_links(f"E-mail {person.email}.") == []
    result = anonymizer.anonymize(f"E-mail {person.email}.", EMPTY, language=PT)
    assert result.text.text == "E-mail [EMAIL]."
    assert result.context.links == ()


@pytest.mark.parametrize("seed", range(10))
def test_rn206_link_pass_covers_what_the_final_check_refuses_as_host_tld_path(seed: int) -> None:
    """Decision 8: every `host.tld/path` the final check refuses is replaced in pass 1."""
    handle = _handle(generate(seed, "pt"))
    for url in (
        f"code.example.org/{handle}",
        f"a-b.example.net/{handle}/",
        f"x.example.com/{seed}",
    ):
        text = f"Ver {url}, ok"
        spans = find_links(text)
        assert len(spans) == 1
        start, end = spans[0]
        assert not has_personal_data_left(text[:start] + "[LINK_1]" + text[end:])


def test_rn206_trailing_sentence_punctuation_is_not_part_of_the_link() -> None:
    text = "Repositório (code.example.org/projeto-x), veja."
    (start, end), *_ = find_links(text)

    assert text[start:end] == "code.example.org/projeto-x"


# ---------------------------------------------------------------- RN-204: name inside a link


@pytest.mark.parametrize("language", [PT, EN])
@pytest.mark.parametrize(
    "template",
    [
        "https://{first}{last}.example.org",
        "https://www.example.net/{first}-{last}",
        "www.example.com/{first}.{last}",
        "folio.example.org/{first}-{last}/",
    ],
)
def test_rn204_name_inside_link_disappears_with_the_link(
    anonymizer: PresidioAnonymizer, language: ContentLanguage, template: str
) -> None:
    person = generate(48, language.value.lower())
    first = person.value("first_name", "no_accents").lower()
    last = person.value("last_name", "no_accents").lower()
    url = template.format(first=first, last=last)

    output = anonymizer.anonymize(f"Portfolio: {url}", EMPTY, language=language).text.text

    assert output == "Portfolio: [LINK_1]"
    assert first not in output.lower()
    assert last not in output.lower()


# ---------------------------------------------------------------- RN-206 / RN-803: the map


def test_rn206_map_stays_only_in_the_session_context(anonymizer: PresidioAnonymizer) -> None:
    person = generate(49, "pt")
    urls = (*person.proof_urls, person.personal_url, f"code.example.org/{_handle(person)}")
    text = "Links: " + ", ".join(urls)

    result = anonymizer.anonymize(text, EMPTY, language=PT)

    assert result.context.links == urls
    assert [f.name for f in dataclasses.fields(AnonymizedText)] == ["text"]
    assert {f.name for f in dataclasses.fields(AnonymizationResult)} == {
        "text",
        "context",
        "marker_counts",
    }
    outside_context = (result.text.text, repr(result.text), repr(dict(result.marker_counts)))
    for url in urls:
        assert all(url not in value for value in outside_context)
        assert url not in repr(result)
        assert url not in repr(result.context)


# ---------------------------------------------------------------- RN-206: kind by domain


TABLE = ProofDomainTable(
    version="1.0",
    domains=(
        ProofDomain(
            domain="code.example.org",
            kind=PublicProofKind.REPOSITORY,
            source="https://code.example.org/about",
            checked_on=datetime.date(2026, 12, 1),
        ),
        ProofDomain(
            domain="papers.example.net",
            kind=PublicProofKind.PUBLICATION,
            source="https://papers.example.net/about",
            checked_on=datetime.date(2026, 12, 1),
        ),
    ),
)


@pytest.mark.parametrize(
    ("url", "kind"),
    [
        ("https://code.example.org/projeto", PublicProofKind.REPOSITORY),
        ("https://team.code.example.org/projeto", PublicProofKind.REPOSITORY),
        ("www.code.example.org/projeto", PublicProofKind.REPOSITORY),
        ("papers.example.net/artigo-1", PublicProofKind.PUBLICATION),
        ("https://notcode.example.org/projeto", PublicProofKind.OTHER),
        ("https://example.com/projeto", PublicProofKind.OTHER),
    ],
)
def test_rn206_kind_by_domain_per_table(url: str, kind: PublicProofKind) -> None:
    assert classify_url(url, TABLE) is kind


def test_rn206_kind_of_each_numbered_link_from_the_session_context(
    anonymizer: PresidioAnonymizer,
) -> None:
    handle = _handle(generate(50, "pt"))
    text = f"Código em https://code.example.org/{handle} e site www.example.com/{handle}"

    context = anonymizer.anonymize(text, EMPTY, language=PT).context

    assert [classify_url(context.link_url(n), TABLE) for n in (1, 2)] == [
        PublicProofKind.REPOSITORY,
        PublicProofKind.OTHER,
    ]


# ---------------------------------------------------------------- RN-804


@pytest.mark.parametrize("language", [PT, EN])
def test_rn804_no_planted_data_in_logs_at_debug(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, language: ContentLanguage
) -> None:
    monkeypatch.setattr(presidio_anonymizer, "_engines", {})
    person = generate(51, language.value.lower())
    handle = _handle(person)
    schemeless = f"code.example.org/{handle}"
    texts = (
        f"{person.full_name}\nLinks: {person.personal_url} | {person.proof_urls[0]} | {schemeless}",
        f"{person.first_name}: www.example.net/{handle}/ e {person.proof_urls[1]}",
    )
    caplog.set_level(logging.DEBUG)
    for name in ("presidio-analyzer", "presidio-anonymizer", "spacy"):
        caplog.set_level(logging.DEBUG, logger=name)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        anonymizer = PresidioAnonymizer()
        context = EMPTY
        for text in texts:
            context = anonymizer.anonymize(text, context, language=language).context
        for number in range(1, context.next_link_number):
            classify_url(context.link_url(number), TABLE)

    logged = "\n".join(
        f"{record.getMessage()} {record.args!r} {record.exc_text or ''}"
        for record in caplog.records
    )
    warned = "\n".join(str(warning.message) for warning in caught)
    planted = (
        person.first_name,
        person.last_name,
        person.full_name,
        handle,
        person.personal_url,
        *person.proof_urls,
    )
    for value in planted:
        assert value not in logged
        assert value not in warned


@pytest.mark.parametrize(
    "template",
    [
        "https://code.example.org/{phone}",
        "code.example.org/{cpf}/x",
        "www.example.net/u/{phone}?ref={cpf}",
    ],
)
def test_rn206_url_with_phone_or_cpf_digits_stays_one_link(
    anonymizer: PresidioAnonymizer, template: str
) -> None:
    """Decision 7: the URL is replaced whole in pass 1, before documents and phones (04.8)."""
    person = generate(52, "pt")
    url = template.format(phone=person.phone, cpf=person.value("cpf", "no_punctuation"))

    result = anonymizer.anonymize(f"Perfil: {url} ok", EMPTY, language=PT)

    assert result.text.text == "Perfil: [LINK_1] ok"
    assert result.context.links == (url,)
    assert result.count(MarkerType.PHONE) == 0
    assert result.count(MarkerType.DOCUMENT) == 0
