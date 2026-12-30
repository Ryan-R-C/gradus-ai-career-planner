"""HTTP link checker (RN-607, step 3; task 07.23; ADR 0005).

`HttpChecker` opens a search result's page through an injectable `HttpTransport`:

- only `https`, on the default port, without user name or password in the URL;
- every address on the way, the first one included, listed in the allowed domains for the plan's
  area and language (`domain_allowed`, RN-607 step 2);
- redirects followed one by one, never automatically, up to `max_redirects`;
- only a 2xx status at the end, and an HTML page;
- at most `max_bytes` read per response, in chunks, with `timeout_seconds` per socket operation
  and `total_timeout_seconds` for the whole check, redirects included, on a monotonic clock;
- `<title>` and the visible text read with `html.parser` (script, style, template, noscript and
  title text left out of the visible text).

The checks of the page's language and of the topic's key terms are task 07.24. Until then,
`check` refuses every link with `INCOMPLETE_CHECK`: no link is shown without the three checks of
RN-607. Nothing here logs: a URL can say something about the topic, and logs hold only IDs and
metrics (RN-804).
"""

import codecs
import http.client
import ssl
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Final, Protocol, cast
from urllib.parse import SplitResult, urljoin, urlsplit

from gradus.domain.models import Area, ContentLanguage
from gradus.domain.resources import AllowedDomainList, domain_allowed
from gradus.ports.link_checker import Refusal, RefusalReason, VerifiedLink

DEFAULT_USER_AGENT: Final = "Mozilla/5.0 (compatible; link-checker/1.0)"
"""Generic: no person's data, no author's name or address (CLAUDE.md, golden rule 3)."""

DEFAULT_MAX_REDIRECTS: Final = 5
DEFAULT_MAX_BYTES: Final = 256 * 1024
DEFAULT_TIMEOUT_SECONDS: Final = 10.0
DEFAULT_TOTAL_TIMEOUT_SECONDS: Final = 30.0
"""Adapter limits, not section 13 parameters (ADR 0005)."""

_REDIRECT_STATUSES: Final = frozenset({301, 302, 303, 307, 308})
_HTML_TYPES: Final = frozenset({"text/html", "application/xhtml+xml"})
_ACCEPT: Final = "text/html,application/xhtml+xml;q=0.9"
_ACCEPT_LANGUAGE: Final[Mapping[ContentLanguage, str]] = {
    ContentLanguage.PT: "pt-BR,pt;q=0.9",
    ContentLanguage.EN: "en",
}
_HTTPS_PORT: Final = 443
_CHUNK_BYTES: Final = 16 * 1024

Monotonic = Callable[[], float]
"""A monotonic clock in seconds, `time.monotonic` by default; the tests pass a fake one."""


class TransportError(Exception):
    """The request did not get a response: DNS, connection, TLS, timeout or protocol error."""


class TransportTimeout(TransportError):
    """The total deadline of the check passed before the response was read."""


@dataclass(frozen=True, slots=True)
class HttpResponse:
    """One response as the transport received it, without following any redirect.

    `body` holds at most the bytes the checker asked for.
    """

    status: int
    headers: Mapping[str, str]
    body: bytes


class HttpTransport(Protocol):
    """One GET request, with no redirect followed and the reading limited to `max_bytes`."""

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        max_bytes: int,
        timeout: float,
        deadline: float,
        monotonic: Monotonic,
    ) -> HttpResponse:
        """Returns the response, whatever its status; raises `TransportError` without one.

        `timeout` applies to each socket operation; `deadline` is the instant, on the checker's
        `monotonic` clock (passed in, so the two never differ), after which the transport stops
        reading and raises `TransportTimeout`.
        """
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class FetchedPage:
    """A page that responded with 2xx through allowed addresses only, before the content checks
    of task 07.24. `url` is the final address."""

    url: str
    title: str
    text_start: str


