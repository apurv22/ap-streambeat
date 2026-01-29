import asyncio
import json
import logging
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from api.routes import alerts, metrics, models
from api.websocket import LiveMetricsHub
from config.settings import settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    app.state.hub = LiveMetricsHub()
    app.state.redis = aioredis.from_url(settings.redis_url)

    # Start Redis subscriber for alerts
    alert_task = asyncio.create_task(_subscribe_alerts(app))
    app.state.alert_task = alert_task

    logger.info("StreamBeat API started")
    yield

    # Shutdown
    alert_task.cancel()
    try:
        await alert_task
    except asyncio.CancelledError:
        pass
    await app.state.redis.close()
    logger.info("StreamBeat API shut down")


async def _subscribe_alerts(app: FastAPI) -> None:
    """Subscribe to Redis alert channel and broadcast via WebSocket."""
    try:
        pubsub = app.state.redis.pubsub()
        await pubsub.subscribe("streambeat:alerts")
        async for message in pubsub.listen():
            if message["type"] == "message":
                data = message["data"]
                if isinstance(data, bytes):
                    data = data.decode()
                alert = json.loads(data)
                region = alert.get("cdn_region", "")
                await app.state.hub.broadcast_alert(region, alert)
    except asyncio.CancelledError:
        pass
    except Exception:
        logger.exception("Alert subscriber error")


app = FastAPI(
    title="StreamBeat",
    description="Real-time CDN streaming quality monitor",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(metrics.router)
app.include_router(alerts.router)
app.include_router(models.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.websocket("/ws/live")
async def websocket_endpoint(
    ws: WebSocket,
    regions: str = Query(""),
):
    region_list = [r.strip() for r in regions.split(",") if r.strip()]
    if not region_list:
        region_list = settings.simulator_regions_list

    hub: LiveMetricsHub = ws.app.state.hub
    await hub.connect(ws, region_list)
    try:
        while True:
            # Keep connection alive; client can send pings
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await hub.disconnect(ws)
