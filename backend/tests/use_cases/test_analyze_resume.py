"""Preparing the resume before any LLM call (RN-201 to RN-206, RN-208; task 04.13).

`prepare_resume` reads the resume, refuses it outside the format, the size or the language, and
anonymizes it; the result holds only the anonymized text and, in the `SessionMemory`, the
anonymizer's context. Fake ports only: the reader, the detector and the anonymizer are written
here, and every personal datum comes from the stage 3 generator (RN-901).
"""

import builtins
import copy
import dataclasses
import inspect
import pickle
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field

import pytest
from evaluation.synthetic import SyntheticPersonalData, generate
from hypothesis import given
from hypothesis import strategies as st

from gradus.config import Parameters
from gradus.domain.models import ContentLanguage
from gradus.domain.resume import LanguageDetection, MarkerType, RejectionReason
from gradus.ports.anonymizer import (
    AnonymizationContext,
    AnonymizationFailure,
    AnonymizationResult,
    AnonymizedText,
)
from gradus.ports.resume_reader import (
    ExtractedText,
    PastedText,
    ResumeInput,
    ResumeRejected,
    UploadedFile,
)
from gradus.use_cases.analyze_resume import (
    ANONYMIZATION_FAILED,
    AnonymizationFailed,
    PreparedResume,
    Rejection,
    ResumePorts,
    prepare_resume,
)
from gradus.use_cases.session_memory import RESUME_SOURCE_ID, SessionMemory

PARAMETERS = Parameters()
LIMITS = {
    "max_resume_pages": PARAMETERS.max_resume_pages,
    "max_resume_characters": PARAMETERS.max_resume_characters,
    "min_language_confidence": PARAMETERS.min_language_confidence,
}


def _person(seed: int = 7, language: str = "pt") -> SyntheticPersonalData:
    return generate(seed, "pt" if language == "pt" else "en")


def _resume_text(person: SyntheticPersonalData) -> str:
    """A short synthetic resume with every kind of planted datum (RN-901)."""
    return (
        f"{person.full_name}\n"
        f"{person.value('email')} | {person.value('phone')} | {person.value('personal_url')}\n"
        f"CPF {person.value('cpf')}\n"
        "Desenvolvedora backend na Empresa Exemplo, de 2021 a 2024, com Python e PostgreSQL.\n"
        f"Projeto: {person.value('proof_url_1')}\n"
    )


def _planted(person: SyntheticPersonalData) -> dict[str, str]:
    return {
        "full_name": person.full_name,
        "first_name": person.first_name,
        "email": person.value("email"),
        "phone": person.value("phone"),
        "cpf": person.value("cpf"),
        "personal_url": person.value("personal_url"),
        "proof_url_1": person.value("proof_url_1"),
    }


def _urls(person: SyntheticPersonalData) -> tuple[str, ...]:
    return (person.value("personal_url"), person.value("proof_url_1"))


# ---------------------------------------------------------------- fake ports


@dataclass
class FakeReader:
    """Returns `extracted`, or raises `ResumeRejected(rejects_with)`."""

    extracted: ExtractedText | None = None
    rejects_with: RejectionReason | None = None
    received: list[ResumeInput] = field(default_factory=list)

    def read(self, resume_input: ResumeInput) -> ExtractedText:
        self.received.append(resume_input)
        if self.rejects_with is not None:
            raise ResumeRejected(self.rejects_with)
        assert self.extracted is not None
        return self.extracted


@dataclass
class FakeDetector:
    detection: LanguageDetection = field(
        default_factory=lambda: LanguageDetection(language="pt", confidence=0.99)
    )
    received: list[str] = field(default_factory=list)

    def detect(self, text: str) -> LanguageDetection:
        self.received.append(text)
        return self.detection


