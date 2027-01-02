"""Internal protocol between the LLM adapter and a provider client (task 05.2).

`LLMClient.complete(request) -> ClientResponse` is the single call that sends text out of the
process. The request carries the messages, the temperature and, for RN-908, the prompt name, its
version (`name@vN`, task 05.3), its fingerprint (`name@vN#<sha256 prefix>`, task 05.4) and the
model; the response carries the answer text and the token
usage (RN-904: cost per session).

The messages are plain `str`: they are the rendered prompt (instructions, matrix and the
`AnonymizedText` placed by `render`, task 05.3), not the person's raw text. The RN-204 boundary
is `render`: only it turns an `AnonymizedText` into message text. `Message` and `ClientRequest`
accept any `str`, so an AST guard (`tests/architecture/test_privacy.py`, task 05.4) checks that
they are built only in `adapters/llm/prompts.py` and `structured.py`, and that `.complete` is
called only in `structured.py` (or forwarded unchanged by a client wrapper, the recorder).

RN-804: no type here shows a text in `repr` or `str`, and `ClientError` carries no text, not
even in its message or its traceback. RN-208: `Message`, `ClientRequest` and `ClientResponse`
cannot be pickled or copied by `copy`; `dataclasses.asdict` cannot be blocked cheaply, and no
code may use it on them.
"""

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, NoReturn, Protocol

_NOT_PERSISTABLE: Final = "LLM call data stays in memory, not persistable (RN-208)"


def refuse_persistence(*_: object) -> NoReturn:
    """RN-208: assigned to `__reduce_ex__` and `__getstate__`, so `pickle` and `copy` fail."""
    raise TypeError(_NOT_PERSISTABLE)


class Role(StrEnum):
    """Who speaks in a message, in the provider-neutral form the provider client translates."""

    SYSTEM = "SYSTEM"
    USER = "USER"
    ASSISTANT = "ASSISTANT"


FINGERPRINT_HASH_LENGTH: Final = 12
"""Twin of `prompts._SHORT_HASH` and of `ports.llm.FINGERPRINT_HASH_LENGTH` (the adapter client
and the port cannot share one constant; `test_client.py` ties the three together)."""

_HASH_PREFIX: Final = re.compile(rf"[0-9a-f]{{{FINGERPRINT_HASH_LENGTH}}}")


def _require_fingerprint(version: str, fingerprint: object) -> None:
    """RN-908 (task 05.4): `<prompt_version>#<first 12 hex digits of the sha256>`."""
    prefix = f"{version}#"
    if (
        not isinstance(fingerprint, str)
        or not fingerprint.startswith(prefix)
        or not _HASH_PREFIX.fullmatch(fingerprint[len(prefix) :])
    ):
        raise ValueError("prompt_fingerprint must be the prompt version, '#' and a sha256 prefix")


_REQUEST_KEY: Final = object()
"""RN-204 (05.4 privacy review): the private key without which `Message` and `ClientRequest`
cannot be built. Only `adapters/llm/structured.py`, which fills them from `render`, may name it
(AST guard in `tests/architecture/test_privacy.py`). So `type(x)(...)`, `x.__class__(...)` and
`dataclasses.replace(x, ...)` fail, because they do not pass it."""


def _require_construction(instance: object, key: object, first_field: str) -> None:
    """RN-204: the key must be `_REQUEST_KEY`, and `__init__` runs only once on an instance (a
    second call would rewrite a frozen object)."""
    if key is not _REQUEST_KEY:
        raise TypeError("Message and ClientRequest are built only by the structured LLM call")
    try:
        getattr(instance, first_field)
    except AttributeError:
        return
    raise TypeError("Message and ClientRequest are immutable: __init__ runs once")


def _require_identifier(name: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-blank text identifier")


@dataclass(frozen=True, slots=True, init=False)
class Message:
    """One message of a request. Built only with `_REQUEST_KEY`, once (RN-204)."""

    role: Role
    text: str

    def __init__(self, role: Role, text: str, *, key: object = None) -> None:
        _require_construction(self, key, "role")
        if not isinstance(role, Role):
            raise ValueError("role must be a Role")
        if not isinstance(text, str):
            raise ValueError(f"text must be a str, not {type(text).__name__}")
        object.__setattr__(self, "role", role)
        object.__setattr__(self, "text", text)

    def __repr__(self) -> str:
        """RN-804: the role and the size, never the content."""
        return f"Message({self.role.value}, <{len(self.text)} characters>)"

    __str__ = __repr__
    __reduce_ex__ = refuse_persistence
    __getstate__ = refuse_persistence


@dataclass(frozen=True, slots=True, init=False)
class ClientRequest:
    """What one call sends: the messages and the temperature, with the prompt (name, version and
    fingerprint) and the model for RN-908. `messages` is stored as a tuple; it may not be
    empty. Built only with `_REQUEST_KEY`, once (RN-204)."""

    prompt_name: str
    prompt_version: str
    prompt_fingerprint: str
    model: str
    messages: tuple[Message, ...]
    temperature: float

    def __init__(
        self,
        *,
        prompt_name: str,
        prompt_version: str,
        prompt_fingerprint: str,
        model: str,
        messages: Iterable[Message],
        temperature: float,
        key: object = None,
    ) -> None:
        _require_construction(self, key, "prompt_name")
        _require_identifier("prompt_name", prompt_name)
        _require_identifier("prompt_version", prompt_version)
        _require_identifier("model", model)
        _require_fingerprint(prompt_version, prompt_fingerprint)
        checked = _message_tuple(messages)
        if (
            isinstance(temperature, bool)
            or not isinstance(temperature, int | float)
            or not math.isfinite(temperature)
            or temperature < 0
        ):
            raise ValueError("temperature must be a finite number not below 0")
        object.__setattr__(self, "prompt_name", prompt_name)
        object.__setattr__(self, "prompt_version", prompt_version)
        object.__setattr__(self, "prompt_fingerprint", prompt_fingerprint)
        object.__setattr__(self, "model", model)
        object.__setattr__(self, "messages", checked)
        object.__setattr__(self, "temperature", temperature)

    @property
    def texts(self) -> tuple[str, ...]:
        """Every text this request sends, in message order."""
        return tuple(message.text for message in self.messages)

    def __repr__(self) -> str:
        """RN-804: identifiers, counts and sizes, never a text."""
        size = sum(len(message.text) for message in self.messages)
        return (
            f"ClientRequest(prompt_fingerprint={self.prompt_fingerprint!r}, model={self.model!r}, "
            f"messages={len(self.messages)}, characters={size}, temperature={self.temperature})"
        )

    __str__ = __repr__
    __reduce_ex__ = refuse_persistence
    __getstate__ = refuse_persistence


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
    __reduce_ex__ = refuse_persistence
    __getstate__ = refuse_persistence


class ClientError(Exception):
    """The provider call failed (network, quota, refusal). It becomes
    `LLMFailure.PROVIDER_ERROR` after one retry (stage 5 decision 3).

    RN-804: it carries no text, not even in its message. The original error may quote the
    request, so a provider client raises it with `from None` inside an `except` block (checked
    in `tests/architecture/test_privacy.py`), and `__suppress_context__` is set here as well, so
    a traceback never shows the inner error.
    """

    def __init__(self) -> None:
        super().__init__()
        self.__suppress_context__ = True

    def __str__(self) -> str:
        return "LLM provider call failed"


class LLMClient(Protocol):
    """A provider client: sends one request and returns the answer, or raises `ClientError`."""

    def complete(self, request: ClientRequest) -> ClientResponse:
        """Sends `request` to the model it names; raises `ClientError` on any provider failure."""
        ...
