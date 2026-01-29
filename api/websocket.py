import json
import time
from collections import defaultdict

from fastapi import WebSocket, WebSocketDisconnect


class LiveMetricsHub:
    def __init__(self):
        self.connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, ws: WebSocket, regions: list[str]) -> None:
        await ws.accept()
        for region in regions:
            self.connections[region].add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        for region_connections in self.connections.values():
            region_connections.discard(ws)

    async def broadcast_metrics(self, region: str, metrics: dict) -> None:
        payload = json.dumps({
            "type": "metrics",
            "timestamp": int(time.time()),
            "region": region,
            "data": metrics,
        })
        dead: set[WebSocket] = set()
        for ws in self.connections.get(region, set()):
            try:
                await ws.send_text(payload)
            except WebSocketDisconnect:
                dead.add(ws)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.connections[region].discard(ws)

    async def broadcast_alert(self, region: str, alert: dict) -> None:
        payload = json.dumps({"type": "alert", **alert})
        dead: set[WebSocket] = set()
        for ws in self.connections.get(region, set()):
            try:
                await ws.send_text(payload)
            except WebSocketDisconnect:
                dead.add(ws)
            except Exception:
                dead.add(ws)
        for ws in dead:
            self.connections[region].discard(ws)
