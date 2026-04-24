from fastapi import APIRouter, Depends, HTTPException, Query

from ..dependencies import get_tenant_id
from ..repositories.event_repository import list_user_events
from ..services.event_service import EventService

router = APIRouter()


@router.get("/{user_id}/events")
async def get_user_events(
    user_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    tenant_id: str = Depends(get_tenant_id),
):
    rows = await list_user_events(tenant_id, user_id, limit)
    return {
        "events": [
            {
                "id": row.event_id,
                "event_type": row.event_type,
                "user_id": user_id,
                "timestamp": row.timestamp.isoformat(),
                "properties": row.properties or {},
                "session_id": row.session_id,
            }
            for row in rows
        ]
    }


@router.get("/{user_id}/context")
async def get_user_context(user_id: str, tenant_id: str = Depends(get_tenant_id)):
    svc = EventService(tenant_id)
    context = await svc.get_user_context_json(user_id)
    if not context:
        raise HTTPException(status_code=404, detail="No context found for user")
    return context.model_dump()
