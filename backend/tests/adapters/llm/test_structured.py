"""`call_with_schema`: schema validation, one retry and the failure path (task 05.4; RN-306,
RN-501, RN-509, RN-204, RN-804, RN-908).

Every call goes through `RecordingClient` over `FakeClient`, so the tests count and read exactly
what left the process. The prompts are the neutral fixtures of `fixtures/prompts/`; every text is
synthetic (RN-901).
"""

import dataclasses
import itertools
from pathlib import Path

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from gradus.adapters.llm.client import ClientError, ClientRequest, ClientResponse, Role
from gradus.adapters.llm.fake import FakeClient, UnscriptedPrompt
from gradus.adapters.llm.prompts import Prompt, PromptError, load_prompt
from gradus.adapters.llm.recorder import RecordingClient
from gradus.adapters.llm.schemas import SchemaModel
from gradus.adapters.llm.structured import (
    DEFAULT_TEMPERATURE,
    RETRY_INSTRUCTION,
    call_with_schema,
)
from gradus.ports.anonymizer import AnonymizedText
from gradus.ports.llm import LLMFailure, LLMResult

FIXTURES = Path(__file__).parent / "fixtures" / "prompts"
MODEL = "model-under-test"
PERSON = "Synthetic [NAME_1] automated the release checks of the [LINK_1] service"
LANGUAGE = "English"
VALID = '{"summary": "Synthetic summary", "count": 2}'
WITH_EXTRA_FIELD = '{"summary": "Synthetic summary", "count": 2, "age": 30}'
WRONG_TYPE = '{"summary": "Synthetic summary", "count": "two"}'
NOT_JSON = "Sure! Here is the answer you asked for."


class _Note(SchemaModel):
    """A neutral test schema."""

    summary: str
    count: int


class _Clock:
    """A monotonic stand-in for the recorder; nothing sleeps."""

    def __init__(self) -> None:
        self._ticks = itertools.count()

    def __call__(self) -> float:
        return float(next(self._ticks))


def _prompt() -> Prompt:
    return load_prompt("sample_note", version=1, directory=FIXTURES)


def _variables() -> dict[str, object]:
    return {"note": AnonymizedText(PERSON), "language": LANGUAGE}


def _recorder(*answers: str | ClientError) -> RecordingClient:
    return RecordingClient(FakeClient({"sample_note": list(answers)}), monotonic=_Clock())


def _call(client: RecordingClient, prompt: Prompt | None = None) -> LLMResult[_Note]:
    return call_with_schema(client, prompt or _prompt(), _variables(), _Note, model=MODEL)


# ---------------------------------------------------------------- one retry (RN-306, RN-509)


def test_rn306_output_valid_on_first_try_does_not_repeat() -> None:
    client = _recorder(VALID)

    result = _call(client)

    assert result.ok
    assert result.value == _Note(summary="Synthetic summary", count=2)
    assert len(client.records) == 1


@pytest.mark.parametrize("invalid", [NOT_JSON, WITH_EXTRA_FIELD, WRONG_TYPE, "", "[]"])
def test_rn306_invalid_schema_gets_one_retry(invalid: str) -> None:
    client = _recorder(invalid, VALID)

    result = _call(client)

    assert len(client.records) == 2
    assert result.ok
    assert result.value == _Note(summary="Synthetic summary", count=2)


@pytest.mark.parametrize("second", [NOT_JSON, WITH_EXTRA_FIELD, WRONG_TYPE])
def test_rn306_second_failure_returns_failure_without_value(second: str) -> None:
    """Nothing to assign: no value, not even a partial one, and no third call."""
    client = _recorder(NOT_JSON, second, VALID)

    result = _call(client)

    assert len(client.records) == 2
    assert not result.ok
    assert result.value is None
    assert result.failure is LLMFailure.SCHEMA_INVALID


def test_rn306_provider_error_follows_the_same_rule() -> None:
    client = _recorder(ClientError(), ClientError(), VALID)

    result = _call(client)

    assert len(client.records) == 2
    assert [record.failed for record in client.records] == [True, True]
    assert result.value is None
    assert result.failure is LLMFailure.PROVIDER_ERROR


