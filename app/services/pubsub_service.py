import json
import os
from typing import Optional

from google.api_core.exceptions import AlreadyExists, NotFound
from google.cloud import pubsub_v1

from ..config import get_settings
from ..logger import logger

publisher: Optional[pubsub_v1.PublisherClient] = None
subscriber: Optional[pubsub_v1.SubscriberClient] = None
topic_path: Optional[str] = None
subscription_path: Optional[str] = None


def _apply_emulator_env() -> None:
    settings = get_settings()
    if settings.PUBSUB_EMULATOR_HOST:
        os.environ["PUBSUB_EMULATOR_HOST"] = settings.PUBSUB_EMULATOR_HOST


async def initialize_pubsub() -> None:
    global publisher, subscriber, topic_path, subscription_path
    settings = get_settings()
    if settings.MOCK_PUBSUB:
        logger.warning("Pub/Sub mocked (MOCK_PUBSUB=true); messages are not published")
        return

    _apply_emulator_env()
    publisher = pubsub_v1.PublisherClient()
    subscriber = pubsub_v1.SubscriberClient()
    topic_path = publisher.topic_path(settings.GCP_PROJECT_ID, settings.PUBSUB_TOPIC)
    subscription_path = subscriber.subscription_path(settings.GCP_PROJECT_ID, settings.PUBSUB_SUBSCRIPTION)

    try:
        publisher.get_topic(request={"topic": topic_path})
    except NotFound:
        try:
            publisher.create_topic(request={"name": topic_path})
            logger.info("Created Pub/Sub topic %s", settings.PUBSUB_TOPIC)
        except AlreadyExists:
            pass

    try:
        subscriber.get_subscription(request={"subscription": subscription_path})
    except NotFound:
        try:
            subscriber.create_subscription(
                request={
                    "name": subscription_path,
                    "topic": topic_path,
                    "ack_deadline_seconds": 60,
                    "retry_policy": {"minimum_backoff": {"seconds": 10}, "maximum_backoff": {"seconds": 600}},
                }
            )
            logger.info("Created Pub/Sub subscription %s", settings.PUBSUB_SUBSCRIPTION)
        except AlreadyExists:
            pass

    logger.info("Pub/Sub ready topic=%s", settings.PUBSUB_TOPIC)


async def close_pubsub() -> None:
    global publisher, subscriber
    if publisher is not None:
        publisher.transport.close()
        publisher = None
    if subscriber is not None:
        subscriber.transport.close()
        subscriber = None


async def publish_user_event_message(payload: dict) -> Optional[str]:
    settings = get_settings()
    if settings.MOCK_PUBSUB or publisher is None or topic_path is None:
        logger.debug("Skipping Pub/Sub publish (mock or uninitialized)")
        return None
    future = publisher.publish(topic_path, data=json.dumps(payload).encode("utf-8"))
    return future.result()
