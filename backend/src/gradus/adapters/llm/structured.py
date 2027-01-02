"""One LLM call validated by a schema, with one retry (task 05.4; RN-306, RN-501, RN-509, RN-204,
RN-804, RN-908; stage 5 decision 3).

`call_with_schema(client, prompt, variables, schema, model=...)`:

1. renders the prompt with `render`, which accepts only a prompt issued by `load_prompt` and
   unchanged, and whose person variables take only the anonymizer's output (RN-204); a refused
   prompt or variable raises before anything is sent (RN-205);
2. sends it as one user message and validates the answer with `schema.model_validate_json`;
3. on an invalid answer or a provider error (`ClientError`), sends the same request once more,
   plus the fixed `RETRY_INSTRUCTION`. The invalid answer and the validation error are not sent
   back: either may echo text, and the retry adds no text of the person;
4. if the retry fails too, returns `LLMResult.failed` with the failure of the last attempt
   (`SCHEMA_INVALID` or `PROVIDER_ERROR`) and no value: nothing is assigned, and the safe path
   is the use case's (Q-05-5, answered (c) in #6; RN-509: the answer counts as vague).

Any other exception (a defect, not the provider) propagates without a retry.

This is the only module that builds a `ClientRequest` (with the client's private
`_REQUEST_KEY`) and, with the recorder that forwards it, calls `.complete`; an AST guard in
`tests/architecture/test_privacy.py` checks it, so every text that leaves the process went
through `render`. The model name comes from configuration (RN-908), never from the person.
Every request and the result carry the prompt's fingerprint (`name@vN#<sha256 prefix>`,
RN-908), which also keys the RN-501 cache (task 05.13).

RN-804: nothing is logged; the validation error is dropped inside its `except` block, so it is
neither kept nor chained.
"""

from collections.abc import Mapping
from typing import Final

from pydantic import ValidationError

from gradus.adapters.llm.client import (
    _REQUEST_KEY,
    ClientError,
    ClientRequest,
    LLMClient,
    Message,
    Role,
)
from gradus.adapters.llm.prompts import Prompt, render
from gradus.adapters.llm.schemas import SchemaModel, require_closed_schema
from gradus.ports.llm import LLMFailure, LLMResult

RETRY_INSTRUCTION: Final = (
    "Your previous answer did not follow the requested format. Answer again with only the "
    "requested JSON object, with exactly the requested fields and no other text."
)
"""Stage 5 decision 3: the fixed text added to the retry. It holds no data of the person."""

DEFAULT_TEMPERATURE: Final = 0.0
"""Stage 5 decision 4: temperature 0 in every call of this stage, unless the prompt's header
sets another value (RN-501 requires 0 in the assessment)."""


def call_with_schema[S: SchemaModel](
    client: LLMClient,
    prompt: Prompt,
    variables: Mapping[str, object],
    schema: type[S],
    *,
    model: str,
) -> LLMResult[S]:
    """RN-306, RN-501 and RN-509: the validated output of `prompt`, with one retry.

    Raises `TypeError` when `schema` is not a closed `SchemaModel` (`require_closed_schema`),
    `ValueError` when `model` is blank, `PromptError` when `prompt` did not come unchanged from
    `load_prompt`, and whatever `render` raises for the variables, always before anything is
    sent.
    """
    require_closed_schema(schema)
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model must be a non-blank text identifier")
    rendered = render(prompt, variables)
    temperature = DEFAULT_TEMPERATURE if prompt.temperature is None else prompt.temperature
    first = ClientRequest(
        prompt_name=prompt.name,
        prompt_version=rendered.version,
        prompt_fingerprint=rendered.fingerprint,
        model=model,
        messages=(Message(Role.USER, rendered.text, key=_REQUEST_KEY),),
        temperature=temperature,
        key=_REQUEST_KEY,
    )
    outcome = _attempt(client, first, schema)
    if isinstance(outcome, LLMFailure):
        retry = ClientRequest(
            prompt_name=first.prompt_name,
            prompt_version=first.prompt_version,
            prompt_fingerprint=first.prompt_fingerprint,
            model=first.model,
            messages=(*first.messages, Message(Role.USER, RETRY_INSTRUCTION, key=_REQUEST_KEY)),
            temperature=first.temperature,
            key=_REQUEST_KEY,
        )
        outcome = _attempt(client, retry, schema)
    if isinstance(outcome, LLMFailure):
        return LLMResult.failed(
            outcome,
            prompt_version=first.prompt_version,
            prompt_fingerprint=first.prompt_fingerprint,
            model=model,
        )
    return LLMResult.success(
        outcome,
        prompt_version=first.prompt_version,
        prompt_fingerprint=first.prompt_fingerprint,
        model=model,
    )


def _attempt[S: SchemaModel](
    client: LLMClient, request: ClientRequest, schema: type[S]
) -> S | LLMFailure:
    """One call: the validated output, or why there is none. The errors stay in here."""
    try:
        response = client.complete(request)
    except ClientError:
        return LLMFailure.PROVIDER_ERROR
    try:
        return schema.model_validate_json(response.text)
    except ValidationError:
        return LLMFailure.SCHEMA_INVALID
