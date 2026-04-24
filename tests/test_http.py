from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.main import app


def test_post_events_rejects_invalid_payloads(client):
    response = client.post(
        "/api/v1/events",
        headers={"X-Tenant-ID": "test-tenant"},
        json={"user_id": "", "event_type": "nope"},
    )
    assert response.status_code == 400


def test_post_events_returns_202_and_status(client, monkeypatch):
    ingest = AsyncMock(return_value={"id": "row-1", "status": "accepted", "event_id": "event-1"})
    monkeypatch.setattr("app.routes.event_routes.EventService", lambda _tenant_id: SimpleNamespace(ingest_event=ingest))

    response = client.post(
        "/api/v1/events",
        headers={"X-Tenant-ID": "test-tenant"},
        json={"user_id": "u1", "event_type": "page_view", "properties": {"a": 1}},
    )

    assert response.status_code == 202
    assert response.json()["status"] == "accepted"
    assert ingest.await_count == 1


def test_post_events_batch_returns_202(client, monkeypatch):
    ingest = AsyncMock(side_effect=[
        {"id": "1", "status": "accepted", "event_id": "e1"},
        {"id": "2", "status": "accepted", "event_id": "e2"},
    ])
    monkeypatch.setattr("app.routes.event_routes.EventService", lambda _tenant_id: SimpleNamespace(ingest_event=ingest))

    response = client.post(
        "/api/v1/events/batch",
        headers={"X-Tenant-ID": "test-tenant"},
        json={
            "events": [
                {"user_id": "u1", "event_type": "login", "properties": {}},
                {"user_id": "u1", "event_type": "signup", "properties": {}},
            ]
        },
    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["total"] == 2
    assert payload["accepted"] == 2


def test_get_user_context_returns_200(client, monkeypatch, sample_context):
    get_context = AsyncMock(return_value=SimpleNamespace(model_dump=lambda: sample_context))
    monkeypatch.setattr("app.routes.user_routes.EventService", lambda _tenant_id: SimpleNamespace(get_user_context_json=get_context))

    response = client.get("/api/v1/users/u1/context", headers={"X-Tenant-ID": "test-tenant"})
    assert response.status_code == 200
    assert response.json()["persona"] == "Test"


def test_get_user_context_returns_404(client, monkeypatch):
    get_context = AsyncMock(return_value=None)
    monkeypatch.setattr("app.routes.user_routes.EventService", lambda _tenant_id: SimpleNamespace(get_user_context_json=get_context))

    response = client.get("/api/v1/users/missing/context", headers={"X-Tenant-ID": "test-tenant"})
    assert response.status_code == 404


def test_get_user_events_returns_shape(client, monkeypatch):
    rows = [
        SimpleNamespace(
            event_id="00000000-0000-4000-8000-000000000099",
            event_type="page_view",
            timestamp=datetime.utcnow(),
            properties={"path": "/"},
            session_id=None,
        )
    ]
    monkeypatch.setattr("app.routes.user_routes.list_user_events", AsyncMock(return_value=rows))

    response = client.get("/api/v1/users/u1/events", headers={"X-Tenant-ID": "test-tenant"})
    assert response.status_code == 200
    assert isinstance(response.json()["events"], list)