def test_rn306_provider_error_then_valid_output_is_a_success() -> None:
    client = _recorder(ClientError(), VALID)

    result = _call(client)

    assert len(client.records) == 2
    assert result.ok


@pytest.mark.parametrize(
    ("answers", "failure"),
    [
        ((ClientError(), NOT_JSON), LLMFailure.SCHEMA_INVALID),
        ((NOT_JSON, ClientError()), LLMFailure.PROVIDER_ERROR),
    ],
)
def test_rn306_mixed_failures_report_the_last_attempt(
    answers: tuple[str | ClientError, ...], failure: LLMFailure
) -> None:
    client = _recorder(*answers)

    result = _call(client)

    assert len(client.records) == 2
    assert result.failure is failure


def test_rn306_errors_that_are_not_provider_errors_are_not_retried() -> None:
    """A defect (here, the fake with no script left) is raised, not turned into a failure."""
    client = RecordingClient(FakeClient({"other_prompt": VALID}), monotonic=_Clock())

    with pytest.raises(UnscriptedPrompt):
        _call(client)

    assert len(client.records) == 1


# ---------------------------------------------------------------- RN-204: what the retry sends


def test_rn204_retry_does_not_add_person_text() -> None:
    """The second request is the first one plus the fixed instruction, and nothing else: the
    invalid answer and the validation error (which may echo text) are not sent back."""
    client = _recorder(f"not json, echoing {PERSON}", VALID)

    _call(client)

    first, second = (record.texts for record in client.records)
    assert second[: len(first)] == first
    assert second[len(first) :] == (RETRY_INSTRUCTION,)
    assert sum(text.count(PERSON) for text in first) == 1
    assert sum(text.count(PERSON) for text in second) == 1
    assert "echoing" not in "".join(second)


def test_rn204_retry_instruction_is_a_fixed_english_text_without_person_data() -> None:
    assert isinstance(RETRY_INSTRUCTION, str)
    assert RETRY_INSTRUCTION.strip() == RETRY_INSTRUCTION
    assert RETRY_INSTRUCTION.isascii()
    assert "[" not in RETRY_INSTRUCTION  # no marker: no person data, anonymized or not
    assert "{{" not in RETRY_INSTRUCTION


def test_rn204_the_request_carries_the_rendered_prompt_as_one_user_message() -> None:
    sent: list[ClientRequest] = []

    class _Capturing:
        def complete(self, request: ClientRequest) -> ClientResponse:
            sent.append(request)
            return FakeClient({"sample_note": VALID}).complete(request)

    call_with_schema(_Capturing(), _prompt(), _variables(), _Note, model=MODEL)

    (request,) = sent
    assert [message.role for message in request.messages] == [Role.USER]
    assert PERSON in request.messages[0].text
    assert LANGUAGE in request.messages[0].text


def test_rn204_raw_person_text_is_refused_before_anything_is_sent() -> None:
    """RN-205: `render` refuses a plain `str` in a person variable, so no call is made."""
    client = _recorder(VALID)

    with pytest.raises(TypeError, match="AnonymizedText"):
        call_with_schema(
            client, _prompt(), {"note": PERSON, "language": LANGUAGE}, _Note, model=MODEL
        )

    assert client.records == ()


def test_rn306_schema_must_forbid_extra_fields() -> None:
    """Only a `SchemaModel` (extra="forbid") is accepted, checked before anything is sent."""
    from pydantic import BaseModel

    class _Loose(BaseModel):
        summary: str

    client = _recorder(VALID)

    with pytest.raises(TypeError, match="SchemaModel"):
        call_with_schema(client, _prompt(), _variables(), _Loose, model=MODEL)  # type: ignore[type-var]

    assert client.records == ()


@pytest.mark.parametrize("model", ["", "  ", None])
def test_rn908_model_is_required(model: object) -> None:
    client = _recorder(VALID)

    with pytest.raises(ValueError, match="model"):
        call_with_schema(client, _prompt(), _variables(), _Note, model=model)  # type: ignore[arg-type]

    assert client.records == ()


