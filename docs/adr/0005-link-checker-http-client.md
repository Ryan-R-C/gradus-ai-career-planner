# ADR 0005 — HTTP client for the link checker

[Português](0005-link-checker-http-client.pt-BR.md)

- Status: proposed. It takes effect when this ADR is merged.
- Date: 2026-12-30
- Task: 07.23 (`docs/plan/stage-07-plan.md`)

## Context

RN-607, step 3, says that before a link is shown the code checks that the page responds
successfully, following redirects only within allowed domains. The link checker
(`backend/src/gradus/ports/link_checker.py`) therefore needs an HTTP client. Task 07.23 says to
use the HTTP client of stage 5, if there is one, and otherwise `urllib.request`, with an ADR.

The backend has no HTTP client among its dependencies (`backend/pyproject.toml` lists only
`pydantic` and `pyyaml` at run time), and the checker needs very little: one GET per address,
with a timeout, a limited reading, no automatic redirect and TLS verification. The addresses
come from search results, so the client must never reach a host outside the list of allowed
domains (`data/allowed_domains.yaml`) or use a scheme other than `https`.

## Decision

- **Client.** The standard library: `urllib.request` for the request and `html.parser` for the
  `<title>` and the visible text. No new dependency.
- **Transport behind a protocol.** `HttpTransport`
  (`get(url, *, headers, max_bytes, timeout, deadline, monotonic)`) in
  `backend/src/gradus/adapters/web_search/http_checker.py`, injected into `HttpChecker`.
  `UrllibTransport` is the real one; the tests use a fake one and open no connection. The
  checker passes its own monotonic clock on every call, so the checker and the transport never
  measure the deadline on different clocks.
- **Narrow opener.** `UrllibTransport` builds its own `OpenerDirector` with only the proxy,
  HTTPS and error handlers, and a redirect handler that follows nothing. There is no `http`,
  `ftp`, `file` or `data` handler, and the transport also refuses any URL that is not `https`.
  TLS uses `ssl.create_default_context()`, which verifies the certificate and the host name.
- **Redirects one by one.** The checker follows each 301, 302, 303, 307 or 308 itself: it
  resolves the `Location` against the current address and checks it (only `https`, default
  port, no user name or password, host accepted by `domain_allowed` for the plan's area and
  language) before requesting it. The first address goes through the same check.
- **Limits** are constructor arguments of `HttpChecker`, with conservative defaults:
  - `max_redirects = 5`;
  - `max_bytes = 262144`: at most 256 KiB read per response, with `read1` in chunks of up to
    16 KiB;
  - `timeout_seconds = 10`: the timeout of each socket operation, never more than the time left
    of the total;
  - `total_timeout_seconds = 30`: the whole check, redirects included, on a monotonic clock
    that the tests replace. A passed deadline gives the `TIMEOUT` refusal.

  They are not section 13 parameters, because the rules do not name them; if the author wants
  them as rule parameters, the rule changes first.
- **What the total deadline bounds.** The checker looks at the deadline before each hop, after
  each response and between the chunks of the body. `read1` returns as soon as some bytes
  arrive, so a server that drips one byte at a time cannot hold a chunk open: hops and the body
  reading overrun the deadline by at most `timeout_seconds` per operation. Connecting, the TLS
  handshake and reading the status line and the headers are bounded only per socket operation
  (`timeout_seconds` each, which a server dripping the headers can repeat). DNS resolution is
  not bounded at all: it ignores the socket timeout.
- **Requests.** A generic `User-Agent` (`Mozilla/5.0 (compatible; link-checker/1.0)`), with no
  person's data and no author's name or address; `Accept` for HTML; `Accept-Language` in the
  plan's language. No cookie is sent, and no header beyond these and the ones `urllib` adds
  itself (`Host`, `Connection: close` and `Accept-Encoding: identity`). Behind a proxy
  (`HTTPS_PROXY`), a `CONNECT` request to the host and port goes to the proxy first, plus
  `Proxy-Authorization` on the `CONNECT` when the proxy URL has credentials.
- **Result.** Only a 2xx status at the end, with an HTML `Content-Type` (or none), gives a page.
  Every other outcome of the network or of the page is a `Refusal` with a `RefusalReason`, and
  nothing is logged. A charset that is not a text encoding for pages (`base64`, `zlib`, `idna`
  and the like) falls back to UTF-8. An unexpected error while what the page sent is handled
  (header lookups, media type, decoding, parsing) becomes `UNREADABLE_PAGE`, without its
  message; a programming error anywhere else (a missing language, a broken transport) still
  raises. Until task 07.24 adds the language and key term checks, `check` refuses every page
  with `INCOMPLETE_CHECK`.

## Consequences

- No new dependency to keep up to date or review. If a later stage adds an HTTP client, the
  checker can move to it by writing another `HttpTransport`, without changing `HttpChecker`.
- The total deadline is not a hard wall: a check can still last longer than
  `total_timeout_seconds` while it resolves a name, connects, does the TLS handshake or reads
  slow headers. Bounding those as well would need a thread or process per request, or another
  client; for now, the author decides whether this is enough.
- There is no connection reuse and no asynchronous request: one link at a time. That is enough
  for `MAX_LINKS_PER_TOPIC` links per topic with the search cache (RN-607, step 6); if latency
  becomes a problem, stage 9's asynchronous generation is where to solve it.
- The host is checked by name against the list, not by its IP address. A listed domain that
  resolves to an internal address would still be requested; the list is maintained by hand with
  a justification for each entry, which keeps that risk low.
- Pages that build their content only with JavaScript have no title or text in the HTML and will
  fail the content check of 07.24, as the stage plan already accepts.
