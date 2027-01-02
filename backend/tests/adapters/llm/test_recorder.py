"""`RecordingClient`: everything that leaves the process, per call (task 05.2; RN-804, RN-904,
RN-908).

Latency comes from an injected monotonic clock; nothing sleeps. All texts are synthetic (RN-901).
"""

import copy
import pickle
from collections.abc import Iterator

import pytest

from gradus.adapters.llm.client import (
    _REQUEST_KEY,
    ClientError,
    ClientRequest,
    ClientResponse,
    LLMClient,
    Message,
    Role,
    TokenUsage,
)
from gradus.adapters.llm.fake import FakeClient
from gradus.adapters.llm.recorder import CallRecord, RecordingClient

INSTRUCTIONS = "Synthetic instructions: answer only in the requested format"
MATRIX = "Synthetic matrix: TEC_DEV competency C01, indicator C01.3"
PERSON = "Synthetic [NAME_1] reduced the deploy time of the [LINK_1] project"
RETRY = "Synthetic retry: answer only in the requested format"


class _Ticks:
    """A fake monotonic clock that returns the given readings in order."""

    def __init__(self, *readings: float) -> None:
        self._readings: Iterator[float] = iter(readings)

    def __call__(self) -> float:
        return next(self._readings)


def _request(*texts: str, prompt: str = "matrix_assessment", model: str = "m-1") -> ClientRequest:
    roles = [Role.SYSTEM, *[Role.USER] * (len(texts) - 1)]
    return ClientRequest(
        key=_REQUEST_KEY,
        prompt_name=prompt,
        prompt_version=f"{prompt}@v1",
        prompt_fingerprint=f"{prompt}@v1#0123456789ab",
        model=model,
        messages=tuple(
            Message(role, text, key=_REQUEST_KEY) for role, text in zip(roles, texts, strict=True)
        ),
        temperature=0.0,
    )


class _FixedUsage:
    def __init__(self, usage: TokenUsage) -> None:
        self.usage = usage

    def complete(self, request: ClientRequest) -> ClientResponse:
        return ClientResponse(text='{"ok": true}', usage=self.usage)


class _Failing:
    def complete(self, request: ClientRequest) -> ClientResponse:
        raise ClientError


def test_rn904_recorder_is_an_llm_client_and_returns_the_inner_response() -> None:
    inner = FakeClient({"matrix_assessment": '{"assessments": []}'})
    recorder: LLMClient = RecordingClient(inner, monotonic=_Ticks(0.0, 1.0))

    response = recorder.complete(_request(INSTRUCTIONS, PERSON))

    assert response.text == '{"assessments": []}'


def test_rn904_recorder_records_all_text_sent() -> None:
    """Instructions, matrix, anonymized text and the retry: every text of every call."""
    inner = FakeClient({"matrix_assessment": ["not json", '{"assessments": []}']})
    recorder = RecordingClient(inner, monotonic=_Ticks(0.0, 0.5, 1.0, 1.5))

    recorder.complete(_request(INSTRUCTIONS, MATRIX, PERSON))
    recorder.complete(_request(INSTRUCTIONS, MATRIX, PERSON, RETRY))

    first, second = recorder.records
    assert first.texts == (INSTRUCTIONS, MATRIX, PERSON)
    assert second.texts == (INSTRUCTIONS, MATRIX, PERSON, RETRY)
    assert recorder.sent_texts() == (
        INSTRUCTIONS,
        MATRIX,
        PERSON,
        INSTRUCTIONS,
        MATRIX,
        PERSON,
        RETRY,
    )


def test_rn904_recorder_records_tokens_and_latency_per_call() -> None:
    recorder = RecordingClient(
        _FixedUsage(TokenUsage(input_tokens=120, output_tokens=30)),
        monotonic=_Ticks(10.0, 10.25, 20.0, 21.5),
    )

    recorder.complete(_request(INSTRUCTIONS, PERSON))
    recorder.complete(_request(INSTRUCTIONS, PERSON))

    assert [record.usage for record in recorder.records] == [
        TokenUsage(input_tokens=120, output_tokens=30),
        TokenUsage(input_tokens=120, output_tokens=30),
    ]
    assert [record.latency_seconds for record in recorder.records] == [0.25, 1.5]


def test_rn908_recorder_records_prompt_version_and_model() -> None:
    inner = FakeClient({"profile_extraction": "{}", "matrix_assessment": "{}"})
    recorder = RecordingClient(inner, monotonic=_Ticks(0.0, 0.1, 0.2, 0.3))

    recorder.complete(_request(INSTRUCTIONS, PERSON, prompt="profile_extraction", model="m-a"))
    recorder.complete(_request(INSTRUCTIONS, PERSON, prompt="matrix_assessment", model="m-b"))

    assert [(r.prompt_name, r.prompt_version, r.model) for r in recorder.records] == [
        ("profile_extraction", "profile_extraction@v1", "m-a"),
        ("matrix_assessment", "matrix_assessment@v1", "m-b"),
    ]
    assert [r.temperature for r in recorder.records] == [0.0, 0.0]


