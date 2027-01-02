"""Recorder of every call that leaves the process (task 05.2; RN-904, RN-908).

`RecordingClient` wraps any `LLMClient` and keeps, in memory only, one `CallRecord` per call:
the texts sent (instructions, matrix, anonymized text and retries alike), the prompt name,
version and fingerprint (task 05.4), the model, the temperature, the token usage and the
latency. RN-904 measures personal data over all of these texts and cost and latency per session;
RN-908 records the versions and the model. A failed call is recorded too: its text may have
left the process.

Lifetime: a recorder is created per session or per evaluation case and dropped with it (or
emptied with `clear()`); it is never wired once, for the whole process, in the production
composition, because its texts would outlive the session (RN-208). `keep_texts=True` (the
default) is for the evaluation, which measures personal data over the texts (RN-904); production
cost tracking uses `keep_texts=False`, which records only the metadata (prompt, model,
temperature, tokens, latency, failure).

Nothing is written to disk (RN-208) and nothing is logged. `CallRecord` and `RecordingClient`
cannot be pickled or copied by `copy`; `dataclasses.asdict` cannot be blocked cheaply, and no
code may use it on a record. RN-804: no `repr` or `str` here shows a text. Latency comes from an
injected monotonic clock, so tests never sleep.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field

from gradus.adapters.llm.client import (
    ClientRequest,
    ClientResponse,
    LLMClient,
    TokenUsage,
    refuse_persistence,
)

Monotonic = Callable[[], float]
"""A monotonic clock in seconds; `time.monotonic` by default, a fake one in the tests."""


@dataclass(frozen=True, slots=True, kw_only=True)
class CallRecord:
    """RN-904 and RN-908: one call as it left the process, with the prompt's fingerprint.
    `usage` is None when it failed; `texts` is empty when the recorder does not keep texts."""

    prompt_name: str
    prompt_version: str
    prompt_fingerprint: str
    model: str
    temperature: float
    texts: tuple[str, ...] = field(repr=False)
    usage: TokenUsage | None
    latency_seconds: float
    failed: bool

    def __repr__(self) -> str:
        """RN-804: identifiers, counts, tokens and time, never a text."""
        return (
            f"CallRecord(prompt_fingerprint={self.prompt_fingerprint!r}, model={self.model!r}, "
            f"texts={len(self.texts)}, usage={self.usage!r}, "
            f"latency_seconds={self.latency_seconds}, failed={self.failed})"
        )

    __str__ = __repr__
    __reduce_ex__ = refuse_persistence
    __getstate__ = refuse_persistence


class RecordingClient:
    """An `LLMClient` that delegates to `inner` and records each call in `records`, for one
    session or one evaluation case. With `keep_texts=False`, only the metadata is recorded."""

    def __init__(
        self,
        inner: LLMClient,
        *,
        monotonic: Monotonic = time.monotonic,
        keep_texts: bool = True,
    ) -> None:
        self._inner = inner
        self._monotonic = monotonic
        self._keep_texts = keep_texts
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
                prompt_fingerprint=request.prompt_fingerprint,
                model=request.model,
                temperature=request.temperature,
                texts=request.texts if self._keep_texts else (),
                usage=usage,
                latency_seconds=latency,
                failed=failed,
            )
        )

    @property
    def records(self) -> tuple[CallRecord, ...]:
        """Every call so far, in order."""
        return tuple(self._records)

    def clear(self) -> None:
        """RN-208: drops every record, texts included."""
        self._records.clear()

    def sent_texts(self) -> tuple[str, ...]:
        """RN-904: every text sent in every call, in order, for the personal data metric."""
        return tuple(text for record in self._records for text in record.texts)

    def __repr__(self) -> str:
        """RN-804: only how many calls."""
        return f"RecordingClient(calls={len(self._records)})"

    __str__ = __repr__
    __reduce_ex__ = refuse_persistence
    __getstate__ = refuse_persistence
