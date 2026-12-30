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
- **Transport behind a protocol.** `HttpTransport` (`get(url, *, headers, max_bytes, timeout)`)
  in `backend/src/gradus/adapters/web_search/http_checker.py`, injected into `HttpChecker`.
  `UrllibTransport` is the real one; the tests use a fake one and open no connection.
- **Narrow opener.** `UrllibTransport` builds its own `OpenerDirector` with only the proxy,
  HTTPS and error handlers, and a redirect handler that follows nothing. There is no `http`,
  `ftp`, `file` or `data` handler, and the transport also refuses any URL that is not `https`.
  TLS uses `ssl.create_default_context()`, which verifies the certificate and the host name.
- **Redirects one by one.** The checker follows each 301, 302, 303, 307 or 308 itself: it
  resolves the `Location` against the current address and checks it (only `https`, default
  port, no user name or password, host accepted by `domain_allowed` for the plan's area and
  language) before requesting it. The first address goes through the same check.
- **Limits** are constructor arguments of `HttpChecker`, with conservative defaults:
  `max_redirects = 5`, `max_bytes = 262144` (256 KiB read per response, in chunks of 16 KiB),
  `timeout_seconds = 10` (each socket operation) and `total_timeout_seconds = 30` (the whole
  check, redirects included, on a monotonic clock that the tests replace). A passed total
  deadline gives the `TIMEOUT` refusal; the socket timeout of each request is never more than
  the time left. They are not section 13 parameters, because the rules do not name
  them; if the author wants them as rule parameters, the rule changes first.
- **Requests.** A generic `User-Agent` (`Mozilla/5.0 (compatible; link-checker/1.0)`), with no
  person's data and no author's name or address; `Accept` for HTML; `Accept-Language` in the
  plan's language. No cookie is sent, and no header beyond these and the ones `urllib` adds
  itself (`Host`, `Connection: close` and `Accept-Encoding: identity`). Behind a proxy
  (`HTTPS_PROXY`), a `CONNECT` request to the host and port goes to the proxy first.
- **Result.** Only a 2xx status at the end, with an HTML `Content-Type` (or none), gives a page.
  Every other outcome is a `Refusal` with a `RefusalReason`, never an exception, and nothing is
  logged. A charset that is not a text encoding for pages (`base64`, `zlib`, `idna` and the
  like) falls back to UTF-8, and any unexpected error while the response is handled becomes
  `UNREADABLE_PAGE`, without its message. Until task 07.24 adds the language and key term checks, `check` refuses every page
  with `INCOMPLETE_CHECK`.

## Consequences

- No new dependency to keep up to date or review. If a later stage adds an HTTP client, the
  checker can move to it by writing another `HttpTransport`, without changing `HttpChecker`.
- `urllib` has no total timeout of its own: the checker enforces `total_timeout_seconds` between
  requests and between chunks of the body. A single blocked socket operation (DNS resolution
  included, which ignores the socket timeout) can still overrun the deadline by up to
  `timeout_seconds` before the check notices it.
- There is no connection reuse and no asynchronous request: one link at a time. That is enough
  for `MAX_LINKS_PER_TOPIC` links per topic with the search cache (RN-607, step 6); if latency
  becomes a problem, stage 9's asynchronous generation is where to solve it.
- The host is checked by name against the list, not by its IP address. A listed domain that
  resolves to an internal address would still be requested; the list is maintained by hand with
  a justification for each entry, which keeps that risk low.
- Pages that build their content only with JavaScript have no title or text in the HTML and will
  fail the content check of 07.24, as the stage plan already accepts.
