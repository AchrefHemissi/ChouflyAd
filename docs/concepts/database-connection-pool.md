# Database connection pool

## A connection
To talk to PostgreSQL, the backend opens a **connection**: a network link with a login, kept open. Opening one
costs a few milliseconds, so the backend keeps some open and reuses them. That set is the **connection pool**.

## Our pool
SQLAlchemy's default, in `backend/app/infrastructure/db.py`:
- **5** connections kept open;
- **10 more** opened temporarily when busy;
- **15 at most per process**;
- when all 15 are busy, the next request **waits** (up to 30 seconds) for one to come back.

## A job borrows a connection only for moments
For example, after uploading a file to fal.ai (`backend/app/services/generators.py`):

```python
url = fal_client.upload_file(path)   # slow (seconds): NO connection held
with projects.edit(pid) as p:        # borrow a connection, lock the ad's row
    p["fal_urls"][rel] = url         # change it
                                     # save, unlock, give the connection back (milliseconds)
```

The slow parts (fal.ai, ElevenLabs, OpenRouter, ffmpeg) happen **between** these quick moments. A 2-minute clip
uses a connection for maybe 20 milliseconds in total.

## Why 15 is enough
With async, 300 jobs can be *waiting* at once, but only the few that are right now in a quick save need a
connection: usually a handful. If 16 need one at the same instant, the 16th waits a few milliseconds.

## The rule that keeps it true
**Never wait for a provider while holding the database.** A provider call inside `with projects.edit(...)` would
hold a connection, and the ad's row lock, for minutes. Other requests for that ad would wait, and the pool would run
dry. The async work adds a test for this rule.

## When it matters: many processes
PostgreSQL accepts about **100** connections in total by default, shared by every process. 10 processes × 15 = 150,
too many. Then:
- lower the pool per process; or
- add **PgBouncer**: a small program between the processes and PostgreSQL that lets hundreds of clients share a few
  real connections.

That's a setting, not a code change.

## Words to know
| Word | Meaning |
|---|---|
| Connection | an open, logged-in link to the database |
| Pool | the set of connections a process keeps and reuses |
| Overflow | extra connections opened for a moment when the pool is busy |
| Row lock | while one request edits an ad (`SELECT … FOR UPDATE`), another waits, so two edits never overwrite each other |
| PgBouncer | a connection pooler that sits in front of PostgreSQL |
