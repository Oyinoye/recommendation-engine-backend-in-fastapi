import asyncio
import json
import time
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from ..dependencies import get_tenant_id
from ..logger import logger
from ..models import BatchBody, IngestEventBody
from ..redis_client import get_redis
from ..services.event_service import EventService, TenantMismatchError

router = APIRouter()


@router.post("/events", status_code=status.HTTP_202_ACCEPTED)
async def post_event(body: IngestEventBody, tenant_id: str = Depends(get_tenant_id)):
    if body.event_id is None:
        body = body.model_copy(update={"event_id": uuid4()})
    svc = EventService(tenant_id)
    try:
        result = await svc.ingest_event(body)
    except TenantMismatchError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "id": result["id"],
        "status": result["status"],
        "event_id": result["event_id"],
        "message": "Duplicate event_id (idempotent)" if result["status"] == "duplicate" else "Event accepted for processing",
    }


@router.post("/events/batch", status_code=status.HTTP_202_ACCEPTED)
async def post_batch(body: BatchBody, tenant_id: str = Depends(get_tenant_id)):
    started = time.time()
    svc = EventService(tenant_id)
    results: list[dict] = []
    batch_size = 25
    for index in range(0, len(body.events), batch_size):
        chunk = body.events[index : index + batch_size]
        chunk_results = await asyncio.gather(*(svc.ingest_event(event) for event in chunk))
        results.extend({"status": item["status"]} for item in chunk_results)
    return {
        "total": len(results),
        "accepted": sum(1 for item in results if item["status"] == "accepted"),
        "duplicates": sum(1 for item in results if item["status"] == "duplicate"),
        "processing_time_ms": int((time.time() - started) * 1000),
    }


@router.get("/events/stream")
async def event_stream(request: Request, tenant_id: str = Depends(get_tenant_id)):
    redis = await get_redis()
    pubsub = redis.pubsub()
    await pubsub.subscribe("realtime_events")

    async def generator():
        try:
            yield ": connected\n\n"
            while True:
                if await request.is_disconnected():
                    break
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message and message.get("data"):
                    try:
                        payload = json.loads(message["data"])
                        if payload.get("tenant_id") == tenant_id:
                            yield f"data: {json.dumps(payload)}\n\n"
                    except Exception:
                        continue
                else:
                    yield ": heartbeat\n\n"
        except asyncio.CancelledError:
            logger.info("SSE stream cancelled tenantId=%s", tenant_id)
        finally:
            await pubsub.unsubscribe("realtime_events")
            await pubsub.close()

    headers = {
        "Cache-Control": "no-cache, no-transform",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    return StreamingResponse(generator(), media_type="text/event-stream", headers=headers)
