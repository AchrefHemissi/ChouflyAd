# Security

Security audits of chouflyAd: what was checked, what was found, and what is still open.

## Audits

| Date | Code checked | How | Result |
|---|---|---|---|
| [2026-12-07](2026-12-07-audit/REPORT.md) | `main` @ `5d42263` | Cloudflare [security-audit skill](https://github.com/cloudflare/security-audit-skill), quick profile (partial pass) | 8 confirmed (1 high, 3 medium, 4 low), 3 to check against production |

## Files of an audit

```
2026-12-07-audit/
  REPORT.md             start here: summary, findings table, fixes, what was not covered
  FINDINGS-DETAIL.md    each medium/high finding step by step: trace, reproduction, fix
  NEEDS-VALIDATION.md   leads that depend on production facts (Caddy, ADMIN_EMAILS, disk size)
  findings.json         the same findings as data (the skill's schema)
```

Paths such as `agents/v-04/artifacts/...` inside the reports point to the audit's evidence files (test harnesses and their output). They were kept outside the repository with the rest of the audit run.

## Open findings (2026-12-07)

| Severity | Finding | Where to fix |
|---|---|---|
| High | Credits are given back after the provider already did the work, when the script is edited mid-job | `backend/app/services/jobs.py`, `backend/app/presentation/routers/projects.py` |
| Medium | An empty `SECRET_KEY` falls back to a public key: anyone can forge a login | `backend/app/infrastructure/config.py`, `docker-compose.yml` |
| Medium | On SQLite, a deleted account's cookie logs in as the next new account | `backend/app/presentation/deps.py`, `routers/auth.py`, a migration |
| Medium | Voice uploads run ffmpeg on the single worker's event loop, with no timeout | `backend/app/presentation/routers/projects.py`, `backend/app/services/media.py` |
| Low | The data export shows internal provider error codes the app hides | `backend/app/services/accounts.py` |
| Low | Every brand logo upload leaves a temp file behind | `backend/app/presentation/routers/brands.py` |
| Low | `voice_id` is put unencoded in the ElevenLabs URL | `backend/app/presentation/schemas.py`, `backend/app/services/generators.py` |
| Low | On SQLite, one account can overwrite another's actor or place picture | `backend/app/services/actors.py`, `places.py`, `jobs.py` |

To check against production: Caddy's `X-Forwarded-For` handling (login throttle), that every `ADMIN_EMAILS` address already has an account, and the disk size (free final-video rebuilds).
