import json
from typing import Any, Dict, Optional

from redis.asyncio import Redis

from ..redis_client import get_redis


async def publish_realtime_event(payload: dict[str, Any]) -> None:
    redis = await get_redis()
    await redis.publish("realtime_events", json.dumps(payload))


async def publish_context_update(payload: dict[str, Any]) -> None:
    redis = await get_redis()
    await redis.publish("context_updates", json.dumps(payload))


async def cache_user_context(tenant_id: str, user_id: str, context: Any, ttl_sec: int = 3600) -> None:
    redis = await get_redis()
    await redis.set(f"ctx:{tenant_id}:{user_id}", json.dumps(context), ex=ttl_sec)


async def get_cached_user_context(tenant_id: str, user_id: str) -> Optional[Any]:
    redis = await get_redis()
    value = await redis.get(f"ctx:{tenant_id}:{user_id}")
    return json.loads(value) if value else None


async def invalidate_user_context_cache(tenant_id: str, user_id: str) -> None:
    redis = await get_redis()
    await redis.delete(f"ctx:{tenant_id}:{user_id}")


async def acquire_lock(redis: Redis, resource: str, ttl_sec: int = 60) -> bool:
    result = await redis.set(f"lock:{resource}", "1", ex=ttl_sec, nx=True)
    return bool(result)


async def release_lock(redis: Redis, resource: str) -> None:
    await redis.delete(f"lock:{resource}")


async def get_user_aggregation(tenant_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    redis = await get_redis()
    value = await redis.get(f"agg:{tenant_id}:{user_id}")
    return json.loads(value) if value else None


async def set_user_aggregation(tenant_id: str, user_id: str, data: Any, ttl_sec: int = 300) -> None:
    redis = await get_redis()
    await redis.set(f"agg:{tenant_id}:{user_id}", json.dumps(data), ex=ttl_sec)
