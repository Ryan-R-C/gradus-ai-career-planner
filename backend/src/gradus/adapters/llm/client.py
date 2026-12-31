"""Internal protocol between the LLM adapter and a provider client (task 05.2).

`LLMClient.complete(request) -> ClientResponse` is the single call that sends text out of the
process. The request carries the messages, the temperature and, for RN-908, the prompt name, its
version (`name@vN`, task 05.3) and the model; the response carries the answer text and the token
usage (RN-904: cost per session).

The messages are plain `str`: they are the rendered prompt (instructions, matrix and the
`AnonymizedText` placed by `render`, task 05.3), not the person's raw text. RN-804: no type here
shows a text in `repr` or `str`, and `ClientError` carries no text, not even in its message.
"""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class Role(StrEnum):
    """Who speaks in a message, in the provider-neutral form the provider client translates."""

    SYSTEM = "SYSTEM"
    USER = "USER"
    ASSISTANT = "ASSISTANT"


def _require_identifier(name: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-blank text identifier")


@dataclass(frozen=True, slots=True)
class Message:
    """One message of a request."""

    role: Role
    text: str

    def __post_init__(self) -> None:
        if not isinstance(self.role, Role):
            raise ValueError("role must be a Role")
        if not isinstance(self.text, str):
            raise ValueError(f"text must be a str, not {type(self.text).__name__}")

    def __repr__(self) -> str:
        """RN-804: the role and the size, never the content."""
        return f"Message({self.role.value}, <{len(self.text)} characters>)"

    __str__ = __repr__


@dataclass(frozen=True, slots=True, kw_only=True)
class ClientRequest:
    """What one call sends: the messages and the temperature, with the prompt and the model for
    RN-908. `messages` is stored as a tuple; it may not be empty."""

    prompt_name: str
    prompt_version: str
    model: str
    messages: tuple[Message, ...]
    temperature: float

    def __post_init__(self) -> None:
        for name in ("prompt_name", "prompt_version", "model"):
            _require_identifier(name, getattr(self, name))
        messages = _message_tuple(self.messages)
        object.__setattr__(self, "messages", messages)
        temperature = self.temperature
        if (
            isinstance(temperature, bool)
            or not isinstance(temperature, int | float)
            or not math.isfinite(temperature)
            or temperature < 0
        ):
            raise ValueError("temperature must be a finite number not below 0")

    @property
    def texts(self) -> tuple[str, ...]:
        """Every text this request sends, in message order."""
        return tuple(message.text for message in self.messages)

    def __repr__(self) -> str:
        """RN-804: identifiers, counts and sizes, never a text."""
        size = sum(len(message.text) for message in self.messages)
        return (
            f"ClientRequest(prompt_version={self.prompt_version!r}, model={self.model!r}, "
            f"messages={len(self.messages)}, characters={size}, temperature={self.temperature})"
        )

    __str__ = __repr__


def _message_tuple(messages: Iterable[object]) -> tuple[Message, ...]:
    values = tuple(messages)
    if not values or not all(isinstance(message, Message) for message in values):
        raise ValueError("messages must be a non-empty sequence of Message")
    return values  # type: ignore[return-value]


@dataclass(frozen=True, slots=True, kw_only=True)
class TokenUsage:
    """Tokens of one call, as the provider reports them (RN-904: cost per session)."""

    input_tokens: int
    output_tokens: int

    def __post_init__(self) -> None:
        for name in ("input_tokens", "output_tokens"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name}: tokens must be a non-negative integer")

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True, slots=True, kw_only=True)
class ClientResponse:
    """The provider's answer text and the token usage of the call."""

    text: str
    usage: TokenUsage

    def __post_init__(self) -> None:
        if not isinstance(self.text, str):
            raise ValueError(f"text must be a str, not {type(self.text).__name__}")
        if not isinstance(self.usage, TokenUsage):
            raise ValueError("usage must be a TokenUsage")

    def __repr__(self) -> str:
        """RN-804: the answer may echo the person's text, so only its size and the tokens."""
        return (
            f"ClientResponse(<{len(self.text)} characters>, "
            f"input_tokens={self.usage.input_tokens}, output_tokens={self.usage.output_tokens})"
        )

    __str__ = __repr__


class ClientError(Exception):
    """The provider call failed (network, quota, refusal). It becomes
    `LLMFailure.PROVIDER_ERROR` after one retry (stage 5 decision 3).

    RN-804: it carries no text, not even in its message. A provider client raises it outside
    its own `except` block, so the original error, which may quote the request, is not kept in
    `__context__`.
    """

    def __init__(self) -> None:
        super().__init__()

    def __str__(self) -> str:
        return "LLM provider call failed"


class LLMClient(Protocol):
    """A provider client: sends one request and returns the answer, or raises `ClientError`."""

    def complete(self, request: ClientRequest) -> ClientResponse:
        """Sends `request` to the model it names; raises `ClientError` on any provider failure."""
        ...
