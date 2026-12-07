# 001: Two layers, two servers, frontend in React

- **Date:** 2026-12-06
- **Status:** Done (PR #1, merged 2026-12-07)

## The problem
The app was one FastAPI server serving everything: the API and the pages. The pages were plain HTML and JavaScript in
`web/`, with one 2,040-line `app.js` that redrew whole screens with `innerHTML`. That worked, but:
- the future features (a pro video editor: timelines, waveforms, video previews) need a real UI framework and its
  libraries (Remotion, wavesurfer, timeline components);
- the frontend and the backend could not be built, deployed or scaled separately.

## What we decided
- **Two folders:** `backend/` (FastAPI, the API only) and `frontend/` (React).
- **Two servers, two commands:**
  - on your computer, `python run.py` in `backend/` and `npm run dev` in `frontend/`;
  - in production, two containers (see [003](003-nginx-serves-the-frontend.md)).
- **Frontend stack:**
  - **React 19 + TypeScript**;
  - **Vite** to build;
  - **React Router** (hash URLs like `/app#settings`, as before);
  - **Zustand** for shared state.
- **One HTML file per page** (`index.html`, `auth.html`, `app.html`, `admin.html`, `terms.html`, `privacy.html`),
  so every URL and every page's CSS stays exactly as it was.
- **The texts** keep the app's own translation function (`t()`, French / English / Arabic) instead of the
  react-i18next library: its plural rules would have changed some Arabic sentences.
- **The browser sees one address:** in development the Vite server passes `/api`, `/files` and `/healthz` on to the
  backend; in production nginx does it.

## What we did not choose, and why
- **CORS** (the browser calling the backend directly at another address): logging in uses a session cookie, and
  cookies across two addresses need extra settings and are easy to get wrong. A proxy keeps "one address" and the
  cookie just works. See [concepts/frontend-backend-proxy.md](../concepts/frontend-backend-proxy.md).
- **A redesign while porting:** rejected. Changing the look and the architecture at the same time makes it
  impossible to know what broke what. See [002](002-one-to-one-port-proven-by-tests.md).
- **Next.js / server rendering:** not needed. The app is behind a login, so search engines don't matter there, and
  a plain built React app is simpler to host.

## What it means
- **Moving the backend:** the backend moved into `backend/`, so its database and media folders moved too
  (`backend/data`, `backend/projects`). See [007](007-small-rules.md) for older copies.
- **The old frontend:** `web/` was deleted at the end (phase 5). Comments like `(web/js/app.js: renderHome)` in the
  React code name the function each piece came from; the old file is in the git history.
- **How it was done:** six phases, one commit each:

  | Phase | Content |
  |---|---|
  | 0 | Move the backend into `backend/` |
  | 1 | React foundation |
  | 2 | Simple pages |
  | 3a | App screens |
  | 3b | Ad wizard |
  | 4 | Docker + nginx |
  | 5 | Delete `web/` |
