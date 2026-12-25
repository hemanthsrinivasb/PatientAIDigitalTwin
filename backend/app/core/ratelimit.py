"""In-memory sliding-window limits. One API process; put a shared limiter in front of several."""
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core import config

_hits = defaultdict(deque)
_lock = threading.Lock()


def check(key, limit, seconds):
    if not config.RATE_LIMITS:
        return
    now = time.monotonic()
    with _lock:
        if len(_hits) > 20000:
            for old in [k for k, v in _hits.items() if not v or v[-1] < now - 3600]:
                del _hits[old]
        window = _hits[key]
        while window and window[0] <= now - seconds:
            window.popleft()
        if len(window) >= limit:
            wait = int(window[0] + seconds - now) + 1
            raise HTTPException(429, f"Too many requests. Try again in {wait} seconds.",
                                headers={"Retry-After": str(wait)})
        window.append(now)


def clear(key):
    with _lock:
        _hits.pop(key, None)


def limit(name, count, seconds):
    """Dependency: at most count requests per client address."""
    def dependency(request: Request):
        check((name, request.client.host if request.client else "?"), count, seconds)
    return dependency
