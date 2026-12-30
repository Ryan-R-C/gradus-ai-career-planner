"""HTTP link checker: https only, redirects one by one, 2xx only and extraction (RN-607, step 3;
task 07.23).

A fake transport stands in for the network: no test opens a connection. Only reserved names
(RFC 2606: `example.org`, `.test`, `.invalid`) appear here.
"""

import socket
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from itertools import pairwise

import pytest

from gradus.adapters.web_search import http_checker
from gradus.adapters.web_search.http_checker import (
    DEFAULT_MAX_BYTES,
    DEFAULT_USER_AGENT,
    FetchedPage,
    HttpChecker,
    HttpResponse,
    Monotonic,
    TransportError,
    TransportTimeout,
    UrllibTransport,
    extract_page,
    read_limited,
)
from gradus.domain.models import Area, ContentLanguage
from gradus.domain.resources import AllowedDomain, AllowedDomainList
from gradus.ports.link_checker import LinkChecker, Refusal, RefusalReason, VerifiedLink

HTML = "text/html; charset=utf-8"
PAGE = (
    b"<!doctype html><html><head><title>  Python  testing guide </title>"
    b"<style>body { color: red }</style><script>var hidden = 1;</script></head>"
    b"<body><nav>Menu</nav><h1>Testing with pytest</h1>\n<p>Write   the test first.</p>"
    b"<noscript>Enable scripts</noscript></body></html>"
)


@dataclass
class FakeClock:
    """A monotonic clock that only moves when a test moves it: no real sleeping."""

    now: float = 1000.0

    def __call__(self) -> float:
        return self.now


@dataclass
class FakeTransport:
    """Answers each URL with a fixed response and records every request, in order.

    Each request moves `clock` forward by `seconds_per_request`.
    """

    responses: Mapping[str, HttpResponse | Exception]
    clock: FakeClock | None = None
    seconds_per_request: float = 0.0
    requests: list[str] = field(default_factory=list)
    headers: list[Mapping[str, str]] = field(default_factory=list)
    limits: list[tuple[int, float]] = field(default_factory=list)
    deadlines: list[float] = field(default_factory=list)
    clocks: list[Monotonic] = field(default_factory=list)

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
        self.requests.append(url)
        self.headers.append(dict(headers))
        self.limits.append((max_bytes, timeout))
        self.deadlines.append(deadline)
        self.clocks.append(monotonic)
        if self.clock is not None:
            self.clock.now += self.seconds_per_request
        response = self.responses.get(url)
        if response is None:
            pytest.fail(f"unexpected request to {url}")
        if isinstance(response, Exception):
            raise response
        return response


def _ok(body: bytes = PAGE, content_type: str = HTML) -> HttpResponse:
    return HttpResponse(status=200, headers={"Content-Type": content_type}, body=body)


def _redirect(location: str, status: int = 301) -> HttpResponse:
    return HttpResponse(status=status, headers={"Location": location}, body=b"")


def _allowed(*domains: str, subdomains: bool = False) -> AllowedDomainList:
    return AllowedDomainList(
        version="1.0",
        domains=tuple(
            AllowedDomain(
                domain=domain,
                areas=frozenset({Area.TECHNOLOGY}),
                languages=frozenset({ContentLanguage.EN}),
                justification="Reserved name used only in tests.",
                checked_on=date(2026, 12, 1),
                subdomains=subdomains,
            )
            for domain in domains
        ),
    )


def _checker(
    responses: Mapping[str, HttpResponse | Exception],
    allowed: AllowedDomainList | None = None,
    *,
    clock: FakeClock | None = None,
    seconds_per_request: float = 0.0,
    **limits: int | float,
) -> tuple[HttpChecker, FakeTransport]:
    clock = clock if clock is not None else FakeClock()
    transport = FakeTransport(responses, clock, seconds_per_request)
    checker = HttpChecker(
        allowed if allowed is not None else _allowed("example.org", "learn.test"),
        transport=transport,
        monotonic=clock,
        **limits,  # type: ignore[arg-type]
    )
    return checker, transport


def _fetch(checker: HttpChecker, url: str) -> FetchedPage | Refusal:
    return checker.fetch(url, area=Area.TECHNOLOGY, language=ContentLanguage.EN)


# ------------------------------------------------------------------ the tests the plan names


