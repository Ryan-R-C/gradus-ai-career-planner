"""Port for the web search that finds study and proof resources (RN-607)."""

from dataclasses import dataclass
from typing import Literal, Protocol

SearchLanguage = Literal["pt", "en"]
"""The plan's language (RN-105), in which the query is written and the results are wanted."""


@dataclass(frozen=True, slots=True)
class SearchQuery:
    """One query as the adapter received it: RN-607, step 1, builds the text from the topic and
    the plan's language, without any data about the person."""

    text: str
    language: SearchLanguage
    max_results: int


@dataclass(frozen=True, slots=True)
class SearchResult:
    """One raw search result. RN-607, steps 2 and 3, decide later whether it may be shown."""

    url: str
    title: str


class WebSearch(Protocol):
    """Web search provider, chosen by `WEB_SEARCH_PROVIDER` (task 07.21)."""

    def search(self, query: str, language: SearchLanguage, max_results: int) -> list[SearchResult]:
        """RN-607, step 1: returns up to `max_results` results for `query` in `language`.

        The results are raw: no domain filter (step 2) and no page check (step 3) is applied
        here.
        """
        ...