def test_rn908_recorder_records_the_prompt_fingerprint() -> None:
    """Task 05.4: the fingerprint, not only `name@vN`, so an in-place prompt edit shows."""
    recorder = RecordingClient(FakeClient({"matrix_assessment": "{}"}), monotonic=_Ticks(0.0, 1.0))

    recorder.complete(_request(INSTRUCTIONS, PERSON))

    (record,) = recorder.records
    assert record.prompt_fingerprint == "matrix_assessment@v1#0123456789ab"
    assert "matrix_assessment@v1#0123456789ab" in repr(record)


def test_rn904_recorder_records_a_failed_call_and_reraises() -> None:
    """The text may have left the process even when the provider fails, so it is counted."""
    recorder = RecordingClient(_Failing(), monotonic=_Ticks(5.0, 7.0))

    with pytest.raises(ClientError):
        recorder.complete(_request(INSTRUCTIONS, PERSON))

    (record,) = recorder.records
    assert record.failed
    assert record.usage is None
    assert record.texts == (INSTRUCTIONS, PERSON)
    assert record.latency_seconds == 2.0


def test_rn904_records_are_read_only_snapshots() -> None:
    recorder = RecordingClient(FakeClient({"matrix_assessment": "{}"}), monotonic=_Ticks(0.0, 1.0))
    recorder.complete(_request(INSTRUCTIONS, PERSON))

    records = recorder.records

    assert isinstance(records, tuple)
    assert isinstance(records[0], CallRecord)
    with pytest.raises(AttributeError):
        records[0].model = "other"  # type: ignore[misc]


def test_rn804_recorder_repr_does_not_show_text() -> None:
    recorder = RecordingClient(
        FakeClient({"matrix_assessment": f"echo {PERSON}"}), monotonic=_Ticks(0.0, 1.0)
    )
    recorder.complete(_request(INSTRUCTIONS, MATRIX, PERSON))

    shown = [repr(recorder), str(recorder), repr(recorder.records), str(recorder.records[0])]

    for text in shown:
        assert "NAME_1" not in text
        assert "deploy" not in text
        assert "instructions" not in text
        assert "TEC_DEV" not in text
    assert "calls=1" in repr(recorder)
    assert "matrix_assessment@v1" in repr(recorder.records[0])


def test_rn904_recorder_without_texts_keeps_only_metadata() -> None:
    """Production cost tracking: tokens, latency, prompt and model, never the texts."""
    recorder = RecordingClient(
        _FixedUsage(TokenUsage(input_tokens=7, output_tokens=2)),
        monotonic=_Ticks(0.0, 0.5),
        keep_texts=False,
    )

    recorder.complete(_request(INSTRUCTIONS, MATRIX, PERSON))

    (record,) = recorder.records
    assert record.texts == ()
    assert recorder.sent_texts() == ()
    assert record.usage == TokenUsage(input_tokens=7, output_tokens=2)
    assert record.latency_seconds == 0.5
    assert (record.prompt_version, record.model) == ("matrix_assessment@v1", "m-1")
    assert record.prompt_fingerprint == "matrix_assessment@v1#0123456789ab"


def test_rn904_recorder_keeps_texts_by_default_for_the_evaluation() -> None:
    recorder = RecordingClient(FakeClient({"matrix_assessment": "{}"}), monotonic=_Ticks(0.0, 1.0))

    recorder.complete(_request(INSTRUCTIONS, PERSON))

    assert recorder.sent_texts() == (INSTRUCTIONS, PERSON)


def test_rn208_recorder_clear_drops_every_record() -> None:
    recorder = RecordingClient(
        FakeClient({"matrix_assessment": "{}"}), monotonic=_Ticks(0.0, 1.0, 2.0, 3.0)
    )
    recorder.complete(_request(INSTRUCTIONS, PERSON))

    recorder.clear()

    assert recorder.records == ()
    assert recorder.sent_texts() == ()
    recorder.complete(_request(INSTRUCTIONS, PERSON))
    assert len(recorder.records) == 1


def test_rn208_recorder_and_records_refuse_pickle_and_copy() -> None:
    recorder = RecordingClient(FakeClient({"matrix_assessment": "{}"}), monotonic=_Ticks(0.0, 1.0))
    recorder.complete(_request(INSTRUCTIONS, PERSON))

    for value in (recorder, recorder.records[0]):
        with pytest.raises(TypeError, match="RN-208"):
            pickle.dumps(value)
        with pytest.raises(TypeError, match="RN-208"):
            copy.copy(value)
        with pytest.raises(TypeError, match="RN-208"):
            copy.deepcopy(value)
