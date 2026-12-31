"""Fake LLM client with answers scripted by prompt name (task 05.2).

For tests and for `run --llm fake` only: it is never selectable through `LLM_PROVIDER`, and no
other module under `src/` imports it (checked by `tests/adapters/llm/test_fake.py`).

A script maps each prompt name to one answer, repeated on every call, or to a list consumed in
order (to script a retry); an item may be a `ClientError` instance, which is raised. Token usage
is a deterministic stand-in: the number of whitespace-separated words sent and answered.
"""

from collections.abc import Mapping, Sequence

from gradus.adapters.llm.client import ClientError, ClientRequest, ClientResponse, TokenUsage

ScriptItem = str | ClientError
Script = Mapping[str, str | Sequence[ScriptItem]]


class UnscriptedPrompt(LookupError):
    """The fake has no (more) answers for a prompt. The message names only the prompt."""


def _items(answers: object) -> tuple[ScriptItem, ...] | None:
    """None for a single repeated answer; the tuple for a list."""
    if isinstance(answers, str):
        return None
    if not isinstance(answers, Sequence) or not answers:
        raise ValueError("script: each prompt needs an answer or a non-empty list of answers")
    items = tuple(answers)
    if not all(isinstance(item, str | ClientError) for item in items):
        raise ValueError("script: an answer must be a str or a ClientError")
    return items


class FakeClient:
    """An `LLMClient` that answers from a script instead of a provider."""

    def __init__(self, script: Script) -> None:
        if not isinstance(script, Mapping) or not script:
            raise ValueError("script: needs at least one prompt name")
        self._repeated: dict[str, str] = {}
        self._queues: dict[str, list[ScriptItem]] = {}
        for name, answers in script.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("script: a prompt name must be non-blank text")
            items = _items(answers)
            if items is None:
                self._repeated[name] = answers  # type: ignore[assignment]
            else:
                self._queues[name] = list(items)

    def complete(self, request: ClientRequest) -> ClientResponse:
        """The next scripted answer for `request.prompt_name`; raises a scripted `ClientError`,
        or `UnscriptedPrompt` when the prompt has no answer left."""
        name = request.prompt_name
        item: ScriptItem
        if name in self._repeated:
            item = self._repeated[name]
        elif self._queues.get(name):
            item = self._queues[name].pop(0)
        else:
            raise UnscriptedPrompt(f"no scripted answer for prompt {name!r}")
        if isinstance(item, ClientError):
            raise item
        sent = sum(len(text.split()) for text in request.texts)
        return ClientResponse(
            text=item, usage=TokenUsage(input_tokens=sent, output_tokens=len(item.split()))
        )

    def __repr__(self) -> str:
        """RN-804: the scripted answers may echo the person's text, so only prompt names."""
        return f"FakeClient(prompts={sorted({*self._repeated, *self._queues})})"

    __str__ = __repr__
