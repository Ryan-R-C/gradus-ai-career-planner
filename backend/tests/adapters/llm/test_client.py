"""Internal LLM client protocol: request, response and token usage (task 05.2; RN-804, RN-908).

All texts here are synthetic (RN-901).
"""

import copy
import math
import pickle
import traceback

import pytest

from gradus.adapters.llm.client import (
    ClientError,
    ClientRequest,
    ClientResponse,
    Message,
    Role,
    TokenUsage,
)

SECRET = "Synthetic [NAME_1] migrated the billing service"
FINGERPRINT = "profile_extraction@v1#0123456789ab"


def _request(**overrides: object) -> ClientRequest:
    values: dict[str, object] = {
        "prompt_name": "profile_extraction",
        "prompt_version": "profile_extraction@v1",
        "prompt_fingerprint": FINGERPRINT,
        "model": "model-under-test",
        "messages": (Message(Role.SYSTEM, "Synthetic instructions"), Message(Role.USER, SECRET)),
        "temperature": 0.0,
    }
    values.update(overrides)
    return ClientRequest(**values)  # type: ignore[arg-type]


def test_client_role_member_name_and_value_are_the_same_text() -> None:
    assert all(role.name == role.value for role in Role)


def test_rn908_request_carries_prompt_version_model_messages_and_temperature() -> None:
    request = _request(messages=[Message(Role.USER, SECRET)])

    assert request.prompt_version == "profile_extraction@v1"
    assert request.prompt_fingerprint == FINGERPRINT
    assert request.model == "model-under-test"
    assert request.messages == (Message(Role.USER, SECRET),)
    assert request.temperature == 0.0
    assert request.texts == (SECRET,)


@pytest.mark.parametrize("field", ["prompt_name", "prompt_version", "model"])
@pytest.mark.parametrize("value", ["", "   ", None, 3])
def test_rn908_request_rejects_blank_identifiers(field: str, value: object) -> None:
    with pytest.raises(ValueError, match=field):
        _request(**{field: value})


@pytest.mark.parametrize(
    "fingerprint",
    ["", None, "profile_extraction@v1", "profile_extraction@v2#0123456789ab", "x@v1#zz"],
)
def test_rn908_request_fingerprint_must_extend_its_prompt_version(fingerprint: object) -> None:
    """Task 05.4: the fingerprint is `name@vN#<sha256 prefix>` of the request's own version."""
    with pytest.raises(ValueError, match="prompt_fingerprint"):
        _request(prompt_fingerprint=fingerprint)


@pytest.mark.parametrize("messages", [(), ("not a message",)])
def test_client_request_rejects_missing_or_malformed_messages(messages: tuple[object, ...]) -> None:
    with pytest.raises(ValueError, match="messages"):
        _request(messages=messages)


@pytest.mark.parametrize("temperature", [-0.1, math.nan, math.inf, True, "0"])
def test_client_request_rejects_invalid_temperature(temperature: object) -> None:
    with pytest.raises(ValueError, match="temperature"):
        _request(temperature=temperature)


def test_client_message_rejects_non_text_and_unknown_role() -> None:
    with pytest.raises(ValueError, match="text"):
        Message(Role.USER, 3)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="role"):
        Message("USER", SECRET)  # type: ignore[arg-type]


@pytest.mark.parametrize(("input_tokens", "output_tokens"), [(-1, 0), (0, -1), (True, 0), (1.5, 0)])
def test_client_token_usage_rejects_invalid_counts(
    input_tokens: object, output_tokens: object
) -> None:
    with pytest.raises(ValueError, match="tokens"):
        TokenUsage(input_tokens=input_tokens, output_tokens=output_tokens)  # type: ignore[arg-type]


def test_rn904_token_usage_total() -> None:
    assert TokenUsage(input_tokens=12, output_tokens=5).total == 17


def test_rn804_request_message_and_response_repr_do_not_show_text() -> None:
    request = _request()
    response = ClientResponse(text=SECRET, usage=TokenUsage(input_tokens=3, output_tokens=4))

    for shown in (repr(request), str(request), repr(request.messages[1]), repr(response)):
        assert "billing" not in shown
        assert "NAME_1" not in shown
        assert "instructions" not in shown
    assert FINGERPRINT in repr(request)
    assert "input_tokens=3" in repr(response)


def test_rn804_client_error_carries_no_text() -> None:
    error = ClientError()

    assert str(error) == "LLM provider call failed"
    assert error.args == ()


def _raise_inside_except() -> ClientError:
    try:
        try:
            raise RuntimeError(f"provider echoed: {SECRET}")
        except RuntimeError:
            raise ClientError  # noqa: B904 - proves the context is suppressed without `from None`
    except ClientError as error:
        return error


def test_rn804_client_error_raised_inside_except_does_not_show_the_inner_error() -> None:
    error = _raise_inside_except()

    shown = "".join(traceback.format_exception(error))

    assert error.__suppress_context__
    assert "billing" not in shown
    assert "provider echoed" not in shown
    assert "LLM provider call failed" in shown


def _persistable_objects() -> list[object]:
    return [
        Message(Role.USER, SECRET),
        _request(),
        ClientResponse(text=SECRET, usage=TokenUsage(input_tokens=1, output_tokens=1)),
    ]


@pytest.mark.parametrize("value", _persistable_objects(), ids=["message", "request", "response"])
def test_rn208_client_types_refuse_pickle_and_copy(value: object) -> None:
    with pytest.raises(TypeError, match="RN-208"):
        pickle.dumps(value)
    with pytest.raises(TypeError, match="RN-208"):
        copy.copy(value)
    with pytest.raises(TypeError, match="RN-208"):
        copy.deepcopy(value)
