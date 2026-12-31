"""Links of the resume and the messages: where they are, their `[LINK_n]` number and their kind
(RN-206, RN-204, RN-803; task 04.10; stage 4, decisions 7 and 10).

Pass 1 of the anonymizer (`presidio_anonymizer`) uses `find_links` and `link_number`, so that a URL
is replaced whole, before anything else, and a name inside it disappears with it (decision 7).

What counts as a URL (`find_links`):

- with a scheme (`https://...`, `ftp://...`);
- starting with `www.`;
- without either, written as `host.tld` followed by a path, a query, a fragment or a port
  (`code.example.org/name`, `joão.example.org/x`, `example.org?tab=1`, `example.org:8080`): the
  same form the final check refuses (decision 8), so pass 1 replaces everything that check would
  find there. Host labels may have accents and `_`. A word with dots alone ("Node.js",
  "ASP.NET"), a version ("3.12/3.13") and an email are not links. A bare domain with nothing
  after the TLD ("name.example.com.br") is not a link for now: whether it is a URL is rule
  question #133. A technology name followed by a slash ("Node.js/React") is, on the safe
  side, like in the final check.

Trailing sentence punctuation (`.`, `,`, `)` without its `(` and so on) is left out of the link.

What counts as the same URL (`link_number`): only the case of the scheme and of the host and one
trailing slash are ignored (`https://Code.Example.org/name/` is `https://code.example.org/name`).
Nothing more aggressive: the path keeps its case, `http` and `https` differ, `www.` is not dropped,
a URL with a scheme differs from the same one without, and the query and fragment count. The form
first seen is the one kept in the context.

The kind comes from the link's host and the table of `data/proof_domains.yaml`
(`proof_domains.py`), through the pure `domain.proofs.classify_url`. The port's context keeps only
the URLs (`AnonymizationContext.links`), so the kind is derived from `context.link_url(n)` when
needed (task 05.8, with the table handed by the composition root); nothing about the kind is kept
in the anonymized text.

Nothing here logs or writes anything (RN-804, RN-208).
"""

import re
from typing import Final

__all__ = ["find_links", "link_number"]

_NOT_IN_URL: Final = r"[^\s<>\"']"

_HOST: Final = r"(?<![\w.-])[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,}"
"""A dotted host whose labels are Unicode letters, digits, `_` or `-` ("joão.example.org",
"meu_site.example.org") and whose last label has only letters. The lookbehind keeps a match from
starting inside a word or a label, so no part of an accented label is left outside the link. A
`/` or `@` before it does not stop it (a host after a path or an at sign is still replaced)."""

_AFTER_HOST: Final = r"(?:/|[?#](?=\S)|:\d{1,5}(?!\d))"
"""What makes a dotted host a link without a scheme: a path, a query or fragment that is not just
a sentence's `?`, or a port (as in `domain/safeguards.py`, RN-607 step 5)."""

LINK: Final = re.compile(
    "|".join(
        (
            # with a scheme
            rf"\b[a-z][a-z0-9+.-]*://{_NOT_IN_URL}+",
            # starting with www.
            rf"\bwww\.{_NOT_IN_URL}+",
            # without a scheme: host.tld followed by a path, a query, a fragment or a port, the
            # same prefix the final check refuses
            rf"{_HOST}{_AFTER_HOST}{_NOT_IN_URL}*",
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
"""A link split into its scheme (optional), authority (user, host, port) and the rest (the host is
read for the kind by `domain.proofs.link_host`)."""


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
