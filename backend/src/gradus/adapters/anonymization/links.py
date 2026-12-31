"""Links of the resume and the messages: where they are, their `[LINK_n]` number and their kind
(RN-206, RN-204, RN-803; task 04.10; stage 4, decisions 7 and 10).

Pass 1 of the anonymizer (`presidio_anonymizer`) uses `find_links` and `link_number`, so that a URL
is replaced whole, before anything else, and a name inside it disappears with it (decision 7).

What counts as a URL (`find_links`):

- with a scheme (`https://...`, `ftp://...`);
- starting with `www.`;
- without either, written as `host.tld/path` (`code.example.org/name`): the same form the final
  check refuses (decision 8), so pass 1 replaces everything that check would find there. A word
  with dots and no slash ("Node.js", "ASP.NET", "example.org"), a version ("3.12/3.13") and an
  email are not links. A technology name followed by a slash ("Node.js/React") is, on the safe
  side, like in the final check.

Trailing sentence punctuation (`.`, `,`, `)` without its `(` and so on) is left out of the link.

What counts as the same URL (`link_number`): only the case of the scheme and of the host and one
trailing slash are ignored (`https://Code.Example.org/name/` is `https://code.example.org/name`).
Nothing more aggressive: the path keeps its case, `http` and `https` differ, `www.` is not dropped,
a URL with a scheme differs from the same one without, and the query and fragment count. The form
first seen is the one kept in the context.

The kind (`link_kind`) comes from the link's host and the table of `data/proof_domains.yaml`
(`proof_domains.py`), through `domain.proofs.classify_link`. The port's context keeps only the
URLs (`AnonymizationContext.links`), so the kind is derived from `context.link_url(n)` when needed;
nothing about the kind is kept in the anonymized text.

Nothing here logs or writes anything (RN-804, RN-208).
"""

import re
from typing import Final

from gradus.domain.models import PublicProofKind
from gradus.domain.proofs import ProofDomainTable, classify_link

__all__ = ["find_links", "link_host", "link_kind", "link_number"]

_NOT_IN_URL: Final = r"[^\s<>\"']"

LINK: Final = re.compile(
    "|".join(
        (
            # with a scheme
            rf"\b[a-z][a-z0-9+.-]*://{_NOT_IN_URL}+",
            # starting with www.
            rf"\bwww\.{_NOT_IN_URL}+",
            # without a scheme: host.tld/path, the same prefix the final check refuses
            rf"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{{2,}}/{_NOT_IN_URL}*",
        )
    ),
    re.IGNORECASE,
)
"""RN-206: a URL with a scheme, starting with `www.` or written as `host.tld/path`."""

_TRAILING: Final = ".,;:!?)]}>'\""
"""Punctuation that ends a sentence after a URL rather than belonging to it."""

_PARTS: Final = re.compile(
    r"(?P<scheme>[a-z][a-z0-9+.-]*://)?(?P<authority>[^/?#]*)(?P<rest>.*)",
    re.IGNORECASE | re.DOTALL,
)
"""A link split into its scheme (optional), authority (user, host, port) and the rest."""


def _strip_trailing(text: str, start: int, end: int) -> int:
    while end > start + 1 and text[end - 1] in _TRAILING:
        closing = text[end - 1]
        if closing == ")" and text.count("(", start, end) >= text.count(")", start, end):
            break
        end -= 1
    return end


def find_links(text: str) -> list[tuple[int, int]]:
    """RN-206: the `(start, end)` of each URL of `text`, in order, without trailing punctuation."""
    return [
        (match.start(), _strip_trailing(text, match.start(), match.end()))
        for match in LINK.finditer(text)
    ]


def _lower_ascii(text: str) -> str:
    """Lowercase only ASCII text: Unicode case folding turns some letters into ASCII ones."""
    return text.lower() if text.isascii() else text


def _same_url_key(url: str) -> str:
    """RN-206: the URL with the scheme and host in lowercase and without one trailing slash."""
    parts = _PARTS.fullmatch(url)
    if parts is None:  # pragma: no cover - the pattern matches any text
        return url
    scheme = (parts["scheme"] or "").lower()
    user, at, host = parts["authority"].rpartition("@")
    rest = parts["rest"].removesuffix("/")
    return f"{scheme}{user}{at}{_lower_ascii(host)}{rest}"


def link_number(url: str, links: list[str]) -> int:
    """RN-206: the session number of `url`; a new URL gets the next number and is appended.

    `links[n - 1]` is the URL of `[LINK_n]`, as in `AnonymizationContext.links`. A URL that is
    the same as one already there (same scheme and host ignoring case, same path, query and
    fragment, ignoring one trailing slash) keeps that number.
    """
    key = _same_url_key(url)
    for number, seen in enumerate(links, start=1):
        if _same_url_key(seen) == key:
            return number
    links.append(url)
    return len(links)


def link_host(url: str) -> str:
    """RN-206: the host of a link found by `find_links`, without user, password or port, in
    lowercase when it is ASCII."""
    authority = _PARTS.fullmatch(url)
    raw = "" if authority is None else authority["authority"]
    host = raw.rpartition("@")[2].partition(":")[0]
    return _lower_ascii(host)


def link_kind(url: str, table: ProofDomainTable) -> PublicProofKind:
    """RN-206 (decision 10): the kind of the link by its host and the table; OTHER outside it."""
    return classify_link(link_host(url), table)
