"""`WebSearch` port, fake adapter and provider factory (RN-607; task 07.21).

Only reserved names (`example.org`, `.test`, `.invalid`) appear here and in the fake adapter.
"""

import pytest

from gradus.adapters.web_search.factory import UnknownWebSearchProvider, create_web_search
from gradus.adapters.web_search.fake import FAKE_RESULTS, FakeWebSearch
from gradus.ports.web_search import SearchQuery, SearchResult, WebSearch


def test_rn607_provider_chosen_by_environment_variable() -> None:
    search = create_web_search({"WEB_SEARCH_PROVIDER": "fake"})

    assert isinstance(search, FakeWebSearch)


@pytest.mark.parametrize("provider", ["", "   ", "acme", "Fake", " fake"])
def test_rn607_unknown_provider_fails_at_startup(provider: str) -> None:
    with pytest.raises(UnknownWebSearchProvider, match="WEB_SEARCH_PROVIDER"):
        create_web_search({"WEB_SEARCH_PROVIDER": provider})


def test_rn607_missing_provider_fails_at_startup() -> None:
    with pytest.raises(UnknownWebSearchProvider, match="WEB_SEARCH_PROVIDER"):
        create_web_search({})


@pytest.mark.parametrize(
    "environment",
    [
        {"WEB_SEARCH_PROVIDER": "acme", "WEB_SEARCH_API_KEY": "Not-A-Real-Key"},
        {"WEB_SEARCH_PROVIDER": "Not-A-Real-Key"},
        {"WEB_SEARCH_PROVIDER": "Not-A-Real-Key", "WEB_SEARCH_API_KEY": "Not-A-Real-Key"},
    ],
)
def test_rn607_unknown_provider_message_does_not_carry_any_value(
    environment: dict[str, str],
) -> None:
    with pytest.raises(UnknownWebSearchProvider) as error:
        create_web_search(environment)

    assert "not-a-real-key" not in str(error.value).lower()


def test_rn607_1_fake_adapter_records_queries_received() -> None:
    search = FakeWebSearch()

    search.search("python unit tests", "en", 2)
    search.search("testes unitários em python", "pt", 5)

    assert search.queries == [
        SearchQuery(text="python unit tests", language="en", max_results=2),
        SearchQuery(text="testes unitários em python", language="pt", max_results=5),
    ]


def test_rn607_fake_adapter_returns_at_most_max_results() -> None:
    search = FakeWebSearch()

    assert search.search("topic", "en", 1) == list(FAKE_RESULTS[:1])
    assert search.search("topic", "en", 100) == list(FAKE_RESULTS)


def test_rn607_fake_results_include_a_host_outside_any_allowed_list() -> None:
    """The fake adapter returns a host that no allowed list will hold, so the domain filter of
    task 07.18 can be proven against it."""
    hosts = {result.url.split("/")[2] for result in FAKE_RESULTS}

    assert any(host.endswith(".invalid") for host in hosts)
    assert all(
        host == "example.org" or host.endswith((".example.org", ".test", ".invalid"))
        for host in hosts
    )


def test_rn607_fake_adapter_satisfies_the_port() -> None:
    search: WebSearch = FakeWebSearch()

    results = search.search("topic", "pt", 3)

    assert all(isinstance(result, SearchResult) for result in results)


@pytest.mark.parametrize(("language", "max_results"), [("es", 3), ("pt", 0), ("en", -1)])
def test_rn607_fake_adapter_refuses_invalid_arguments(language: str, max_results: int) -> None:
    with pytest.raises(ValueError, match=r"language|max_results"):
        FakeWebSearch().search("topic", language, max_results)  # type: ignore[arg-type]
