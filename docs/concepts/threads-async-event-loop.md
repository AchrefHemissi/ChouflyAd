# Threads, async and the event loop

## A thread
A **thread** is one line of work inside a program: it runs one instruction after another. A program can have
several threads, and the operating system switches between them.

## Synchronous code blocks its thread
**Synchronous** code does one thing and waits until it's finished before the next. When our job code calls
`requests.post(...)` or `time.sleep(2)`, the operating system puts **the whole thread to sleep** until the answer
comes. The thread can't leave that job halfway to start another one, because nothing in the code says
"you can pause me here".

**Before December 2026:** a pool of 4 threads ran our jobs, so 4 jobs at a time, even when all 4 were just waiting.

```
thread 1: [job A: send to fal ...... waiting 90 s ...... save]
thread 2: [job B: send to fal ...... waiting 90 s ...... save]
thread 3: [job C ...]
thread 4: [job D ...]
job E:    waiting for a free thread
```

## Async: `await` gives the thread back
**Asynchronous** code marks every waiting point with `await`. At an `await`, the job says "I'm waiting, do
something else", and a small scheduler, the **event loop**, switches to another job. When the answer arrives, the
loop resumes the job exactly where it stopped.

```
one thread: A sends → B sends → C sends → D sends → E sends → …   (all waiting together)
            … fal answers C → C saves → fal answers A → A saves → …
```

One thread can wait for **hundreds** of jobs, because waiting no longer takes the thread.

**The waiter picture:**
- With synchronous code, the waiter stands at the kitchen until the dish is ready: 4 waiters serve 4 tables.
- With async, the waiter gives the order to the kitchen, serves other tables, and comes back when the kitchen calls.

## Does `await` work with one thread only?
Mostly yes. One event loop runs on one thread, and the jobs on that loop take turns at each `await`. A job stays on
its loop; `await` never moves it to another thread. But:
- you can run **several loops**, in several threads or processes, each with its own jobs;
- a loop can hand a blocking call to **helper threads** with `await asyncio.to_thread(...)`. The loop keeps running
  other jobs and picks up the result when it's ready. We use this for short database calls.

## The catch: everything that waits must be async
`await` frees the thread only if **every** call down the chain is async. One synchronous call (`requests`,
`time.sleep`, `subprocess.run`) inside an async job blocks the whole loop, so every job freezes. That's why:
- the jobs get their **own** loop, separate from the web server's, so a mistake can't freeze the website;
- we convert one provider at a time, with tests after each step.

See decision [005](../decisions/005-async-jobs-before-redis.md).

| Blocking | Async version |
|---|---|
| `requests.post(...)` | `await client.post(...)` with `httpx.AsyncClient` |
| `time.sleep(2)` | `await asyncio.sleep(2)` |
| `subprocess.run([...])` | `await asyncio.create_subprocess_exec(...)` |
| a short database call | `await asyncio.to_thread(fn, ...)` |

## How our backend does it now
```
backend process
├── web server thread(s)   pages and API requests (uvicorn)
├── "job-loop" thread      ONE event loop: every job waits here for fal, ElevenLabs, OpenRouter
└── "job-helper" threads   short blocking work: the database, files, ffmpeg (16 by default)
```
- A job awaits the providers on the job loop. When it needs the database or ffmpeg, it hands that call to a
  helper thread (`await background.to_thread(...)`) and the loop keeps serving the other jobs.
- **Limits per provider** (`async with background.limit("fal")`): a **semaphore** is a counter of free places.
  Ten places for fal means the 11th job waits its turn on the loop, without using a thread.
- **ffmpeg stays a plain call on a helper thread.** It works the processor instead of waiting on the network, so
  an event loop wouldn't make it faster. At most one runs per processor core.

Code: `backend/app/services/background.py`. Measured result and details:
[decision 005](../decisions/005-async-jobs-before-redis.md#how-it-was-built).

## Words to know
| Word | Meaning |
|---|---|
| Synchronous / blocking | waits on the spot; the thread does nothing else meanwhile |
| Asynchronous | can pause at `await` and let other work run |
| Coroutine | a function defined with `async def`; it can pause at `await` |
| Event loop | the scheduler that runs coroutines and switches between them |
| Concurrency | many things *in progress* at once (waiting together) |
| Parallelism | many things *running at the same instant* on different CPU cores (see [the GIL](gil-threads-processes.md)) |
| Semaphore | a counter of free places: `async with` takes one, or waits for one to be freed |
| Helper thread | a thread from a small pool that runs one blocking call for the loop, then takes the next |