@pytest.mark.parametrize("status", [404, 410, 500, 503, 304, 199])
def test_rn607_3_page_with_error_is_refused(status: int) -> None:
    url = "https://example.org/missing"
    response = HttpResponse(status=status, headers={"Content-Type": HTML}, body=PAGE)
    checker, _ = _checker({url: response})

    assert _fetch(checker, url) == Refusal(RefusalReason.HTTP_ERROR)


def test_rn607_3_page_with_error_is_refused_when_the_connection_fails() -> None:
    url = "https://example.org/slow"
    checker, _ = _checker({url: TransportError("timed out")})

    assert _fetch(checker, url) == Refusal(RefusalReason.NETWORK_ERROR)


@pytest.mark.parametrize(
    "location",
    [
        "https://unlisted.invalid/page",
        "https://badexample.org/page",
        "https://docs.example.org/page",  # a subdomain, and the entry does not accept them
        "https://127.0.0.1/admin",
        "https://localhost/admin",
    ],
)
def test_rn607_3_redirect_to_a_domain_not_allowed_is_refused(location: str) -> None:
    url = "https://example.org/start"
    checker, transport = _checker({url: _redirect(location)})

    assert _fetch(checker, url) == Refusal(RefusalReason.REDIRECT_NOT_ALLOWED)
    assert transport.requests == [url]


def test_rn607_3_redirect_to_http_is_refused_before_it_is_requested() -> None:
    url = "https://example.org/start"
    checker, transport = _checker({url: _redirect("http://example.org/page")})

    assert _fetch(checker, url) == Refusal(RefusalReason.NOT_HTTPS)
    assert transport.requests == [url]


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_rn607_3_redirect_within_the_list_is_followed(status: int) -> None:
    first = "https://example.org/start"
    second = "https://learn.test/moved"
    final = "https://learn.test/guide"
    checker, transport = _checker(
        {
            first: _redirect(second, status),
            second: _redirect("/guide", status),  # relative to the current address
            final: _ok(),
        }
    )

    page = _fetch(checker, first)

    assert isinstance(page, FetchedPage)
    assert page.url == final
    assert transport.requests == [first, second, final]


def test_rn607_3_redirect_beyond_the_limit_is_refused() -> None:
    urls = [f"https://example.org/hop{index}" for index in range(4)]
    responses = {url: _redirect(next_url) for url, next_url in pairwise(urls)}
    responses[urls[-1]] = _ok()
    checker, transport = _checker(responses, max_redirects=2)

    assert _fetch(checker, urls[0]) == Refusal(RefusalReason.TOO_MANY_REDIRECTS)
    assert transport.requests == urls[:3]


def test_rn607_3_redirect_without_location_is_refused() -> None:
    url = "https://example.org/start"
    checker, _ = _checker({url: HttpResponse(status=302, headers={}, body=b"")})

    assert _fetch(checker, url) == Refusal(RefusalReason.HTTP_ERROR)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.org/page",
        "ftp://example.org/page",
        "file:///etc/hosts",
        "HTTP://example.org/page",
        "javascript:alert(1)",
    ],
)
def test_rn607_3_url_without_https_is_refused(url: str) -> None:
    checker, transport = _checker({})

    assert _fetch(checker, url) == Refusal(RefusalReason.NOT_HTTPS)
    assert transport.requests == []


@pytest.mark.parametrize(
    "url",
    [
        "https://",
        "https:///path",
        "https://user:secret@example.org/page",
        "https://example.org:8443/page",
        "https://example.org:notaport/page",
        "https://exa mple.org/page",
        "",
    ],
)
def test_rn607_3_malformed_url_is_refused_without_a_request(url: str) -> None:
    checker, transport = _checker({})

    assert _fetch(checker, url) == Refusal(RefusalReason.INVALID_URL)
    assert transport.requests == []


@pytest.mark.parametrize("url", ["https://unlisted.invalid/page", "https://docs.example.org/page"])
def test_rn607_3_first_address_outside_the_list_is_refused_without_a_request(url: str) -> None:
    checker, transport = _checker({})

    assert _fetch(checker, url) == Refusal(RefusalReason.DOMAIN_NOT_ALLOWED)
    assert transport.requests == []


def test_rn607_3_address_listed_for_another_area_or_language_is_refused() -> None:
    url = "https://example.org/page"
    checker, transport = _checker({url: _ok()})

    other_area = checker.fetch(url, area=Area.NURSING, language=ContentLanguage.EN)
    other_language = checker.fetch(url, area=Area.TECHNOLOGY, language=ContentLanguage.PT)

    assert other_area == Refusal(RefusalReason.DOMAIN_NOT_ALLOWED)
    assert other_language == Refusal(RefusalReason.DOMAIN_NOT_ALLOWED)
    assert transport.requests == []


