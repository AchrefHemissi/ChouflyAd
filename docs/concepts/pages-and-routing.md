# Pages and routing: who decides what you see

## Two levels of "address"
A URL like `https://chouflyad.com/app/ads/abc123/voice` is handled in two places:

| Part | Example | Handled by |
|---|---|---|
| **the page** | `/app` | the **server**: it chooses which HTML page to send |
| **the screen** | `/ads/abc123/voice` (after `/app`) | the **browser**: JavaScript chooses which screen to draw |

## Level 1: the server picks the page by its path
There is one HTML file per page:

| URL | File | Checked before sending it |
|---|---|---|
| `/` | `index.html` | nothing |
| `/terms`, `/privacy` | `terms.html`, `privacy.html` | nothing |
| `/login`, `/signup` | `auth.html` | already logged in → redirect to `/app` |
| `/app` | `app.html` | not logged in → redirect to `/login` |
| `/admin` | `admin.html` | not logged in → `/login`; not an admin → `/app` |

The HTML is almost empty: a frame, the CSS and the JavaScript. Before the migration, FastAPI sent these files
(`pages.py`). Now nginx sends them and asks the backend for the redirects (see
[decision 003](../decisions/003-nginx-serves-the-frontend.md) and [nginx.md](nginx.md)).

## Level 2: inside `/app`, the rest of the path picks the screen
- `/app` → my ads;
- `/app/settings` → settings;
- `/app/actors`, `/app/places`, `/app/brands` → the libraries (`/app/actors/new` → make a new one, `/app/brands/<id>` → edit a brand);
- `/app/ads/<ad id>/voice` → an ad at one of its steps: `product`, `script`, `voice`, `actor`, `place`, `scenes`, `video`.

The server sends `app.html` for every `/app/...` address. React Router (`frontend/src/app/routes.tsx`) reads the
path and draws the matching screen. Moving to another screen changes the address **without reloading the page**:
this is called **client-side routing**.

The screens get their data from the API as JSON (`GET /api/projects/<id>`), never as HTML.

Old links like `/app#abc123/3` or `/app#settings` (the app used the hash before) are turned into the new address
when the page opens, so bookmarks still work (`fromOldHash` in `frontend/src/app/nav.ts`).

## Path vs query parameters
Query parameters (`?key=value`) are for things that filter what is shown, like `/api/admin/costs?days=7`. Which
screen to show is part of the path.

## Words to know
| Word | Meaning |
|---|---|
| Path | the part of the URL after the domain, before `?` |
| Query parameters | `?key=value` after the path; sent to the server |
| Client-side routing | the browser's JavaScript chooses the screen from the URL, without asking the server for a page |
| Server-side redirect | the server answers "go to this other URL instead" (a 303 or 307) before sending any page |
