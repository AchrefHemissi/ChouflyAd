# Findings detail (confirmed medium/high/critical)

## [HIGH] Owner can get paid steps refunded after the provider work is done by editing the script mid-job, and the generated file stays downloadable

Fingerprint: `backend/app/services/jobs.py:_work:release-after-provider-work-on-save-failure`

Each paid job (scene clip, scene image, voice line) sets credits aside with credits.hold. jobs._work releases that hold on any exception, including one raised in the job's save() after the provider has already generated (and billed) the result. PUT /api/projects/{pid}/script has no busy check (DELETE /api/projects/{pid} refuses with ad_busy). While a job runs, the owner can save a script with fewer scenes or lines. projects.set_script replaces p['script'], so when the provider returns, scene_clip.save indexes scenes[j] out of range and raises IndexError. The generic except branch in _work then releases the full hold. The operator's provider cost row stays recorded, and the output file stays at clips/scene{j}_{n}.mp4 (audio/line{i}_voice.mp3 and images/... for the variants), where the owner can download it through GET /files/{pid}/{rel}. The balance is back where it started, so the owner can repeat this as often as they like. Every paid generation step becomes free for that account, including HD clips for accounts that hold a pack.

**Root cause:** jobs._work (backend/app/services/jobs.py:92-96) treats every exception as a failed step and calls credits.release(hold). It does not tell a provider failure apart from a failure while saving the state after the paid provider call succeeded. projects.set_script, reached from PUT /script (routers/projects.py:137-142), can remove the scene or line a running job will write to, because nothing refuses the edit while the ad is busy.

**Invariant:** credits.py (lines 3-4) says a step keeps its credits if it succeeds and gives them back only if it fails. Once the provider has returned a result, the hold should be captured. Script edits that would remove a running step's scene or line should be refused while the ad is busy, as delete_project already does.

### Trace
1. `backend/app/presentation/routers/projects.py:292` (entrypoint, make_scene_clip): Owner calls POST /api/projects/{pid}/scenes/{j}/clip (owned_project dependency, index checked against the current script)
2. `backend/app/services/jobs.py:441` (propagation, scene_clip): _start holds clip_price credits, sets st_clip=running and schedules the job on the job loop
3. `backend/app/services/generators.py:636` (propagation, make_scene_clip): Output path clips/scene{j}_{n}.mp4 is chosen. The provider call (or MOCK placeholder) writes the clip and records the operator's cost before the function returns.
4. `backend/app/presentation/routers/projects.py:141` (propagation, save_script): A concurrent PUT /api/projects/{pid}/script with fewer scenes or lines is accepted: validate() runs but there is no is_busy check
5. `backend/app/services/projects.py:446` (propagation, set_script): p['script'] is replaced with the new, shorter lines and scenes lists, so index j no longer exists
6. `backend/app/services/jobs.py:433` (propagation, scene_clip.save): p['script']['scenes'][j].update(...) raises IndexError after the provider work is done
7. `backend/app/services/jobs.py:95` (sink, _work): The generic except branch calls credits.release(hold), giving back the full hold even though the paid provider work completed

### Evidence
- `backend/app/services/jobs.py:95`: except Exception -> credits.release(hold), with no distinction between a provider failure and a failure to save after generation
- `backend/app/presentation/routers/projects.py:138`: save_script has no projects.is_busy check, while delete_project (line 96) refuses with ad_busy
- `backend/app/services/jobs.py:164`: Voice-line save indexes lines[i] the same way (variant: the ElevenLabs conversion is refunded when the line is removed)
- `backend/app/services/jobs.py:408`: Scene-image save indexes scenes[j] the same way (variant: the image generation is refunded)
- `backend/app/presentation/routers/files.py:12`: GET /files/{pid}/{rel:path} lets the owner download any media file in the ad folder except project.json, including the orphaned generated output
- `backend/app/services/credits.py:3`: Stated rule: a step keeps its credits if it succeeds and gives them back only if it fails

### Local reproduction

