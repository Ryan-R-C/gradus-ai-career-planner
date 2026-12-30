"""Resources of a study topic (RN-607 steps 1, 2, 4, 6 and 7; RN-105; task 07.25).

Fake ports only, no network. Only reserved names (`example.org`, `.test`, `.invalid`) appear in
the URLs, so no test asserts anything about a real site.
"""

import datetime
import inspect
import typing
from collections.abc import Mapping

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gradus.adapters.web_search.fake import FakeWebSearch
from gradus.adapters.web_search.memory_cache import MemorySearchCache
from gradus.config import Parameters
from gradus.domain.models import Area, ContentLanguage, Matrix, Resource, Topic
from gradus.domain.resources import AllowedDomain, AllowedDomainList, domain_allowed
from gradus.ports.link_checker import Refusal, RefusalReason, VerifiedLink
from gradus.ports.search_cache import CachedSearch, CacheKey
from gradus.ports.web_search import SearchLanguage, SearchQuery, SearchResult
from gradus.use_cases.find_resources import FindResources, TopicResources, topic_query
from tests.domain.factories import (
    conversation_evidence,
    example,
    fictitious_matrix,
    resume_evidence,
)

MAX_LINKS_PER_TOPIC = Parameters().max_links_per_topic  # 3 in section 13
SEARCH_CACHE_DAYS = Parameters().search_cache_days  # 30 in section 13
TODAY = datetime.date(2026, 12, 30)
CHECKED_ON = datetime.date(2026, 12, 1)

# Synthetic canary sentences (RN-901): if any of their words reached a query, the test would see it.
CANARY_RESUME_SENTENCE = "Canário Ômega: liderei o Projeto Fictício Épsilon na Empresa Exemplo Beta"
CANARY_MESSAGE = "Canário Ômega: no Projeto Fictício Épsilon eu revisei o código toda semana"

# The factory's indicator text: "Fictitious indicator A2 (pt)" / "Fictitious indicator A2 (en)".
TOPIC = Topic(competency_id="COMP-FIC-A", indicator_id="IND-FIC-A-2", position=1)


# ---------------------------------------------------------------- fakes


class FixedClock:
    """`Clock` whose date the test moves by hand."""

    def __init__(self, today: datetime.date = TODAY) -> None:
        self.current = today

    def today(self) -> datetime.date:
        return self.current


class ScriptedSearch:
    """`WebSearch` that returns the given results and records the queries."""

    def __init__(self, results: list[SearchResult]) -> None:
        self.results = results
        self.queries: list[SearchQuery] = []

    def search(self, query: str, language: SearchLanguage, max_results: int) -> list[SearchResult]:
        self.queries.append(SearchQuery(text=query, language=language, max_results=max_results))
        return list(self.results[:max_results])


class FakeChecker:
    """`LinkChecker` that accepts every URL unless told otherwise, and records the calls.

    `refused` maps a URL to its refusal reason; `final_url` maps a URL to the address it
    "redirects" to; `titles` maps a URL to its page title.
    """

    def __init__(
        self,
        *,
        refused: Mapping[str, RefusalReason] | None = None,
        final_url: Mapping[str, str] | None = None,
        titles: Mapping[str, str] | None = None,
    ) -> None:
        self.refused = dict(refused or {})
        self.final_url = dict(final_url or {})
        self.titles = dict(titles or {})
        self.calls: list[tuple[str, Area, ContentLanguage]] = []

    def check(self, url: str, *, area: Area, language: ContentLanguage) -> VerifiedLink | Refusal:
        self.calls.append((url, area, language))
        if url in self.refused:
            return Refusal(self.refused[url])
        return VerifiedLink(
            url=self.final_url.get(url, url),
            title=self.titles.get(url, f"Page title of {url}"),
            text_start="Start of the page text",
        )