class HttpChecker:
    """`LinkChecker` over HTTP (RN-607, step 3)."""

    def __init__(
        self,
        allowed: AllowedDomainList,
        *,
        transport: HttpTransport | None = None,
        max_redirects: int = DEFAULT_MAX_REDIRECTS,
        max_bytes: int = DEFAULT_MAX_BYTES,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        total_timeout_seconds: float = DEFAULT_TOTAL_TIMEOUT_SECONDS,
        user_agent: str = DEFAULT_USER_AGENT,
        monotonic: Monotonic = time.monotonic,
    ) -> None:
        if max_redirects < 0:
            raise ValueError(f"max_redirects must be 0 or more, got {max_redirects}")
        if max_bytes < 1:
            raise ValueError(f"max_bytes must be at least 1, got {max_bytes}")
        if timeout_seconds <= 0:
            raise ValueError(f"timeout_seconds must be above 0, got {timeout_seconds}")
        if total_timeout_seconds <= 0:
            raise ValueError(f"total_timeout_seconds must be above 0, got {total_timeout_seconds}")
        self._allowed = allowed
        self._transport: HttpTransport = transport if transport is not None else UrllibTransport()
        self._total_timeout = total_timeout_seconds
        self._monotonic = monotonic
        self._max_redirects = max_redirects
        self._max_bytes = max_bytes
        self._timeout = timeout_seconds
        self._user_agent = user_agent

    def check(self, url: str, *, area: Area, language: ContentLanguage) -> VerifiedLink | Refusal:
        """RN-607, step 3. Until task 07.24, a page that passes `fetch` is still refused with
        `INCOMPLETE_CHECK`: the language and key term checks do not exist yet."""
        page = self.fetch(url, area=area, language=language)
        if isinstance(page, Refusal):
            return page
        return Refusal(RefusalReason.INCOMPLETE_CHECK)

    def fetch(self, url: str, *, area: Area, language: ContentLanguage) -> FetchedPage | Refusal:
        """RN-607, step 3: the page at the end of the redirects, or the first reason to refuse.

        Each address is checked before it is requested, so no request goes to a host outside the
        list or over plain HTTP. Nothing a page sends raises: an unexpected error while what the
        page sent is handled (headers, decoding, parsing) becomes `UNREADABLE_PAGE`, without its
        message. Programming errors anywhere else still raise.
        """
        deadline = self._monotonic() + self._total_timeout
        refusal = self._refuse_address(url, area, language, RefusalReason.DOMAIN_NOT_ALLOWED)
        if refusal is not None:
            return refusal
        headers = {
            "User-Agent": self._user_agent,
            "Accept": _ACCEPT,
            "Accept-Language": _ACCEPT_LANGUAGE[language],
        }
        current = url
        for hop in range(self._max_redirects + 1):
            remaining = deadline - self._monotonic()
            if remaining <= 0:
                return Refusal(RefusalReason.TIMEOUT)
            try:
                response = self._transport.get(
                    current,
                    headers=headers,
                    max_bytes=self._max_bytes,
                    timeout=min(self._timeout, remaining),
                    deadline=deadline,
                    monotonic=self._monotonic,
                )
            except TransportTimeout:
                return Refusal(RefusalReason.TIMEOUT)
            except TransportError:
                return Refusal(RefusalReason.NETWORK_ERROR)
            if self._monotonic() >= deadline:
                return Refusal(RefusalReason.TIMEOUT)
            if response.status in _REDIRECT_STATUSES:
                try:
                    location = _header(response.headers, "Location")
                except Exception:
                    return Refusal(RefusalReason.UNREADABLE_PAGE)
                if not location:
                    return Refusal(RefusalReason.HTTP_ERROR)
                if hop == self._max_redirects:
                    return Refusal(RefusalReason.TOO_MANY_REDIRECTS)
                try:
                    current = urljoin(current, location.strip())
                except ValueError:
                    return Refusal(RefusalReason.INVALID_URL)
                refusal = self._refuse_address(
                    current, area, language, RefusalReason.REDIRECT_NOT_ALLOWED
                )
                if refusal is not None:
                    return refusal
                continue
            if not 200 <= response.status < 300:
                return Refusal(RefusalReason.HTTP_ERROR)
            try:
                return self._page(current, response)
            except Exception:
                return Refusal(RefusalReason.UNREADABLE_PAGE)
        raise AssertionError("unreachable: the last hop returns")  # pragma: no cover

    def _page(self, url: str, response: HttpResponse) -> FetchedPage | Refusal:
        """What the page sent: its type, decoding and parsing. The caller turns any error here
        into `UNREADABLE_PAGE`."""
        content_type = _header(response.headers, "Content-Type") or ""
        if content_type.strip() and _media_type(content_type) not in _HTML_TYPES:
            return Refusal(RefusalReason.NOT_HTML)
        title, text = extract_page(response.body[: self._max_bytes], content_type)
        return FetchedPage(url=url, title=title, text_start=text)

    def _refuse_address(
        self, url: str, area: Area, language: ContentLanguage, domain_refusal: RefusalReason
    ) -> Refusal | None:
        parts = _split(url)
        if isinstance(parts, Refusal):
            return parts
        host = parts.hostname or ""
        if not domain_allowed(host, self._allowed, area=area, language=language):
            return Refusal(domain_refusal)
        return None