- Principal: Authenticated owner of an ad with trial credits, calling the API directly
- Inputs:
  - `POST /api/projects/{pid}/scenes/1/clip`
  - `PUT /api/projects/{pid}/script {"actor_prompt":"A young Tunisian man","lines":[{"text":"<line 0>"}],"scenes":[{"type":"talking","line":0,"image_prompt":"street","motion_prompt":"","overlay":"","duration":3}]}`
  - `GET /files/{pid}/clips/scene1_0.mp4`
- Steps:
  1. Sandboxed pytest (MOCK_MODE=1, no network) with agents/v-09/scratch/test_v09_refund.py. Sign up (160 trial credits), create an ad, save the 2-line/2-scene test script and give scene 2 an image.
  2. Wrap generators.make_scene_clip so the real MOCK generator runs first (it writes clips/scene1_0.mp4 with ffmpeg and records the cost row), then waits on a gate. The gate stands in for provider latency.
  3. POST the scene 2 clip (11 credits held, balance 149). While the job waits, PUT /script with only line 0 and scene 0 (200), then release the gate.
  4. Read the balance, the ad's holds and cost rows, and GET the clip file. As a control, run the same flow without the PUT.
- Observed: Edit run: the PUT returned 200 and the job crashed with IndexError at jobs.py:433 (scene_clip.save). The log shows 'credits given back ... scene 2 clip credits=11'. The balance was 160 before and 160 after, and the hold is [('scene 2 clip', 11, 'released')]. A provider usage row 'scene 2 b-roll' (mock cost_usd=0.2100) is recorded for the ad. GET /files/{pid}/clips/scene1_0.mp4 returned 200 video/mp4, 61074 bytes. Control run without the edit: the hold was 'captured' and the balance went from 160 to 149, for the same cost row and the same file. Artifact: agents/v-09/artifacts/v09-refund-1.txt.

### Conditions and containment
- authentication_level: Any signed-in user acting on their own ad (a free trial account is enough)
- data_state: A balance large enough to place the hold, an ad whose script contains the targeted scene or line, and the step's prerequisite (scene image, or recording for a voice line)
- timing_dependency: PUT /script has to land after the job loaded the ad state and before save() runs, which covers the whole provider latency (seconds to minutes). The client sees the job as running in the meantime.

### Remediation

Refuse owner script edits while any step of the ad is running, and check this inside the same locked edit() transaction so there is no check-then-act gap. Do not put the check inside set_script itself: the script-generation job calls projects.set_script from its own save() while script_st is 'running', so the check would break that job. As defense in depth, capture the hold as soon as the paid provider call has returned, before save(), so a later save failure cannot refund paid work. save() should also tolerate a scene or line that disappeared by keeping the file and capturing instead of raising.

`backend/app/services/projects.py`:
```
def set_script(pid: str, script: dict, refuse_busy: bool = False) -> None:
    with edit(pid) as p:
        if refuse_busy and is_busy(p):
            raise AppError("ad_busy")
        old = p.get("script") or {"lines": [], "scenes": []}
        ...  # unchanged
```

`backend/app/presentation/routers/projects.py`:
```
@router.put("/{pid}/script")
def save_script(body: ScriptIn, p: dict = Depends(owned_project)):
    script = body.model_dump()
    script_writer.validate(script)
    projects.set_script(p["id"], script, refuse_busy=True)   # 409 ad_busy while any step runs
    return projects.view(p["id"])
```

`backend/app/services/jobs.py`:
```
# in each paid work(): the provider has returned, so the step is paid for; capture before saving
async def work():
    rel = await generators.make_scene_clip(pid, j)
    await background.to_thread(credits.capture, held_ref())   # settle() is idempotent: _work's later release/capture is a no-op
    await background.to_thread(save, rel)
# regression: start a clip, PUT a shorter script mid-job -> 409 ad_busy; and if save() raises after generation, the hold stays 'captured'
```

## [MEDIUM] An empty SECRET_KEY from the shipped .env template falls back to a public signing key, so anyone can forge a session for any account, including admins

Fingerprint: `backend/app/infrastructure/config.py:SECRET_KEY-default-fallback-dev-only-change-me`

