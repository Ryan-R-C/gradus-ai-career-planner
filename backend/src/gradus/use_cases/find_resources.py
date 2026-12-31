"""Resources of a study topic (RN-607 steps 1, 2, 4, 6 and 7; RN-105; task 07.25).

For one `Topic`, the code:

1. builds the query only from the matrix: the text of the indicator the topic came from (answer
   to Q-07-2 (c), issue #8), in the plan's language (RN-105). Nothing about the person (resume,
   conversation, evidence) is an input of this use case, so nothing of theirs can reach the
   query (RN-607, step 1);
2. drops every result whose host is not listed for the matrix area and the plan's language
   (RN-607, step 2), before any request to it;
3. checks the remaining results with the `LinkChecker`, in the provider's order, until
   `MAX_LINKS_PER_TOPIC` are accepted (RN-607, steps 3 and 4);
4. records the lookup date through the `Clock` port (RN-607, step 4);
5. keeps the final result, an empty one included, in the `SearchCache` for `SEARCH_CACHE_DAYS`
   days (RN-607, step 6).

A topic that ends with no accepted link shows "no verified resource" (RN-607, step 7; text key
`plan.no_verified_resource`). Nothing here logs: a URL or a query can say something about the
plan, and logs hold only IDs and metrics (RN-804).
"""

from dataclasses import dataclass
from datetime import date
from typing import Final
from urllib.parse import urlsplit

from gradus.domain.models import Area, ContentLanguage, Matrix, Resource, Topic
from gradus.domain.resources import AllowedDomainList, domain_allowed
from gradus.ports.clock import Clock
from gradus.ports.link_checker import LinkChecker, VerifiedLink
from gradus.ports.search_cache import CachedSearch, CacheKey, SearchCache
from gradus.ports.web_search import SearchLanguage, WebSearch

DEFAULT_MAX_SEARCH_RESULTS: Final = 10
"""How many raw results the provider is asked for, so that results outside the list or refused
by the checker still leave room for `MAX_LINKS_PER_TOPIC` links. A technical choice of task
07.25 (cost of each search and of each check), recorded in its entry of
docs/plan/stage-07-plan.md; not a section 13 parameter. ADR 0005 covers only the checker's
limits, not this one."""

_SEARCH_LANGUAGE: Final[dict[ContentLanguage, SearchLanguage]] = {
    ContentLanguage.PT: "pt",
    ContentLanguage.EN: "en",
}


@dataclass(frozen=True, slots=True, kw_only=True)
class TopicResources:
    """RN-607, steps 4 and 7: the topic and its accepted resources, at most
    `MAX_LINKS_PER_TOPIC`, in the provider's order."""

    topic: Topic
    resources: tuple[Resource, ...]

    @property
    def no_verified_resource(self) -> bool:
        """RN-607, step 7: the topic shows the note "no verified resource"."""
        return not self.resources


