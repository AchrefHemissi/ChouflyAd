# Deploying on a server

Putting chouflyAd on a server, scaling it later, and what is not built yet.

[← Back to the README](../README.md)

## Deploying on a server

One Linux server (a small VPS is enough to start) with Docker:

```bash
git clone git@github.com:AchrefHemissi/ChouflyAd.git && cd ChouflyAd
cp .env.example .env
#   in .env set: MOCK_MODE=0, the API keys, SESSION_HTTPS_ONLY=1,
#   SECRET_KEY=<python -c "import secrets; print(secrets.token_urlsafe(48))">
#   POSTGRES_PASSWORD=<another long random value>
make up                                                      # docker compose up -d --build --remove-orphans
make cli-docker ARGS="create-user --email you@example.com"
```

This starts three containers: **db** (PostgreSQL), **backend** (the API, with FFmpeg and Arabic fonts inside) and
**frontend** (nginx: the pages, and the way in to the backend, which is not reachable from outside). Data lives in
Docker volumes: `pgdata` (database) and `media` (files). The frontend listens on `127.0.0.1:8000` only, so put
**HTTPS** in front, e.g. with Caddy 2.5 or later (`/etc/caddy/Caddyfile`, it gets the certificate automatically):

```
chouflyad.com {
    reverse_proxy 127.0.0.1:8000
}
```

Then go through the [deployment checklist](deployment-checklist.md): SSH keys only, firewall, Caddy timeouts,
fail2ban, updates.

The containers have fixed addresses on their own network (`10.231.42.0/24`, in `docker-compose.yml`): that is how
nginx and the backend know which server to believe about the visitor's address, for the rate limits. The first
`make deploy` after this change needs `docker compose down` before it, so Docker makes the network again.

| Task | With `make` | The same without `make` |
|---|---|---|
| Health check | | `GET /healthz` returns `{"ok": true}` when the app and database are fine (Docker uses it too) |
| Logs | `make logs S=backend` (`S=frontend` for nginx) | `docker compose logs -f backend` |
| Update (migrations run by themselves) | `make deploy` | `git pull && docker compose up -d --build --remove-orphans` |
| Backup (daily), plus a copy of the `media` volume | `make backup` | `docker compose exec db pg_dump -U chouflyad chouflyad > backup.sql` |
| Admin commands | `make cli-docker ARGS="list-users"` | `docker compose exec backend python -m app.cli list-users` |

No `make` on the server yet? `sudo apt install make` (Debian, Ubuntu).

- The first update after the split into backend + frontend needs `--remove-orphans` (included in `make up` and
  `make deploy`), to stop the old `app` container that held port 8000.
- **Moving your local ads to the server:** copy your `backend/projects/` folder into the `media` volume, then run
  `make cli-docker ARGS="import-legacy --email you@example.com"`.

### Scaling later

Today it's one app process: background jobs and login throttling live in memory. That's fine for a first group of
users. The jobs are async: one process waits for many AI calls at once, up to each provider's limit (`JOB_LIMITS` in
`.env`, see [decision 005](decisions/005-async-jobs-before-redis.md)). When you need more: move jobs to a queue
(e.g. RQ + Redis) so several app processes can run, and media to object storage (S3 / Cloudflare R2). The database
part is already ready for that (PostgreSQL, row locking on updates). The order: [roadmap](roadmap.md).

### Not built yet

Payments, email verification at sign-up, usage limits per account, and a library of consenting Tunisian voice
actors. See the [roadmap](roadmap.md).
