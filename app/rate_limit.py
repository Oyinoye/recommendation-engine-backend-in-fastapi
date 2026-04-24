import asyncio
import time
from collections import deque

from fastapi import HTTPException

from .config import get_settings

_buckets: dict[str, deque[float]] = {}
_lock = asyncio.Lock()


async def enforce_rate_limit(key: str) -> None:
    settings = get_settings()
    now = time.time() * 1000
    window_start = now - settings.RATE_LIMIT_WINDOW_MS

    async with _lock:
        bucket = _buckets.setdefault(key, deque())
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= settings.RATE_LIMIT_MAX_REQUESTS:
            raise HTTPException(status_code=429, detail="Too many requests")
        bucket.append(now)
