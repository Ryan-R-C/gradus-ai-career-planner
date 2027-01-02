"""The session memory: the anonymized resume and the anonymizer's context, only in memory
(RN-206, RN-208, RN-803, RN-804; task 04.13). Synthetic data only (RN-901)."""

import copy
import dataclasses
import pickle

import pytest
from evaluation.synthetic import generate

from gradus.domain.models import ContentLanguage
from gradus.ports.anonymizer import AnonymizationContext, AnonymizedText
from gradus.use_cases.session_memory import RESUME_SOURCE_ID, SessionMemory

PERSON = generate(11, "pt")


def _memory() -> SessionMemory:
    return SessionMemory(
        resume_text=AnonymizedText("[NOME]\nDesenvolvedor na Empresa Exemplo. [LINK_1]"),
        context=AnonymizationContext(
            name_parts=(PERSON.first_name, PERSON.last_name), links=(PERSON.personal_url,)
        ),
        resume_language=ContentLanguage.PT,
    )


def test_rn208_memory_holds_the_resume_with_its_source_id() -> None:
    memory = _memory()
    assert memory.resume_source_id == RESUME_SOURCE_ID
    assert memory.resume_text.text.startswith("[NOME]")
    assert memory.resume_language is ContentLanguage.PT
    assert memory.context.link_url(1) == PERSON.personal_url


@pytest.mark.parametrize(
    "persist",
    [pickle.dumps, copy.copy, copy.deepcopy, dataclasses.asdict, dataclasses.astuple],
    ids=["pickle", "copy", "deepcopy", "asdict", "astuple"],
)
def test_rn803_memory_cannot_be_pickled_copied_or_dumped(persist: object) -> None:
    """RN-803: like the `AnonymizationContext`, the memory is never stored."""
    with pytest.raises(TypeError):
        persist(_memory())  # type: ignore[operator]


def test_rn803_memory_is_read_only() -> None:
    memory = _memory()
    with pytest.raises(AttributeError):
        memory.resume_text = AnonymizedText("")  # type: ignore[misc]
    with pytest.raises(AttributeError):
        memory.extra = 1  # type: ignore[attr-defined]


def test_rn804_memory_repr_shows_no_text_name_or_url() -> None:
    memory = _memory()
    for shown in (repr(memory), str(memory)):
        assert PERSON.first_name not in shown
        assert PERSON.personal_url not in shown
        assert "Empresa Exemplo" not in shown
        assert "[NOME]" not in shown


@pytest.mark.parametrize("source_id", ["", "   "])
def test_blank_source_id_is_refused(source_id: str) -> None:
    with pytest.raises(ValueError, match="source_id"):
        SessionMemory(
            resume_text=AnonymizedText("x"),
            context=AnonymizationContext(),
            resume_language=ContentLanguage.EN,
            resume_source_id=source_id,
        )


def test_rn803_memory_refuses_a_context_of_another_type() -> None:
    with pytest.raises(TypeError):
        SessionMemory(
            resume_text=AnonymizedText("x"),
            context={"links": (PERSON.personal_url,)},  # type: ignore[arg-type]
            resume_language=ContentLanguage.EN,
        )
