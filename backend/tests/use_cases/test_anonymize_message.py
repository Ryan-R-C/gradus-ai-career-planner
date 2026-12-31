"""The person's messages through the same anonymizer, with the session context (RN-207, RN-205,
RN-206, RN-302, RN-803, RN-804; task 04.14).

`anonymize_message` hands each message to the anonymizer with the resume's context (the name
parts learned from the resume and the links already numbered) and the resume's language, and
returns the anonymized message with its own `source_id` (an evidence source with origin
CONVERSATION, RN-302) and the session memory with the new links. Fake anonymizer only; every
personal datum comes from the stage 3 generator (RN-901).
"""

import builtins
import copy
import dataclasses
import pickle
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field

import pytest
from evaluation.synthetic import SyntheticPersonalData, generate
from hypothesis import given
from hypothesis import strategies as st

from gradus.domain.models import ContentLanguage
from gradus.domain.resume import MarkerType
from gradus.ports.anonymizer import (
    AnonymizationContext,
    AnonymizationFailure,
    AnonymizationResult,
    AnonymizedText,
)
from gradus.use_cases import analyze_resume
from gradus.use_cases.session_memory import (
    ANONYMIZATION_FAILED,
    RESUME_SOURCE_ID,
    AnonymizationFailed,
    AnonymizedMessage,
    PreparedMessage,
    SessionMemory,
    StaleSessionMemory,
    anonymize_message,
)

PERSON = generate(23, "pt")
THIRD_PARTY = generate(24, "pt")
"""Another synthetic person: a colleague the person mentions in a message."""


def _memory(
    person: SyntheticPersonalData = PERSON,
    *,
    name_parts: tuple[str, ...] | None = None,
    language: ContentLanguage = ContentLanguage.PT,
) -> SessionMemory:
    """The memory `prepare_resume` leaves: the resume had the personal URL as `[LINK_1]`."""
    return SessionMemory(
        resume_text=AnonymizedText("[NOME]\nDesenvolvedora na Empresa Exemplo. [LINK_1]"),
        context=AnonymizationContext(
            name_parts=(person.first_name, person.last_name) if name_parts is None else name_parts,
            links=(person.personal_url,),
        ),
        resume_language=language,
    )