def _split(url: str) -> SplitResult | Refusal:
    """Only `https`, a host, the default port and no credentials in the URL."""
    if not url or any(char.isspace() or not char.isprintable() for char in url):
        return Refusal(RefusalReason.INVALID_URL)
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return Refusal(RefusalReason.INVALID_URL)
    if parts.scheme != "https":
        return Refusal(RefusalReason.NOT_HTTPS)
    if not parts.hostname or parts.username is not None or parts.password is not None:
        return Refusal(RefusalReason.INVALID_URL)
    if port not in (None, _HTTPS_PORT):
        return Refusal(RefusalReason.INVALID_URL)
    return parts


def _header(headers: Mapping[str, str], name: str) -> str | None:
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return value
    return None


def _media_type(content_type: str) -> str:
    return content_type.split(";", 1)[0].strip().lower()


_NOT_FOR_PAGES: Final = frozenset({"idna", "punycode", "unicode-escape", "raw-unicode-escape"})
"""Text codecs for host names or Python literals, never a page's charset."""


def _charset(content_type: str) -> str:
    """The header's charset when it is a text encoding for pages, otherwise UTF-8.

    Bytes-to-bytes codecs (`base64`, `hex`, `zlib`, `bz2`, `uu`, `rot13`) are refused through
    `CodecInfo._is_text_encoding`, the flag `bytes.decode` itself checks.
    """
    for parameter in content_type.split(";")[1:]:
        key, _, value = parameter.partition("=")
        if key.strip().lower() == "charset":
            name = value.strip().strip("\"'")
            try:
                info = codecs.lookup(name)
            except LookupError:
                break
            if getattr(info, "_is_text_encoding", False) and info.name not in _NOT_FOR_PAGES:
                return info.name
            break
    return "utf-8"


def _decode(body: bytes, content_type: str) -> str:
    try:
        return body.decode(_charset(content_type), errors="replace")
    except (LookupError, UnicodeError):
        return body.decode("utf-8", errors="replace")


def extract_page(body: bytes, content_type: str) -> tuple[str, str]:
    """RN-607, step 3: the page's `<title>` and its visible text, whitespace collapsed.

    The charset comes from the `Content-Type` header, UTF-8 when it is missing, unknown or not
    a text encoding; undecodable bytes are replaced, never an error. Only the first `<title>`
    counts (an SVG icon can carry another one); script, style, template and noscript are not
    visible text.
    """
    parser = _PageParser()
    parser.feed(_decode(body, content_type))
    parser.close()
    return _collapse("".join(parser.title)), _collapse("".join(parser.text))


