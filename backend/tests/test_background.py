"""The job loop: jobs wait for providers together on one thread, and keep the context of the request."""
import asyncio
import contextvars
import threading
import time

import pytest

from app.services import background

who = contextvars.ContextVar("who", default="nobody")


def test_waiting_jobs_share_one_thread():
    async def wait():
        await asyncio.sleep(0.3)
        return threading.current_thread().name

    t0 = time.monotonic()
    futures = [background.start(wait()) for _ in range(50)]
    names = {f.result(timeout=5) for f in futures}
    assert names == {"job-loop"}
    assert time.monotonic() - t0 < 2          # 50 waits of 0.3 s at once, not one after the other


def test_a_job_keeps_the_context_of_the_request_that_started_it():
    async def job():
        return who.get(), await background.to_thread(who.get)

    token = who.set("ad-42")
    try:
        assert background.run(job()) == ("ad-42", "ad-42")
    finally:
        who.reset(token)


def test_blocking_work_runs_on_a_helper_thread():
    async def job():
        return await background.to_thread(lambda: threading.current_thread().name)
    assert background.run(job()).startswith("job-helper")


def test_a_failure_reaches_the_caller():
    async def job():
        raise ValueError("bad")
    with pytest.raises(ValueError):
        background.run(job())


def test_run_from_the_loop_itself_is_refused():
    async def inner():
        return 1

    async def job():
        c = inner()
        try:
            background.run(c)
        finally:
            c.close()
    with pytest.raises(RuntimeError):
        background.run(job())


def test_limit_lets_only_so_many_run_at_once(monkeypatch):
    monkeypatch.setitem(background.config.LIMITS, "test-provider", 2)
    now = top = 0

    async def call():
        nonlocal now, top
        async with background.limit("test-provider"):
            now += 1
            top = max(top, now)
            await asyncio.sleep(0.05)
            now -= 1

    async def many():
        await asyncio.gather(*(call() for _ in range(10)))
    background.run(many())
    assert top == 2


def test_only_so_many_ffmpeg_run_at_once(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from app.services import media
    monkeypatch.setattr(media, "_ffmpeg_slots", threading.BoundedSemaphore(2))
    now = top = 0
    lock = threading.Lock()

    def fake_run(cmd, **kwargs):
        nonlocal now, top
        with lock:
            now += 1
            top = max(top, now)
        time.sleep(0.05)
        with lock:
            now -= 1
        return type("R", (), {"returncode": 0, "stdout": "1.0", "stderr": ""})()
    monkeypatch.setattr(media.subprocess, "run", fake_run)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: media.run(["ffmpeg", "-i", "x"]), range(8)))
    assert top == 2
