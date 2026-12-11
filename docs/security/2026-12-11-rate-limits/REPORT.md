# Rate limits review (2026-12-11)

How chouflyAd protects itself from request floods and password guessing, checked before launch while planning
issue #25. A manual review of the request path and of the planned rules, not a tool-run audit.

- **Code checked:** `main` @ `8a6bdcc`
- **Out of scope:** AI usage and free accounts (#26), limits for "forgot password" (#21, not built yet)

## The request path

```
Internet ──► Caddy (HTTPS, on the server, not in this repo)
               ──► nginx (frontend container, published on 127.0.0.1:8000 only)
                     ──► backend (uvicorn, one worker, not published)
```

## Limits in place today

| Limit | Where |
|---|---|
| 5 wrong passwords per address + email in 10 minutes | `backend/app/services/accounts.py` (`log_in`) |
| Size of each uploaded file (pictures 15 MB, audio 30 MB, a request 200 MB) | `routers/projects.py`, `deploy/nginx/nginx.conf` |
| One run of the same step per ad at a time | `backend/app/services/jobs.py` |

Anything else can be called as fast as anyone wants.

## Built in #25 (branch `feat/rate-limits`)

**Backend:** all the rules in one table, `RULES` in `backend/app/services/limits.py`, checked in one middleware
(`backend/app/presentation/ratelimits.py`). Every number can be changed in `.env`.

| Rule | Limit | Per |
|---|---|---|
| Every request (not the media files, not `/healthz`) | 120 a minute | address |
| Log-in and sign-up | 5 a minute | address |
| Wrong passwords: log-in, and account deletion | 5 in 15 minutes | address + email (log-in), account (deletion) |
| Photos in one upload request | 10 | request |

**nginx** (`deploy/nginx/nginx.conf`), before Python: 10 requests a second per address on the API (bursts of 40),
30 a second on the media files (bursts of 100), 5 a minute for log-in and sign-up, 20 open connections per
address, a 1 MB body limit except on the upload routes (200 MB), and short timeouts for slow clients.

**uvicorn:** at most 200 requests at once (`--limit-concurrency`), then "busy" (503).

**The API's map** (`/api/docs`, `/api/openapi.json`) is off when the app is live (`MOCK_MODE=0`). This also closes the
note about it in the [2026-12-07 report](../2026-12-07-audit/REPORT.md).

**Considered and left out: a limit on heavy work per account** (uploads, video builds, the data export: 20 an
hour). Accounts are free, so a new account gets around it, while a real seller re-recording lines and rebuilding
videos could reach it in the middle of their work. The flood limits, the size limits (15 MB a photo, 30 MB an audio
file, 10 photos a request, 1 MB on the other routes) and ffmpeg's own limit (one job per processor core, the rest
wait in line; one build per ad at a time) cover the rest. What remained, the disk slowly filling up, needs other
tools: a storage cap per account (#26) and an alert when the server's disk gets full (#31).

Tests: `backend/tests/test_limits.py`. One of them keeps nginx in step: a new upload route missing from nginx's
upload routes makes it fail.

## Open risks

### 1. Faked address: the per-address limits can be bypassed

**Severity:** High once the app is public. Not exposed when found.

**What happens.** The backend identifies a visitor by `request.client.host`. uvicorn takes it from the **leftmost**
entry of the `X-Forwarded-For` header, because it trusts that header from anyone (`--forwarded-allow-ips "*"` in
`backend/Dockerfile`). nginx **adds** its own entry to the header the visitor sent, instead of replacing it
(`$proxy_add_x_forwarded_for` in `frontend/proxy.inc`, now `deploy/nginx/proxy.inc`). So a visitor who sends their own `X-Forwarded-For` chooses
the address the backend sees. A new fake address on each request gets fresh limits each time. The result is
unlimited password guessing, and the planned per-address flood limit doesn't hold either.

**Why it's not exposed today.** The app isn't public yet, and nginx only listens on `127.0.0.1`. Caddy 2.5 and later,
with no `trusted_proxies`, replaces the header with the real address, which also closes the hole. That depends on
Caddy's version and configuration, which live outside this repository. This is the same lead as the first one in
[2026-12-07 NEEDS-VALIDATION](../2026-12-07-audit/NEEDS-VALIDATION.md).

**Fix.** Take the address from the connection itself, which can't be faked, and have each server trust only the server
directly in front of it:
- **nginx:** use the address Caddy passes on (`real_ip_header X-Forwarded-For`) only when the connection comes from
  Caddy (`set_real_ip_from`, Caddy's address only); otherwise use the connection's address. Then **replace** the header
  for the backend: `X-Forwarded-For $remote_addr`.
- **backend:** trust forwarded headers from nginx only, not from `*`.
- **Later, with Cloudflare:** Caddy trusts only Cloudflare's published address ranges and reads `CF-Connecting-IP`.

**Status:** Fixed in #25. Checked on 2026-12-11 by running nginx (1.24) and uvicorn (0.55, the Dockerfile's flags)
with this configuration, the visitor and Caddy connecting from different addresses:

| Request | Address the backend saw |
|---|---|
| Visitor, straight to nginx, with `X-Forwarded-For: 1.2.3.4` | the visitor's own (header ignored) |
| Through Caddy, which wrote the visitor's address | the visitor's |
| Through a Caddy that *adds* to the visitor's header (`1.2.3.4, <visitor>`) | the visitor's (the last one, Caddy's) |
| Visitor writing Caddy's address in the header | the visitor's own (header ignored) |
| Visitor straight to uvicorn, with a header | the visitor's own (uvicorn believes nginx only) |

Checked again the same day with the real `docker compose` stack (Docker 29.1, nginx 1.29.8, the repository's
images; the address the backend counted read from its "rate limited" log line):

| Request | Address the backend counted |
|---|---|
| Through the published port, the way Caddy comes in (nginx saw it from `10.231.42.1`), header `198.51.100.7` | `198.51.100.7` |
| The same, header `1.2.3.4, 198.51.100.8` | `198.51.100.8` |
| Another container (`10.231.42.50`) straight to nginx, header `1.2.3.4` | `10.231.42.50` |
| Another container (`10.231.42.51`) straight to the backend, header `1.2.3.4` | `10.231.42.51` |

How it works: in `docker-compose.yml` the containers have fixed addresses. nginx (`10.231.42.10`) believes
`X-Forwarded-For` only from the network's gateway (`10.231.42.1`), where Caddy's connections arrive, and takes
the last address in it (`real_ip_recursive off`). Otherwise it uses the connection's address. It then **replaces**
the header for the backend (`X-Forwarded-For $remote_addr`). The backend believes it from nginx only
(`FORWARDED_ALLOW_IPS=10.231.42.10`, no more `*`).

### 2. Large attacks from many addresses (DDoS, botnets)

**Severity:** High once the app is public. Can't be fixed in code.

**What happens.** Every rule counts per address or per account. An attack from thousands of addresses, each staying
under the limit, gets through. A large flood also fills the server's internet connection before nginx can refuse
anything, so the site goes down for real users even though each request is refused.

**Fix.** A service in front of the server, which absorbs the traffic on its own network:
- **Cloudflare, free plan:** flood protection, Bot Fight Mode, the server's address hidden. The server's firewall then
  accepts web traffic only from Cloudflare's address ranges, so nobody can go around it.
- **Cloudflare Turnstile** on sign-up and log-in: an invisible "real browser" check that a script calling the API
  directly can't pass.
- **To remember:** payment providers (Konnect, Flouci) will call the backend to confirm payments; Cloudflare must
  let their addresses through.

**Status:** Open. Before launch (roadmap item 4, with Caddy, Sentry and backups).

## Accepted for now

| Risk | Why it's accepted |
|---|---|
| Many phones share one address on mobile networks: real users may wait a minute | Rare while there are few users; the numbers can be changed in `.env` |
| The counts are kept in memory: they reset on restart and count one process only | The backend runs one process (`--workers 1`); they move to Redis if it ever runs on several servers |
| One account guessed from many addresses is slowed down, not stopped | The upside: an attacker can't lock the real owner out. Turnstile (risk 2) closes it |
| No cap on the total storage of one account: the disk can slowly fill up | A storage cap per account (#26), and an alert when the disk gets full (#31) |