class RecordingCache(MemorySearchCache):
    """`MemorySearchCache` that also records the keys it stored, in order."""

    def __init__(self) -> None:
        super().__init__()
        self.stored_keys: list[CacheKey] = []

    def put(self, key: CacheKey, entry: CachedSearch) -> None:
        self.stored_keys.append(key)
        super().put(key, entry)


def _entry(domain: str, *, subdomains: bool = False) -> AllowedDomain:
    return AllowedDomain(
        domain=domain,
        areas=frozenset({Area.TECHNOLOGY}),
        languages=frozenset({ContentLanguage.PT, ContentLanguage.EN}),
        justification="Reserved name used only in tests.",
        checked_on=CHECKED_ON,
        subdomains=subdomains,
    )


ALLOWED = AllowedDomainList(
    version="test-1",
    domains=(_entry("example.org", subdomains=True), _entry("learn.example.test")),
)


def _result(url: str) -> SearchResult:
    return SearchResult(url=url, title=f"Search title of {url}")


LISTED_RESULTS = [
    _result("https://example.org/a"),
    _result("https://docs.example.org/b"),
    _result("https://learn.example.test/c"),
    _result("https://example.org/d"),
    _result("https://example.org/e"),
]


def _finder(
    search: object,
    checker: FakeChecker | None = None,
    *,
    cache: MemorySearchCache | None = None,
    clock: FixedClock | None = None,
    allowed: AllowedDomainList = ALLOWED,
) -> FindResources:
    return FindResources(
        web_search=search,  # type: ignore[arg-type]
        link_checker=checker if checker is not None else FakeChecker(),
        cache=cache if cache is not None else MemorySearchCache(),
        clock=clock if clock is not None else FixedClock(),
        allowed_domains=allowed,
        max_links_per_topic=MAX_LINKS_PER_TOPIC,
        search_cache_days=SEARCH_CACHE_DAYS,
    )


def _find(
    finder: FindResources,
    *,
    matrix: Matrix | None = None,
    language: ContentLanguage = ContentLanguage.EN,
    topic: Topic = TOPIC,
) -> TopicResources:
    return finder.find(
        topic, matrix=matrix if matrix is not None else fictitious_matrix(), language=language
    )


# ---------------------------------------------------------------- section 13


def test_section13_max_links_per_topic_3_and_search_cache_days_30() -> None:
    assert (MAX_LINKS_PER_TOPIC, SEARCH_CACHE_DAYS) == (3, 30)


# ---------------------------------------------------------------- step 1


def test_rn607_1_query_without_resume_or_conversation_text() -> None:
    """The guarantee is structural: `FindResources.find` and `topic_query` accept only a
    `Topic`, a `Matrix` and a `ContentLanguage`, so no text of the person can reach the query,
    and the query stored in the cache is the normalized indicator text. The canary sentences in
    the person's evidence only document the intent: they are never passed in, so on their own
    they could not fail."""
    for function, skip in ((FindResources.find, 1), (topic_query, 0)):
        parameters = list(inspect.signature(function).parameters)[skip:]
        hints = typing.get_type_hints(function)
        assert [hints[name] for name in parameters] == [Topic, Matrix, ContentLanguage]

    canaries = [
        resume_evidence(CANARY_RESUME_SENTENCE),
        conversation_evidence(CANARY_MESSAGE, concrete_example=example()),
    ]
    search = FakeWebSearch()
    cache = RecordingCache()

    for language in ContentLanguage:
        _find(_finder(search, cache=cache), matrix=fictitious_matrix(), language=language)

    for language, text in (
        (ContentLanguage.PT, "fictitious indicator a2 (pt)"),
        (ContentLanguage.EN, "fictitious indicator a2 (en)"),
    ):
        assert cache.get(CacheKey(query=text, language=language, area=Area.TECHNOLOGY))
    assert [key.query for key in cache.stored_keys] == [
        "fictitious indicator a2 (pt)",
        "fictitious indicator a2 (en)",
    ]

    assert [query.text for query in search.queries] == [
        "Fictitious indicator A2 (pt)",
        "Fictitious indicator A2 (en)",
    ]
    canary_words = {"canário", "ômega", "épsilon", "fictício"}
    for query in search.queries:
        assert not canary_words & set(query.text.casefold().split())
        for evidence in canaries:
            assert evidence.excerpt not in query.text


