# Needs validation (prioritised leads, no severity)

## Wildcard proxy-header trust lets a client-supplied X-Forwarded-For entry choose the login-throttle key unless the outer proxy overwrites it

Fingerprint: `backend/Dockerfile:forwarded-allow-ips-wildcard-leftmost-xff-login-throttle-key`

The backend runs uvicorn with --proxy-headers --forwarded-allow-ips "*" (backend/Dockerfile:35-36). With trust-all, uvicorn's ProxyHeadersMiddleware sets request.client.host to the leftmost X-Forwarded-For entry (always_trust -> x_forwarded_for_hosts[0], seen in the 0.55.0 venv source). nginx forwards `X-Forwarded-For $proxy_add_x_forwarded_for` (frontend/proxy.inc:5), which keeps any incoming X-Forwarded-For and appends its peer. nginx has no real_ip handling and no limit_req. The login throttle key is `request.client.host|email` (auth.py:30, accounts.py:76; 5 failures per 10 minutes, config.py:51-52), and there is no per-account limit. So if the out-of-repo TLS proxy passes a client-supplied X-Forwarded-For through, an anonymous attacker can put a new leftmost address on each request and make unlimited online password guesses against any account email. They are limited only by scrypt time (about 30 ms per attempt). Client IPs in the logs can be spoofed the same way. Local reproduction (agents/v-12/artifacts/xff-uvicorn-live.txt) ran the real uvicorn CLI with the Dockerfile flags over loopback HTTP and added the address nginx would append. A constant X-Forwarded-For got 429 after 5 failures. Rotating the leftmost entry gave 12 failures in a row with no 429, then a 200 with the correct password for the dummy account victim@example.com. When the outer proxy replaces the header with the real client address (emulated), the throttle held (429 after 5). Exploitability therefore depends on the deployed outer proxy. The README's suggested setup (Caddy `reverse_proxy` with no trusted_proxies) drops client X-Forwarded-For on Caddy 2.5 and later, which would close the hole. Older Caddy, `trusted_proxies` set, a CDN or load balancer in front, or another reverse proxy would leave it open.

**Claimed root cause:** backend/Dockerfile:35-36 trusts forwarded headers from every peer (`--forwarded-allow-ips "*"`) instead of only the nginx container. frontend/proxy.inc:5 appends to the incoming X-Forwarded-For instead of replacing it or deriving it from a trusted hop. The login-throttle identity (accounts.py:76) is therefore chosen by the client, unless an unobserved outer proxy removes client-supplied X-Forwarded-For.

### Trace
1. `frontend/proxy.inc:5` (entrypoint): `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for` keeps the X-Forwarded-For the client sent and appends nginx's peer address.
2. `backend/Dockerfile:36` (propagation): `--proxy-headers --forwarded-allow-ips "*"`: with always_trust, uvicorn sets scope client host to the leftmost X-Forwarded-For entry.
3. `backend/app/presentation/routers/auth.py:30` (propagation): request.client.host is passed as client_key to accounts.log_in.
4. `backend/app/services/accounts.py:76` (sink): Throttle key is f"{client_key}|{email}". Each new spoofed leftmost address gets a new 5-attempt budget (LoginThrottle, security.py:43-71).

### Evidence
- `backend/Dockerfile:36`: Forwarded headers are trusted from any peer.
- `frontend/proxy.inc:5`: Incoming X-Forwarded-For is kept and appended to, not replaced with $remote_addr. nginx.conf has no real_ip or limit_req.
- `backend/app/services/accounts.py:76`: Throttle is keyed by IP and email only, with no per-account limit.
- `backend/app/infrastructure/config.py:51`: LOGIN_MAX_ATTEMPTS = 5 per IP+email within LOGIN_WINDOW_SECONDS = 600 (line 52).
- `README.md:620`: The documented outer proxy is an operator-supplied Caddy `reverse_proxy 127.0.0.1:8000`, not in the repo. Its X-Forwarded-For handling decides whether this can be exploited.
- `docker-compose.yml:57`: Only nginx is published, on 127.0.0.1:8000, so every internet request reaches it through the outer proxy.

### Blocker
- The deployed outer proxy is not in the repository. It is not observable whether it replaces client-supplied X-Forwarded-For (Caddy 2.5 or later with no trusted_proxies, as in the README example) or passes or appends it (older Caddy, a trusted_proxies setting, a CDN or load balancer in front, or a different proxy). Local source and the sandbox reproduction show the bypass whenever a client-controlled X-Forwarded-For reaches nginx.

