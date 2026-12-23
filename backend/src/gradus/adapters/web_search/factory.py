"""Chooses the web search adapter by `WEB_SEARCH_PROVIDER` (RN-607; task 07.21).

The provider's key comes only from `WEB_SEARCH_API_KEY`; the real provider joins in task 07.22,
with its choice recorded in an ADR. Until then, `fake` is the only provider.
"""

from collections.abc import Callable, Mapping
from typing import Final

from gradus.adapters.web_search.fake import FakeWebSearch
from gradus.ports.web_search import WebSearch

PROVIDER_VARIABLE: Final = "WEB_SEARCH_PROVIDER"
API_KEY_VARIABLE: Final = "WEB_SEARCH_API_KEY"


class UnknownWebSearchProvider(ValueError):
    """`WEB_SEARCH_PROVIDER` is missing or names no known provider; the application does not
    start. The message names the variable and the known providers, never a value."""


def _fake(_environment: Mapping[str, str]) -> WebSearch:
    return FakeWebSearch()


_PROVIDERS: Final[Mapping[str, Callable[[Mapping[str, str]], WebSearch]]] = {"fake": _fake}


def create_web_search(environment: Mapping[str, str]) -> WebSearch:
    """RN-607: builds the adapter named by `WEB_SEARCH_PROVIDER`. A missing or unknown name
    raises `UnknownWebSearchProvider` at startup, not at the first search.

    The message does not repeat the variable's value: a key written in the wrong variable must
    not reach a log or a traceback."""
    name = environment.get(PROVIDER_VARIABLE, "")
    if name not in _PROVIDERS:
        known = ", ".join(sorted(_PROVIDERS))
        raise UnknownWebSearchProvider(
            f"{PROVIDER_VARIABLE} is missing or names no known provider (known: {known})"
        )
    return _PROVIDERS[name](environment)
