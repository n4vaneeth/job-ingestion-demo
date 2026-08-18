# Design Document — Job Listing Ingestion

[ APScheduler ] --(triggers every ~30m)--> [ Ingestion Pipeline ]
                                                  |
                                            (Rotates UA & Paces)
                                                  |
                                        [ Primary: RemoteOK API ] 
                                                  |-- (Success) ----> [ Defensive Parser ]
                                                  |                           |
                                           (Fails/Empty)                      |
                                                  v                     (Validates Schema)
                                        [ Fallback: WWR RSS ]                 |
                                                  |---------------------------+
                                                                              v
                                                                      [ SQLite (jobs.db) ]
                                                                      (Upsert / Deduping)
## 1. Detection surface

What actually gives an automated client away on a site like LinkedIn,
Indeed, Naukri, or Wellfound:

- **TLS/HTTP fingerprinting** — the TLS handshake and header ordering of
  `requests`/`httpx` don't match a real browser's, and can be fingerprinted
  independent of the User-Agent string.
- **Headless browser tells** — `navigator.webdriver === true`, missing
  plugins/mimeTypes, unusual canvas/WebGL rendering, no real viewport
  resize events, inconsistent timezone/locale vs IP geolocation.
- **Request timing/behavior** — inhumanly consistent intervals, no mouse
  movement or scroll before an action, fetching pages faster than a human
  could read them, hitting endpoints in an order no UI click-path produces.
- **Missing/mismatched headers** — no `Referer`, no `Accept-Language`, a
  `User-Agent` that doesn't match the `Sec-CH-UA` client hints, or a UA that
  never changes across thousands of requests.
- **IP/account-level signals** — many requests from one IP in a short
  window, a fresh account immediately scraping at volume, no prior "normal"
  browsing history on the account.

**What this design accounts for:** UA rotation + matching Accept headers,
jittered pacing, session reuse (not a fresh connection per request), and
retry/backoff instead of hammering on failure. **What it doesn't
account for** (and would need for a harder target): TLS fingerprint
spoofing, real headless-browser stealth (e.g. playwright-stealth), and
IP rotation — see the trade-offs section in DECISIONS.md.

## 2. Ingestion strategy

- **Rotation** — rotate User-Agent per request from a small pool of
  realistic desktop/mobile strings; for a harder target this would extend
  to rotating proxies/residential IPs, since UA rotation alone doesn't
  fool IP-based rate limiting.
- **Pacing** — randomized jitter between requests (not a fixed sleep),
  and a jittered scheduler interval so the whole pipeline doesn't run on
  a predictable clock.
- **Session/identity management** — reuse a single HTTP session per run
  (cookies, connection) rather than a fresh identity per request, which is
  closer to how a real browser session behaves.
- **Plan B when the primary source gets shut down** — the pipeline tries
  the primary source first; on failure (after retries with exponential
  backoff) it automatically fails over to a secondary source and logs
  which source served the data. In production against a harder target,
  plan B would also include: a cached "last known good" snapshot to serve
  stale-but-available data, and a manual circuit-breaker to pause ingestion
  entirely rather than keep hammering a source that's actively blocking us.

## 3. Resilience

- **Markup/schema changes** — listings are parsed defensively: unexpected
  or missing fields are skipped per-row (logged as a warning) instead of
  crashing the whole batch. A response that comes back structurally empty
  is treated as a failure and triggers fallback, not silently accepted as
  "zero jobs today."
- **Rate limiting** — retry with exponential backoff + jitter (via
  `tenacity`), capped at a handful of attempts before giving up and
  failing over.
- **Empty responses** — explicitly checked and treated as an error
  condition (not "success, zero results"), since a silently-empty scrape
  is worse than a loud failure.
- **Observability** — every run logs source used, count ingested, and any
  errors to an `ingest_runs` table, so a human can see *why* a run came
  back empty instead of just noticing the data went stale.

## 4. Where you'd stop

Every platform in scope here (LinkedIn, Indeed, Naukri, Wellfound) has ToS
language against automated scraping. The personal/technical line for this
design:

- Never automate against a **logged-in account** on a platform whose ToS
  prohibits it — that's the difference between scraping public data and
  violating an agreement you (or an account holder) accepted.
- Don't build around **CAPTCHA-solving** — that's a deliberate anti-abuse
  control, and defeating it directly is a different category of thing than
  handling rate limits or rotating headers.
- Prefer **public APIs/feeds** the platform itself publishes (or a
  reasonable request-rate against public pages) over anything designed to
  impersonate a logged-in user at scale.
- This demo only runs against public, ToS-permitting sources (RemoteOK's
  public API, We Work Remotely's public RSS) precisely to stay on the right
  side of that line while still proving the ingestion pattern end-to-end.