The compose deployment loads .env through env_file. .env is copied from .env.example, which ships `SECRET_KEY=` empty. config.py treats the empty value as unset and signs Starlette session cookies with `dev-only-change-me`, a constant committed in the repository. Startup only logs a warning, whatever MOCK_MODE is. The session cookie holds only `{"uid": <int>}`, and user ids are sequential integer primary keys. Anyone who reads the public default can therefore mint a valid cookie for uid 1, which is the operator's first account created by the README deploy step and normally the one listed in ADMIN_EMAILS, or for any other uid. They then act as that user: read and change the user's ads, brands and recordings, spend the user's credits, and, for an ADMIN_EMAILS account, call /api/admin/* (all users' costs, give credit packs). docker-compose.yml fails closed when POSTGRES_PASSWORD is empty but has no matching guard for SECRET_KEY.

**Root cause:** backend/app/infrastructure/config.py:39 `SECRET_KEY = os.getenv("SECRET_KEY") or _DEV_SECRET` falls back to a public constant (line 38) instead of refusing to start or using an unguessable key. Nothing downstream rejects that state: main.py:30-31 only logs a warning, and docker-compose.yml passes .env through env_file (line 33) with no `${SECRET_KEY:?}` interpolation guard.

**Invariant:** Session cookies must never be signed with a value that can be learned from the repository. A deployment must refuse to start when SECRET_KEY is empty, unset or equal to the dev default. A local run with no key must use an unguessable per-process key or an explicit opt-in, never the public constant.

### Trace
1. `backend/app/main.py:56` (entrypoint, create_app / SessionMiddleware): An anonymous HTTP client's `choufly_session` cookie is checked by SessionMiddleware using `secret_key=config.SECRET_KEY`. Any cookie signed with that key is accepted, and its JSON payload becomes request.session.
2. `backend/app/infrastructure/config.py:39` (propagation, module config): When SECRET_KEY is empty (the .env.example value, passed through compose env_file) or unset, `or _DEV_SECRET` makes the key the public constant `dev-only-change-me` from line 38.
3. `backend/app/main.py:30` (propagation, lifespan): SECRET_KEY_IS_DEFAULT only triggers log.warning (line 31). Startup continues, including with MOCK_MODE=0.
4. `backend/app/presentation/deps.py:9` (propagation, current_user): The uid from the forged session is trusted without further checks.
5. `backend/app/presentation/deps.py:10` (sink, current_user): accounts.get(uid) loads the chosen user and returns it as the authenticated principal. admin_user (deps.py:17-21) then grants /api/admin when that user's email is in ADMIN_EMAILS (accounts.py:43).

### Evidence
- `backend/app/infrastructure/config.py:38`: Hardcoded fallback `_DEV_SECRET = "dev-only-change-me"`.
- `backend/app/infrastructure/config.py:39`: `os.getenv("SECRET_KEY") or _DEV_SECRET`: an empty or unset value falls back to the public constant.
- `.env.example:9`: The shipped template, which the README deploy steps and `make install` copy to .env, leaves `SECRET_KEY=` empty.
- `docker-compose.yml:33`: The backend gets .env through env_file, so SECRET_KEY='' reaches the app.
- `docker-compose.yml:15`: The sibling secret POSTGRES_PASSWORD uses `${POSTGRES_PASSWORD:?...}` to fail closed. SECRET_KEY has no equivalent guard.
- `backend/app/main.py:31`: The only reaction to the default key is a log warning.
- `backend/app/presentation/routers/auth.py:14`: The session holds only `uid`, so a forged cookie needs no other secret.
- `backend/app/infrastructure/models.py:34`: User ids are integer primary keys assigned in sequence, so target uids are guessable (uid 1 is the first account).
- `backend/app/services/accounts.py:43`: is_admin is computed from the loaded user's email in ADMIN_EMAILS, so a forged uid of an admin account carries admin authority.
- `backend/app/presentation/routers/admin.py:9`: The /api/admin router is protected only by the admin_user dependency, which the forged session satisfies.

### Local reproduction

- Principal: Anonymous internet client of a deployment whose .env kept the template's empty SECRET_KEY.
- Inputs:
  - `Environment: SECRET_KEY='' (what compose env_file passes for `SECRET_KEY=`), ADMIN_EMAILS=owner@example.com, MOCK_MODE=1`
  - `Cookie choufly_session = itsdangerous.TimestampSigner('dev-only-change-me').sign(base64.b64encode(json.dumps({"uid": 1})))`
  - `Control cookie: the same payload signed with 'not-the-key'`
