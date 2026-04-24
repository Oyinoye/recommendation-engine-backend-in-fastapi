from types import SimpleNamespace
from unittest.mock import AsyncMock


def test_post_batch_rejects_invalid_payload(client):
    response = client.post(
        "/api/v1/events/batch",
        headers={"X-Tenant-ID": "test-tenant"},
        json={"events": []},
    )
    assert response.status_code == 400


def test_post_events_propagates_500(client, monkeypatch):
    ingest = AsyncMock(side_effect=RuntimeError("db down"))
    monkeypatch.setattr("app.routes.event_routes.EventService", lambda _tenant_id: SimpleNamespace(ingest_event=ingest))

    response = client.post(
        "/api/v1/events",
        headers={"X-Tenant-ID": "test-tenant"},
        json={"user_id": "u1", "event_type": "page_view", "properties": {}},
    )

    assert response.status_code == 500
