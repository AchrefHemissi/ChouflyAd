# The GIL: threads vs processes

## The question
"Shouldn't we use more threads on the same machine before adding servers?" Using one machine fully first is right.
But in Python it's done with **processes**, not threads.

## The GIL
Python has a **Global Interpreter Lock** (GIL): inside one process, **only one thread runs Python code at a time**,
even on an 8-core machine. The threads take turns.

- **For waiting**, threads still help: a thread that waits on the network or a file releases the GIL, so others run
  meanwhile. Async does this better, with one thread instead of hundreds
  (see [threads-async-event-loop.md](threads-async-event-loop.md)).
- **For CPU work** (calculating, encoding), more threads give **no** speed: they share one core's worth of Python.

Python 3.13 has an experimental build without the GIL, but it isn't ready for production with our libraries.

## Processes
A **process** is a separate running program with its own memory and its own GIL. Several processes really run at
the same time on different cores. That's how Python uses a whole machine.

| Way | Uses several cores? | Good for |
|---|---|---|
| more threads, one process | no (only while waiting) | waiting, but async does it better |
| async, one loop | no, but it waits on hundreds of things | waiting for providers (our case) |
| **more processes, same machine** | **yes** | using the whole server |
| more servers | yes, more machines | when one machine is full |

## In our app
- **ffmpeg** (the heavy work: final video, audio cuts, frames) already runs as **separate processes**, so several
  videos at once already spread over all cores.
- **Waiting for fal.ai, ElevenLabs and OpenRouter** is most of a job's time and uses no CPU: async handles it.
- **Python's own work** (web requests, JSON, some image handling) is light. When one process isn't enough, run
  more processes.

## The catch with more processes
Processes **don't share memory**: two processes on the same machine know about each other as little as two
servers do. Anything kept in memory must move to a shared place first:
- the list of running jobs;
- the job queue;
- the login attempt counts.

That shared place is Redis (see [job-queue-redis.md](job-queue-redis.md)). The order of growth is in decision
[006](../decisions/006-scaling-order.md).