def test_rn607_1_topic_of_another_competency_is_a_programming_error() -> None:
    wrong = Topic(competency_id="COMP-FIC-B", indicator_id="IND-FIC-A-2", position=1)
    with pytest.raises(ValueError, match="IND-FIC-A-2"):
        _find(_finder(FakeWebSearch()), topic=wrong)


def test_rn607_1_topic_with_an_indicator_outside_the_matrix_is_a_programming_error() -> None:
    missing = Topic(competency_id="COMP-FIC-A", indicator_id="IND-FIC-Z-9", position=1)
    with pytest.raises(ValueError, match="IND-FIC-Z-9"):
        _find(_finder(FakeWebSearch()), topic=missing)


# ---------------------------------------------------------------- step 2

_HOSTS = st.sampled_from(
    [
        "example.org",
        "docs.example.org",
        "learn.example.test",
        "other.example.test",
        "unlisted.example.invalid",
        "example.org.example.invalid",
        "badexample.org",
    ]
)
_PATHS = st.sampled_from(["", "/", "/a", "/topic?x=1"])
_URLS = st.builds(lambda host, path: f"https://{host}{path}", _HOSTS, _PATHS)


@given(
    urls=st.lists(_URLS, max_size=12),
    redirects=st.dictionaries(_URLS, _URLS, max_size=6),
    language=st.sampled_from(list(ContentLanguage)),
)
def test_rn607_2_property_result_outside_the_list_never_becomes_a_resource(
    urls: list[str], redirects: dict[str, str], language: ContentLanguage
) -> None:
    """Even with a checker that accepts everything, and "redirects" anywhere, no resource has a
    domain outside the list for the plan's area and language."""
    checker = FakeChecker(final_url=redirects)
    finder = _finder(ScriptedSearch([_result(url) for url in urls]), checker)

    found = _find(finder, language=language)

    for resource in found.resources:
        assert domain_allowed(resource.domain, ALLOWED, area=Area.TECHNOLOGY, language=language)
    for url, _area, _language in checker.calls:
        host = url.split("://", 1)[1].split("/", 1)[0].split("?", 1)[0]
        assert domain_allowed(host, ALLOWED, area=Area.TECHNOLOGY, language=language)


def test_rn607_2_result_outside_the_list_is_not_even_checked() -> None:
    checker = FakeChecker()
    search = ScriptedSearch(
        [_result("https://unlisted.example.invalid/x"), _result("https://example.org/a")]
    )

    found = _find(_finder(search, checker))

    assert [call[0] for call in checker.calls] == ["https://example.org/a"]
    assert [resource.url for resource in found.resources] == ["https://example.org/a"]


def test_rn607_2_checker_called_with_the_matrix_area_and_the_plans_language() -> None:
    checker = FakeChecker()

    _find(_finder(ScriptedSearch(LISTED_RESULTS[:1]), checker), language=ContentLanguage.PT)

    assert checker.calls == [("https://example.org/a", Area.TECHNOLOGY, ContentLanguage.PT)]


# ---------------------------------------------------------------- step 4


def test_rn607_4_at_most_max_links_per_topic() -> None:
    checker = FakeChecker()

    found = _find(_finder(ScriptedSearch(LISTED_RESULTS), checker))

    assert len(found.resources) == MAX_LINKS_PER_TOPIC
    assert len(checker.calls) == MAX_LINKS_PER_TOPIC  # stops checking once the limit is reached


