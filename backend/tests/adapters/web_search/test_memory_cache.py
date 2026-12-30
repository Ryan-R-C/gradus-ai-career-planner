"""In-memory search cache (RN-607, step 6; task 07.25). Only reserved names in the URLs."""

import datetime

from gradus.adapters.web_search.memory_cache import MemorySearchCache
from gradus.domain.models import Area, ContentLanguage, Resource
from gradus.ports.search_cache import CachedSearch, CacheKey, SearchCache

KEY = CacheKey(query="fictitious query", language=ContentLanguage.EN, area=Area.TECHNOLOGY)
RESOURCE = Resource(
    url="https://example.org/a",
    title="Page title",
    domain="example.org",
    language=ContentLanguage.EN,
    accessed_on=datetime.date(2026, 12, 30),
)


def test_rn607_6_memory_cache_returns_what_was_stored() -> None:
    cache: SearchCache = MemorySearchCache()
    entry = CachedSearch(resources=(RESOURCE,), stored_on=datetime.date(2026, 12, 30))

    assert cache.get(KEY) is None
    cache.put(KEY, entry)

    assert cache.get(KEY) == entry


def test_rn607_6_memory_cache_keeps_an_empty_result() -> None:
    cache = MemorySearchCache()
    entry = CachedSearch(resources=(), stored_on=datetime.date(2026, 12, 30))

    cache.put(KEY, entry)

    assert cache.get(KEY) == entry


def test_rn607_6_memory_cache_separates_language_and_area() -> None:
    cache = MemorySearchCache()
    cache.put(KEY, CachedSearch(resources=(RESOURCE,), stored_on=datetime.date(2026, 12, 30)))

    assert cache.get(CacheKey(query=KEY.query, language=ContentLanguage.PT, area=KEY.area)) is None
    assert cache.get(CacheKey(query=KEY.query, language=KEY.language, area=Area.NURSING)) is None


def test_rn607_6_memory_cache_replaces_an_entry() -> None:
    cache = MemorySearchCache()
    cache.put(KEY, CachedSearch(resources=(RESOURCE,), stored_on=datetime.date(2026, 12, 1)))
    newer = CachedSearch(resources=(), stored_on=datetime.date(2026, 12, 30))

    cache.put(KEY, newer)

    assert cache.get(KEY) == newer
