from datetime import datetime
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(monkeypatch):
    async def noop():
        return None

    monkeypatch.setattr("app.main.initialize_database", noop)
    monkeypatch.setattr("app.main.get_redis", noop)
    monkeypatch.setattr("app.main.initialize_pubsub", noop)
    monkeypatch.setattr("app.main.close_pubsub", noop)
    monkeypatch.setattr("app.main.close_redis", noop)
    monkeypatch.setattr("app.main.close_database", noop)

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sample_context():
    return {
        "persona": "Test",
        "segment": "Casual",
        "confidence_score": 0.5,
        "top_interests": ["x"],
        "engagement_score": 5,
        "churn_risk": "Low",
        "recommendations": ["r"],
        "generated_at": datetime.utcnow().isoformat(),
    }