def _collapse(text: str) -> str:
    return " ".join(text.split())


_HIDDEN: Final = frozenset({"script", "style", "template", "noscript", "title"})
_INLINE: Final = frozenset(
    {
        "a", "abbr", "b", "bdi", "bdo", "cite", "code", "data", "dfn", "em", "i", "kbd",
        "mark", "q", "s", "samp", "small", "span", "strong", "sub", "sup", "time", "u", "var",
        "wbr",
    }
)  # fmt: skip
"""Tags that do not separate words: `<b>py</b>test` stays `pytest`."""


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: list[str] = []
        self.text: list[str] = []
        self._hidden_depth = 0
        self._in_title = False
        self._title_done = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _HIDDEN:
            self._hidden_depth += 1
            if tag == "title" and not self._title_done:
                self._in_title = True
        elif tag not in _INLINE:
            self.text.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in _HIDDEN:
            if self._hidden_depth:
                self._hidden_depth -= 1
            if tag == "title" and self._in_title:
                self._in_title = False
                self._title_done = True
        elif tag not in _INLINE:
            self.text.append(" ")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title.append(data)
        elif not self._hidden_depth:
            self.text.append(data)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Hands every 3xx back as a response: the checker follows redirects itself, one by one."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: object,
        code: int,
        msg: str,
        headers: object,
        newurl: str,
    ) -> None:
        return None


class UrllibTransport:
    """`HttpTransport` with the standard library only (ADR 0005).

    The opener holds only the proxy, HTTPS and error handlers: no `http`, `ftp`, `file` or
    `data` handler, so a URL with another scheme cannot be opened even by mistake. TLS uses the
    default context, which verifies the certificate and the host name. The timeout applies to
    each socket operation; the body is read with `read1` until `max_bytes` or the deadline, on
    the clock the checker passes in.
    """

    def __init__(self) -> None:
        opener = urllib.request.OpenerDirector()
        for handler in (
            urllib.request.ProxyHandler(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()),
            urllib.request.HTTPDefaultErrorHandler(),
            _NoRedirect(),
            urllib.request.HTTPErrorProcessor(),
        ):
            opener.add_handler(handler)
        self._opener = opener

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        max_bytes: int,
        timeout: float,
        deadline: float,
        monotonic: Monotonic,
    ) -> HttpResponse:
        if urlsplit(url).scheme != "https":
            raise TransportError("only https is opened")
        request = urllib.request.Request(url, headers=dict(headers), method="GET")
        try:
            with self._opener.open(request, timeout=timeout) as response:
                return HttpResponse(
                    status=response.status,
                    headers=dict(response.headers.items()),
                    body=read_limited(cast("_Readable", response), max_bytes, deadline, monotonic),
                )
        except urllib.error.HTTPError as error:
            with error:
                return HttpResponse(
                    status=error.code,
                    headers=dict(error.headers.items()) if error.headers else {},
                    body=b"",
                )
        except TransportError:
            raise
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as error:
            raise TransportError(type(error).__name__) from None


class _Readable(Protocol):
    def read1(self, size: int, /) -> bytes: ...


def read_limited(stream: _Readable, max_bytes: int, deadline: float, monotonic: Monotonic) -> bytes:
    """Reads chunks of at most 16 KiB until `max_bytes`, the end of the stream or the deadline;
    a passed deadline raises `TransportTimeout`, whatever was already read.

    `read1` returns as soon as some bytes arrive, so a server that drips one byte at a time
    cannot hold one chunk open past the deadline: the overrun is at most one socket timeout.
    """
    chunks: list[bytes] = []
    remaining = max_bytes
    while remaining > 0:
        if monotonic() >= deadline:
            raise TransportTimeout("deadline passed")
        chunk = stream.read1(min(_CHUNK_BYTES, remaining))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    if monotonic() >= deadline:
        raise TransportTimeout("deadline passed")
    return b"".join(chunks)[:max_bytes]
