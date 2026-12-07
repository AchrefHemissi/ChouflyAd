"""The job loop: where every background job runs and waits for the AI providers.

One thread runs an asyncio event loop. Each job is a task on it: at every `await` (waiting for fal.ai,
ElevenLabs, OpenRouter…) the loop moves on to another job, so one thread waits for hundreds of jobs at once
instead of one thread per job (see docs/concepts/threads-async-event-loop.md).

- The jobs get their own loop, not the web server's: a job that blocks by mistake slows the jobs, never the pages.
- Short blocking work (the database, files, Pillow) runs on helper threads: `await to_thread(fn, ...)`.
- How many calls run at once is limited per provider (`async with limit("fal"):`), under each account's own limit.
- Code that is not async (a web request, the command line) runs a coroutine and waits for its answer with `run()`.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import contextvars
import functools
import os
import threading
from typing import Any, Awaitable, Callable, TypeVar

import httpx

from ..infrastructure import config

T = TypeVar("T")

_loop: asyncio.AbstractEventLoop | None = None
_thread: threading.Thread | None = None
_start_lock = threading.Lock()


def _the_loop() -> asyncio.AbstractEventLoop:
    """The job loop, started the first time it is needed (by the first job, or a test)."""
    global _loop, _thread, _http
    with _start_lock:
        if _loop is None or _loop.is_closed() or not (_thread and _thread.is_alive()):
            lp = asyncio.new_event_loop()
            lp.set_default_executor(concurrent.futures.ThreadPoolExecutor(
                max_workers=config.JOB_HELPER_THREADS, thread_name_prefix="job-helper"))
            t = threading.Thread(target=lp.run_forever, name="job-loop", daemon=True)
            t.start()
            _loop, _thread = lp, t
            _limits.clear()            # semaphores and the HTTP client belong to one loop
            _http = None
    return _loop


def on_loop() -> bool:
    """True when called from the job loop's own thread."""
    return _thread is not None and threading.current_thread() is _thread


def start(coro: Awaitable[T]) -> concurrent.futures.Future:
    """Runs a coroutine on the job loop and returns at once. The job keeps the caller's context (request id,
    user), so its log lines carry them, as they did when it ran on a thread."""
    ctx = contextvars.copy_context()
    loop = _the_loop()
    out: concurrent.futures.Future = concurrent.futures.Future()

    def create() -> None:
        task = loop.create_task(coro, context=ctx)

        def done(t: asyncio.Task) -> None:
            if t.cancelled():
                out.cancel()
            elif t.exception() is not None:
                out.set_exception(t.exception())
            else:
                out.set_result(t.result())
        task.add_done_callback(done)

    loop.call_soon_threadsafe(create)
    return out


def run(coro: Awaitable[T]) -> T:
    """Runs a coroutine on the job loop and waits for its answer, from code that is not async
    (a web request, the command line). Never call it from the loop itself: there, use `await`."""
    if on_loop():
        raise RuntimeError("background.run() called from the job loop: await the coroutine instead")
    return start(coro).result()


async def to_thread(fn: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
    """Runs a short blocking call (database, files, Pillow) on a helper thread and waits for it without
    blocking the loop. The call keeps the job's context."""
    loop = asyncio.get_running_loop()
    ctx = contextvars.copy_context()
    return await loop.run_in_executor(None, functools.partial(ctx.run, fn, *args, **kwargs))


# ---- how many calls to each provider run at once
_limits: dict[str, asyncio.Semaphore] = {}


def limit(name: str) -> asyncio.Semaphore:
    """`async with limit("fal"):` waits for a free place (config.LIMITS, e.g. fal 10, ElevenLabs 3)."""
    sem = _limits.get(name)
    if sem is None:
        sem = _limits[name] = asyncio.Semaphore(config.LIMITS.get(name) or os.cpu_count() or 2)
    return sem


# ---- one HTTP client for every call from the jobs: its connections are reused (no new TLS handshake per call)
_http: httpx.AsyncClient | None = None


def http() -> httpx.AsyncClient:
    """The job loop's HTTP client. Redirects are followed, as `requests` did."""
    global _http
    if _http is None:
        _http = httpx.AsyncClient(follow_redirects=True, timeout=60)
    return _http
