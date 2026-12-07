# 005: Make the background jobs async before adding Redis

- **Date:** 2026-12-07
- **Status:** Agreed, next to build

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
