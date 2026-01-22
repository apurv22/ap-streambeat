import asyncio
import logging

import numpy as np
import redis.asyncio as aioredis

from config.settings import settings
from models.registry import ModelRegistry
from models.serving import AnomalyDetector, AnomalyResult

logger = logging.getLogger(__name__)


class StreamAnomalyDetector:
    """Thin wrapper around AnomalyDetector with Redis-based model reload subscription."""

    def __init__(self, detector: AnomalyDetector | None = None):
        self.detector = detector or AnomalyDetector()
        self._redis: aioredis.Redis | None = None
        self._subscribe_task: asyncio.Task | None = None

    async def detect(self, region: str, feature_vector: np.ndarray) -> AnomalyResult:
        return self.detector.predict(region, feature_vector)

    async def start_model_watcher(self) -> None:
        """Subscribe to Redis for model reload signals."""
        try:
            self._redis = aioredis.from_url(settings.redis_url)
            pubsub = self._redis.pubsub()
            await pubsub.subscribe("streambeat:model_reload")
            self._subscribe_task = asyncio.create_task(self._watch_loop(pubsub))
        except Exception:
            logger.exception("Failed to start model watcher")

    async def _watch_loop(self, pubsub) -> None:
        try:
            async for message in pubsub.listen():
                if message["type"] == "message":
                    version = message["data"].decode() if isinstance(message["data"], bytes) else message["data"]
                    logger.info("Model reload signal received: %s", version)
                    await self._reload_model(version)
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.exception("Model watcher error")

    async def _reload_model(self, version: str) -> None:
        try:
            registry = ModelRegistry()
            model, scaler = registry.download(version)
            await self.detector.hot_swap(model, scaler, version)
            logger.info("Model hot-swapped to version %s", version)
        except Exception:
            logger.exception("Failed to reload model %s", version)

    async def stop(self) -> None:
        if self._subscribe_task:
            self._subscribe_task.cancel()
        if self._redis:
            await self._redis.close()
