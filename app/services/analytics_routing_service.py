from ..config import get_settings
from ..logger import logger


async def route_raw_event_to_bigquery(payload: dict) -> None:
    settings = get_settings()
    if not settings.BIGQUERY_DATASET:
        return
    logger.debug(
        "BigQuery routing enabled (stub) dataset=%s event_id=%s",
        settings.BIGQUERY_DATASET,
        payload.get("event_id"),
    )
