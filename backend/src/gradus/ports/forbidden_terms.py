"""Port for the forbidden terms list (RN-808, RN-607 step 5, RN-605, RN-610; RN-908)."""

from typing import Protocol

from gradus.domain.safeguards import ForbiddenTermList


class InvalidForbiddenTerms(RuntimeError):
    """The list file is missing or fails validation; the message names the file and the problems.

    It lives in the port, not in the adapter, so use cases can handle it. No generated text is
    checked against an invalid list: an invalid list never becomes an empty one.
    """


class ForbiddenTerms(Protocol):
    """The hand-maintained list of `data/forbidden_terms.yaml`, already validated."""

    def load(self) -> ForbiddenTermList:
        """RN-808: the list for pt and en, with the version each evaluation run records (RN-908).

        Raises `InvalidForbiddenTerms` when the file is missing or invalid.
        """
        ...
