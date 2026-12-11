# Security

Security audits of chouflyAd: what was checked, what was found, and what is still open.

## Audits

| Date | Code checked | How | Result |
|---|---|---|---|
| [2026-12-07](2026-12-07-audit/REPORT.md) | `main` @ `5d42263` | Cloudflare [security-audit skill](https://github.com/cloudflare/security-audit-skill), quick profile (partial pass) | 8 confirmed (1 high, 3 medium, 4 low), 3 to check against production |
| [2026-12-11](2026-12-11-rate-limits/REPORT.md) | `main` @ `8a6bdcc` | Manual review of rate limits and the request path (#25) | Faked address: fixed in #25. Still open before launch: large attacks from many addresses (Cloudflare) |

## Files of an audit

```
2026-12-07-audit/
  REPORT.md             start here: summary, findings table, fixes, what was not covered
  FINDINGS-DETAIL.md    each medium/high finding step by step: trace, reproduction, fix
  NEEDS-VALIDATION.md   leads that depend on production facts (Caddy, ADMIN_EMAILS, disk size)
  findings.json         the same findings as data (the skill's schema)
```

Paths such as `agents/v-04/artifacts/...` inside the reports point to the audit's evidence files (test harnesses and their output). They were kept outside the repository with the rest of the audit run.

## Findings (2026-12-07)

All 8 confirmed findings are fixed in the `fix/security-audit` branch, with regression tests in `backend/tests/test_security.py`.

| Severity | Finding | Status |
|---|---|---|
| High | Credits are given back after the provider already did the work, when the script is edited mid-job | Fixed: credits are captured as soon as the provider delivers (`jobs._paid`); the script can't be saved while a step runs (`ad_busy`) |
| Medium | An empty `SECRET_KEY` falls back to a public key: anyone can forge a login | Fixed: a random key kept in `DATA_DIR/.secret_key` (0600); `docker-compose.yml` refuses to start without `SECRET_KEY` |
| Medium | On SQLite, a deleted account's cookie logs in as the next new account | Fixed: the cookie also carries the account's creation time (`deps.session_user`). Everyone is logged out once after the update |
| Medium | Voice uploads run ffmpeg on the single worker's event loop, with no timeout | Fixed: run on a thread; ffmpeg stopped after 15 min (ffprobe 1 min); recordings converted up to 10 min |
| Low | The data export shows internal provider error codes the app hides | Fixed: the export filters each ad like the app does |
| Low | Every brand logo upload leaves a temp file behind | Fixed: removed after the request; someone else's brand refused before the upload is processed |
| Low | `voice_id` is put unencoded in the ElevenLabs URL | Fixed: `[A-Za-z0-9_-]{1,64}` only, and URL-encoded |
| Low | On SQLite, one account can overwrite another's actor or place picture | Fixed: only the very library item the ad made (same owner and creation time) |

Still open, to check against production: ~~Caddy's `X-Forwarded-For` handling (login throttle)~~ (no longer depends on Caddy: fixed in #25, see 2026-12-11), that every `ADMIN_EMAILS` address already has an account, and the disk size (free final-video rebuilds).

## Open risks (2026-12-11)

| Severity | Risk | Status |
|---|---|---|
| High once public | A visitor can fake their address in `X-Forwarded-For` and get around every per-address limit | Fixed in #25: nginx and the backend take the address from the connection and believe only the server in front; checked with nginx and uvicorn |
| High once public | Attacks from thousands of addresses get past per-address limits and can fill the server's connection | Open: the [deployment checklist](../deployment-checklist.md) for now (firewall, fail2ban, the hosting provider's flood protection); Cloudflare and Turnstile later |