def test_rn607_4_checked_in_the_providers_order_until_the_limit() -> None:
    checker = FakeChecker(refused={"https://docs.example.org/b": RefusalReason.HTTP_ERROR})

    found = _find(_finder(ScriptedSearch(LISTED_RESULTS), checker))

    assert [call[0] for call in checker.calls] == [
        "https://example.org/a",
        "https://docs.example.org/b",
        "https://learn.example.test/c",
        "https://example.org/d",
    ]
    assert [resource.url for resource in found.resources] == [
        "https://example.org/a",
        "https://learn.example.test/c",
        "https://example.org/d",
    ]


def test_rn607_4_limit_comes_from_the_parameter() -> None:
    finder = FindResources(
        web_search=ScriptedSearch(LISTED_RESULTS),
        link_checker=FakeChecker(),
        cache=MemorySearchCache(),
        clock=FixedClock(),
        allowed_domains=ALLOWED,
        max_links_per_topic=1,
        search_cache_days=SEARCH_CACHE_DAYS,
    )

    assert [resource.url for resource in _find(finder).resources] == ["https://example.org/a"]


def test_rn607_4_resource_with_title_domain_and_lookup_date() -> None:
    checker = FakeChecker(
        final_url={"https://example.org/a": "https://docs.example.org/final"},
        titles={"https://example.org/a": "Verified page title"},
    )

    found = _find(
        _finder(ScriptedSearch(LISTED_RESULTS[:1]), checker, clock=FixedClock(TODAY)),
        language=ContentLanguage.EN,
    )

    assert found.resources == (
        Resource(
            url="https://docs.example.org/final",
            title="Verified page title",
            domain="docs.example.org",
            language=ContentLanguage.EN,
            accessed_on=TODAY,
        ),
    )


def test_rn607_4_same_final_page_appears_once() -> None:
    checker = FakeChecker(final_url={"https://example.org/d": "https://example.org/a"})
    search = ScriptedSearch(
        [_result("https://example.org/a"), _result("https://example.org/a"), LISTED_RESULTS[3]]
    )

    found = _find(_finder(search, checker))

    assert [resource.url for resource in found.resources] == ["https://example.org/a"]


def test_rn607_4_page_without_a_title_is_not_a_resource() -> None:
    checker = FakeChecker(titles={"https://example.org/a": ""})

    found = _find(_finder(ScriptedSearch(LISTED_RESULTS[:2]), checker))

    assert [resource.url for resource in found.resources] == ["https://docs.example.org/b"]


def test_rn607_4_provider_asked_for_more_results_than_the_limit() -> None:
    search = ScriptedSearch(LISTED_RESULTS)

    _find(_finder(search))

    assert search.queries[0].max_results >= MAX_LINKS_PER_TOPIC


# ---------------------------------------------------------------- step 6


def test_rn607_6_cache_reused_within_search_cache_days() -> None:
    search = ScriptedSearch(LISTED_RESULTS)
    clock = FixedClock(TODAY)
    finder = _finder(search, clock=clock)

    first = _find(finder)
    clock.current = TODAY + datetime.timedelta(days=SEARCH_CACHE_DAYS - 1)
    second = _find(finder)

    assert len(search.queries) == 1
    assert second == first
    assert all(resource.accessed_on == TODAY for resource in second.resources)


def test_rn607_6_cache_expires_after_search_cache_days() -> None:
    search = ScriptedSearch(LISTED_RESULTS)
    clock = FixedClock(TODAY)
    finder = _finder(search, clock=clock)

    _find(finder)
    later = TODAY + datetime.timedelta(days=SEARCH_CACHE_DAYS)
    clock.current = later
    found = _find(finder)

    assert len(search.queries) == 2
    assert all(resource.accessed_on == later for resource in found.resources)


def test_rn607_6_empty_result_is_also_cached() -> None:
    search = ScriptedSearch([_result("https://unlisted.example.invalid/x")])
    finder = _finder(search)

    assert _find(finder).resources == ()
    assert _find(finder).resources == ()
    assert len(search.queries) == 1


