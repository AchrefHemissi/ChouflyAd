# 003: nginx serves the pages and protects them by asking the backend

- **Date:** 2026-12-07
- **Status:** Done (phase 4, plus the review fixes)

## The problem
Once the backend serves only the API, something must serve the built React pages in production, and keep the old
server-side redirects:
- `/app` for someone not logged in → `/login`;
- `/login` or `/signup` when already logged in → `/app`;
- `/admin` for someone who isn't an admin → `/app` (or `/login`).

Only the backend knows who is logged in (the session cookie).

## What we decided
- **Three containers** in `docker-compose.yml`:
  - **frontend**, nginx: serves the built pages and passes `/api`, `/files` and `/healthz` on to the backend;
  - **backend**, FastAPI: not reachable from outside;
  - **db**, PostgreSQL.
- **Only the frontend is published**, on `127.0.0.1:8000`, so Caddy (HTTPS) points at the same place as before.
- **Redirects:** before serving `/app`, `/admin`, `/login` or `/signup`, nginx asks the backend, through a feature
  called `auth_request`, at `GET /api/auth/gate/<page>`. The backend answers with a code only, no page:

  | Gate | 204 means | 401 means | 403 means |
  |---|---|---|---|
  | `app` | logged in, serve the page | not logged in → nginx sends to `/login` | (not used) |
  | `admin` | admin, serve the page | not logged in → `/login` | not an admin → `/app` |
  | `login` | not logged in, serve the page | (not used) | already logged in → `/app` |

- **Caching:**
  - built JS and CSS (`/assets/…`) are kept by browsers for a year: their names contain a fingerprint of their
    content, so a new build has new names;
  - the pages themselves are always checked again (`no-cache`).
- **Security headers** on everything nginx answers itself: `nosniff`, `DENY` frames, `same-origin` referrer, as the
  backend did.
- **Safety details** (from the code review):
  - nginx looks the backend's address up again every 10 seconds, so a recreated backend doesn't cause 502 errors;
  - `/app.html`, `/admin.html` and `/auth.html` can't be opened directly, only through the gated addresses.
- **nginx runs as a normal user** (the "unprivileged" image, port 8080 inside the container).

## What we did not choose, and why
- **Checking login only in the React code:** the page would load first and then jump to `/login`. The old app
  redirected on the server, and the port had to behave the same.
- **Serving the pages from FastAPI:** that keeps the two layers glued together, and every page request would cost a
  Python worker.
- **Two public addresses** (one for the API, one for the pages): see CORS in [001](001-two-servers-react-frontend.md).

## What it means
- **The first deploy** after this change needs `docker compose up -d --build --remove-orphans`, to stop the old `app`
  container that held port 8000.
- **Logs:** `docker compose logs -f backend` (the API) and `frontend` (nginx).
- Explained further in [concepts/nginx.md](../concepts/nginx.md) and
  [concepts/docker-compose.md](../concepts/docker-compose.md).

## Later change (2026-12-11): nginx's settings moved to `deploy/nginx/`
With the rate limits and the visitor's real address (#25), nginx became the front door of the server, not only the
server of the pages. Its settings (`nginx.conf`, `proxy.inc`, `headers.inc`) moved from `frontend/` to
`deploy/nginx/`, next to the other server settings. The image is still built from `frontend/`: docker-compose.yml
gives the build `deploy/nginx/` as a second folder (`additional_contexts`, named `nginx`).