- Steps:
  1. In the sandbox, set SECRET_KEY to the empty string and ADMIN_EMAILS=owner@example.com before importing app.main.
  2. Using one TestClient, sign up owner@example.com (uid 1, admin) and victim@example.com (uid 2).
  3. With a fresh TestClient that has no cookie, call GET /api/auth/me and GET /api/admin/costs. Both should return 401.
  4. With a fresh TestClient, set choufly_session to {"uid":1} signed with 'dev-only-change-me'. Call GET /api/auth/me, GET /api/auth/gate/admin and GET /api/admin/costs. Repeat with {"uid":2}.
  5. Control: set choufly_session to {"uid":1} signed with 'not-the-key' and repeat the three calls.
- Observed: config.SECRET_KEY_IS_DEFAULT was True with key 'dev-only-change-me', and startup logged only a warning. With no cookie: /api/auth/me 401 and /api/admin/costs 401. Forged uid=1: /api/auth/me 200 {id:1, email:owner@example.com, is_admin:true}, /api/auth/gate/admin 204, /api/admin/costs 200 with the cost report JSON. Forged uid=2: /api/auth/me 200 {id:2, email:victim@example.com, is_admin:false}, /api/admin/costs 403. Control key: 401 on all three (agents/v-03/artifacts/v03-default-secret-forgery.txt).

### Conditions and containment
- system_configuration: The deployed .env leaves SECRET_KEY empty or unset, which is the state shipped in .env.example. The README deploy steps tell the operator to set it. If they do not, the only signal is one startup log warning.
- authentication_level: None. An anonymous client only needs the public default key from the repository and a guessable integer user id.
- authorization_role: Admin functions require the forged uid to belong to an account whose email is in ADMIN_EMAILS. Without that, the attacker gets full user-level access to the targeted account.

### Remediation

Remove the public constant as a signing key. If SECRET_KEY is empty, unset or equal to the old default, refuse to start unless local development is explicitly opted in. In that case, sign with a random per-process key from `secrets.token_urlsafe` (sessions end on restart) rather than a value in the repository. A MOCK_MODE=1 exemption alone is not enough, because .env.example ships MOCK_MODE=1, so a deployment left at template values would still be exempt. Also add a compose interpolation guard that mirrors POSTGRES_PASSWORD, so `docker compose up` fails when the key is missing. Regression tests: importing config with SECRET_KEY='' and no opt-in raises. With the opt-in, the key differs from 'dev-only-change-me' and a cookie signed with 'dev-only-change-me' gets 401.

`backend/app/infrastructure/config.py`:
```
import secrets

_DEV_SECRET = "dev-only-change-me"   # old public default: never accepted as a signing key
SECRET_KEY = (os.getenv("SECRET_KEY") or "").strip()
SECRET_KEY_IS_DEFAULT = not SECRET_KEY or SECRET_KEY == _DEV_SECRET
if SECRET_KEY_IS_DEFAULT:
    if os.getenv("ALLOW_EPHEMERAL_SECRET") != "1":
        raise RuntimeError("SECRET_KEY must be set to a long random value in .env (see .env.example)")
    SECRET_KEY = secrets.token_urlsafe(48)   # local only: unguessable, sessions end on restart
```

`docker-compose.yml`:
```
    env_file: .env
    environment:
      SECRET_KEY: ${SECRET_KEY:?set SECRET_KEY in .env}
      DATABASE_URL: postgresql+psycopg://chouflyad:${POSTGRES_PASSWORD}@db:5432/chouflyad
      DATA_DIR: /data
      MEDIA_DIR: /media
```

## [MEDIUM] On the default SQLite database, a deleted account's saved session cookie logs in as the next account to sign up (user id reuse)

Fingerprint: `backend/app/presentation/deps.py:current_user:session-uid-not-bound-to-account-instance`