class FindResources:
    """Finds the resources of each study topic (RN-607; task 07.25).

    The limits come from `config.Parameters` through whoever composes the application;
    `allowed_domains` is the list already loaded through the `AllowedDomains` port.

    The final result is cached even when it is empty because checks failed for a temporary
    reason (provider error, timeout, network error, `INCOMPLETE_CHECK`); whether such a search
    should be cached is rule question #112, and the behavior stays as it is until the answer.
    """

    def __init__(
        self,
        *,
        web_search: WebSearch,
        link_checker: LinkChecker,
        cache: SearchCache,
        clock: Clock,
        allowed_domains: AllowedDomainList,
        max_links_per_topic: int,
        search_cache_days: int,
        max_search_results: int = DEFAULT_MAX_SEARCH_RESULTS,
    ) -> None:
        for name, value in (
            ("max_links_per_topic", max_links_per_topic),
            ("search_cache_days", search_cache_days),
            ("max_search_results", max_search_results),
        ):
            if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                raise ValueError(f"{name} must be an integer of at least 1, got {value!r}")
        self._search = web_search
        self._checker = link_checker
        self._cache = cache
        self._clock = clock
        self._allowed = allowed_domains
        self._max_links = max_links_per_topic
        self._cache_days = search_cache_days
        self._max_results = max_search_results

    def find(self, topic: Topic, *, matrix: Matrix, language: ContentLanguage) -> TopicResources:
        """RN-607, steps 1, 2, 4, 6 and 7, and RN-105: the topic's resources in `language`.

        `matrix` is the plan's target matrix, whose area selects the allowed domains; `language`
        is the plan's (`Plan.language`). A topic whose indicator is not in the matrix, or is
        in another competency, is a programming error upstream (07.17) and raises `ValueError`.
        """
        language = ContentLanguage(language)
        query = topic_query(topic, matrix, language)
        key = CacheKey(query=_normalize(query), language=language, area=matrix.area)
        today = self._clock.today()
        cached = self._cache.get(key)
        if cached is not None and _fresh(cached.stored_on, today, self._cache_days):
            resources = self._still_allowed(cached.resources, matrix.area, language)
            return TopicResources(topic=topic, resources=resources)
        resources = self._look_up(query, matrix.area, language, today)
        self._cache.put(key, CachedSearch(resources=resources, stored_on=today))
        return TopicResources(topic=topic, resources=resources)

    def _look_up(
        self, query: str, area: Area, language: ContentLanguage, today: date
    ) -> tuple[Resource, ...]:
        """RN-607, steps 2 to 4: filter by the list, then check in order until the limit.

        The result, empty or not, is cached by `find`, including links refused for a temporary
        reason (rule question #112).
        """
        results = self._search.search(query, _SEARCH_LANGUAGE[language], self._max_results)
        accepted: list[Resource] = []
        seen: set[str] = set()
        for result in results:
            if len(accepted) == self._max_links:
                break
            if result.url in seen or not self._allowed_url(result.url, area, language):
                continue
            seen.add(result.url)
            checked = self._checker.check(result.url, area=area, language=language)
            if not isinstance(checked, VerifiedLink):
                continue
            resource = _resource(checked, language, today)
            if resource is None or any(r.url == resource.url for r in accepted):
                continue
            if not self._allowed_url(resource.url, area, language):
                continue
            accepted.append(resource)
        return tuple(accepted)

    def _allowed_url(self, url: str, area: Area, language: ContentLanguage) -> bool:
        """RN-607, step 2: the URL's host is listed for the area and the language."""
        host = _host(url)
        return host is not None and domain_allowed(
            host, self._allowed, area=area, language=language
        )

    def _still_allowed(
        self, resources: tuple[Resource, ...], area: Area, language: ContentLanguage
    ) -> tuple[Resource, ...]:
        """RN-607, steps 2 and 6: a cached resource whose domain left the list (or whose
        language or area no longer match) is not shown, and the limit still holds."""
        kept = (
            resource
            for resource in resources
            if resource.language == language and self._allowed_url(resource.url, area, language)
        )
        return tuple(kept)[: self._max_links]


def topic_query(topic: Topic, matrix: Matrix, language: ContentLanguage) -> str:
    """RN-607, step 1, and RN-105: the query is the text of the topic's indicator in the
    plan's language (Q-07-2 (c), issue #8). Only matrix fields go in.
    """
    located = matrix.locate_indicator(topic.indicator_id)
    if located is None:
        raise ValueError(f"indicator {topic.indicator_id!r} is not in matrix {matrix.id!r}")
    competency, level = located
    if competency.id != topic.competency_id:
        raise ValueError(
            f"indicator {topic.indicator_id!r} belongs to {competency.id!r}, "
            f"not to the topic's competency {topic.competency_id!r}"
        )
    indicator = next(i for i in competency.indicators[level] if i.id == topic.indicator_id)
    return indicator.text.pt if language is ContentLanguage.PT else indicator.text.en


def _normalize(query: str) -> str:
    """RN-607, step 6: the cache key ignores case and repeated whitespace."""
    return " ".join(query.split()).casefold()


def _fresh(stored_on: date, today: date, cache_days: int) -> bool:
    """RN-607, step 6: an entry is reused while it is younger than `SEARCH_CACHE_DAYS` days.

    Stored on day D, it is reused up to day D + `SEARCH_CACHE_DAYS` - 1 and searched again from
    day D + `SEARCH_CACHE_DAYS`. A date in the future (the clock went back) is not trusted.
    """
    age = (today - stored_on).days
    return 0 <= age < cache_days


def _host(url: str) -> str | None:
    try:
        return urlsplit(url).hostname
    except ValueError:
        return None


def _resource(link: VerifiedLink, language: ContentLanguage, today: date) -> Resource | None:
    """RN-607, step 4: the resource with the page's title, the final URL's domain and today's
    date; None when the page has no title or the address is not a valid resource URL."""
    host = _host(link.url)
    if host is None or not link.title.strip():
        return None
    try:
        return Resource(
            url=link.url, title=link.title, domain=host, language=language, accessed_on=today
        )
    except ValueError:
        return None
