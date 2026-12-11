# Frontend, backend and the proxy

## The two parts
- **Backend** (`backend/`, FastAPI, Python): the rules and the data. It answers **API** requests like
  `GET /api/projects` with JSON, keeps the database, runs the AI jobs and serves the media files (`/files/...`).
- **Frontend** (`frontend/`, React, TypeScript): what runs **in the browser**. It's built into plain HTML, CSS and
  JavaScript files, and it calls the API to get and change data.

## Why the browser must see one address
Logging in sets a **session cookie**: a small signed value the browser sends back with every request so the backend
knows who you are. It carries its own deadline ("valid until"), not the time it was made, so a server clock that
jumps back can't log anyone out (`backend/app/presentation/sessions.py`, #14). A browser sends a cookie only to the
address that set it.

If the pages came from `app.example.com` and the API from `api.example.com`, the browser would treat them as two
different sites:
- calls between them need **CORS** (rules that allow one site to call another);
- the cookie needs special settings, which are easy to get wrong.

## The answer: a proxy
A **proxy** (more precisely a *reverse proxy*) is a server that receives every request and passes some of them on
to another server, then hands the answer back. The browser only ever talks to the proxy, so to the browser there
is **one** site.

```
browser ──► proxy ──┬── /api, /files, /healthz ──► backend (FastAPI)
                    └── everything else ─────────► the built pages
```

- **In development:** `npm run dev` starts Vite's server on http://localhost:5173. It serves the pages and proxies
  `/api`, `/files` and `/healthz` to the backend on port 8000 (`frontend/vite.config.ts`).
- **In production:** nginx does the same job (see [nginx.md](nginx.md)), and **Caddy** sits in front of it for
  HTTPS. That makes two proxies in a row, which is normal.

## Words to know
| Word | Meaning |
|---|---|
| API | the set of URLs the backend answers with data (JSON), not pages |
| Session cookie | the browser's proof of login, signed so it can't be faked |
| CORS | browser rules for one site calling another site's API |
| Reverse proxy | a server in front that passes requests on to the right server |
| Build | turning the TypeScript/React source into plain files a browser can load (`npm run build` → `frontend/dist/`) |
