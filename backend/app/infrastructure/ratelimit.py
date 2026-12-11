"""Counting hits in a sliding time window, for the rate limits (services/limits.py). Standard library only.

In memory, so it resets on restart and only counts this one process: enough for a single server. To move to
Redis (roadmap), write another class with the same methods and make `counter` an instance of it; the callers
don't change. A key is always used with the same window ("gen-min:12" for one minute, "gen-hour:12" for an hour).
"""
import math
import threading
import time
from collections import deque


class MemoryCounter:
    def __init__(self, sweep_every: int = 600):
        self._hits: dict[str, tuple[float, deque[float]]] = {}     # key -> (window, times of its hits)
        self._lock = threading.Lock()
        self._sweep_every, self._swept = sweep_every, time.monotonic()

    def wait(self, key: str, limit: int, window: float) -> int:
        """Seconds until one more hit fits under `limit` per `window` (0: it fits now). Counts nothing."""
        with self._lock:
            return self._wait(key, limit, window, time.monotonic())

    def hit(self, key: str, limit: int, window: float) -> int:
        """Counts a hit if it fits and returns 0. Otherwise counts nothing and returns the seconds to wait."""
        with self._lock:
            now = time.monotonic()
            w = self._wait(key, limit, window, now)
            if not w:
                self._add(key, window, now)
            return w

    def add(self, key: str, window: float) -> None:
        """Counts a hit without checking (e.g. a wrong password)."""
        with self._lock:
            self._add(key, window, time.monotonic())

    def forget(self, key: str) -> None:
        """Clears one key (e.g. the wrong passwords from one address, once the right one is given)."""
        with self._lock:
            self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    # ---- inside the lock
    def _recent(self, key: str, window: float, now: float) -> deque[float]:
        _, q = self._hits.get(key, (window, deque()))
        while q and now - q[0] >= window:
            q.popleft()
        return q

    def _wait(self, key: str, limit: int, window: float, now: float) -> int:
        q = self._recent(key, window, now)
        if len(q) < limit:
            return 0
        # the hit that has to leave the window before one more fits
        return max(1, math.ceil(q[len(q) - limit] + window - now))

    def _add(self, key: str, window: float, now: float) -> None:
        q = self._recent(key, window, now)
        q.append(now)
        self._hits[key] = (window, q)
        if now - self._swept > self._sweep_every:      # forget the keys nobody has used for a whole window
            self._swept = now
            for k in [k for k, (w, v) in self._hits.items() if not v or now - v[-1] >= w]:
                del self._hits[k]


counter = MemoryCounter()
