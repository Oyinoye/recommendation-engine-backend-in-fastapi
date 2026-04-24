from datetime import datetime

from ..config import get_settings
from ..logger import logger
from ..models import UserContextRecord
from ..redis_client import get_redis
from ..repositories.event_repository import list_user_events
from ..repositories.user_context_repository import upsert_user_context
from ..services import cache_service as cache
from ..services.llm_service import generate_user_context_from_events


async def process_user_context(tenant_id: str, user_id: str, priority: str) -> dict:
    settings = get_settings()
    events = await list_user_events(tenant_id, user_id, 50)
    if len(events) < settings.WORKER_MIN_EVENTS:
        return {"status": "skipped", "reason": "insufficient_data"}

    last = await cache.get_user_aggregation(tenant_id, user_id)
    cooldown = 60_000 if priority == "high_priority" else settings.WORKER_COOLDOWN_MS
    now_ms = int(datetime.utcnow().timestamp() * 1000)
    if last and now_ms - int(last.get("timestamp", 0)) < cooldown:
        return {"status": "skipped", "reason": "cooldown"}

    context: UserContextRecord = await generate_user_context_from_events(events)
    await upsert_user_context(tenant_id, user_id, context)
    await cache.invalidate_user_context_cache(tenant_id, user_id)
    await cache.cache_user_context(tenant_id, user_id, context.model_dump())
    await cache.set_user_aggregation(tenant_id, user_id, {"timestamp": now_ms, "context": context.model_dump()})
    await cache.publish_context_update(
        {
            "type": "CONTEXT_UPDATED",
            "tenant_id": tenant_id,
            "user_id": user_id,
            "data": {
                "status": "completed",
                "persona": context.persona,
                "segment": context.segment,
                "confidence": context.confidence_score,
            },
            "timestamp": datetime.utcnow().isoformat(),
        }
    )
    logger.info("User context generated tenantId=%s userId=%s segment=%s", tenant_id, user_id, context.segment)
    return {
        "status": "completed",
        "persona": context.persona,
        "segment": context.segment,
        "confidence": context.confidence_score,
    }


async def with_per_user_lock(tenant_id: str, user_id: str, priority: str, fn):
    redis = await get_redis()
    lock_key = f"{tenant_id}:{user_id}"
    locked = await cache.acquire_lock(redis, lock_key, 60)
    if not locked and priority != "high_priority":
        return None
    if not locked and priority == "high_priority":
        return await fn()
    try:
        return await fn()
    finally:
        await cache.release_lock(redis, lock_key)
