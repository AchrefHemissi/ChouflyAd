# 005: Make the background jobs async before adding Redis

- **Date:** 2026-12-07
- **Status:** Done (2026-12-07, branch `async-jobs`)

## The problem
The slow AI work runs in background **threads** inside the backend process: scene pictures, clips, voices and the
final video. There is a pool of **4 threads** (`backend/app/services/jobs.py`), and each job keeps its thread from
start to end, even though it spends almost all of that time **waiting**:
- for fal.ai to make an image or a clip;
- for ElevenLabs to convert a voice;
- for OpenRouter to plan the script.

The code that waits is synchronous (`requests.post`, the synchronous fal client, `time.sleep` while polling,
`subprocess.run` for ffmpeg), so a waiting job blocks its thread. Result: **4 jobs at a time for all users
together**. Three users each asking for 6 clips means 18 jobs; 14 of them wait in line while the screen already
says "running".

## What we decided
Do async first, without changing what the app does. Redis comes later ([006](006-scaling-order.md)).

- **One job loop:** a single dedicated thread runs an asyncio **event loop**, and every job becomes a task on it.
  At each `await` (waiting for a provider) the loop moves on to another job, so one thread waits for hundreds of
  jobs at once. See [concepts/threads-async-event-loop.md](../concepts/threads-async-event-loop.md).
- **Kept apart from the web server:** the jobs get their own loop, not the web server's, so a job that blocks by
  mistake slows only the jobs, never the pages.
- **Limits per provider instead of "4 for everything":** for example fal 10, ElevenLabs 3, ffmpeg = the number of
  CPUs, as settings, under each account's own limit.
- **Libraries:** each blocking call gets an async version.

  | Blocking today | Async version |
  |---|---|
  | `requests` | `httpx.AsyncClient` |
  | synchronous fal client | fal's async functions |
  | `time.sleep` | `asyncio.sleep` |
  | `subprocess.run` | `asyncio.create_subprocess_exec` |
  | database and file writes | stay synchronous, short, run on helper threads with `asyncio.to_thread` |

  Test-only libraries: `respx` (fake HTTP answers) and `pytest-asyncio`.
- **Steps**, one commit each, the app working the same after every one:
  1. the job loop, running today's code unchanged on helper threads;
  2. fal.ai;
  3. ElevenLabs;
  4. OpenRouter and BytePlus;
  5. ffmpeg;
  6. cost checks and downloads.
- **What stays exactly as it is:**
  - statuses and error codes;
  - credits held, then kept on success or given back on failure;
  - "already running" refusals;
  - timeouts and retries;
  - collecting a fal result we already paid for;
  - test mode.
- **A rule to keep:** never wait for a provider while holding the database (no provider call inside
  `with projects.edit(...)`). A test will check it. See
  [concepts/database-connection-pool.md](../concepts/database-connection-pool.md).

## What we did not choose, and why
- **Redis first:** Redis lets several processes share the work, but each process would still block a thread per
  waiting job. The waste is inside each process, so we fix that first.
- **Just more threads** (raise the pool from 4 to 16): it helps, and it's a one-line change, but every waiting job
  still costs a whole thread, and it doesn't prepare the code for a queue.
- **Async database (asyncpg, async SQLAlchemy):** our database calls take milliseconds; making them async is a large
  change for a tiny gain.
- **Putting jobs on the web server's own loop:** one blocking call would freeze every page for every user.

## What it means
- **The limits move out of our code:** providers' limits per account, CPU for ffmpeg, database connections.
- **It prepares the queue:** every job becomes a clean "do X for ad Y with these inputs" function, which is exactly
  what a Redis queue needs later.

## How it was built
**The pieces:**
- **`backend/app/services/background.py`:** the job loop.
  - `start(coro)` starts a job and returns at once.
  - `run(coro)` lets non-async code (a web request, the command line) wait for an answer.
  - `to_thread(fn)` sends blocking work to a helper thread.
  - `limit("fal")` holds one of a provider's places.
  - `http()` is the shared HTTP client.
- **`jobs.py`:** each job is a task on that loop. The rules around it did not change: credits held, then kept or
  given back; "already running"; statuses; error codes.
- **Now async:**
  - fal.ai and BytePlus (`providers/`, `generators._fal`, `_wait`, `_download`, `_fal_url`, the `make_*` steps);
  - ElevenLabs (`convert_voice`, `convert_take`, `ambience`);
  - OpenRouter (`llm.achat`, script writing, naming the actors and places).
- **Saving to the ad** (`projects.edit`, the database, files) runs on helper threads, and never while waiting for a
  provider. `tests/test_architecture.py` checks that nothing is awaited inside `with projects.edit(...)`.

**Where we did not follow the plan, and why:**
| Plan | What we did | Why |
|---|---|---|
| `asyncio.create_subprocess_exec` for ffmpeg | ffmpeg stays a plain call on a helper thread, with **at most one per processor core** at once (`media._sub`) | ffmpeg uses the processor, not the network: waiting for it with an event loop makes nothing faster. The real limit is the cores. Without the cap, 16 helper threads could start 16 encodes that slow each other down. The video code (`assemble.py`, `media.py`) is a long chain of plain calls; rewriting it would be risky for no gain. |
| Async cost checks | `costs.fal_price` and `confirm_fal` stay plain calls | the price is asked once per model per cache period; the check of fal's bills runs once an hour on its own thread. Neither keeps a job waiting. |
| `respx` and `pytest-asyncio` for tests | none: httpx's built-in `MockTransport` fakes the HTTP answers, and tests run coroutines with `background.run()` | no new libraries |
| BytePlus in step 4 | moved with fal in step 2 | both go through the same `_fal` (one route can hand a task to the other) |

**Still waiting inside a web request, as before:** planning the scenario (`llm.chat` waits for `achat` on the job
loop) and the voice list (`list_voices`). Making them async wouldn't help: the request has to wait for the answer
anyway.

**Settings** (`.env`):
- `JOB_LIMITS`: how many calls at once per provider, as JSON. The defaults are
  `{"fal": 10, "byteplus": 5, "elevenlabs": 3, "openrouter": 8, "ffmpeg": <cores>}`. For example
  `JOB_LIMITS={"fal": 20}` if your fal account allows it.
- `JOB_HELPER_THREADS`: helper threads for the blocking work (16 by default, at least 4).

**Measured** (40 actor jobs started at once, each taking 3 s at a fake fal; the real job code otherwise):
| | All 40 done in |
|---|---|
| Before: 4 job threads | 30.5 s |
| Now, fal limit 10 (default) | 12.4 s |
| Now, fal limit 100 | 4.3 s |

The process used at most 8 threads in every run. With async, the provider's limit sets the speed, not our thread
count.

**What did not change:** the jobs still live in this one process's memory. A restart still stops the jobs in
progress (their credits are given back), and two processes would each have their own "already running" list. That
is what Redis is for ([006](006-scaling-order.md), [job-queue-redis.md](../concepts/job-queue-redis.md)).
