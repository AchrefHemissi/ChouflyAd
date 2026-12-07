# Pages and routing: who decides what you see

## Two levels of "address"
A URL like `https://chouflyad.tn/app#abc123/3` has two parts that are handled in different places:

| Part | Example | Handled by |
|---|---|---|
| **path** | `/app` | the **server**: it chooses which HTML page to send |
| **hash** (after `#`) | `#abc123/3` | the **browser**: JavaScript chooses which screen to draw |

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

## Level 2: inside `/app`, the hash picks the screen
- `/app` (no hash) → my ads;
- `/app#settings` → settings;
- `/app#actors`, `#places`, `#brands` → the libraries (`#actors/new` → make a new one);
- `/app#<ad id>/3` → step 3 of an ad.

When the hash changes, the JavaScript draws the matching screen **without reloading the page**. This is called
**client-side routing**. It's the same old app (`web/js/app.js`, `route()`) and new app (React Router's hash router,
`frontend/src/app/routes.tsx`), which is why every old link still works.

The screens get their data from the API as JSON (`GET /api/projects/<id>`), never as HTML.

## Hash vs query parameters
| | Query parameters (`/app?page=settings`) | Hash (`/app#settings`) |
|---|---|---|
| Sent to the server? | yes | **no**, it stays in the browser |
| Changing it reloads the page? | yes | **no**, JavaScript draws another screen |
| Back / Forward buttons | work | work |

Query parameters are for things the **server** must know (like `/api/admin/costs?days=7`). The hash is for things
only the **browser** needs, such as which screen to show.

## Words to know
| Word | Meaning |
|---|---|
| Path | the part of the URL after the domain, before `?` and `#` |
| Query parameters | `?key=value` after the path; sent to the server |
| Hash / fragment | the part after `#`; never sent to the server |
| Client-side routing | the browser's JavaScript chooses the screen from the URL, without asking the server for a page |
| Server-side redirect | the server answers "go to this other URL instead" (a 303 or 307) before sending any page |
