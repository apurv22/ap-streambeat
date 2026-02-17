import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def app_and_client():
    mock_redis = MagicMock()
    mock_pubsub = MagicMock()
    mock_pubsub.subscribe = AsyncMock()

    async def mock_listen():
        await asyncio.sleep(999999)
        yield

    mock_pubsub.listen = mock_listen
    mock_redis.pubsub.return_value = mock_pubsub
    mock_redis.close = AsyncMock()

    with patch("api.main.aioredis") as mock_aioredis:
        mock_aioredis.from_url.return_value = mock_redis

        from api.main import app

        with TestClient(app) as c:
            yield app, c


class TestWebSocket:
    def test_connect_and_receive(self, app_and_client):
        app, client = app_and_client
        with client.websocket_connect("/ws/live?regions=us-east-1") as ws:
            # Broadcast metrics through the hub
            loop = asyncio.new_event_loop()
            loop.run_until_complete(
                app.state.hub.broadcast_metrics("us-east-1", {"test": True})
            )
            loop.close()

            data = ws.receive_text()
            parsed = json.loads(data)
            assert parsed["type"] == "metrics"
            assert parsed["region"] == "us-east-1"
            assert parsed["data"]["test"] is True

    def test_connect_multiple_regions(self, app_and_client):
        app, client = app_and_client
        with client.websocket_connect("/ws/live?regions=us-east-1,eu-west-1") as ws:
            loop = asyncio.new_event_loop()
            loop.run_until_complete(
                app.state.hub.broadcast_metrics("eu-west-1", {"region": "eu"})
            )
            loop.close()

            data = ws.receive_text()
            parsed = json.loads(data)
            assert parsed["region"] == "eu-west-1"

    def test_broadcast_alert(self, app_and_client):
        app, client = app_and_client
        with client.websocket_connect("/ws/live?regions=us-east-1") as ws:
            loop = asyncio.new_event_loop()
            loop.run_until_complete(
                app.state.hub.broadcast_alert("us-east-1", {
                    "cdn_region": "us-east-1",
                    "severity": "high",
                    "message": "test alert",
                })
            )
            loop.close()

            data = ws.receive_text()
            parsed = json.loads(data)
            assert parsed["type"] == "alert"
            assert parsed["severity"] == "high"
