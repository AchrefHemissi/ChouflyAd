"""Waiting for background jobs in the tests: one helper, with a generous time limit and a clear failure.

A loop with a short, fixed limit (2.5 s, 5 s) fails at random on a busy machine; one that gives up silently then
checks results that aren't there yet. wait_until does neither (#14).
"""
import time

TIMEOUT = 30          # seconds: far more than any job takes in test mode, so only a real hang fails


def wait_until(check, what: str, timeout: float = TIMEOUT, every: float = 0.05):
    """Calls check() until it returns something true, and returns that. After `timeout` seconds, fails saying
    what didn't happen."""
    end = time.monotonic() + timeout
    while True:
        got = check()
        if got:
            return got
        if time.monotonic() > end:
            raise AssertionError(f"{what} didn't happen within {timeout:g} s")
        time.sleep(every)
