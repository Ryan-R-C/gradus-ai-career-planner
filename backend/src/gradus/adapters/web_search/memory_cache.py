"""In-memory search cache (RN-607, step 6; task 07.25).

Lives as long as the process; task 08.13 replaces it with PostgreSQL. It keeps only resources
from the matrix-built query (no data about the person) and never logs.
"""

from gradus.ports.search_cache import CachedSearch, CacheKey


class MemorySearchCache:
    """`SearchCache` in a dictionary. The use case decides whether an entry is too old."""

    def __init__(self) -> None:
        self._entries: dict[CacheKey, CachedSearch] = {}

    def get(self, key: CacheKey) -> CachedSearch | None:
        """RN-607, step 6: the stored entry, or None."""
        return self._entries.get(key)

    def put(self, key: CacheKey, entry: CachedSearch) -> None:
        """RN-607, step 6: stores the entry, an empty result included."""
        self._entries[key] = entry
