from typing import Optional

from redis.asyncio import Redis

from .config import get_settings
from .logger import logger

client: Optional[Redis] = None


async def get_redis() -> Redis:
    global client
    if client is None:
        settings = get_settings()
        client = Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD,
            decode_responses=True,
        )
        await client.ping()
        logger.info("Redis connected")
    return client


async def close_redis() -> None:
    global client
    if client is not None:
        await client.close()
        client = None
