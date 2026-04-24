from fastapi import HTTPException

import pytest

from app.dependencies import get_tenant_id


@pytest.mark.asyncio
async def test_get_tenant_id_uses_default_in_non_production(monkeypatch):
    request = type("Req", (), {"client": type("Client", (), {"host": "127.0.0.1"})()})()
    async def noop(_key):
        return None
    monkeypatch.setattr("app.dependencies.enforce_rate_limit", noop)
    tenant = await get_tenant_id(request=request, tenant_id_query=None, x_tenant_id=None)
    assert tenant


@pytest.mark.asyncio
async def test_get_tenant_id_raises_in_production(monkeypatch):
    request = type("Req", (), {"client": type("Client", (), {"host": "127.0.0.1"})()})()

    class ProdSettings:
        NODE_ENV = "production"
        DEFAULT_TENANT_ID = "dev-tenant"

    monkeypatch.setattr("app.dependencies.get_settings", lambda: ProdSettings())
    async def noop(_key):
        return None
    monkeypatch.setattr("app.dependencies.enforce_rate_limit", noop)

    with pytest.raises(HTTPException) as exc:
        await get_tenant_id(request=request, tenant_id_query=None, x_tenant_id=None)

    assert exc.value.status_code == 401
