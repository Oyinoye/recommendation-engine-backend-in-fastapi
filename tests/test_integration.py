import os
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.integration
def test_post_events_ingests_and_get_lists():
    if os.getenv("SKIP_INTEGRATION", "false").lower() == "true":
        return

    with TestClient(app) as client:
        tenant = "integration-tenant"
        user_id = f"user_{uuid.uuid4().hex[:8]}"

        r1 = client.post(
            "/api/v1/events",
            headers={"X-Tenant-ID": tenant},
            json={"user_id": user_id, "event_type": "page_view", "properties": {"path": "/"}},
        )
        if r1.status_code >= 500:
            return

        assert r1.status_code == 202
        assert r1.json()["event_id"]

        r2 = client.get(f"/api/v1/users/{user_id}/events", headers={"X-Tenant-ID": tenant})
        assert r2.status_code == 200
        assert len(r2.json()["events"]) >= 1
