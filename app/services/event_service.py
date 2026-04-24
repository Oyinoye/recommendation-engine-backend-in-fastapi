from typing import Optional

import asyncio
from uuid import uuid4

from ..database import transaction
from ..logger import logger
from ..models import UserContextRecord
from ..repositories.event_repository import TenantMismatchError, insert_event
from ..repositories.user_context_repository import get_latest_user_context
from .analytics_routing_service import route_raw_event_to_bigquery
from .cache_service import (
    cache_user_context,
    get_cached_user_context,
    invalidate_user_context_cache,
    publish_realtime_event,
)
from .pubsub_service import publish_user_event_message


class EventService:
    def __init__(self, tenant_id: str):
        self.tenant_id = tenant_id

    async def ingest_event(self, input_data) -> dict:
        event_id = str(input_data.event_id or uuid4())
        timestamp = input_data.timestamp
        properties = input_data.properties or {}

        async with transaction() as conn:
            inserted, row_id = await insert_event(
                conn,
                event_id=event_id,
                tenant_id=self.tenant_id,
                user_id=input_data.user_id,
                event_type=input_data.event_type,
                timestamp=timestamp,
                properties=properties,
                session_id=input_data.session_id,
            )

        if not inserted:
            logger.info("Duplicate event ignored after idempotent insert eventId=%s tenantId=%s", event_id, self.tenant_id)
            return {"id": row_id, "status": "duplicate", "event_id": event_id}

        payload = {
            "id": event_id,
            "tenant_id": self.tenant_id,
            "user_id": input_data.user_id,
            "event_type": input_data.event_type,
            "timestamp": timestamp.isoformat(),
            "properties": properties,
        }

        await publish_realtime_event(payload)
        await publish_user_event_message(
            {
                "event_id": event_id,
                "tenant_id": self.tenant_id,
                "user_id": input_data.user_id,
                "event_type": input_data.event_type,
                "timestamp": timestamp.isoformat(),
                "priority": "high_priority" if input_data.event_type == "purchase" else "normal",
            }
        )
        asyncio.create_task(route_raw_event_to_bigquery(payload))
        return {"id": row_id, "status": "accepted", "event_id": event_id}

    async def get_user_context_json(self, user_id: str) -> Optional[UserContextRecord]:
        cached = await get_cached_user_context(self.tenant_id, user_id)
        if cached:
            return UserContextRecord.model_validate(cached)
        db = await get_latest_user_context(self.tenant_id, user_id)
        if db:
            await cache_user_context(self.tenant_id, user_id, db.model_dump())
        return db

    async def refresh_context_cache(self, user_id: str, context: UserContextRecord) -> None:
        await invalidate_user_context_cache(self.tenant_id, user_id)
        await cache_user_context(self.tenant_id, user_id, context.model_dump())


__all__ = ["EventService", "TenantMismatchError"]