The Starlette SessionMiddleware cookie is signed but stateless, and it holds only {'uid': <int>}. deps.current_user and the /api/auth/gate route accept any validly signed uid that matches a row in users. Deleting an account (DELETE /api/account) clears only the session of the browser that sent the request. A copy of the signed cookie stays valid for up to SESSION_MAX_AGE (30 days by default), and no server-side revocation state exists. On SQLite (used when DATABASE_URL is unset), users.id is a plain INTEGER PRIMARY KEY with no AUTOINCREMENT, so SQLite gives the next insert max(rowid)+1. When the deleted account had the highest id, the next account to sign up gets that same id. An attacker can sign up, copy their cookie, delete their own account with their own password, and wait. The next account created on the instance then receives the attacker's old id, and the saved cookie authenticates as that account. This exposes the account's identity and private ads, and every other current_user/owned_project route (photos, voice recordings, brands, credits, data export) accepts it the same way. If the next signup's email is in ADMIN_EMAILS, the cookie also passes admin_user, because is_admin is computed from the resolved account's email. That admin case was not reproduced. Before the victim signs up, the stale cookie is correctly rejected with 401. Deleting an account that is not the highest id does not cause reuse.

**Root cause:** The session credential is bound only to a reusable integer primary key. _start_session stores only uid, and current_user and gate resolve it with accounts.get(uid) and check nothing else, such as a creation time, a per-account session nonce or version, or a non-reusable random id. Account deletion has no server-side revocation. The SQLite users table (migration 0001, unchanged by the batch rebuild in 0002) has no AUTOINCREMENT, so the id of the highest deleted row is handed to the next insert.

**Invariant:** Every session issued for an account stops authenticating once that account is deleted. A session can never resolve to a different account created later.

### Trace
1. `backend/app/presentation/routers/auth.py:19` (entrypoint, signup): Anonymous POST /api/auth/signup creates the attacker's account and calls _start_session.
2. `backend/app/presentation/routers/auth.py:14` (propagation, _start_session): Only request.session['uid'] = user['id'] goes into the signed stateless cookie. The attacker keeps a copy of the cookie value.
3. `backend/app/presentation/routers/account.py:38` (propagation, delete_account): After accounts.delete_account succeeds, only the requesting client's session is cleared. Saved copies of the signed cookie are not revoked.
4. `backend/app/services/accounts.py:136` (propagation, delete_account): After the password check and ad cleanup, repo.delete(uid) removes the user. No revocation state is recorded.
5. `backend/app/repositories/users.py:73` (propagation, delete): The users row is hard-deleted.
6. `backend/migrations/versions/0001_initial.py:22` (propagation, upgrade): users.id is created as INTEGER PRIMARY KEY without sqlite_autoincrement. The observed DDL is 'id INTEGER NOT NULL ... PRIMARY KEY (id)' and there is no sqlite_sequence table, so SQLite reuses max(rowid)+1.
7. `backend/app/repositories/users.py:26` (propagation, insert): s.flush() assigns the next signup the deleted account's id.
8. `backend/app/presentation/deps.py:10` (sink, current_user): accounts.get(uid) resolves the stale uid to the new account. current_user, owned_project and admin_user then authorize the replayed cookie as that account.

### Evidence
- `backend/app/presentation/deps.py:9`: uid is read from the session with no other binding, and it is accepted whenever accounts.get returns a row.
- `backend/app/presentation/routers/auth.py:55`: The nginx page gate uses the same uid-only lookup (observed 204 for /api/auth/gate/app with the stale cookie).
- `backend/app/infrastructure/models.py:34`: User.id is mapped_column(Integer, primary_key=True) with no autoincrement or sqlite_autoincrement option.
- `backend/app/infrastructure/config.py:24`: DATABASE_URL falls back to SQLite under DATA_DIR when it is unset.
- `backend/app/infrastructure/config.py:48`: SESSION_MAX_AGE defaults to 30 days. It is the only limit on how long a saved cookie is accepted.
- `backend/app/main.py:58`: SessionMiddleware is stateless and signed with max_age=SESSION_MAX_AGE. There is no server-side session store to revoke.

### Local reproduction

- Principal: An anonymous internet user who can sign up on an instance that uses the default SQLite database, keep their own session cookie, and delete their own account.
- Inputs:
  - `POST /api/auth/signup {"name":"n","email":"attacker@example.test","password":"secret123","accept_terms":true} -> save the choufly_session cookie`
  - `DELETE /api/account {"password":"secret123"}`
  - `(victim, separate client) POST /api/auth/signup {"email":"victim@example.test",...}; POST /api/projects name=Victim private ad`
  - `GET /api/auth/me, GET /api/projects and GET /api/auth/gate/app with the saved attacker choufly_session cookie`