def test_rn607_3_title_and_start_of_text_extracted_from_the_html() -> None:
    url = "https://example.org/guide"
    checker, _ = _checker({url: _ok()})

    page = _fetch(checker, url)

    assert page == FetchedPage(
        url=url,
        title="Python testing guide",
        text_start="Menu Testing with pytest Write the test first.",
    )


def test_rn607_3_without_content_check_no_link_is_accepted() -> None:
    """Until task 07.24, a page that passes every check of 07.23 is still refused."""
    url = "https://example.org/start"
    final = "https://example.org/guide"
    checker, transport = _checker({url: _redirect(final), final: _ok()})

    result = checker.check(url, area=Area.TECHNOLOGY, language=ContentLanguage.EN)

    assert result == Refusal(RefusalReason.INCOMPLETE_CHECK)
    assert not isinstance(result, VerifiedLink)
    assert transport.requests == [url, final]


# ------------------------------------------------------------------ reading and extraction


def test_rn607_3_checker_satisfies_the_port() -> None:
    checker, _ = _checker({})
    port: LinkChecker = checker

    assert port.check("http://example.org/", area=Area.TECHNOLOGY, language=ContentLanguage.EN) == (
        Refusal(RefusalReason.NOT_HTTPS)
    )


def test_rn607_3_errors_pass_through_check_unchanged() -> None:
    url = "https://example.org/missing"
    checker, _ = _checker({url: HttpResponse(status=404, headers={}, body=b"")})

    result = checker.check(url, area=Area.TECHNOLOGY, language=ContentLanguage.EN)

    assert result == Refusal(RefusalReason.HTTP_ERROR)


@pytest.mark.parametrize("content_type", ["application/pdf", "image/png", "text/plain"])
def test_rn607_3_page_that_is_not_html_is_refused(content_type: str) -> None:
    url = "https://example.org/file"
    checker, _ = _checker({url: _ok(b"%PDF-1.7", content_type)})

    assert _fetch(checker, url) == Refusal(RefusalReason.NOT_HTML)


@pytest.mark.parametrize("content_type", ["application/xhtml+xml", "TEXT/HTML", ""])
def test_rn607_3_html_content_types_are_read(content_type: str) -> None:
    url = "https://example.org/guide"
    headers = {"Content-Type": content_type} if content_type else {}
    checker, _ = _checker({url: HttpResponse(status=200, headers=headers, body=PAGE)})

    page = _fetch(checker, url)

    assert isinstance(page, FetchedPage)
    assert page.title == "Python testing guide"


def test_rn607_3_headers_are_case_insensitive() -> None:
    url = "https://example.org/start"
    final = "https://example.org/guide"
    checker, _ = _checker(
        {
            url: HttpResponse(status=301, headers={"location": final}, body=b""),
            final: HttpResponse(status=200, headers={"content-type": "text/pdf"}, body=PAGE),
        }
    )

    assert _fetch(checker, url) == Refusal(RefusalReason.NOT_HTML)


def test_rn607_3_reading_is_limited_and_each_request_has_the_timeout() -> None:
    url = "https://example.org/start"
    final = "https://example.org/guide"
    checker, transport = _checker(
        {url: _redirect(final), final: _ok()}, max_bytes=1024, timeout_seconds=2.5
    )

    _fetch(checker, url)

    assert transport.limits == [(1024, 2.5), (1024, 2.5)]


def test_rn607_3_body_longer_than_the_limit_is_cut_before_parsing() -> None:
    url = "https://example.org/long"
    body = b"<title>Start</title><p>" + b"a" * 50 + b" tail</p>"
    checker, _ = _checker({url: _ok(body)}, max_bytes=40)

    page = _fetch(checker, url)

    assert isinstance(page, FetchedPage)
    assert "tail" not in page.text_start


def test_rn607_3_generic_user_agent_without_personal_data() -> None:
    url = "https://example.org/guide"
    checker, transport = _checker({url: _ok()})

    _fetch(checker, url)

    sent = transport.headers[0]
    assert sent["User-Agent"] == DEFAULT_USER_AGENT
    assert "@" not in DEFAULT_USER_AGENT
    assert set(sent) == {"User-Agent", "Accept", "Accept-Language"}


