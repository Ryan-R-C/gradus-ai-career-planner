"""Fake web search: fixed results and a record of the queries received (RN-607; task 07.21)."""

from typing import Final, get_args

from gradus.ports.web_search import SearchLanguage, SearchQuery, SearchResult

FAKE_RESULTS: Final[tuple[SearchResult, ...]] = (
    SearchResult(url="https://example.org/study/topic", title="Topic study guide"),
    SearchResult(url="https://docs.example.org/topic", title="Topic reference"),
    SearchResult(url="https://learn.example.test/topic", title="Topic course page"),
    SearchResult(url="https://unlisted.example.invalid/topic", title="Topic on an unlisted host"),
)
"""Only reserved names. The `.invalid` host is outside any allowed list on purpose, so the
RN-607 step 2 filter can be proven against this adapter."""

_LANGUAGES: Final = frozenset(get_args(SearchLanguage))


class FakeWebSearch:
    """Returns `FAKE_RESULTS` for any query and records each query in `queries`, in order."""

    def __init__(self) -> None:
        self.queries: list[SearchQuery] = []

    def search(self, query: str, language: SearchLanguage, max_results: int) -> list[SearchResult]:
        """RN-607, step 1: records the query and returns up to `max_results` fixed results."""
        if language not in _LANGUAGES:
            raise ValueError(f"language must be one of {sorted(_LANGUAGES)}, got {language!r}")
        if max_results < 1:
            raise ValueError(f"max_results must be at least 1, got {max_results}")
        self.queries.append(SearchQuery(text=query, language=language, max_results=max_results))
        return list(FAKE_RESULTS[:max_results])
