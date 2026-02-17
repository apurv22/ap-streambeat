import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    """Create a test client with mocked dependencies."""
    # Mock Redis before importing the app
    mock_redis = MagicMock()
    mock_pubsub = MagicMock()
    mock_pubsub.subscribe = AsyncMock()

    # Create an async iterator that blocks forever (simulates listening)
    async def mock_listen():
        await asyncio.sleep(999999)
        yield  # Never reached, but makes it an async generator

    mock_pubsub.listen = mock_listen
    mock_redis.pubsub.return_value = mock_pubsub
    mock_redis.close = AsyncMock()

    with patch("api.main.aioredis") as mock_aioredis:
        mock_aioredis.from_url.return_value = mock_redis

        from api.main import app

        # Mock DB sessions for routes
        mock_session = MagicMock()
        mock_session.execute.return_value.scalars.return_value.all.return_value = []
        mock_session.execute.return_value.scalars.return_value.first.return_value = None
        mock_session.get.return_value = None

        def override_session():
            yield mock_session

        from db.session import get_session
        app.dependency_overrides[get_session] = override_session

        with TestClient(app) as c:
            yield c

        app.dependency_overrides.clear()


class TestHealthEndpoint:
    def test_health(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


class TestMetricsEndpoints:
    def test_get_region_metrics(self, client):
        response = client.get("/metrics/us-east-1?window=300&limit=10")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_metrics_summary(self, client):
        response = client.get("/metrics/summary/all")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, dict)


class TestAlertEndpoints:
    def test_list_alerts(self, client):
        response = client.get("/alerts")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_list_alerts_with_filters(self, client):
        response = client.get("/alerts?region=us-east-1&severity=high")
        assert response.status_code == 200

    def test_acknowledge_alert_not_found(self, client):
        response = client.post("/alerts/999/acknowledge")
        assert response.status_code == 404

    def test_resolve_alert_not_found(self, client):
        response = client.post("/alerts/999/resolve")
        assert response.status_code == 404

    def test_export_alerts_csv(self, client):
        response = client.get("/alerts/export?format=csv")
        assert response.status_code == 200
        assert "text/csv" in response.headers.get("content-type", "")


class TestModelEndpoints:
    def test_list_models(self, client):
        response = client.get("/models")
        assert response.status_code == 200
        assert isinstance(response.json(), list)

    def test_get_active_model_not_found(self, client):
        response = client.get("/models/active")
        assert response.status_code == 404
