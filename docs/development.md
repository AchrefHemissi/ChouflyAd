# Development

Rules for contributing and a tour of the code.

[← Back to the README](../README.md)

## Rules

> [!IMPORTANT]
> - Only clone or convert voices you have **written permission** to use.
> - Don't use real people's faces without permission. The AI actor is generated.
> - Label AI ads as AI-generated where platforms require it.

---

## For developers

Why it is built this way, the decisions we made and the technical ideas behind them: **[docs/](README.md)**.

```
backend/     FastAPI: the API, background jobs, video assembly (Python). Paths below are inside this folder.
frontend/    React + Vite: the pages (TypeScript). In production nginx serves the built files and passes
             /api, /files and /healthz on to the backend (frontend/Dockerfile).
deploy/      the server's settings: nginx/ (the front door: pages, rate limits, the visitor's real address)
docs/        decisions, concepts and the roadmap
.env         settings for both, next to the main README
Makefile     the short commands (make help)
docker-compose.yml   deployment: db, backend, frontend
```

The backend is one web server (FastAPI) serving the API, organized in **layers**. Each layer only calls the one
below it:

```
app/main.py, app/cli.py          entry points: wire the layers together (web server, admin commands)
     ↓
app/presentation/                routes, request schemas, permissions, CLI: read input, call services
     ↓
app/services/                    business rules: accounts, ads, consent, AI steps, video
     ↓
app/repositories/                the only code that touches the database, the media folder, old files
     ↓
app/infrastructure/              settings, database connection and tables, password hashing
```

`tests/test_architecture.py` **fails if a file breaks these rules**: a file outside the layer folders, a router
importing the database, a service importing FastAPI, infrastructure importing a service, and so on. If it fails, move
the code to the right layer instead of loosening the rule.

<details>
<summary><b>Every backend file</b></summary>

```
app/
  main.py              entry point: builds the web app (migrations + recovery at startup, session, headers, routers)
  cli.py               entry point: python -m app.cli … (updates the database, then runs the command)

  presentation/        HTTP and command line
    routers/             one file per area
      auth.py              /api/auth/signup, login, logout, me; gate/<page> (asked by nginx before a page)
      account.py           /api/account: consent, download my data, delete my account
      projects.py          /api/projects/...  (the 6 steps; also receives uploaded files)
      files.py             /files/<ad>/...  (media, owner only)
      system.py            /api/config, /api/voices
      health.py            /healthz
    schemas.py           validated request bodies
    deps.py              "who is logged in", "may they open this ad"
    cli.py               the admin commands (import-legacy, create-user, reset-password, list-users)

  services/            business logic (no SQL, no HTTP)
    accounts.py          sign-up, log-in, consent, export zip, delete account
    projects.py          an ad's life cycle and progress rules (script, photos, recordings, costs, recovery)
    jobs.py              runs the slow steps in the background (credits, statuses, "already running")
    background.py        the job loop: jobs wait for the AI providers together (async), limits per provider
    scenario.py          the text AI plans the person's text into scenes (borders, type, label, direction)
    llm.py               the text AI, through OpenRouter (any model)
    script_writer.py     the free cutter, and the old 'AI writes the script' option
    generators.py        ElevenLabs voice, fal.ai images / lip sync / b-roll (or test-mode fakes)
    assemble.py          FFmpeg: final 9:16 video
    media.py             FFmpeg helpers, placeholder media
    legacy.py            importing data from older versions
    health.py            is the app able to work

  repositories/        data access (returns plain dicts)
    users.py             users table
    projects.py          projects table (state JSON, version, row locking)
    media_files.py       the media folder on disk
    legacy.py            the first database and old project.json files (read-only)
    system.py            database health

  infrastructure/      used by everything above, never imports it
    config.py            every setting, read from .env
    db.py                SQLAlchemy engine/session, migrations runner
    models.py            tables: users, projects
    security.py          password hashing (scrypt) and login throttling

migrations/          database schema versions (Alembic)
assets/music/        the default music track (default.mp3, not in git)
tests/               pytest: architecture rules, accounts, consent, export, deletion, ownership, ads, storage, import
Dockerfile           the backend image (docker-compose.yml)
```
</details>

<details>
<summary><b>Every frontend folder</b></summary>

React + TypeScript, built by Vite. One HTML file per page, at the same URLs as always:

```
index.html  terms.html  privacy.html    /  /terms  /privacy  (static HTML, a little script for the language)
auth.html  app.html  admin.html         /login + /signup,  /app,  /admin  (React)
src/
  lib/                 shared by every page: api.ts (calls to the backend), i18n.ts + texts.ts (French/English/Arabic),
                       toast.ts, types.ts
  components/          shared pieces: dialogs, toasts, the language menu, the glow
  styles/              the CSS: base.css (shared design), landing, auth, app, admin, legal
  pages/               the scripts of the static pages
  auth/  admin/        the /login + /signup and /admin pages
  app/                 /app: main.tsx (start), Layout.tsx (sidebar, top bar), routes.tsx (the #addresses)
    pages/               home, my actors / places / brands, settings
    ad/                  an ad, step by step: store.ts (state), model.ts (rules), AdPage.tsx, Studio.tsx, steps/
    shared/              pieces used by several screens
public/              copied as is (images, display.js)
Dockerfile           the production image: the built pages + nginx (its settings: deploy/nginx/)
```

The code was ported one-to-one from the first frontend (plain HTML/JS, removed after the port); comments like
`(web/js/app.js: renderHome)` name the function it came from, in the git history.
</details>

**Where to put new code:** a new URL goes in `presentation/routers/`; what it decides goes in `services/`; how it's
stored goes in `repositories/` (plus a change in `infrastructure/models.py` and a migration if a table changes).

**Run the tests:** `make test` (or, in `backend/`: `pip install -r requirements-dev.txt`, then `python -m pytest`).
To run them on PostgreSQL: `DATABASE_URL=postgresql+psycopg://user:pass@host/db python -m pytest`.
Before a pull request: `make check`.

**Changing the database schema:** edit `app/infrastructure/models.py`, then (in `backend/`)
`alembic revision --autogenerate -m "what changed"`, check the new file in `migrations/versions/`, and commit it.
It's applied automatically at the next start.