### Local plan

Done (agents/v-12/artifacts/xff-uvicorn-live.txt, harness agents/v-12/scratch/xff_live.py). In the sandbox, uvicorn 0.55.0 ran with the Dockerfile flags `--proxy-headers --forwarded-allow-ips *` on loopback. Requests sent nginx-style X-Forwarded-For values '<client>, 172.18.0.3' to POST /api/auth/login for the dummy account victim@example.com. Results: constant X-Forwarded-For gave [401 x5, 429, 429]. A rotated leftmost entry (198.51.100.1..12) gave 12 x 401, then 200 with the correct password. An emulated overwriting outer proxy (constant 203.0.113.9) gave [401 x5, 429, 429]. Regression test after the fix: set --forwarded-allow-ips to the nginx container address only, and have nginx set X-Forwarded-For from a trusted hop only (`$remote_addr`, or real_ip with set_real_ip_from limited to the outer proxy). The same rotated sequence must then reach 429 after 5 failures.

### Owner-observed check (no audit traffic to production)

The owner checks the production Caddyfile and the output of `caddy version` (or the actual outer proxy/CDN configuration). Confirm there is no `trusted_proxies` global or server option, that the version is 2.5 or later, and that nothing else sits in front of Caddy. Then, on a staging copy only, send one request with the dummy header `X-Forwarded-For: 192.0.2.1`. Check whether the X-Forwarded-For that nginx logs as received (or a temporary debug echo of request.client.host) shows the real client address or 192.0.2.1. Do not send audit traffic to production.

## Admin authority goes to whoever first signs up with an unregistered ADMIN_EMAILS address, because signup does not verify email ownership

Fingerprint: `backend/app/services/accounts.py:public:admin-by-unverified-signup-email`

