# Roadmap

What's planned after the move to two servers (decision [001](decisions/001-two-servers-react-frontend.md)), in
order. Update the status as things land.

| # | Item | Why | Status |
|---|---|---|---|
| 1 | **Async background jobs** | 4 jobs at a time for all users; waiting jobs block threads ([005](decisions/005-async-jobs-before-redis.md)) | Done (branch `async-jobs`) |
| 2 | **CI** (GitHub Actions): backend tests, frontend type check + build, Docker build, on every PR | catch breakage before merging, not by hand | **Next** |
| 3 | **Generated API types** (openapi-typescript): the frontend's types made from the backend's API | a backend change that breaks the frontend fails the build | To do |
| 4 | **Before launch:** Caddy HTTPS, **Sentry** (error reports from backend and browser), **daily database backups** to R2 | security, knowing about errors, not losing data | To do |
| 5 | **Redis:** job queue, shared "already running" locks, login throttling | several processes on one machine, deploys without killing jobs ([006](decisions/006-scaling-order.md)) | When one process isn't enough |
| 6 | **Media on R2 + CDN** with signed links | disk space, a second server, faster video downloads | When the disk fills or a 2nd server is needed |

## Not built yet (product)
From the main README:
- payment for credit packs (Konnect / Flouci);
- a phone check for the free trial;
- email verification and password reset by email;
- usage limits per account;
- a library of consenting Tunisian voice actors;
- the final, lawyer-reviewed legal pages.