- Steps:
  1. Sandbox (no network, MOCK_MODE=1, SECRET_KEY=test-secret, fresh SQLite under /scratch/data): tools/sbx.sh v-04 v04-stale-session.txt 'python -m pytest -q -s -p no:cacheprovider --rootdir /target/backend -c /target/backend/pytest.ini /input/test_v04.py'
  2. The test uses FastAPI TestClient against app.main:app. It signs up the attacker and saves the cookie, deletes the account, checks that the stale cookie is rejected before any new signup, signs up the victim on a separate client and creates an ad, then replays the saved cookie on a third client. It also runs a control that deletes a non-highest id and dumps the SQLite users DDL.
- Observed: agents/v-04/artifacts/v04-stale-session.txt: attacker id 1; delete attacker: 200 {'ok': True}; stale cookie before victim signup -> /api/auth/me: 401; victim id 1 (same as attacker: True); stale attacker cookie -> /api/auth/me: 200 {'id': 1, 'email': 'victim@example.test', 'is_admin': False}; -> /api/projects: 200 ['Victim private ad']; -> /api/auth/gate/app: 204. Control: deleting middle id 2 while top id is 3, the next signup got id 4 (no reuse). users DDL has 'id INTEGER NOT NULL ... PRIMARY KEY (id)' with no AUTOINCREMENT, and no sqlite_sequence table.

### Conditions and containment
- system_configuration: The database is SQLite (DATABASE_URL unset, the config.py default). With PostgreSQL, as in docker-compose, sequences do not reuse ids, so that setup is not affected.
- authentication_level: The attacker needs only a self-registered account (open signup) and its password, to delete it.
- data_state: When it is deleted, the attacker's account must hold the highest users.id, which is true right after the attacker's own signup. A control run showed that deleting a non-highest id is not reused.
- timing_dependency: The victim is whoever creates the next account after the deletion, and must do so before the saved cookie's max_age (30 days by default) runs out.
- user_interaction: A victim must sign up normally. The attacker cannot choose who it is.

### Remediation

Bind every session to the specific account instance and check that binding in one shared lookup, used by both current_user and the gate route. Store a per-account value that cannot be reused when the session starts: preferably a random session_nonce column, rotated on password reset and on deletion, or else the account's created_at. Reject the session when the value does not match. Also stop id reuse on SQLite with a batch migration that rebuilds users with sqlite_autoincrement=True, set the same option on the User model, or move to non-reusable ids. Existing cookies without the binding will be rejected once, which forces a single re-login. Regression test: sign up, keep the cookie, delete the account, sign up another user, and assert that the kept cookie gets 401 on /api/auth/me and the gate route returns 401.

`backend/app/presentation/deps.py`:
```
def session_user(request: Request) -> dict | None:
    """The logged-in account, only if the cookie was issued for this exact account instance."""
    uid = request.session.get("uid")
    user = accounts.get(uid) if uid else None
    if user and request.session.get("since") != user["created_at"]:
        user = None
    return user


def current_user(request: Request) -> dict:
    user = session_user(request)
    if not user:
        request.session.clear()
        raise AppError("not_logged_in")
    return user
```

`backend/app/presentation/routers/auth.py`:
```
from ..deps import current_user, session_user

def _start_session(request: Request, user: dict) -> dict:
    request.session.clear()          # new session after login (no session fixation)
    request.session["uid"] = user["id"]
    request.session["since"] = user["created_at"]   # binds the cookie to this account instance, not just its id
    return user

# in gate():
#     user = session_user(request)
```

`backend/migrations/versions/0009_users_autoincrement.py`:
```
def upgrade() -> None:
    # SQLite only: rebuild users with AUTOINCREMENT so deleted ids are never handed out again.
    if op.get_bind().dialect.name == "sqlite":
        with op.batch_alter_table("users", recreate="always", table_kwargs={"sqlite_autoincrement": True}) as b:
            pass
```

## [MEDIUM] Recording/take uploads run ffmpeg synchronously on the single worker's event loop with no timeout, stalling every tenant's requests

