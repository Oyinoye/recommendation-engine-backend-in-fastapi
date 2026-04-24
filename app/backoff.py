import asyncio
import random


async def sleep_ms(ms: int) -> None:
    await asyncio.sleep(ms / 1000)


def compute_backoff_ms(attempt: int, base_ms: int = 500, cap_ms: int = 30_000) -> int:
    exp = min(cap_ms, base_ms * (2 ** max(0, attempt - 1)))
    jitter = random.randint(0, 250)
    return min(cap_ms, exp + jitter)


async def with_exponential_backoff(fn, max_retries: int, is_retryable):
    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            return await fn()
        except Exception as exc:  # pragma: no cover - depends on external services
            last_error = exc
            if not is_retryable(exc) or attempt == max_retries:
                raise
            await sleep_ms(compute_backoff_ms(attempt))
    raise last_error


def is_vertex_retryable(error: Exception) -> bool:
    message = str(error).lower()
    return any(
        token in message
        for token in ("429", "resource exhausted", "unavailable", "503", "500", "deadline")
    )
