# nginx

**nginx** (say "engine-x") is a fast web server. In our project it is the **frontend container**
(`frontend/Dockerfile`, `deploy/nginx/nginx.conf`):
- it serves the built pages;
- it passes `/api`, `/files` and `/healthz` on to the backend;
- it does the login redirects;
- it adds caching and security headers.

## locations
`nginx.conf` is a list of **locations**: rules that say "for URLs like this, do that".

```nginx
location /api/ { proxy_pass http://backend; }   # pass on to the backend
location = /   { try_files /index.html =404; }  # serve the homepage file
```

`try_files` means "serve this file if it exists, otherwise do the next thing".

## Asking the backend before serving a page: `auth_request`
Only the backend knows who is logged in. Before serving `/app`, nginx makes a small hidden request to
`/api/auth/gate/app`, passing the visitor's cookie, and looks only at the answer's status code:
- **204:** serve the page;
- **401:** send the visitor to `/login` (a 303 redirect);
- **403:** send them to `/app`.

That's how the old server-side redirects still work. See decision [003](../decisions/003-nginx-serves-the-frontend.md).

## Caching: why `/assets/` can be kept a year
A browser keeps copies of files to load pages faster, and the server tells it for how long, with `Cache-Control`.
- Vite names the built files after their content: `app-BvuQLeAa.js`. A new build gives new names, so an old copy
  can never be wrong. nginx says "keep it a year" (`immutable`).
- The pages (`app.html`…) keep the same name across builds, so nginx says `no-cache`: "check for a newer version
  every time". That check is cheap, because the server answers "not changed" when nothing changed.

## Security headers
Small instructions sent with every answer (in `deploy/nginx/headers.inc`):

| Header | Meaning |
|---|---|
| `X-Content-Type-Options: nosniff` | the browser must trust the file type we send, not guess it |
| `X-Frame-Options: DENY` | no other site may show our pages inside a frame (protects against clickjacking) |
| `Referrer-Policy: same-origin` | don't tell other sites which of our pages a visitor came from |

## Two problems the code review found
- **Addresses change:** nginx looked up `backend`'s address once, at start. Docker can give a recreated container
  a new address, and then nginx kept calling the old one, so every API call failed with a **502 Bad Gateway**.
  Fix: `resolver 127.0.0.11 valid=10s` (Docker's internal address book) plus `resolve` on the server line. nginx
  now looks the address up again every 10 seconds.
- **Raw page files:** `/admin.html` could be opened directly, skipping the gate. Now those files return 404 unless
  reached through `/admin`, `/app` or `/login`.

## Words to know
| Word | Meaning |
|---|---|
| 204 / 303 / 307 / 401 / 403 / 404 / 502 | no content / see other page / redirect, same method / not logged in / not allowed / not found / the server behind the proxy didn't answer |
| Upstream | the server nginx passes requests on to (our backend) |
| Unprivileged image | an nginx container that runs as a normal user, not root (so it listens on port 8080, not 80) |
