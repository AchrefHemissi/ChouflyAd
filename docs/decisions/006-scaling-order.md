# 006: Scaling order: async → more processes (Redis) → more servers (R2)

- **Date:** 2026-12-07
- **Status:** Agreed

## The problem
How do we grow when users grow, without rewriting the app each time? And should we use more threads on one machine
before adding servers?

## What we decided
Use one machine fully before adding machines, in this order:

| Stage | What | Needs | Grows by |
|---|---|---|---|
| 1 | **async jobs** ([005](005-async-jobs-before-redis.md)) | nothing new | a bigger server, higher limits in `.env` |
| 2 | **more processes on the same machine** | **Redis** | `docker compose up -d --scale worker=4`, more web processes |
| 3 | **more servers** | Redis + **R2** for media | the same containers on another machine |

**Why processes and not threads:** in Python only one thread runs Python code at a time (the GIL). More threads
help only for waiting, and async does that better. To use several CPU cores you need several **processes**. See
[concepts/gil-threads-processes.md](../concepts/gil-threads-processes.md). Our heaviest work, ffmpeg, already runs as
separate processes, so it already uses all cores.

**What must move out of the process before stage 2:**

| In one process's memory today | Shared version |
|---|---|
| the jobs | a Redis queue: any worker takes the next one |
| "already running" (no double charge) | Redis locks |
| login throttling counts | Redis counters |
| background cost checking | runs on one worker only (a Redis lock) |
| recovery of interrupted jobs at startup | workers recover jobs whose worker died |
| media on the server's disk | R2 (only needed for stage 3; processes on one machine share the disk) |

Login sessions are signed cookies, so any backend copy accepts them. nginx already spreads requests over several
backend copies.

## What we did not choose, and why
- **More threads instead of processes:** no CPU gain in Python (the GIL).
- **More servers first:** a second server needs everything in stage 2 *and* shared media, while one machine is far
  from full.

## What it means
- **Database:** PostgreSQL accepts about 100 connections by default; each process can use up to 15. With many
  processes, lower that number or add **PgBouncer**. See
  [concepts/database-connection-pool.md](../concepts/database-connection-pool.md).
- Explained further in [concepts/job-queue-redis.md](../concepts/job-queue-redis.md) and
  [concepts/object-storage-cdn.md](../concepts/object-storage-cdn.md).