def test_rn607_6_cache_is_per_query_language_and_area() -> None:
    search = ScriptedSearch(LISTED_RESULTS)
    cache = MemorySearchCache()
    finder = _finder(search, cache=cache)

    _find(finder, language=ContentLanguage.EN)
    _find(finder, language=ContentLanguage.PT)
    _find(finder, topic=Topic(competency_id="COMP-FIC-A", indicator_id="IND-FIC-A-3", position=2))

    assert [(query.text, query.language) for query in search.queries] == [
        ("Fictitious indicator A2 (en)", "en"),
        ("Fictitious indicator A2 (pt)", "pt"),
        ("Fictitious indicator A3 (en)", "en"),
    ]
    key = CacheKey(
        query="fictitious indicator a2 (en)", language=ContentLanguage.EN, area=Area.TECHNOLOGY
    )
    assert cache.get(key) is not None


def test_rn607_6_cached_resource_from_a_domain_later_removed_from_the_list_is_dropped() -> None:
    """The cache never brings back a link the current list no longer allows (step 2)."""
    cache = MemorySearchCache()
    _find(_finder(ScriptedSearch(LISTED_RESULTS), cache=cache))
    narrower = AllowedDomainList(version="test-2", domains=(_entry("learn.example.test"),))
    search = ScriptedSearch(LISTED_RESULTS)

    found = _find(_finder(search, cache=cache, allowed=narrower))

    assert [resource.url for resource in found.resources] == ["https://learn.example.test/c"]
    assert search.queries == []


# ---------------------------------------------------------------- step 7


def test_rn607_7_topic_without_an_accepted_link_shows_no_verified_resource() -> None:
    """Until 07.24 the real checker refuses every link with INCOMPLETE_CHECK."""
    checker = FakeChecker(
        refused={result.url: RefusalReason.INCOMPLETE_CHECK for result in LISTED_RESULTS}
    )

    found = _find(_finder(ScriptedSearch(LISTED_RESULTS), checker))

    assert found.topic == TOPIC
    assert found.resources == ()
    assert found.no_verified_resource is True


def test_rn607_7_topic_with_an_accepted_link_has_a_verified_resource() -> None:
    found = _find(_finder(ScriptedSearch(LISTED_RESULTS)))

    assert found.no_verified_resource is False


# ---------------------------------------------------------------- RN-105


@pytest.mark.parametrize(
    ("language", "search_language", "query"),
    [
        (ContentLanguage.PT, "pt", "Fictitious indicator A2 (pt)"),
        (ContentLanguage.EN, "en", "Fictitious indicator A2 (en)"),
    ],
)
def test_rn105_resources_in_the_plans_language(
    language: ContentLanguage, search_language: str, query: str
) -> None:
    search = ScriptedSearch(LISTED_RESULTS)
    checker = FakeChecker()

    found = _find(_finder(search, checker), language=language)

    assert [(q.text, q.language) for q in search.queries] == [(query, search_language)]
    assert {call[2] for call in checker.calls} == {language}
    assert found.resources
    assert {resource.language for resource in found.resources} == {language}


# ---------------------------------------------------------------- construction


@pytest.mark.parametrize(
    ("name", "value"),
    [("max_links_per_topic", 0), ("search_cache_days", 0), ("max_search_results", 0)],
)
def test_rn607_invalid_limits_fail_at_construction(name: str, value: int) -> None:
    arguments: dict[str, object] = {
        "web_search": FakeWebSearch(),
        "link_checker": FakeChecker(),
        "cache": MemorySearchCache(),
        "clock": FixedClock(),
        "allowed_domains": ALLOWED,
        "max_links_per_topic": MAX_LINKS_PER_TOPIC,
        "search_cache_days": SEARCH_CACHE_DAYS,
        name: value,
    }
    with pytest.raises(ValueError, match=name):
        FindResources(**arguments)  # type: ignore[arg-type]
