"""Port for the cache of web search results (RN-607, step 6; task 07.25).

The cache keeps the final result of a topic's search, the accepted resources with their lookup
date or an empty result, per normalized query, plan language and matrix area. Whether an entry
is still valid (`SEARCH_CACHE_DAYS`) is decided by the use case, not by the adapter. In memory in
stage 7 (`adapters/web_search/memory_cache.py`); in PostgreSQL in task 08.13.
"""

from dataclasses import dataclass
from datetime import date
from typing import Protocol

from gradus.domain.models import Area, ContentLanguage, Resource


@dataclass(frozen=True, slots=True, kw_only=True)
class CacheKey:
    """RN-607, step 6: the normalized query (built only from the matrix, step 1), the plan's
    language and the matrix area. Nothing in it comes from the person."""

    query: str
    language: ContentLanguage
    area: Area


@dataclass(frozen=True, slots=True, kw_only=True)
class CachedSearch:
    """RN-607, step 6: the accepted resources (possibly none) and the date they were stored."""

    resources: tuple[Resource, ...]
    stored_on: date


class SearchCache(Protocol):
    """Stores and returns the last result of each search."""

    def get(self, key: CacheKey) -> CachedSearch | None:
        """The stored entry for `key`, whatever its age, or None."""
        ...

    def put(self, key: CacheKey, entry: CachedSearch) -> None:
        """Stores `entry` for `key`, replacing any earlier one."""
        ...
