from typing import Optional

from fastapi import Header, HTTPException, Query, Request

from .config import get_settings
from .rate_limit import enforce_rate_limit


async def get_tenant_id(
    request: Request,
    tenant_id_query: Optional[str] = Query(default=None, alias="tenant_id"),
    x_tenant_id: Optional[str] = Header(default=None),
) -> str:
    settings = get_settings()
    tenant_id = (x_tenant_id or tenant_id_query or "").strip()
    if tenant_id:
        client_host = request.client.host if request.client else "unknown"
        await enforce_rate_limit(f"{tenant_id}:{client_host}")
        return tenant_id

    if settings.NODE_ENV != "production":
        client_host = request.client.host if request.client else "unknown"
        await enforce_rate_limit(f"{settings.DEFAULT_TENANT_ID}:{client_host}")
        return settings.DEFAULT_TENANT_ID

    raise HTTPException(status_code=401, detail="Tenant ID required (X-Tenant-ID header or tenant_id query parameter)")