Admin status is not stored. It is recomputed on every request as u['email'].lower() in config.ADMIN_EMAILS (accounts.public). Anonymous POST /api/auth/signup accepts any well-formed email after strip() and lower(), inserts the account and starts a session at once. It never checks that the registrant controls the address, and email verification is listed as 'Not built yet' in the README. So if an address in the deployed ADMIN_EMAILS has no account row, the first person to register it becomes admin. That can happen when an admin was planned but never signed up, when the operator signed up under a different address or spelling, or when an admin deleted their account (repo.delete frees the email and ADMIN_EMAILS is unchanged). The new admin can then use every /api/admin/* route: provider-cost totals across all users and ads (GET /api/admin/costs), any user's call history (GET /api/admin/costs/users/{uid}), POST /api/admin/costs/confirm, and handing out credit packs to any account (POST /api/admin/users/{uid}/packs). Because is_admin is also checked elsewhere, the claimer additionally gets unfiltered provider error codes, the admin page gate, HD without a pack (credits.py) and the ability to share actors with every account (actors.py). The real owner can no longer sign up with that address (409 email_taken). My sandbox run reproduced every step except the deciding deployment fact. With ADMIN_EMAILS=owner@example.test and no account for it, signing up as ' OWNER@Example.test' returned 201 with is_admin=true. GET /api/admin/costs then returned 200 with every user's cost data, GET /api/admin/costs/users/1 returned 200 for another user's history, and gate/admin returned 204. A non-listed user got 403 on /api/admin/costs. A later signup by the real owner got 409 (agents/v-06/artifacts/v06-admin-email-signup.txt). ADMIN_EMAILS is empty by default (.env.example), so a stock install is not exposed. Whether anyone can exploit this depends only on the production ADMIN_EMAILS list compared with the users table.

**Claimed root cause:** The admin authorization decision is derived from a self-asserted, unverified attribute: the email typed at open signup. It is matched against an environment list of email strings each time it is computed. Nothing proves the caller controls the address, and no operator-set admin flag is bound to a specific account. Any account row that holds a listed address is admin, whoever created it.

### Trace
1. `backend/app/presentation/routers/auth.py:18` (entrypoint): POST /api/auth/signup is open to anonymous callers. Line 21 calls accounts.sign_up with the caller-supplied email, and line 24 starts a session for the new uid.
2. `backend/app/presentation/schemas.py:25` (propagation): The email gets only strip(), lower() and the EMAIL_RE shape check. Nothing proves ownership.
3. `backend/app/services/accounts.py:62` (propagation): The account is inserted with the normalized email and returned through public() immediately, with no verification step or pending state.
4. `backend/app/services/accounts.py:43` (propagation): is_admin = u['email'].lower() in config.ADMIN_EMAILS. This is recomputed for every request through accounts.get(uid).
5. `backend/app/presentation/deps.py:19` (sink): The router-level admin gate allows any user whose is_admin is true.

### Evidence
- `backend/app/infrastructure/config.py:197`: ADMIN_EMAILS is a set of lower-cased email strings read from the environment. It is not tied to account ids.
- `backend/app/presentation/routers/admin.py:9`: All /api/admin routes depend only on admin_user.
- `backend/app/presentation/routers/admin.py:33`: POST /api/admin/users/{uid}/packs: an admin can give credit packs to any account.
- `backend/app/presentation/routers/admin.py:17`: GET /api/admin/costs/users/{uid}: any user's provider-call history.
- `backend/app/services/credits.py:128`: HD access is also granted by email membership in ADMIN_EMAILS.
- `backend/app/services/accounts.py:136`: Account deletion removes the user row, so a previously registered admin address becomes claimable again while it is still in ADMIN_EMAILS.
- `.env.example:19`: ADMIN_EMAILS is empty by default, so a stock install is not exposed. Exposure needs a configured address with no account.
- `README.md:649`: Email verification is listed under 'Not built yet'.

### Blocker
- Whether any address in the production ADMIN_EMAILS has no matching row in the users table (never registered, registered under a different address, or since deleted) is a deployment data/configuration fact. It is not visible in source and cannot be observed locally. Every other step was reproduced locally (agents/v-06/artifacts/v06-admin-email-signup.txt).

### Local plan

Done (agents/v-06/artifacts/v06-admin-email-signup.txt): in the sandbox with ADMIN_EMAILS=owner@example.test and a fresh SQLite database, signing up as ' OWNER@Example.test' returned 201 with is_admin=true. /api/admin/costs and /api/admin/costs/users/1 returned 200 and /api/auth/gate/admin returned 204. A non-listed user got 403 on /api/admin/costs, and a later signup by the real owner got 409 email_taken.

### Owner-observed check (no audit traffic to production)

Owner-only and read-only; send no audit traffic. On the production host, read the ADMIN_EMAILS value the backend container runs with (docker compose exec backend printenv ADMIN_EMAILS). Then check each lower-cased, trimmed entry against the users table (docker compose exec backend python -m app.cli list-users, or SELECT lower(email) FROM users WHERE lower(email) IN (...)). Any entry with no row can be claimed by anyone through open signup. Also confirm that every existing row for a listed address was created by the intended person. If an entry is unregistered, remove it from ADMIN_EMAILS or register it yourself right away. The durable fix is an operator-set admin flag on the account, set through the CLI (or email verification required before is_admin applies), instead of matching emails at request time.

## Free, unlimited final-video rebuilds keep every output file and share global ffmpeg slots

Fingerprint: `backend/app/services/assemble.py:build:free-final-rebuild-unbounded-out-files`

POST /api/projects/{pid}/final (ad owner only, via deps.owned_project) starts the final assembly with no credit hold: jobs.final calls _start without a hold. The only guard is _clashes, which refuses a second 'final video' for the same ad while one is running. assemble.build names its output out/ad_{n+1}.mp4, where n is the number of existing ad_*.mp4 files, and nothing ever deletes an older build. Old builds go away only when the whole ad folder is deleted (media_files.delete_dir), and no route removes a single out/ file. Once an ad has its clips, the owner can rebuild it without limit, one rebuild at a time per ad and in parallel across ads. Clips can be bought with the 160 trial credits a free signup gets, and signup has no email verification. Each rebuild runs roughly 18 ffmpeg processes, including full x264 encodes, under the one process-wide BoundedSemaphore(LIMITS['ffmpeg'] = cpu_count) that serves every user. Each rebuild also adds a full-size video to the shared projects volume (appdata in docker-compose.yml). There is no per-account rebuild count, rate limit or storage quota in source, and nginx has no limit_req or limit_conn. Local reproduction (agents/v-07/artifacts/free-rebuilds-3.txt, MOCK_MODE, dummy account): one ad with mock clips was built 3 times in a row. Every POST returned 202 and every build reached 'done'. The credit balance stayed at 56 before and after each build. The builds ran 19, 18 and 18 ffmpeg calls through media._sub, and out/ held ad_1.mp4, ad_2.mp4 and ad_3.mp4 (758,505 bytes each). The mechanism is therefore shown locally. Whether this causes a shared outage (the volume fills, or other users' jobs wait for ffmpeg slots) depends on deployment facts that are not in the repository.

**Claimed root cause:** The free final job has no per-account rate, count or storage bound, and assemble.build adds a new out/ad_{n+1}.mp4 on every run instead of replacing the previous output, so retained disk and shared ffmpeg time grow without limit at no credit cost.

### Trace
1. `backend/app/presentation/routers/projects.py:329` (entrypoint): POST /api/projects/{pid}/final by the authenticated ad owner (owned_project). The only check is need_script. It returns 202 and can be repeated.
2. `backend/app/services/jobs.py:475` (propagation): _start(pid, 'final video', st, work) with no hold argument, so no credits are held or spent. _clashes refuses a new build only while the same ad's 'final video' is running.
3. `backend/app/services/media.py:29` (propagation): Every ffmpeg step of the build takes one slot of the process-wide _ffmpeg_slots semaphore, which all users share, with no per-account share.
4. `backend/app/services/assemble.py:345` (sink): final = out/ad_{n+1}.mp4 and the full join encode is written there. Earlier ad_*.mp4 files are never removed.

### Evidence
- `backend/app/services/assemble.py:344`: n = len(list((d / 'out').glob('ad_*.mp4'))), so every successful build adds a new file instead of overwriting the last one
- `backend/app/services/jobs.py:475`: Comment and code say putting the video together is free: _start is called with no hold
- `backend/app/services/jobs.py:30`: _clashes deduplicates only by (pid, job name) while the job runs: there is no count, rate or per-account limit
- `backend/app/services/media.py:23`: One global threading.BoundedSemaphore(config.LIMITS['ffmpeg']) for all users
- `backend/app/infrastructure/config.py:162`: LIMITS['ffmpeg'] defaults to os.cpu_count(), the only ffmpeg concurrency bound
- `backend/app/infrastructure/config.py:195`: Every new account gets TRIAL_CREDITS = 160. In the local run this was enough to buy the clips for one ad, with 56 credits left over
- `backend/app/repositories/media_files.py:33`: The only removal of out/ files is delete_dir of the whole ad folder; delete_file is used only for product photos

### Blocker
- The deployed size of the appdata/PROJECTS_DIR volume, any filesystem or per-user quota, any disk monitoring, and any host-side cleanup of old out/ad_*.mp4 files are not in the repository. They decide whether free rebuilds can realistically fill shared storage before an operator notices.
- Real production per-build output size and duration (real fal/BytePlus clips, final X264 preset and CRF from deployment env, host cpu_count) are not observable locally. The mock build is 758,505 bytes and about 18 ffmpeg processes. These figures decide how many free rebuilds fill the volume or keep every ffmpeg slot busy, and so how much paying users' jobs are delayed.

### Local plan

Done in the sandbox: agents/v-07/artifacts/free-rebuilds-3.txt (harness agents/v-07/scratch/test_v07_free_rebuilds.py, MOCK_MODE). The harness signs up one dummy account and creates one ad. It plans the HARES script, uploads 2.5 s sine recordings and converts them, then buys the actor, images and clips with trial credits. It then calls POST /api/projects/{pid}/final 3 times, waiting for final.st == 'done' each time. Result: 202/done each time, balance 56 -> 56, 18-19 ffmpeg calls per build, out/ holds ad_1.mp4, ad_2.mp4 and ad_3.mp4. The harness forces '-threads 1' and '-filter_threads 1' only because the sandbox has TasksMax=64; the application code paths are unchanged. Optional extension in the same bounded fixture: run two ads' /final in parallel and record the peak number of held _ffmpeg_slots, keeping total output under the 64 MiB tmpfs.

### Owner-observed check (no audit traffic to production)

Owner-observed only; send no audit traffic. (1) Report the size and free space of the appdata volume that holds PROJECTS_DIR, and whether any filesystem quota, disk alert or cron/host cleanup removes old projects/*/out/ad_*.mp4. (2) From existing production data, report the typical size of one out/ad_*.mp4 and the typical 'final video' job time from the 'job done job=final video ... ms=' log lines, plus the host cpu_count or any JOB_LIMITS override for ffmpeg. (3) Report whether Caddy or another proxy in front of nginx applies any per-IP or per-account rate limit to POST /api/projects/*/final. Together these give how many free rebuilds fill the volume, and how many parallel rebuilds across ads fill every ffmpeg slot.