@dataclass
class FakeAnonymizer:
    """Mimics the adapter's contract (RN-204, RN-206, RN-207): the context's name parts are
    replaced; when the context has none, it learns the first two words of the text as a name
    (the real adapter learns a name only when the context has none). URLs continue the
    context's numbering; a URL already in the context keeps its number."""

    person: SyntheticPersonalData = PERSON
    raises: BaseException | None = None
    calls: list[tuple[str, AnonymizationContext, ContentLanguage]] = field(default_factory=list)

    def anonymize(
        self, text: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        self.calls.append((text, context, language))
        if self.raises is not None:
            raise self.raises
        name_parts = context.name_parts or tuple(text.split()[:2])
        links = list(context.links)
        counts: dict[MarkerType, int] = {}
        for url in (*self.person.proof_urls, self.person.personal_url):
            if url in text:
                if url not in links:
                    links.append(url)
                text = text.replace(url, MarkerType.LINK.marker(links.index(url) + 1))
                counts[MarkerType.LINK] = counts.get(MarkerType.LINK, 0) + 1
        for value, marker_type in (
            (self.person.value("email"), MarkerType.EMAIL),
            (self.person.value("phone"), MarkerType.PHONE),
            *((part, MarkerType.NAME) for part in name_parts),
        ):
            if value in text:
                counts[marker_type] = counts.get(marker_type, 0) + text.count(value)
                text = text.replace(value, marker_type.marker())
        return AnonymizationResult(
            text=AnonymizedText(text),
            context=AnonymizationContext(name_parts=name_parts, links=tuple(links)),
            marker_counts=counts,
        )


def _anonymize(
    text: str, memory: SessionMemory | None = None, anonymizer: FakeAnonymizer | None = None
) -> PreparedMessage | AnonymizationFailed:
    return anonymize_message(text, memory or _memory(), anonymizer or FakeAnonymizer())


def _prepared(text: str, memory: SessionMemory | None = None) -> PreparedMessage:
    result = _anonymize(text, memory)
    assert isinstance(result, PreparedMessage)
    return result


def _strings(value: object) -> Iterator[str]:
    """Every `str` reachable from `value` through dataclass fields, slots, mappings and
    sequences."""
    seen: set[int] = set()
    stack: list[object] = [value]
    while stack:
        current = stack.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        if isinstance(current, str):
            yield current
        elif isinstance(current, Mapping):
            stack.extend([*current.keys(), *current.values()])
        elif isinstance(current, tuple | list | set | frozenset):
            stack.extend(current)
        elif dataclasses.is_dataclass(current) and not isinstance(current, type):
            stack.extend(getattr(current, f.name) for f in dataclasses.fields(current))
        elif hasattr(type(current), "__slots__"):
            for klass in type(current).__mro__:
                for slot in getattr(klass, "__slots__", ()):
                    if hasattr(current, slot):
                        stack.append(getattr(current, slot))


# ---------------------------------------------------------------- RN-207: the plan's tests


def test_rn207_message_with_name_learned_from_resume_becomes_marker() -> None:
    text = f"Sou {PERSON.first_name} e liderei a migração; {PERSON.last_name} assina os commits."
    anonymizer = FakeAnonymizer()
    result = _anonymize(text, anonymizer=anonymizer)
    assert isinstance(result, PreparedMessage)
    assert result.message.text.text == "Sou [NOME] e liderei a migração; [NOME] assina os commits."
    [(_, context, _)] = anonymizer.calls
    assert context.name_parts == (PERSON.first_name, PERSON.last_name)
    assert result.count(MarkerType.NAME) == 2


def test_rn207_message_with_email_and_phone_becomes_marker() -> None:
    text = f"Pode escrever para {PERSON.value('email')} ou ligar no {PERSON.value('phone')}."
    result = _prepared(text)
    assert result.message.text.text == "Pode escrever para [EMAIL] ou ligar no [TELEFONE]."
    assert PERSON.value("email") not in set(_strings(result.message))
    assert result.count(MarkerType.EMAIL) == 1
    assert result.count(MarkerType.PHONE) == 1


def test_rn207_link_in_message_continues_the_session_numbering() -> None:
    """RN-206: the resume numbered the personal URL as `[LINK_1]`; a new URL in a message is
    `[LINK_2]`, the same URL again keeps `[LINK_1]`, and the returned memory keeps the map."""
    first_proof = PERSON.proof_urls[0]
    text = f"O projeto está em {first_proof} e meu site segue em {PERSON.personal_url}."
    result = _prepared(text)
    assert result.message.text.text == "O projeto está em [LINK_2] e meu site segue em [LINK_1]."
    assert result.memory.context.links == (PERSON.personal_url, first_proof)
    assert result.memory.context.link_url(2) == first_proof

    second_proof = PERSON.proof_urls[1]
    following = _prepared(f"Outro: {second_proof}", result.memory)
    assert following.message.text.text == "Outro: [LINK_3]"
    assert following.memory.context.next_link_number == 4


def test_rn207_failure_in_message_does_not_return_text() -> None:
    text = f"Sou {PERSON.full_name}, {PERSON.value('email')}."
    result = _anonymize(text, anonymizer=FakeAnonymizer(raises=AnonymizationFailure()))
    assert result == AnonymizationFailed()
    assert isinstance(result, AnonymizationFailed)
    assert list(_strings(result)) == [ANONYMIZATION_FAILED]


# ---------------------------------------------------------------- RN-205: any failure

_EXCEPTION_TYPES = sorted(
    {
        klass
        for klass in vars(builtins).values()
        if isinstance(klass, type) and issubclass(klass, Exception)
    }
    - {UnicodeDecodeError, UnicodeEncodeError, UnicodeTranslateError}
    | {AnonymizationFailure},
    key=lambda klass: klass.__name__,
)


def _build(klass: type[Exception], message: str) -> Exception:
    if klass is AnonymizationFailure:
        return AnonymizationFailure()
    if issubclass(klass, ExceptionGroup):
        return ExceptionGroup(message, [ValueError(message)])
    return klass(message)


@given(
    klass=st.sampled_from(_EXCEPTION_TYPES),
    quote_the_text=st.booleans(),
    chained=st.sampled_from(["none", "cause", "context"]),
)
def test_rn205_any_anonymizer_exception_in_message_becomes_failure(
    klass: type[Exception], quote_the_text: bool, chained: str
) -> None:
    """RN-205: whatever the anonymizer raises (quoting the message, in its text or chained), the
    result is only the error code; no exception escapes with the text."""
    text = f"Meu email é {PERSON.value('email')}."
    error = _build(klass, text if quote_the_text else "unexpected")
    if chained == "cause":
        error.__cause__ = ValueError(text)
    elif chained == "context":
        error.__context__ = RuntimeError(text)
    result = _anonymize(text, anonymizer=FakeAnonymizer(raises=error))
    assert result == AnonymizationFailed()
    assert list(_strings(result)) == [ANONYMIZATION_FAILED]


def test_rn205_anonymizer_returning_something_else_in_message_becomes_failure() -> None:
    anonymizer = FakeAnonymizer()

    def returns_the_text(
        text: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> object:
        return text

    anonymizer.anonymize = returns_the_text  # type: ignore[method-assign,assignment]
    assert _anonymize(f"Sou {PERSON.full_name}.", anonymizer=anonymizer) == AnonymizationFailed()


def test_rn205_result_with_a_plain_str_text_becomes_failure() -> None:
    """An `AnonymizationResult` does not check its text's type; a broken adapter that puts the
    original `str` there must not get it through."""
    anonymizer = FakeAnonymizer()
    text = f"Sou {PERSON.full_name}."

    def plain_text(
        message: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        return AnonymizationResult(text=message, context=context)  # type: ignore[arg-type]

    anonymizer.anonymize = plain_text  # type: ignore[method-assign]
    assert _anonymize(text, anonymizer=anonymizer) == AnonymizationFailed()


def test_rn206_result_that_renumbers_the_session_links_becomes_failure() -> None:
    """RN-206: `[LINK_1]` of the resume must keep its URL. A result whose links do not start
    with the session's links would point the resume's markers at other URLs."""
    anonymizer = FakeAnonymizer()

    def renumbers(
        message: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        return AnonymizationResult(
            text=AnonymizedText("[LINK_1]"),
            context=AnonymizationContext(
                name_parts=context.name_parts, links=(PERSON.proof_urls[0], *context.links)
            ),
        )

    anonymizer.anonymize = renumbers  # type: ignore[method-assign]
    assert _anonymize(f"Veja {PERSON.proof_urls[0]}", anonymizer=anonymizer) == (
        AnonymizationFailed()
    )


def test_rn205_interrupt_in_message_is_not_swallowed() -> None:
    with pytest.raises(KeyboardInterrupt):
        _anonymize("Olá", anonymizer=FakeAnonymizer(raises=KeyboardInterrupt()))


def test_rn205_failure_is_the_same_type_as_the_resume_failure() -> None:
    """One error for the person (RN-205), whether the resume or a message failed."""
    assert analyze_resume.AnonymizationFailed is AnonymizationFailed
    assert analyze_resume.ANONYMIZATION_FAILED == ANONYMIZATION_FAILED


# ---------------------------------------------------------------- RN-207: the person's name


def test_rn207_message_starting_with_third_party_name_keeps_the_persons_name_parts() -> None:
    """Note of the 04.12 review: the anonymizer learns a name only when the context has none,
    so a message must not replace the person's name parts in the memory."""
    text = f"{THIRD_PARTY.first_name} {THIRD_PARTY.last_name} revisou meu código."
    memory = _memory()
    result = _prepared(text, memory)
    assert result.memory.context.name_parts == memory.context.name_parts


def test_rn207_name_learned_from_a_message_is_never_adopted_into_the_memory() -> None:
    """When the resume gave no name, the anonymizer may learn one from the message (it is
    replaced there), but the memory keeps the resume's (empty) name parts: the next message is
    anonymized without it, as the resume left it."""
    text = f"{THIRD_PARTY.first_name} {THIRD_PARTY.last_name} revisou meu código."
    memory = _memory(name_parts=())
    anonymizer = FakeAnonymizer()
    result = anonymize_message(text, memory, anonymizer)
    assert isinstance(result, PreparedMessage)
    assert THIRD_PARTY.first_name not in result.message.text.text
    assert result.memory.context.name_parts == ()

    anonymize_message("Segunda mensagem.", result.memory, anonymizer)
    assert anonymizer.calls[-1][1].name_parts == ()


def test_rn207_message_always_receives_the_resume_context() -> None:
    memory = _memory()
    anonymizer = FakeAnonymizer()
    first = anonymize_message("Primeira.", memory, anonymizer)
    assert isinstance(first, PreparedMessage)
    anonymize_message("Segunda.", first.memory, anonymizer)
    assert anonymizer.calls[0][1] is memory.context
    assert anonymizer.calls[1][1].name_parts == memory.context.name_parts
    assert anonymizer.calls[1][1].links == memory.context.links


@pytest.mark.parametrize("language", list(ContentLanguage))
def test_rn207_message_uses_the_resume_language(language: ContentLanguage) -> None:
    """Decision 6 of stage 4: messages reuse the accepted language of the resume (RN-203) to
    pick the engine; a message is not detected again."""
    anonymizer = FakeAnonymizer()
    anonymize_message("Sim, usei Python.", _memory(language=language), anonymizer)
    [(_, _, engine_language)] = anonymizer.calls
    assert engine_language is language


# ---------------------------------------------------------------- RN-302: the message's source


def test_rn302_each_message_gets_a_new_deterministic_source_id() -> None:
    """Each message is its own evidence source (origin CONVERSATION): its `source_id` comes from
    the memory's message count, so the same session gives the same ids, without a clock or
    randomness, and never the resume's id."""
    memory = _memory()
    ids = []
    for text in ("Primeira.", "Segunda.", "Terceira."):
        result = _prepared(text, memory)
        ids.append(result.message.source_id)
        memory = result.memory
    assert len(set(ids)) == 3
    assert RESUME_SOURCE_ID not in ids
    assert memory.message_count == 3

    replay = _memory()
    for expected, text in zip(ids, ("Primeira.", "Segunda.", "Terceira."), strict=True):
        result = _prepared(text, replay)
        assert result.message.source_id == expected
        replay = result.memory


def test_rn302_new_memory_keeps_the_resume_and_its_source() -> None:
    memory = _memory()
    result = _prepared("Uma mensagem.", memory)
    assert result.memory is not memory
    assert result.memory.resume_text is memory.resume_text
    assert result.memory.resume_source_id == memory.resume_source_id
    assert result.memory.resume_language is memory.resume_language
    assert memory.message_count == 0


@pytest.mark.parametrize("count", [-1, True, 1.0, "1"])
def test_rn302_invalid_message_count_is_refused(count: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        SessionMemory(
            resume_text=AnonymizedText("x"),
            context=AnonymizationContext(),
            resume_language=ContentLanguage.PT,
            message_count=count,  # type: ignore[arg-type]
        )


def test_rn302_resume_source_id_cannot_be_a_message_source_id() -> None:
    memory = _memory()
    message_id = _prepared("Uma.", memory).message.source_id
    with pytest.raises(ValueError, match="source_id"):
        SessionMemory(
            resume_text=AnonymizedText("x"),
            context=AnonymizationContext(),
            resume_language=ContentLanguage.PT,
            resume_source_id=message_id,
        )


# ---------------------------------------------------------------- RN-803 and RN-804


def test_rn803_anonymized_message_holds_only_text_and_source_id() -> None:
    message = _prepared(f"Sou {PERSON.first_name}.").message
    assert set(_strings(message)) == {message.text.text, message.source_id}
    assert PERSON.first_name not in message.text.text


@pytest.mark.parametrize(
    "persist",
    [pickle.dumps, copy.copy, copy.deepcopy, dataclasses.asdict, dataclasses.astuple],
    ids=["pickle", "copy", "deepcopy", "asdict", "astuple"],
)
def test_rn803_message_results_cannot_be_pickled_copied_or_dumped(persist: object) -> None:
    """RN-803: the full conversation messages are never stored."""
    result = _prepared("Uma mensagem.")
    for value in (result, result.message):
        with pytest.raises(TypeError):
            persist(value)  # type: ignore[operator]


def test_rn803_anonymized_message_is_read_only() -> None:
    message = _prepared("Uma mensagem.").message
    with pytest.raises(AttributeError):
        message.source_id = "x"  # type: ignore[misc]


def test_rn804_message_results_repr_show_no_text() -> None:
    text = f"Sou {PERSON.first_name}, site {PERSON.proof_urls[0]}, Empresa Exemplo."
    result = _prepared(text)
    for value in (result, result.message):
        for shown in (repr(value), str(value)):
            assert PERSON.first_name not in shown
            assert PERSON.proof_urls[0] not in shown
            assert "Empresa Exemplo" not in shown
            assert "[NOME]" not in shown


def test_rn204_anonymized_message_requires_an_anonymized_text() -> None:
    with pytest.raises(TypeError):
        AnonymizedMessage(text="plain", source_id="message_1")  # type: ignore[arg-type]


# ---------------------------------------------------------------- RN-206 and RN-302: stale memory


def test_rn302_second_call_with_the_old_memory_is_refused() -> None:
    """A memory that already produced a newer one is stale: reusing it would give two messages
    the same `source_id` and point `[LINK_n]` at two URLs (RN-206). The call raises before the
    anonymizer runs, with no text in the error."""
    memory = _memory()
    first = _prepared(f"Veja {PERSON.proof_urls[0]}", memory)
    anonymizer = FakeAnonymizer()
    text = f"Veja {PERSON.proof_urls[1]}"
    with pytest.raises(StaleSessionMemory) as raised:
        anonymize_message(text, memory, anonymizer)
    assert anonymizer.calls == []
    assert PERSON.proof_urls[1] not in str(raised.value)
    assert raised.value.args == ()
    assert raised.value.__cause__ is None
    assert raised.value.__context__ is None
    # the newest memory still works
    assert isinstance(anonymize_message(text, first.memory, anonymizer), PreparedMessage)


def test_rn302_chain_of_memories_works_and_each_old_one_becomes_stale() -> None:
    m0 = _memory()
    r1 = _prepared("Primeira.", m0)
    r2 = _prepared("Segunda.", r1.memory)
    r3 = _prepared("Terceira.", r2.memory)
    assert [r.message.source_id for r in (r1, r2, r3)] == ["message_1", "message_2", "message_3"]
    for stale in (m0, r1.memory, r2.memory):
        with pytest.raises(StaleSessionMemory):
            anonymize_message("De novo.", stale, FakeAnonymizer())


def test_rn205_failed_message_leaves_the_memory_current() -> None:
    """A failure produces no new memory, so the same memory may be used for the next message."""
    memory = _memory()
    failed = anonymize_message("Olá", memory, FakeAnonymizer(raises=AnonymizationFailure()))
    assert failed == AnonymizationFailed()
    assert _prepared("Olá de novo.", memory).message.source_id == "message_1"


# ---------------------------------------------------------------- RN-205 and RN-206: result guards


def _returning(build: object) -> FakeAnonymizer:
    anonymizer = FakeAnonymizer()
    anonymizer.anonymize = build  # type: ignore[method-assign,assignment]
    return anonymizer


@pytest.mark.parametrize("context", [None, object(), {"links": ()}], ids=["none", "obj", "dict"])
def test_rn205_result_with_a_context_of_another_type_becomes_failure(context: object) -> None:
    def broken(
        text: str, ctx: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        return AnonymizationResult(text=AnonymizedText("x"), context=context)  # type: ignore[arg-type]

    assert _anonymize("Meu texto.", anonymizer=_returning(broken)) == AnonymizationFailed()


def test_rn205_whole_message_smuggled_into_the_links_becomes_failure() -> None:
    """A broken adapter that keeps the original message as a 'link' must not get it into the
    memory: a new link must be a URL-shaped piece of the message with its `[LINK_n]` marker."""
    text = f"Sou {PERSON.full_name}, email {PERSON.value('email')}."

    def smuggles(
        message: str, ctx: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        number = ctx.next_link_number
        return AnonymizationResult(
            text=AnonymizedText(f"[LINK_{number}]"),
            context=AnonymizationContext(name_parts=ctx.name_parts, links=(*ctx.links, message)),
        )

    assert _anonymize(text, anonymizer=_returning(smuggles)) == AnonymizationFailed()


def test_rn206_new_link_that_is_not_in_the_message_becomes_failure() -> None:
    def invents(
        message: str, ctx: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        number = ctx.next_link_number
        return AnonymizationResult(
            text=AnonymizedText(f"veja [LINK_{number}]"),
            context=AnonymizationContext(
                name_parts=ctx.name_parts, links=(*ctx.links, PERSON.proof_urls[1])
            ),
        )

    text = f"veja {PERSON.proof_urls[0]}"
    assert _anonymize(text, anonymizer=_returning(invents)) == AnonymizationFailed()


def test_rn206_new_link_without_its_marker_becomes_failure() -> None:
    proof = PERSON.proof_urls[0]

    def no_marker(
        message: str, ctx: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        return AnonymizationResult(
            text=AnonymizedText("veja o projeto"),
            context=AnonymizationContext(name_parts=ctx.name_parts, links=(*ctx.links, proof)),
        )

    assert _anonymize(f"veja {proof}", anonymizer=_returning(no_marker)) == AnonymizationFailed()


def test_rn206_new_url_repeated_in_the_message_is_one_link_with_two_markers() -> None:
    proof = PERSON.proof_urls[0]
    result = _prepared(f"{proof} e de novo {proof}")
    assert result.message.text.text == "[LINK_2] e de novo [LINK_2]"
    assert result.memory.context.links == (PERSON.personal_url, proof)
