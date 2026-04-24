import asyncio
import json
from typing import Optional, Tuple

from google.cloud import pubsub_v1

from ..config import get_settings
from ..logger import logger, serialize_error
from ..services.pubsub_service import _apply_emulator_env
from .context_processing import process_user_context, with_per_user_lock


async def _handle_message(message) -> None:
    acked = False
    try:
        data = json.loads(message.data.decode("utf-8"))
        tenant_id = data.get("tenant_id")
        user_id = data.get("user_id")
        priority = "high_priority" if data.get("priority") == "high_priority" else "normal"
        if not tenant_id or not user_id:
            message.ack()
            return

        result = await with_per_user_lock(
            tenant_id,
            user_id,
            priority,
            lambda: process_user_context(tenant_id, user_id, priority),
        )
        if result is None:
            logger.debug("Skipped due to lock contention tenantId=%s userId=%s", tenant_id, user_id)
        message.ack()
        acked = True
    except Exception as exc:  # pragma: no cover - depends on background delivery
        logger.error("Worker message failed error=%s", serialize_error(exc))
        attempt = getattr(message, "delivery_attempt", 1) or 1
        if not acked and attempt < 5:
            message.nack()
        elif not acked:
            message.ack()


async def start_context_worker() -> Tuple[Optional[pubsub_v1.subscriber.futures.StreamingPullFuture], Optional[pubsub_v1.SubscriberClient]]:
    settings = get_settings()
    if settings.MOCK_PUBSUB:
        logger.warning("Context worker not subscribing because MOCK_PUBSUB=true")
        return None, None

    _apply_emulator_env()
    subscriber = pubsub_v1.SubscriberClient()
    subscription_path = subscriber.subscription_path(settings.GCP_PROJECT_ID, settings.PUBSUB_SUBSCRIPTION)

    def callback(message):
        asyncio.run(_handle_message(message))

    future = subscriber.subscribe(
        subscription_path,
        callback=callback,
        flow_control=pubsub_v1.types.FlowControl(max_messages=max(1, settings.WORKER_CONCURRENCY) * 2),
    )
    logger.info("Context worker subscribed subscription=%s", settings.PUBSUB_SUBSCRIPTION)
    return future, subscriber
