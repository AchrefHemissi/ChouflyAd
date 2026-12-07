# Provider limits, the ad's lock, and waiting vs working

Three ideas behind the async jobs ([decision 005](../decisions/005-async-jobs-before-redis.md)).

## 1. Limits per provider (not different keys)
There is still **one key per provider** (`FAL_KEY`, `ELEVENLABS_API_KEY`, `OPENROUTER_API_KEY`, the BytePlus keys).
A **limit** is how many requests we send to that provider **at the same time**, at most.

**Before:** one shared limit of 4 jobs, whatever the provider. Four clips waiting at fal were enough to block
everything, so a voice conversion waited in line even though ElevenLabs had nothing to do.

**Now:** each provider has its own counter.
```
fal         ██████████  10 at once  → the 11th clip waits its turn on our side
ElevenLabs  ███          3 at once  → a voice starts right away, even while 10 clips are at fal
OpenRouter  ████████     8 at once
BytePlus    █████        5 at once
```

**Why a limit at all:** each provider account accepts only so many requests at once. Above that, the provider
queues them or refuses them ("too many requests").

**Setting them:** the defaults are estimates. Check each account's real limit and set it in `.env`, for example
`JOB_LIMITS={"fal": 20}` if your fal plan allows 20.

In the code, a limit is a **semaphore** (a counter of free places): `async with background.limit("fal"):` takes a
place or waits for one, without using a thread while it waits.

## 2. The ad's lock: never wait for a provider inside `projects.edit`
`with projects.edit(pid) as p:` opens the ad, **locks it**, lets the code change it, then saves it and unlocks it.
The lock stops two jobs on the same ad from overwriting each other's changes. It is held on the ad's row in the
database (`SELECT … FOR UPDATE`), so it also takes one database connection
([connection pool](database-connection-pool.md)) for as long as it lasts.

The rule: open the ad only to write the result.

```python
# ✗ wrong: the ad stays locked for the 90 s fal takes
with projects.edit(pid) as p:
    rels = await generators.make_actor(pid)    # waits 90 s for fal
    p["actor"]["image"] = rels[0]

# ✓ right: wait first, then lock for a few milliseconds
rels = await generators.make_actor(pid)
with projects.edit(pid) as p:
    p["actor"]["image"] = rels[0]
```

In the wrong version, everything else on that ad waits 90 s (another scene finishing, the person editing the
script), and a database connection (out of 15 per process) is held the whole time.

**The test that guards it:** every provider call is an `await`, so
`tests/test_architecture.py::test_nothing_is_awaited_while_an_ad_is_being_edited` reads the code and fails if an
`await` appears inside a `with ...edit(...)` block.

**Helper threads:** saving is a plain blocking call that takes milliseconds. The job loop hands it to a helper
thread (`await background.to_thread(...)`), so the loop never stops serving the other jobs.

## 3. Waiting vs working: why ffmpeg is not async
A job can be slow for two very different reasons:

| | Waiting (fal, ElevenLabs, OpenRouter) | Working (ffmpeg) |
|---|---|---|
| Where the work happens | on the provider's computers | on **our** server's processor |
| What our server does meanwhile | nothing, it just waits for the answer | computes the video at full power |
| Does async help? | **yes**: one thread can wait for hundreds | **no**: nothing to wait for, the processor is busy |

**The kitchen picture:** async helps a waiter who orders from an outside kitchen, because they can serve other
tables while it cooks. ffmpeg is **our own cook**, and the number of cooks is the number of processor cores.
Giving a cook 16 dishes at once doesn't make them cook faster; every dish just takes longer.

**Example** (4 cores, one final video takes 20 s on its own; rough numbers):
- **16 videos at once, no cap:** they share the 4 cores, so **nobody** gets a video before about 80 s, and they use
  16 times the memory.
- **Capped at 4:** the first 4 people get theirs at 20 s, the next 4 at 40 s, and so on. The last one is still done
  at about 80 s, but most people wait less.

Before, the 4-thread job pool happened to cap ffmpeg at 4 too. Now there are 16 helper threads, so the cap is
explicit: at most one ffmpeg per processor core (`media._sub`, `JOB_LIMITS={"ffmpeg": N}` to change it).
Doing more ffmpeg at once means more cores: a bigger server, or a second one (see [the GIL](gil-threads-processes.md)
and [decision 006](../decisions/006-scaling-order.md)).

## Words to know
| Word | Meaning |
|---|---|
| I/O-bound | slow because it **waits** (network, disk): async helps |
| CPU-bound | slow because it **computes**: only more cores help |
| Semaphore | a counter of free places; `async with` takes one or waits |
| Row lock | a database lock on one record, held until the change is saved |
| Concurrency limit | how many requests a provider account accepts at the same time |