Fingerprint: `backend/app/services/projects.py:_secs:upload-ffmpeg-blocks-event-loop`

upload_recording and upload_take (backend/app/presentation/routers/projects.py) are async def handlers. After saving the upload (up to 30 MiB), they call the synchronous projects.attach_recording / attach_take directly. Those call _secs, which runs media.to_wav (ffmpeg -y -i <upload> ... measure.wav) and media.duration (ffprobe) through media._sub -> subprocess.run with no timeout, on the asyncio event-loop thread. The shipped backend runs one uvicorn worker (backend/Dockerfile --workers 1), so while the conversion runs no other request from any user is served, including /healthz, /files, the auth gate and sync def routes, whose threadpool dispatch also needs the loop. media._sub also takes the process-wide _ffmpeg_slots semaphore on that thread. When background jobs hold every slot, the event loop itself blocks until a slot frees. Conversion time scales with the decoded duration of the accepted input, not with the request size. On a real in-process uvicorn server, a 1.29 MB Ogg upload that decodes to 180 s stalled a concurrent /healthz for 0.75 s. With all 12 ffmpeg slots held for 3 s, a 1-second WAV take upload stalled /healthz for 2.77 s. Any self-registered user who gives voice consent (self-service) can repeat this without a rate limit. Brand logo create/update (Pillow decode and resize in brands._save_logo, called from async handlers) shares the root cause; that variant was confirmed from source only and not measured.

**Root cause:** Blocking CPU and process work (ffmpeg/ffprobe via subprocess.run, a threading.BoundedSemaphore acquire, and Pillow decode for brand logos) runs inside async def FastAPI handlers without run_in_threadpool. media._sub sets no subprocess timeout, and to_wav sets no cap on decoded duration.

**Invariant:** Upload handlers should only store the file and return, or do any measuring or conversion off the event loop (thread pool or background job) under the ffmpeg semaphore, with a wall-clock timeout and a maximum decoded duration, so one user's upload cannot pause request handling for other tenants.

### Trace
1. `backend/app/presentation/routers/projects.py:160` (entrypoint, upload_take): async def handler for POST /api/projects/{pid}/take (authenticated owner with voice consent). It saves the upload (max 30 MiB, extension in AUDIO_TYPES) to audio/take_rec.<ext>.
2. `backend/app/presentation/routers/projects.py:168` (propagation, upload_take): Calls the synchronous projects.attach_take(p["id"], rel) directly on the event loop. upload_recording does the same with attach_recording at line 154.
3. `backend/app/services/projects.py:176` (propagation, _secs): media.duration(media.to_wav(d / rel, d / "tmp" / "measure.wav")) runs during the request.
4. `backend/app/services/media.py:56` (propagation, to_wav): run(["ffmpeg", "-y", "-i", src, "-ac", "1", "-ar", "44100", dst]), with no duration cap and no timeout.
5. `backend/app/services/media.py:30` (sink, _sub): Acquires _ffmpeg_slots and calls subprocess.run(cmd, **kwargs) with no timeout on the calling thread, which is the event-loop thread here.

### Evidence
- `backend/app/presentation/routers/projects.py:147`: upload_recording is async def and calls projects.attach_recording synchronously at line 154.
- `backend/app/services/media.py:26`: _sub passes no timeout. The ffmpeg branch blocks on the process-wide BoundedSemaphore(config.LIMITS["ffmpeg"]) on the caller's thread.
- `backend/app/services/media.py:23`: _ffmpeg_slots is shared with background jobs (size os.cpu_count() by default, backend/app/infrastructure/config.py line 162).
- `backend/Dockerfile:35`: uvicorn runs with --workers 1: one event loop serves all users.
- `backend/app/presentation/routers/brands.py:35`: Variant, source only: the async create handler (and update at line 41) calls brands.create/update, which run the Pillow decode, exif_transpose and LANCZOS thumbnail in backend/app/services/brands.py line 35 on the event loop.

### Local reproduction