@dataclass
class FakeAnonymizer:
    """Replaces each planted datum with its marker by plain replacement, numbering the URLs in
    order (RN-204, RN-206). `raises` makes it fail with that exception instead."""

    person: SyntheticPersonalData
    raises: BaseException | None = None
    calls: list[tuple[str, AnonymizationContext, ContentLanguage]] = field(default_factory=list)
    returned: list[AnonymizationResult] = field(default_factory=list)

    def anonymize(
        self, text: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        self.calls.append((text, context, language))
        if self.raises is not None:
            raise self.raises
        links = list(context.links)
        counts: dict[MarkerType, int] = {}
        for url in _urls(self.person):
            if url in text:
                links.append(url)
                text = text.replace(url, MarkerType.LINK.marker(len(links)))
                counts[MarkerType.LINK] = counts.get(MarkerType.LINK, 0) + 1
        for value, marker_type in (
            (self.person.value("email"), MarkerType.EMAIL),
            (self.person.value("phone"), MarkerType.PHONE),
            (self.person.value("cpf"), MarkerType.DOCUMENT),
            (self.person.full_name, MarkerType.NAME),
            (self.person.first_name, MarkerType.NAME),
        ):
            if value in text:
                counts[marker_type] = counts.get(marker_type, 0) + text.count(value)
                text = text.replace(value, marker_type.marker())
        result = AnonymizationResult(
            text=AnonymizedText(text),
            context=AnonymizationContext(
                name_parts=(self.person.first_name, self.person.last_name), links=tuple(links)
            ),
            marker_counts=counts,
        )
        self.returned.append(result)
        return result


def _ports(
    person: SyntheticPersonalData,
    *,
    extracted: ExtractedText | None = None,
    rejects_with: RejectionReason | None = None,
    detection: LanguageDetection | None = None,
    raises: BaseException | None = None,
) -> tuple[ResumePorts, FakeReader, FakeDetector, FakeAnonymizer]:
    reader = FakeReader(
        extracted=extracted or ExtractedText(text=_resume_text(person), pages=1),
        rejects_with=rejects_with,
    )
    detector = FakeDetector(detection) if detection else FakeDetector()
    anonymizer = FakeAnonymizer(person, raises=raises)
    ports = ResumePorts(reader=reader, language_detector=detector, anonymizer=anonymizer)
    return ports, reader, detector, anonymizer


def _prepare(
    ports: ResumePorts, resume_input: ResumeInput | None = None
) -> PreparedResume | Rejection | AnonymizationFailed:
    return prepare_resume(resume_input or UploadedFile(b"%PDF-1.7 synthetic"), ports, **LIMITS)


def _strings(value: object, *, skip: Callable[[object], bool] = lambda _: False) -> Iterator[str]:
    """Every `str` reachable from `value` through dataclass fields, slots, properties of the
    use case's own types, mappings and sequences; `skip` prunes a branch."""
    seen: set[int] = set()
    stack: list[object] = [value]
    while stack:
        current = stack.pop()
        if id(current) in seen or skip(current):
            continue
        seen.add(id(current))
        if isinstance(current, str):
            yield current
        elif isinstance(current, bytes):
            yield current.decode("utf-8", "replace")
        elif isinstance(current, Mapping):
            stack.extend(current.keys())
            stack.extend(current.values())
        elif isinstance(current, tuple | list | set | frozenset):
            stack.extend(current)
        elif dataclasses.is_dataclass(current) and not isinstance(current, type):
            stack.extend(getattr(current, f.name) for f in dataclasses.fields(current))
        elif hasattr(type(current), "__slots__"):
            for klass in type(current).__mro__:
                for slot in getattr(klass, "__slots__", ()):
                    if hasattr(current, slot):
                        stack.append(getattr(current, slot))


def _objects(value: object) -> Iterator[object]:
    """Every object reachable from `value` the same way as `_strings`."""
    seen: set[int] = set()
    stack: list[object] = [value]
    while stack:
        current = stack.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        yield current
        if isinstance(current, str | bytes):
            continue
        if isinstance(current, Mapping):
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


# ---------------------------------------------------------------- the happy path


def test_rn204_prepared_resume_holds_the_session_memory() -> None:
    person = _person()
    ports, *_ = _ports(person)
    result = _prepare(ports)
    assert isinstance(result, PreparedResume)
    memory = result.memory
    assert isinstance(memory, SessionMemory)
    assert memory.resume_source_id == RESUME_SOURCE_ID
    assert memory.resume_language is ContentLanguage.PT
    assert memory.context.links == _urls(person)
    assert result.count(MarkerType.LINK) == 2
    assert result.count(MarkerType.BIRTH) == 0


def test_rn206_anonymizer_starts_from_an_empty_context() -> None:
    """A resume opens the session: nothing learned yet, the link numbering starts at 1."""
    person = _person()
    ports, _, _, anonymizer = _ports(person)
    _prepare(ports)
    [(_, context, _)] = anonymizer.calls
    assert context.name_parts == ()
    assert context.links == ()


# ---------------------------------------------------------------- RN-201 to RN-203: rejections


def _rejection_cases(person: SyntheticPersonalData) -> dict[str, tuple[dict[str, object], str]]:
    text = _resume_text(person)
    return {
        "format_not_accepted": ({"rejects_with": RejectionReason.FORMAT_NOT_ACCEPTED}, ""),
        "pdf_without_text_by_the_reader": ({"rejects_with": RejectionReason.PDF_WITHOUT_TEXT}, ""),
        "pdf_without_visible_character": (
            {"extracted": ExtractedText(text=" \n\t\u200b ", pages=1)},
            RejectionReason.PDF_WITHOUT_TEXT,
        ),
        "too_many_pages": (
            {"extracted": ExtractedText(text=text, pages=PARAMETERS.max_resume_pages + 1)},
            RejectionReason.TOO_MANY_PAGES,
        ),
        "too_many_characters": (
            {
                "extracted": ExtractedText(
                    text="a" * (PARAMETERS.max_resume_characters + 1), pages=None
                )
            },
            RejectionReason.TOO_MANY_CHARACTERS,
        ),
        "language_not_accepted": (
            {"detection": LanguageDetection(language="es", confidence=0.99)},
            RejectionReason.LANGUAGE_NOT_ACCEPTED,
        ),
        "language_uncertain": (
            {"detection": LanguageDetection(language="pt", confidence=0.5)},
            RejectionReason.LANGUAGE_UNCERTAIN,
        ),
    }


REJECTION_IDS = tuple(_rejection_cases(_person()))


@pytest.mark.parametrize("case", REJECTION_IDS)
def test_rn201_rejection_stops_before_anonymizing(case: str) -> None:
    """RN-201 to RN-203: a refused resume never reaches the anonymizer, and the result carries
    only the reason."""
    person = _person()
    options, expected = _rejection_cases(person)[case]
    ports, _, _, anonymizer = _ports(person, **options)  # type: ignore[arg-type]
    result = _prepare(ports)
    assert isinstance(result, Rejection)
    reason = options.get("rejects_with", expected)
    assert result == Rejection(reason=RejectionReason(str(reason)))
    assert anonymizer.calls == []
    assert [f.name for f in dataclasses.fields(result)] == ["reason"]


def test_rn202_rejection_by_size_does_not_detect_the_language() -> None:
    """The order is read → extractable text → size → language → anonymize."""
    person = _person()
    ports, _, detector, _ = _ports(
        person,
        extracted=ExtractedText(text=_resume_text(person), pages=PARAMETERS.max_resume_pages + 1),
    )
    assert _prepare(ports) == Rejection(reason=RejectionReason.TOO_MANY_PAGES)
    assert detector.received == []


def test_rn202_exactly_the_limits_goes_on() -> None:
    person = _person()
    text = _resume_text(person)
    text += "x" * (PARAMETERS.max_resume_characters - len(text))
    ports, *_ = _ports(
        person, extracted=ExtractedText(text=text, pages=PARAMETERS.max_resume_pages)
    )
    assert isinstance(_prepare(ports), PreparedResume)


def test_rn202_truncated_pdf_over_the_page_limit_is_too_many_pages() -> None:
    """RN-202: a PDF whose extraction the reader cut short (more pages than its ceiling) may have
    no visible character in the part read; the size decides, not the visible-text re-check."""
    person = _person()
    ports, *_ = _ports(
        person, extracted=ExtractedText(text=" \n ", pages=PARAMETERS.max_resume_pages + 1)
    )
    assert _prepare(ports) == Rejection(reason=RejectionReason.TOO_MANY_PAGES)


def test_rn202_truncated_pdf_over_the_character_limit_is_too_many_characters() -> None:
    """RN-202: a PDF cut short past the character ceiling, all invisible, is too long first."""
    person = _person()
    invisible = " " * (PARAMETERS.max_resume_characters + 1)
    ports, *_ = _ports(person, extracted=ExtractedText(text=invisible, pages=1))
    assert _prepare(ports) == Rejection(reason=RejectionReason.TOO_MANY_CHARACTERS)


def test_rn201_visible_text_check_applies_to_pdf_text() -> None:
    """RN-201: the PDF reader already refuses a PDF without visible text; the use case checks the
    extracted PDF text again (a PDF is the only format with pages: Q-04-4 (a))."""
    person = _person()
    ports, _, detector, anonymizer = _ports(person, extracted=ExtractedText(text="   ", pages=2))
    assert _prepare(ports) == Rejection(reason=RejectionReason.PDF_WITHOUT_TEXT)
    assert detector.received == []
    assert anonymizer.calls == []


@pytest.mark.skip(reason="rule question #117: RN-201 has no reason for an empty DOCX or text")
@pytest.mark.parametrize(
    "resume_input", [UploadedFile(b"PK\x03\x04 synthetic docx"), PastedText(" \n ")]
)
def test_rn201_empty_docx_or_pasted_text_rejects(resume_input: ResumeInput) -> None:
    """Waits for #117: which reason an empty DOCX or blank pasted text gets is not in RN-201.
    Whatever the answer, it is refused before the anonymizer; the reason is filled in then."""
    person = _person()
    ports, _, _, anonymizer = _ports(person, extracted=ExtractedText(text=" \n ", pages=None))
    result = _prepare(ports, resume_input)
    assert isinstance(result, Rejection)
    assert anonymizer.calls == []


@pytest.mark.parametrize(("language", "expected"), [("pt", "PT"), ("en", "EN")])
def test_rn203_language_detected_in_the_extracted_text(language: str, expected: str) -> None:
    """RN-203: the detector receives the text the reader extracted (not the upload), and the
    accepted language picks the anonymizer's engine and goes to the session memory."""
    person = _person(language=language)
    extracted = ExtractedText(text=_resume_text(person), pages=None)
    ports, reader, detector, anonymizer = _ports(
        person,
        extracted=extracted,
        detection=LanguageDetection(language=language, confidence=0.95),
    )
    upload = UploadedFile(b"PK\x03\x04 synthetic docx bytes")
    result = _prepare(ports, upload)
    assert reader.received == [upload]
    assert detector.received == [extracted.text]
    [(anonymized_input, _, engine_language)] = anonymizer.calls
    assert anonymized_input == extracted.text
    assert engine_language is ContentLanguage[expected]
    assert isinstance(result, PreparedResume)
    assert result.memory.resume_language is ContentLanguage[expected]


# ---------------------------------------------------------------- RN-205: anonymizer failure


def test_rn205_anonymizer_failure_becomes_error_without_text() -> None:
    person = _person()
    ports, *_ = _ports(person, raises=AnonymizationFailure())
    result = _prepare(ports)
    assert result == AnonymizationFailed()
    assert isinstance(result, AnonymizationFailed)
    assert result.code == ANONYMIZATION_FAILED
    assert [f.name for f in dataclasses.fields(result)] == ["code"]
    assert list(_strings(result)) == [ANONYMIZATION_FAILED]


_EXCEPTION_TYPES = sorted(
    {
        klass
        for klass in vars(builtins).values()
        if isinstance(klass, type) and issubclass(klass, Exception)
    }
    # These need extra constructor arguments; their bases (ValueError) are in the set.
    - {UnicodeDecodeError, UnicodeEncodeError, UnicodeTranslateError}
    | {AnonymizationFailure, ResumeRejected},
    key=lambda klass: klass.__name__,
)
"""Every built-in error type and the ports' own, which a library inside the anonymizer could
raise."""


def _build(klass: type[Exception], message: str) -> Exception:
    if klass is AnonymizationFailure:
        return AnonymizationFailure()
    if klass is ResumeRejected:
        return ResumeRejected(RejectionReason.FORMAT_NOT_ACCEPTED)
    if issubclass(klass, ExceptionGroup):
        return ExceptionGroup(message, [ValueError(message)])
    return klass(message)


@given(
    klass=st.sampled_from(_EXCEPTION_TYPES),
    seed=st.integers(min_value=0, max_value=10_000),
    quote_the_text=st.booleans(),
    chained=st.sampled_from(["none", "cause", "context"]),
)
def test_rn205_any_anonymizer_exception_becomes_failure(
    klass: type[Exception], seed: int, quote_the_text: bool, chained: str
) -> None:
    """RN-205: whatever the anonymizer raises (a library error that quotes the resume included,
    in its message or in a chained `__cause__`/`__context__`), the result is only the error
    code: no exception escapes with the text, no text is returned."""
    person = _person(seed)
    text = _resume_text(person)
    error = _build(klass, text if quote_the_text else "unexpected")
    if chained == "cause":
        error.__cause__ = ValueError(text)
    elif chained == "context":
        error.__context__ = RuntimeError(text)
    ports, *_ = _ports(person, extracted=ExtractedText(text=text, pages=1), raises=error)
    result = _prepare(ports)
    assert result == AnonymizationFailed()
    assert list(_strings(result)) == [ANONYMIZATION_FAILED]


def test_rn205_anonymizer_returning_something_else_becomes_failure() -> None:
    """No path returns text that did not come out of the anonymizer as an `AnonymizationResult`
    (a broken adapter returning the original text, for example)."""
    person = _person()
    ports, _, _, anonymizer = _ports(person)

    def returns_the_text(
        text: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> object:
        return text

    anonymizer.anonymize = returns_the_text  # type: ignore[method-assign,assignment]
    assert _prepare(ports) == AnonymizationFailed()


def test_rn205_interrupt_is_not_swallowed() -> None:
    """Only errors become the RN-205 failure; an interrupt (not an `Exception`) still stops the
    process."""
    person = _person()
    ports, *_ = _ports(person, raises=KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        _prepare(ports)


# ---------------------------------------------------------------- RN-208, RN-204, RN-206


def test_rn208_result_does_not_keep_the_original_text() -> None:
    """RN-208: neither the upload, the extracted text nor any planted datum is reachable from the
    result; only the anonymized text and the context are kept."""
    person = _person()
    text = _resume_text(person)
    extracted = ExtractedText(text=text, pages=1)
    upload = UploadedFile(text.encode())
    ports, *_ = _ports(person, extracted=extracted)
    result = _prepare(ports, upload)
    assert isinstance(result, PreparedResume)
    reachable = list(_objects(result))
    assert not any(obj is extracted or obj is upload or obj is ports for obj in reachable)
    assert not any(isinstance(obj, ExtractedText | UploadedFile | PastedText) for obj in reachable)
    strings = list(_strings(result, skip=lambda obj: isinstance(obj, AnonymizationContext)))
    assert text not in strings
    for name, value in _planted(person).items():
        assert not any(value in string for string in strings), name


def test_rn204_prepared_resume_only_has_anonymized_text() -> None:
    """RN-204: the only resume text in the result is the `AnonymizedText` the anonymizer
    returned, and no planted datum survives in it."""
    person = _person()
    ports, _, _, anonymizer = _ports(person)
    result = _prepare(ports)
    assert isinstance(result, PreparedResume)
    [returned] = anonymizer.returned
    assert result.memory.resume_text is returned.text
    assert isinstance(result.memory.resume_text, AnonymizedText)
    for name, value in _planted(person).items():
        assert value not in result.memory.resume_text.text, name
    assert "[NOME]" in result.memory.resume_text.text
    assert "[LINK_1]" in result.memory.resume_text.text


def test_rn204_session_memory_refuses_text_that_is_not_anonymized() -> None:
    """RN-204: the memory only takes an `AnonymizedText` as the resume text."""
    person = _person()
    with pytest.raises(TypeError):
        SessionMemory(
            resume_text=_resume_text(person),  # type: ignore[arg-type]
            context=AnonymizationContext(),
            resume_language=ContentLanguage.PT,
        )


def test_rn206_prepared_resume_has_no_url_outside_the_session_memory() -> None:
    """RN-206 (from 04.10): the `n → url` map lives only in the `SessionMemory`'s context; no
    other field of the result has a URL of the resume."""
    person = _person()
    ports, *_ = _ports(person)
    result = _prepare(ports)
    assert isinstance(result, PreparedResume)
    assert result.memory.context.link_url(1) == person.value("personal_url")
    assert result.memory.context.link_url(2) == person.value("proof_url_1")
    outside = list(_strings(result, skip=lambda obj: isinstance(obj, AnonymizationContext)))
    for url in _urls(person):
        assert not any(url in string for string in outside), url


@pytest.mark.parametrize(
    "persist",
    [pickle.dumps, copy.copy, copy.deepcopy, dataclasses.asdict, dataclasses.astuple],
    ids=["pickle", "copy", "deepcopy", "asdict", "astuple"],
)
def test_rn803_prepared_resume_cannot_be_pickled_copied_or_dumped(
    persist: Callable[[object], object],
) -> None:
    """RN-803: the prepared resume holds the session memory, which is never stored."""
    person = _person()
    ports, *_ = _ports(person)
    result = _prepare(ports)
    assert isinstance(result, PreparedResume)
    with pytest.raises(TypeError):
        persist(result)


def test_rn804_results_repr_show_no_text() -> None:
    person = _person()
    ports, *_ = _ports(person)
    result = _prepare(ports)
    assert isinstance(result, PreparedResume)
    for shown in (repr(result), str(result), repr(result.memory), str(result.memory)):
        for name, value in _planted(person).items():
            assert value not in shown, name
        assert "[NOME]" not in shown


def test_prepare_resume_signature() -> None:
    """The plan's signature: `prepare_resume(input, ports)`, with the section 13 limits as
    keyword arguments (the composition passes them from `Parameters`)."""
    parameters = inspect.signature(prepare_resume).parameters
    assert list(parameters)[:2] == ["resume_input", "ports"]
    for name in LIMITS:
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert hasattr(PARAMETERS, name)
