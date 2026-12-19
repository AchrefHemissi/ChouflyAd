<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../frontend/public/img/logo-dark.svg">
    <img alt="chouflyAd" src="../frontend/public/img/logo.svg" width="72">
  </picture>
</p>

<h1 align="center">chouflyAd · project notes</h1>

<p align="center">
  Why the project is built the way it is, and the technical ideas behind it, explained simply.<br>
  <sub>The main <a href="../README.md">README</a> says <b>how</b> to install, run and deploy. These notes say <b>why</b>.</sub>
</p>

<p align="center">
  <a href="#decisions">Decisions</a> ·
  <a href="#concepts">Concepts</a> ·
  <a href="roadmap.md">Roadmap</a> ·
  <a href="security/README.md">Security</a> ·
  <a href="../README.md">Back to the README</a>
</p>

---

```
docs/
  README.md        this page
  roadmap.md       what is planned next, in which order, and why
  setup.md, using-the-app.md, costs-and-credits.md, data-and-privacy.md,
  errors-and-troubleshooting.md, development.md, deployment.md    the guides that used to be in the README
  benchmark.md, agents.md, copilot.md, example-baggy-ad.md                   the models, the AI roles, and a real run
  decisions/       one file per decision: the problem, what we chose, what we rejected
  concepts/        technical ideas explained from zero (threads, async, nginx, Docker…)
  security/        security audits: what was checked, what was found, what is still open
  vision/          where the product goes: the AI video editor for ads, with mock-ups
  deployment-checklist.md   what to set up on the server itself: SSH, firewall, Caddy, fail2ban, updates
  email-forwarding.md       receiving email at @chouflyad.com for free, forwarded to your own inbox
  assets/          the brand: logo, colors, font, the README banners
```

## Decisions

| # | Decision | Status |
|---|---|---|
| [001](decisions/001-two-servers-react-frontend.md) | Two layers, two servers: FastAPI backend (API only) and React frontend | Done |
| [002](decisions/002-one-to-one-port-proven-by-tests.md) | Port the frontend one-to-one, and prove nothing changed | Done |
| [003](decisions/003-nginx-serves-the-frontend.md) | nginx serves the pages and protects them by asking the backend | Done |
| [004](decisions/004-old-bugs-fixed-in-a-separate-pr.md) | Keep the old app's bugs during the port, fix them in a separate PR | Done |
| [005](decisions/005-async-jobs-before-redis.md) | Make the background jobs async before adding Redis | Done |
| [006](decisions/006-scaling-order.md) | Scaling order: async → more processes (Redis) → more servers (R2) | Agreed |
| [007](decisions/007-small-rules.md) | Small rules: container user `sbou3i`, no cache files in git, old data folders | Done |
| [008](decisions/008-keep-the-ad-in-one-record.md) | Keep each ad in one record: the save line is 1 ms, fal is 90 s | Agreed |
| [009](decisions/009-the-ad-as-a-timeline.md) | Store the ad as a timeline: scenes with ids, each with its own layers and what was made | Accepted |
| [010](decisions/010-remotion-for-the-preview.md) | Remotion for the live preview; ffmpeg keeps making the final video | Proposed |

## Concepts

| Concept | In one line |
|---|---|
| [Frontend, backend and the proxy](concepts/frontend-backend-proxy.md) | Why the browser sees one address while there are two servers |
| [Pages and routing](concepts/pages-and-routing.md) | The server picks the page by path; the browser picks the screen by `#hash` |
| [What the browser receives](concepts/what-the-browser-receives.md) | An empty HTML page + a JavaScript program that builds the screens from JSON |
| [nginx](concepts/nginx.md) | The web server in front: pages, redirects, caching, security headers |
| [Docker and docker compose](concepts/docker-compose.md) | Images, containers, services, volumes, healthchecks, orphans |
| [Threads, async and the event loop](concepts/threads-async-event-loop.md) | Why `await` lets one thread wait for hundreds of jobs |
| [The GIL: threads vs processes](concepts/gil-threads-processes.md) | Why more threads don't make Python faster, and processes do |
| [Provider limits, the ad's lock, waiting vs working](concepts/limits-locks-and-cpu.md) | Calls at once per provider, why we never wait inside `projects.edit`, why ffmpeg isn't async |
| [Database connection pool](concepts/database-connection-pool.md) | What "15 connections per process" means |
| [Job queue and Redis](concepts/job-queue-redis.md) | How several processes share the work without paying twice |
| [Object storage (R2) and CDN](concepts/object-storage-cdn.md) | Where media goes when one disk is not enough |
| [Proving the UI didn't change](concepts/visual-comparison-testing.md) | Pixel diffs, accessibility trees, behaviour flows |
| [Git, GitHub and pull requests](concepts/git-github-prs.md) | SSH keys, `gh` login, branches, PR order |
| [The Makefile](concepts/makefile.md) | `make dev`, `make check`, `make deploy`: short commands for everyday tasks |

## Adding to these notes

- **A new decision:** copy the template in [decisions/README.md](decisions/README.md), number it, and add it to the table above.
- **A new concept:** one file in `concepts/`, written for someone who has never heard of it, and one line in the table above.
