# Job queue and Redis

## Redis
**Redis** is a very fast database that keeps its data in memory. It's commonly used as the **shared memory** of
several processes or servers: counters, locks, lists of things to do.

## Today: everything in one process
The backend is one process (`--workers 1` in `backend/Dockerfile`). Three things live in its memory:
- **the jobs themselves:** they run in that process, so a restart or deploy kills the ones in progress (they are
  marked failed and their credits are given back);
- **the "already running" list:** it refuses a second click on the same thing, so nobody pays twice;
- **the login throttling counts:** after several wrong passwords, logins slow down.

With two processes, each would have its own list and its own counts: double clicks could slip through (and be
charged twice), and an attacker would get twice the password tries.

## A job queue
A **queue** is a to-do list that several **workers** read from.

```
web backend ──"make clip 3 of ad X"──► Redis queue ──► worker 1
                                                   ──► worker 2   (any free worker takes the next job)
```

- **The web side only records the job and answers right away.** Workers do the work.
- **More capacity** = more workers (`docker compose up -d --scale worker=4`).
- **A web deploy doesn't kill jobs.** Queued jobs wait in Redis, and a worker finishes its current job before it
  stops.

## Locks: no double spending across processes
A **lock** in Redis is a key that only one process can create at a time ("ad X, clip 3: running"). The first
click creates it; a second click, from any process or server, finds it and is refused. The lock has an expiry
(and the worker renews it while it works), so if a worker crashes, the lock disappears and the job can be retried
or marked failed.

## Login throttling
The failed-login counts move to Redis counters with an expiry. Every process sees and increases the same number.

## When we add it
After the async work (decision [005](../decisions/005-async-jobs-before-redis.md)), when one process isn't enough or
when restarts during deploys start to bother users (decision [006](../decisions/006-scaling-order.md)). Without a
`REDIS_URL` setting, the app will keep running the jobs inside the backend, so development stays simple.

## Words to know
| Word | Meaning |
|---|---|
| Queue | a shared to-do list of jobs |
| Worker | a process that takes jobs from the queue and does them |
| Lock | a marker only one process can hold, so the same thing doesn't run twice |
| Expiry (TTL) | a key deletes itself after a time, so a crashed worker's lock doesn't stay forever |
