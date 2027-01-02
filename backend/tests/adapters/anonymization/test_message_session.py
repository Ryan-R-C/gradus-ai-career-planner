"""Messages through the real anonymizer, with the resume's session context (RN-207, RN-206,
RN-302; task 04.14).

An integration test of `anonymize_message` with `PresidioAnonymizer`: the resume opens the
session (empty context), and the person's messages reuse what the anonymizer learned from it.
Synthetic data only (RN-901): every personal value comes from `evaluation.synthetic.generate`,
the hosts are reserved names and the companies are fictitious.
"""

import pytest
from evaluation.synthetic import generate

from gradus.adapters.anonymization.presidio_anonymizer import PresidioAnonymizer
from gradus.domain.models import ContentLanguage
from gradus.ports.anonymizer import AnonymizationContext
from gradus.use_cases.session_memory import PreparedMessage, SessionMemory, anonymize_message

PT = ContentLanguage.PT
PERSON = generate(31, "pt")
THIRD_PARTY = generate(32, "pt")


@pytest.fixture(scope="module")
def anonymizer() -> PresidioAnonymizer:
    return PresidioAnonymizer()


@pytest.fixture
def memory(anonymizer: PresidioAnonymizer) -> SessionMemory:
    resume = (
        f"{PERSON.full_name}\n"
        f"São Paulo, SP | {PERSON.email} | {PERSON.personal_url}\n\n"
        "Experiência\n"
        "Empresa Fictícia de Logística Ltda. (03/2021 a 06/2026)\n"
        "Atuei no time de pagamentos, com Python e PostgreSQL.\n"
    )
    # A fresh memory per test: a memory that produced a newer one is stale (StaleSessionMemory).
    result = anonymizer.anonymize(resume, AnonymizationContext(), language=PT)
    assert result.context.name_parts, "the resume must teach the anonymizer the person's name"
    return SessionMemory(resume_text=result.text, context=result.context, resume_language=PT)


def test_rn207_real_anonymizer_replaces_name_email_phone_and_continues_links(
    anonymizer: PresidioAnonymizer, memory: SessionMemory
) -> None:
    proof = PERSON.proof_urls[0]
    text = (
        f"Sim, eu ({PERSON.first_name}) publiquei o código em {proof}. "
        f"Meu contato é {PERSON.email} ou {PERSON.value('phone')}."
    )
    result = anonymize_message(text, memory, anonymizer)
    assert isinstance(result, PreparedMessage)
    output = result.message.text.text
    for planted in (PERSON.first_name, PERSON.email, PERSON.value("phone"), proof):
        assert planted not in output
    assert "[NOME]" in output
    assert "[EMAIL]" in output
    assert "[TELEFONE]" in output
    assert "[LINK_2]" in output
    assert result.memory.context.links == (PERSON.personal_url, proof)


def test_rn207_real_anonymizer_keeps_the_persons_name_after_a_third_party_message(
    anonymizer: PresidioAnonymizer, memory: SessionMemory
) -> None:
    text = f"{THIRD_PARTY.first_name} {THIRD_PARTY.last_name} revisou o meu código."
    result = anonymize_message(text, memory, anonymizer)
    assert isinstance(result, PreparedMessage)
    assert result.memory.context.name_parts == memory.context.name_parts

    following = anonymize_message(
        f"Eu, {PERSON.first_name}, conduzi o projeto.", result.memory, anonymizer
    )
    assert isinstance(following, PreparedMessage)
    assert PERSON.first_name not in following.message.text.text