@pytest.mark.parametrize(
    ("language", "accept_language"),
    [(ContentLanguage.PT, "pt-BR,pt;q=0.9"), (ContentLanguage.EN, "en")],
)
def test_rn607_3_page_requested_in_the_plans_language(
    language: ContentLanguage, accept_language: str
) -> None:
    url = "https://example.org/guide"
    allowed = AllowedDomainList(
        version="1.0",
        domains=(
            AllowedDomain(
                domain="example.org",
                areas=frozenset({Area.TECHNOLOGY}),
                languages=frozenset({ContentLanguage.PT, ContentLanguage.EN}),
                justification="Reserved name used only in tests.",
                checked_on=date(2026, 12, 1),
            ),
        ),
    )
    checker, transport = _checker({url: _ok()}, allowed)

    checker.fetch(url, area=Area.TECHNOLOGY, language=language)

    assert transport.headers[0]["Accept-Language"] == accept_language


@pytest.mark.parametrize(
    ("limits", "message"),
    [
        ({"max_redirects": -1}, "max_redirects"),
        ({"max_bytes": 0}, "max_bytes"),
        ({"timeout_seconds": 0}, "timeout_seconds"),
    ],
)
def test_limits_must_be_valid(limits: dict[str, int | float], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _checker({}, **limits)


def test_rn607_3_extraction_uses_the_charset_of_the_header() -> None:
    body = "<title>Introdução à enfermagem</title><p>Cuidados básicos</p>".encode("latin-1")

    title, text = extract_page(body, "text/html; charset=ISO-8859-1")

    assert title == "Introdução à enfermagem"
    assert text == "Cuidados básicos"


@pytest.mark.parametrize("content_type", ["text/html", "text/html; charset=not-a-charset"])
def test_rn607_3_extraction_falls_back_to_utf8(content_type: str) -> None:
    body = "<title>Introdução</title><p>Prática</p>".encode()

    assert extract_page(body, content_type) == ("Introdução", "Prática")


def test_rn607_3_extraction_skips_script_style_and_template() -> None:
    body = (
        b"<title>Guide</title><p>Visible</p><script>hidden()</script>"
        b"<style>.hidden{}</style><template>hidden</template><p>&amp; more</p>"
    )

    assert extract_page(body, HTML) == ("Guide", "Visible & more")


def test_rn607_3_extraction_without_title_gives_empty_title() -> None:
    assert extract_page(b"<p>Only text</p>", HTML) == ("", "Only text")


def test_rn607_3_extraction_keeps_only_the_first_title() -> None:
    body = b"<title>Page</title><svg><title>Icon</title></svg><p>Body</p>"

    assert extract_page(body, HTML) == ("Page", "Body")


@pytest.mark.parametrize(
    "url", ["http://example.org/", "file:///etc/hosts", "ftp://example.org/", "data:,text"]
)
def test_rn607_3_urllib_transport_opens_only_https(url: str) -> None:
    """Refused before any socket is opened, so this test needs no network."""
    with pytest.raises(TransportError):
        UrllibTransport().get(
            url, headers={}, max_bytes=1, timeout=1.0, deadline=0.0, monotonic=lambda: 0.0
        )


def test_rn607_3_default_checker_uses_the_urllib_transport() -> None:
    checker = HttpChecker(_allowed("example.org"))

    assert checker.check(
        "http://example.org/", area=Area.TECHNOLOGY, language=ContentLanguage.EN
    ) == (Refusal(RefusalReason.NOT_HTTPS))


# ------------------------------------------------------------------ review fixes


@pytest.mark.parametrize(
    "charset", ["base64", "hex", "rot13", "zlib", "bz2", "uu", "idna", "punycode"]
)
def test_rn607_3_extraction_with_a_non_text_charset_falls_back_to_utf8(charset: str) -> None:
    body = "<title>Introdução</title><p>Prática</p>".encode()

    assert extract_page(body, f"text/html; charset={charset}") == ("Introdução", "Prática")


@pytest.mark.parametrize("charset", ["base64", "idna", "zlib"])
def test_rn607_3_page_with_a_non_text_charset_does_not_raise(charset: str) -> None:
    url = "https://example.org/guide"
    checker, _ = _checker({url: _ok(content_type=f"text/html; charset={charset}")})

    page = _fetch(checker, url)

    assert isinstance(page, FetchedPage)
    assert page.title == "Python testing guide"
    assert checker.check(url, area=Area.TECHNOLOGY, language=ContentLanguage.EN) == Refusal(
        RefusalReason.INCOMPLETE_CHECK
    )


def test_rn607_3_unexpected_error_while_reading_the_page_is_a_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(body: bytes, content_type: str) -> tuple[str, str]:
        raise RuntimeError("secret text from the page")

    monkeypatch.setattr(http_checker, "extract_page", broken)
    url = "https://example.org/guide"
    checker, _ = _checker({url: _ok()})

    result = checker.check(url, area=Area.TECHNOLOGY, language=ContentLanguage.EN)

    assert result == Refusal(RefusalReason.UNREADABLE_PAGE)
    assert "secret" not in repr(result)


def test_rn607_3_total_deadline_stops_the_redirects() -> None:
    urls = [f"https://example.org/hop{index}" for index in range(4)]
    responses = {url: _redirect(next_url) for url, next_url in pairwise(urls)}
    responses[urls[-1]] = _ok()
    clock = FakeClock()
    checker, transport = _checker(
        responses, clock=clock, seconds_per_request=4.0, total_timeout_seconds=10.0
    )

    assert _fetch(checker, urls[0]) == Refusal(RefusalReason.TIMEOUT)
    assert transport.requests == urls[:3]  # at 4 s, 8 s and 12 s: the third passes the deadline
    assert transport.deadlines == [1010.0, 1010.0, 1010.0]


def test_rn607_3_socket_timeout_never_exceeds_the_time_left() -> None:
    first = "https://example.org/start"
    final = "https://example.org/guide"
    clock = FakeClock()
    checker, transport = _checker(
        {first: _redirect(final), final: _ok()},
        clock=clock,
        seconds_per_request=6.0,
        timeout_seconds=5.0,
        total_timeout_seconds=10.0,
    )

    _fetch(checker, first)

    # 5 s at the start; after 6 s, only 4 s are left of the 10 s total.
    assert transport.limits == [(DEFAULT_MAX_BYTES, 5.0), (DEFAULT_MAX_BYTES, 4.0)]


def test_rn607_3_page_that_arrives_after_the_deadline_is_refused() -> None:
    url = "https://example.org/guide"
    checker, _ = _checker({url: _ok()}, seconds_per_request=10.0, total_timeout_seconds=10.0)

    assert _fetch(checker, url) == Refusal(RefusalReason.TIMEOUT)


def test_rn607_3_transport_timeout_is_a_timeout_refusal() -> None:
    url = "https://example.org/guide"
    checker, _ = _checker({url: TransportTimeout("deadline passed")})

    assert _fetch(checker, url) == Refusal(RefusalReason.TIMEOUT)


def test_total_timeout_must_be_above_zero() -> None:
    with pytest.raises(ValueError, match="total_timeout_seconds"):
        _checker({}, total_timeout_seconds=0)


@dataclass
class SlowStream:
    """Hands out `chunk` bytes per read and moves the clock forward by `seconds` each time."""

    clock: FakeClock
    seconds: float
    data: bytes
    sizes: list[int] = field(default_factory=list)

    def read1(self, size: int, /) -> bytes:
        self.sizes.append(size)
        self.clock.now += self.seconds
        chunk, self.data = self.data[:size], self.data[size:]
        return chunk


def test_rn607_3_reading_stops_at_the_deadline() -> None:
    clock = FakeClock()
    stream = SlowStream(clock, seconds=1.0, data=b"a" * 100_000)

    with pytest.raises(TransportTimeout):
        read_limited(stream, 100_000, deadline=clock.now + 2.5, monotonic=clock)
    assert len(stream.sizes) == 3


def test_rn607_3_reading_in_chunks_up_to_the_limit() -> None:
    clock = FakeClock()
    stream = SlowStream(clock, seconds=0.0, data=b"a" * 100_000)

    body = read_limited(stream, 40_000, deadline=clock.now + 1.0, monotonic=clock)

    assert body == b"a" * 40_000
    assert stream.sizes == [16_384, 16_384, 7_232]


def test_rn607_3_reading_ends_with_the_stream() -> None:
    clock = FakeClock()
    stream = SlowStream(clock, seconds=0.0, data=b"short")

    assert read_limited(stream, 40_000, deadline=clock.now + 1.0, monotonic=clock) == b"short"


@pytest.mark.parametrize(
    ("location", "final"),
    [
        ("/guide", "https://example.org/guide"),
        ("https:/guide", "https://example.org/guide"),
        ("guide", "https://example.org/guide"),
        ("https://EXAMPLE.ORG/guide", "https://EXAMPLE.ORG/guide"),
        ("https://example.org:443/guide", "https://example.org:443/guide"),
    ],
)
def test_rn607_3_redirect_within_the_list_is_followed_in_any_written_form(
    location: str, final: str
) -> None:
    url = "https://example.org/start"
    checker, transport = _checker({url: _redirect(location), final: _ok()})

    page = _fetch(checker, url)

    assert isinstance(page, FetchedPage)
    assert transport.requests == [url, final]


@pytest.mark.parametrize(
    ("location", "reason"),
    [
        ("//evil.invalid/", RefusalReason.REDIRECT_NOT_ALLOWED),
        ("https://example.org./guide", RefusalReason.REDIRECT_NOT_ALLOWED),
        ("https://exämple.org/guide", RefusalReason.REDIRECT_NOT_ALLOWED),
        ("https://xn--exmple-cua.org/guide", RefusalReason.REDIRECT_NOT_ALLOWED),
        ("https://[::1]/guide", RefusalReason.REDIRECT_NOT_ALLOWED),
        ("https://127.0.0.1/guide", RefusalReason.REDIRECT_NOT_ALLOWED),
        ("https://user@example.org/guide", RefusalReason.INVALID_URL),
        ("https://example.org@evil.invalid/guide", RefusalReason.INVALID_URL),
        ("https://evil.invalid\\@example.org/guide", RefusalReason.INVALID_URL),
        ("https://example.org:8443/guide", RefusalReason.INVALID_URL),
        ("http://example.org/guide", RefusalReason.NOT_HTTPS),
        ("//example.org:80/guide", RefusalReason.INVALID_URL),
    ],
)
def test_rn607_3_redirect_bypass_is_refused_before_it_is_requested(
    location: str, reason: RefusalReason
) -> None:
    url = "https://example.org/start"
    checker, transport = _checker({url: _redirect(location)})

    assert _fetch(checker, url) == Refusal(reason)
    assert transport.requests == [url]


def test_rn607_3_redirect_loop_ends_at_the_limit() -> None:
    first = "https://example.org/a"
    second = "https://example.org/b"
    checker, transport = _checker(
        {first: _redirect(second), second: _redirect(first)}, max_redirects=3
    )

    assert _fetch(checker, first) == Refusal(RefusalReason.TOO_MANY_REDIRECTS)
    assert transport.requests == [first, second, first, second]


def test_rn607_3_dripping_server_is_stopped_near_the_deadline() -> None:
    """A local socket pair, no network: the sender drips one byte every 50 ms, inside the 0.1 s
    socket timeout, so only the total deadline can stop the reading."""
    reader, writer = socket.socketpair()
    reader.settimeout(0.1)
    stop = threading.Event()

    def drip() -> None:
        while not stop.is_set():
            try:
                writer.sendall(b"a")
            except OSError:
                return
            stop.wait(0.05)

    sender = threading.Thread(target=drip, daemon=True)
    sender.start()
    stream = reader.makefile("rb")
    try:
        start = time.monotonic()
        with pytest.raises(TransportTimeout):
            read_limited(stream, 100_000, deadline=start + 0.5, monotonic=time.monotonic)
        elapsed = time.monotonic() - start
    finally:
        stop.set()
        sender.join(timeout=1.0)
        stream.close()
        reader.close()
        writer.close()

    assert elapsed < 0.5 + 0.1 + 0.2  # the deadline, one socket timeout and some slack


def test_rn607_3_transport_reads_on_the_checkers_clock() -> None:
    url = "https://example.org/guide"
    clock = FakeClock()
    checker, transport = _checker({url: _ok()}, clock=clock)

    _fetch(checker, url)

    assert transport.clocks == [clock]


def test_missing_accept_language_entry_raises_instead_of_refusing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(http_checker, "_ACCEPT_LANGUAGE", {})
    checker, _ = _checker({"https://example.org/guide": _ok()})

    with pytest.raises(KeyError):
        _fetch(checker, "https://example.org/guide")


def test_programming_error_in_the_transport_raises_instead_of_refusing() -> None:
    url = "https://example.org/guide"
    checker, _ = _checker({url: TypeError("bug in a transport")})

    with pytest.raises(TypeError):
        _fetch(checker, url)


def test_rn607_3_unexpected_error_in_the_location_header_is_a_refusal() -> None:
    class BrokenHeaders(dict[str, str]):
        def items(self):  # type: ignore[no-untyped-def,override]
            raise RuntimeError("broken")

    url = "https://example.org/start"
    response = HttpResponse(status=301, headers=BrokenHeaders(), body=b"")
    checker, _ = _checker({url: response})

    assert _fetch(checker, url) == Refusal(RefusalReason.UNREADABLE_PAGE)
