"""Port for the check of a link before it is shown (RN-607, step 3; task 07.23).

A search result only becomes a resource after the checker opens the page: it must respond
successfully, following redirects only within allowed domains, be in the plan's language and
have a key term of the topic in the title or the start of the text. The checker answers with
the page it verified or with the reason it refused the link; a refusal is never an exception,
so a broken page only removes one link (RN-607, step 7).
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from gradus.domain.models import Area, ContentLanguage


class RefusalReason(StrEnum):
    """RN-607, step 3: why a link is not shown, counted without the URL (RN-804).

    TIMEOUT: the whole check, redirects included, went past its total time. UNREADABLE_PAGE:
    handling the response failed in an unexpected way; the error's message is not kept.

    INCOMPLETE_CHECK refuses a page that passed every check the checker already runs: until
    task 07.24 adds the language and key term checks, no link is accepted, because RN-607 allows
    none to appear without the three checks.
    """

    INVALID_URL = "INVALID_URL"
    NOT_HTTPS = "NOT_HTTPS"
    DOMAIN_NOT_ALLOWED = "DOMAIN_NOT_ALLOWED"
    REDIRECT_NOT_ALLOWED = "REDIRECT_NOT_ALLOWED"
    TOO_MANY_REDIRECTS = "TOO_MANY_REDIRECTS"
    HTTP_ERROR = "HTTP_ERROR"
    NETWORK_ERROR = "NETWORK_ERROR"
    TIMEOUT = "TIMEOUT"
    NOT_HTML = "NOT_HTML"
    UNREADABLE_PAGE = "UNREADABLE_PAGE"
    INCOMPLETE_CHECK = "INCOMPLETE_CHECK"


@dataclass(frozen=True, slots=True)
class Refusal:
    """RN-607, step 3: the link is not shown, for `reason`."""

    reason: RefusalReason


@dataclass(frozen=True, slots=True, kw_only=True)
class VerifiedLink:
    """RN-607, step 3: a page that passed every check.

    `url` is the final address, after the redirects; `title` is the page's `<title>` and
    `text_start` the start of its visible text, both with the whitespace collapsed.
    """

    url: str
    title: str
    text_start: str


class LinkChecker(Protocol):
    """Opens a search result's page and decides whether it may be shown (RN-607, step 3)."""

    def check(self, url: str, *, area: Area, language: ContentLanguage) -> VerifiedLink | Refusal:
        """RN-607, step 3: the verified page, or the refusal with its reason.

        `area` and `language` are the plan's: every address on the way, the first one included,
        must be listed for them (RN-607, step 2).
        """
        ...
