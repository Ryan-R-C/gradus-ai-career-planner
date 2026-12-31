"""Recorder of every call that leaves the process (task 05.2; RN-904, RN-908).

`RecordingClient` wraps any `LLMClient` and keeps, in memory only, one `CallRecord` per call:
the texts sent (instructions, matrix, anonymized text and retries alike), the prompt name and
version, the model, the temperature, the token usage and the latency. RN-904 measures personal
data over all of these texts and cost and latency per session; RN-908 records the versions and
the model. A failed call is recorded too: its text may have left the process.

Nothing is written to disk (RN-208) and nothing is logged. RN-804: no `repr` or `str` here shows
a text. Latency comes from an injected monotonic clock, so tests never sleep.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from gradus.adapters.llm.client import ClientRequest, ClientResponse, LLMClient, TokenUsage

Monotonic = Callable[[], float]
"""A monotonic clock in seconds; `time.monotonic` by default, a fake one in the tests."""


@dataclass(frozen=True, slots=True, kw_only=True)
class CallRecord:
    """RN-904 and RN-908: one call as it left the process. `usage` is None when it failed."""

    prompt_name: str
    prompt_version: str
    model: str
    temperature: float
    texts: tuple[str, ...] = field(repr=False)
    usage: TokenUsage | None
    latency_seconds: float
    failed: bool

    def __repr__(self) -> str:
        """RN-804: identifiers, counts, tokens and time, never a text."""
        return (
            f"CallRecord(prompt_version={self.prompt_version!r}, model={self.model!r}, "
            f"texts={len(self.texts)}, usage={self.usage!r}, "
            f"latency_seconds={self.latency_seconds}, failed={self.failed})"
        )

    __str__ = __repr__


class RecordingClient:
    """An `LLMClient` that delegates to `inner` and records each call in `records`."""

    def __init__(self, inner: LLMClient, *, monotonic: Monotonic = time.monotonic) -> None:
        self._inner = inner
        self._monotonic = monotonic
        self._records: list[CallRecord] = []

    def complete(self, request: ClientRequest) -> ClientResponse:
        """RN-904: sends through `inner`, records the call (failed or not) and returns or
        re-raises exactly what `inner` did."""
        start = self._monotonic()
        try:
            response = self._inner.complete(request)
        except BaseException:
            self._record(request, usage=None, latency=self._monotonic() - start, failed=True)
            raise
        self._record(request, usage=response.usage, latency=self._monotonic() - start, failed=False)
        return response

    def _record(
        self, request: ClientRequest, *, usage: TokenUsage | None, latency: float, failed: bool
    ) -> None:
        self._records.append(
            CallRecord(
                prompt_name=request.prompt_name,
                prompt_version=request.prompt_version,
                model=request.model,
                temperature=request.temperature,
                texts=request.texts,
                usage=usage,
                latency_seconds=latency,
                failed=failed,
            )
        )

    @property
    def records(self) -> tuple[CallRecord, ...]:
        """Every call so far, in order."""
        return tuple(self._records)

    def sent_texts(self) -> tuple[str, ...]:
        """RN-904: every text sent in every call, in order, for the personal data metric."""
        return tuple(text for record in self._records for text in record.texts)

    def __repr__(self) -> str:
        """RN-804: only how many calls."""
        return f"RecordingClient(calls={len(self._records)})"

    __str__ = __repr__
