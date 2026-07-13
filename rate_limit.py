"""In-memory sliding-window rate limiter (per-process)."""
from __future__ import annotations

import threading
import time
from collections import defaultdict

_lock = threading.Lock()
_hits: dict[str, list[float]] = defaultdict(list)


def allow(key: str, limit: int, window_sec: int) -> bool:
    if limit <= 0 or window_sec <= 0:
        return True
    now = time.time()
    cutoff = now - window_sec
    with _lock:
        bucket = [t for t in _hits[key] if t > cutoff]
        if len(bucket) >= limit:
            _hits[key] = bucket
            return False
        bucket.append(now)
        _hits[key] = bucket
        return True