- Principal: An authenticated ordinary user uploads a take recording to their own ad, while another client polls GET /healthz on the same single-process server.
- Inputs:
  - `take.ogg: 1,289,283-byte Ogg Vorbis file (lavfi anoisesrc, 180 s, stereo, q0) sent as multipart field audio to POST /api/projects/{pid}/take`
  - `take.wav: 1 s 300 Hz sine WAV sent to POST /api/projects/{pid}/take while all config.LIMITS["ffmpeg"] (12) _ffmpeg_slots are held for 3 s, standing in for background jobs`
- Steps:
  1. In the approved sandbox (MOCK_MODE=1, loopback only), start the real app with uvicorn.Server(Config(app, host=127.0.0.1, workers=1)) in-process.
  2. Over HTTP: POST /api/auth/signup, POST /api/projects with one PNG, PUT /api/projects/{pid}/script with one line and one talking scene, then POST /api/account/consent {"kind":"voice"}.
  3. From a second thread, poll GET /healthz every 20 ms and record latencies before and during the upload.
  4. Upload take.ogg as the take and record the upload wall time and the maximum /healthz latency during the upload.
  5. Acquire all _ffmpeg_slots, schedule their release after 3 s, upload take.wav as the take, and record the same measurements. Harness: agents/v-11/scratch/test_v11.py. Output: agents/v-11/artifacts/v11-event-loop-stall.txt.
- Observed: A: status 200, take_secs=180.0, upload_wall=0.76 s, /healthz max latency 0.004 s before and 0.750 s during the upload. B: status 200, upload_wall=2.78 s, /healthz max latency 0.014 s before and 2.766 s during the upload. Unrelated requests were blocked for the whole conversion or semaphore wait. Larger inputs (up to 30 MiB with a much longer decoded duration) were deliberately not tested, so the worst-case stall length is unmeasured.

### Conditions and containment
- authentication_level: Any signed-up user (self-service signup, no email verification) who owns an ad with a saved script.
- authorization_role: The user has given voice consent via POST /api/account/consent {"kind":"voice"}, which is self-service.
- system_configuration: Single uvicorn worker, as shipped in backend/Dockerfile.
- data_state: Stall length grows with the decoded duration of the uploaded audio. Separately, the loop blocks for as long as background ffmpeg jobs hold all _ffmpeg_slots.

### Remediation

Keep upload-time ffmpeg, ffprobe, semaphore and Pillow work off the event loop. Either run attach_recording/attach_take and brand logo processing through starlette's run_in_threadpool (or make that step a plain def / background job), or defer measurement to the existing background job path. Also bound the work: give media._sub a wall-clock timeout (ffmpeg and ffprobe), treat subprocess.TimeoutExpired as ffmpeg_failed, and cap decoded duration in to_wav (-t) so it cannot grow with input duration. Moving work to the threadpool alone keeps the loop responsive but lets slow conversions tie up threadpool tokens, so the timeout and duration cap are needed too.

`backend/app/presentation/routers/projects.py`:
```
from starlette.concurrency import run_in_threadpool
...
    await save_upload(audio, dst, MAX_AUDIO)
    await run_in_threadpool(projects.attach_take, p["id"], rel)
    return projects.view(p["id"])
# upload_recording: await run_in_threadpool(projects.attach_recording, p["id"], i, rel)
```

`backend/app/services/media.py`:
```
FFMPEG_TIMEOUT = 300
MAX_INPUT_SECS = 600

def _sub(cmd, **kwargs):
    kwargs.setdefault("timeout", FFMPEG_TIMEOUT)
    if cmd[0] != "ffmpeg":
        return subprocess.run(cmd, **kwargs)
    with _ffmpeg_slots:
        return subprocess.run(cmd, **kwargs)

def run(cmd):
    try:
        r = _sub(cmd, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        raise AppError("ffmpeg_failed", ref=new_ref())
    ...

def to_wav(src, dst):
    run(["ffmpeg", "-y", "-i", str(src), "-t", str(MAX_INPUT_SECS), "-ac", "1", "-ar", "44100", str(dst)])
    return dst
```

`backend/app/presentation/routers/brands.py`:
```
from starlette.concurrency import run_in_threadpool
...
    return await run_in_threadpool(brands.create, user["id"], name[:120], description[:1000], await _logo(logo))
# update: return await run_in_threadpool(brands.update, user["id"], brand_id, name, description, await _logo(logo))
```
