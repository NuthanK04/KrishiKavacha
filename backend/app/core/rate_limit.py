"""In-process sliding-window rate limiter.

Good for a single API process. When running several API instances, move this
to Redis (REDIS_URL) so limits are shared. OTP and inbound-SMS limits are also
enforced from the database, so they hold across instances already.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, *, limit: int, window_seconds: float) -> bool:
        """Record a hit; return False if the key is over its limit."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= now - window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True

    def check(self, key: str, *, limit: int, window_seconds: float) -> None:
        if not self.hit(key, limit=limit, window_seconds=window_seconds):
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "Too many requests. Please wait and try again.",
                headers={"Retry-After": str(int(window_seconds))},
            )

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()
