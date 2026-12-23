"""Port for the list of allowed domains of web search (RN-607, step 2; RN-908)."""

from typing import Protocol

from gradus.domain.resources import AllowedDomainList


class InvalidAllowedDomains(RuntimeError):
    """The list file is missing or fails validation; the message names the file and the problems.

    It lives in the port, not in the adapter, so use cases can handle it. No search runs without
    a valid list: an invalid list never becomes an empty one.
    """


class AllowedDomains(Protocol):
    """The hand-maintained list of `data/allowed_domains.yaml`, already validated."""

    def load(self) -> AllowedDomainList:
        """RN-607, step 2: the list, with the version each evaluation run records (RN-908).

        Raises `InvalidAllowedDomains` when the file is missing or invalid.
        """
        ...
