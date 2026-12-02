"""A small in-memory rate limiter, to slow down password guessing and email spam.

It keeps the times of recent attempts per key. That works for one server process, which is what
this app runs as. If you ever run several copies, move this to Redis.
"""
import threading
import time
from collections import deque

from fastapi import HTTPException, Request, status

_hits: dict[str, deque] = {}
_lock = threading.Lock()


def reset() -> None:
    """Forget everything (used by the tests)."""
    with _lock:
        _hits.clear()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _prune(key: str, window: float, now: float) -> deque:
    q = _hits.setdefault(key, deque())
    while q and now - q[0] > window:
        q.popleft()
    if not q:
        # keep the table from growing without limit
        if len(_hits) > 20000:
            for k in [k for k, v in _hits.items() if not v][:5000]:
                _hits.pop(k, None)
    return q


def too_many(wait: int) -> HTTPException:
    minutes = max(1, round(wait / 60))
    when = f"{wait} seconds" if wait < 60 else f"{minutes} minute{'s' if minutes != 1 else ''}"
    return HTTPException(
        status.HTTP_429_TOO_MANY_REQUESTS,
        f"Too many attempts. Please try again in {when}.",
        headers={"Retry-After": str(wait)},
    )


def hit(key: str, limit: int, window: float) -> None:
    """Counts one attempt, and refuses it if `limit` attempts already happened in the last `window` seconds."""
    now = time.monotonic()
    with _lock:
        q = _prune(key, window, now)
        if len(q) >= limit:
            raise too_many(int(window - (now - q[0])) + 1)
        q.append(now)


def blocked(key: str, limit: int, window: float) -> None:
    """Refuses if `limit` events were already recorded for this key (does not count a new one)."""
    now = time.monotonic()
    with _lock:
        q = _prune(key, window, now)
        if len(q) >= limit:
            raise too_many(int(window - (now - q[0])) + 1)


def record(key: str, window: float) -> None:
    now = time.monotonic()
    with _lock:
        _prune(key, window, now).append(now)


def clear(key: str) -> None:
    with _lock:
        _hits.pop(key, None)