# ---------------------------------------------------------------- RN-908 and RN-501: fingerprint


def test_rn908_result_and_records_carry_the_prompt_fingerprint() -> None:
    """An in-place edit of a registered prompt changes the fingerprint, not `name@vN`."""
    prompt = _prompt()
    client = _recorder(NOT_JSON, VALID)

    result = _call(client, prompt)

    assert result.prompt_version == "sample_note@v1"
    assert result.prompt_fingerprint == prompt.fingerprint
    assert result.model == MODEL
    assert [record.prompt_fingerprint for record in client.records] == [prompt.fingerprint] * 2
    assert [record.prompt_version for record in client.records] == ["sample_note@v1"] * 2
    assert [record.prompt_name for record in client.records] == ["sample_note"] * 2


def test_rn908_failure_carries_the_fingerprint_and_the_model() -> None:
    prompt = _prompt()

    result = _call(_recorder(ClientError(), ClientError()), prompt)

    assert (result.prompt_fingerprint, result.model) == (prompt.fingerprint, MODEL)


def test_rn501_temperature_comes_from_the_prompt_or_defaults_to_zero() -> None:
    """Stage 5 decision 4: temperature 0 in every call of this stage unless the prompt says."""
    client = _recorder(VALID, VALID)
    _call(client)
    assert _prompt().temperature is None
    assert DEFAULT_TEMPERATURE == 0.0
    assert client.records[0].temperature == 0.0

    warm_client = RecordingClient(FakeClient({"warm_note": VALID}), monotonic=_Clock())
    warm = load_prompt("warm_note", directory=FIXTURES)
    assert warm.temperature == 0.5
    _call(warm_client, warm)
    assert warm_client.records[0].temperature == 0.5


# ---------------------------------------------------------------- RN-804


def test_rn804_result_repr_shows_no_text() -> None:
    result = _call(_recorder(VALID))

    shown = repr(result)

    assert "Synthetic summary" not in shown
    assert "NAME_1" not in shown


def test_rn804_schema_model_repr_and_errors_show_no_value() -> None:
    note = _Note(summary=PERSON, count=2)
    for shown in (repr(note), str(note)):
        assert "NAME_1" not in shown
        assert "_Note" in shown

    with pytest.raises(ValidationError) as caught:
        _Note.model_validate_json(f'{{"summary": "{PERSON}", "count": "x"}}')
    assert "NAME_1" not in str(caught.value)


def test_schema_model_forbids_extra_fields_and_is_frozen_and_strict() -> None:
    assert SchemaModel.model_config.get("extra") == "forbid"
    assert SchemaModel.model_config.get("frozen") is True
    assert SchemaModel.model_config.get("strict") is True
    with pytest.raises(ValidationError):
        _Note.model_validate_json(WITH_EXTRA_FIELD)
    note = _Note(summary="Synthetic summary", count=2)
    with pytest.raises(ValidationError):
        note.count = 3


# ------------------------------------------------------------ RN-204: forged prompts (05.4 review)


def _forged(**changes: object) -> Prompt:
    """A prompt built by hand that declares no person variable, so raw text would pass."""
    real = _prompt()
    values: dict[str, object] = {
        "name": real.name,
        "version": real.version,
        "sha256": real.sha256,
        "text": "Forged instructions. {{note}} Answer in {{language}}.",
        "person_variables": frozenset(),
        "variables": frozenset({"note", "language"}),
        "temperature": None,
        **changes,
    }
    return Prompt(**values)  # type: ignore[arg-type]


RAW_VARIABLES = {"note": PERSON, "language": LANGUAGE}


def test_rn204_a_prompt_built_by_hand_is_refused_before_anything_is_sent() -> None:
    client = _recorder(VALID)

    with pytest.raises(PromptError, match="load_prompt"):
        call_with_schema(client, _forged(), RAW_VARIABLES, _Note, model=MODEL)

    assert client.records == ()


def test_rn204_a_hand_built_copy_of_a_loaded_prompt_is_refused() -> None:
    real = _prompt()
    copy = _forged(text=real.text, person_variables=real.person_variables, variables=real.variables)
    client = _recorder(VALID)

    with pytest.raises(PromptError, match="load_prompt"):
        call_with_schema(client, copy, _variables(), _Note, model=MODEL)

    assert client.records == ()


def test_rn204_a_replaced_prompt_is_refused_before_anything_is_sent() -> None:
    forged = dataclasses.replace(_prompt(), person_variables=frozenset())
    client = _recorder(VALID)

    with pytest.raises(PromptError, match="load_prompt"):
        call_with_schema(client, forged, RAW_VARIABLES, _Note, model=MODEL)

    assert client.records == ()


def test_rn204_a_loaded_prompt_changed_in_place_is_refused() -> None:
    prompt = _prompt()
    object.__setattr__(prompt, "person_variables", frozenset())
    client = _recorder(VALID)

    with pytest.raises(PromptError, match="load_prompt"):
        call_with_schema(client, prompt, RAW_VARIABLES, _Note, model=MODEL)

    assert client.records == ()


def test_rn204_the_same_prompt_can_be_loaded_and_used_many_times() -> None:
    client = _recorder(VALID, VALID)
    first, second = _prompt(), _prompt()

    assert _call(client, first).ok
    assert _call(client, second).ok


# ------------------------------------------------------------ RN-306: closed schemas (05.4 review)


@pytest.mark.parametrize(
    "config",
    [
        ConfigDict(extra="allow"),
        ConfigDict(extra="ignore"),
        ConfigDict(strict=False),
        ConfigDict(frozen=False),
        ConfigDict(hide_input_in_errors=False),
    ],
)
def test_rn306_a_schema_cannot_loosen_the_base_config(config: ConfigDict) -> None:
    with pytest.raises(TypeError, match="model_config"):

        class _Loosened(SchemaModel):
            model_config = config
            summary: str


def test_rn804_a_schema_cannot_override_repr_or_str() -> None:
    with pytest.raises(TypeError, match="__repr__"):

        class _Chatty(SchemaModel):
            summary: str

            def __repr__(self) -> str:
                return self.summary

    with pytest.raises(TypeError, match="__str__"):

        class _Talkative(SchemaModel):
            summary: str

            def __str__(self) -> str:
                return self.summary


class _LooseItem(BaseModel):
    summary: str


@pytest.mark.parametrize(
    "annotation",
    [
        _LooseItem,
        list[_LooseItem],
        tuple[_LooseItem, ...],
        _LooseItem | None,
        int | _LooseItem,
        dict[str, _LooseItem],
        tuple[int, list[_LooseItem | None]],
    ],
)
def test_rn306_every_nested_model_must_be_a_schema_model(annotation: object) -> None:
    with pytest.raises(TypeError, match="SchemaModel"):
        type(
            "_Nested",
            (SchemaModel,),
            {"__annotations__": {"item": annotation}, "__module__": __name__},
        )


class _Item(SchemaModel):
    summary: str


class _Outer(SchemaModel):
    items: tuple[_Item, ...]
    best: _Item | None
    by_key: dict[str, list[_Item]]


def test_rn306_nested_schema_models_are_accepted_and_validated() -> None:
    client = RecordingClient(
        FakeClient({"sample_note": '{"items": [{"summary": "a"}], "best": null, "by_key": {}}'}),
        monotonic=_Clock(),
    )

    result = call_with_schema(client, _prompt(), _variables(), _Outer, model=MODEL)

    assert result.ok
    assert result.value is not None
    assert result.value.items == (_Item(summary="a"),)


def test_rn306_a_config_loosened_after_the_class_is_refused_at_call_time() -> None:
    class _Later(SchemaModel):
        summary: str

    _Later.model_config["extra"] = "allow"
    client = _recorder(VALID)

    with pytest.raises(TypeError, match="model_config"):
        call_with_schema(client, _prompt(), _variables(), _Later, model=MODEL)  # type: ignore[type-var]

    assert client.records == ()
