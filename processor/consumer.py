import asyncio
import json
import logging
import time
from dataclasses import asdict

import redis

from config.settings import settings
from kafka import KafkaConsumer
from models.serving import AnomalyDetector
from processor.alerting import AlertingEngine
from processor.anomaly import StreamAnomalyDetector
from processor.sink import PostgresSink
from processor.windows import RollingWindowProcessor
from simulator.event_generator import CDNEventGenerator

logger = logging.getLogger(__name__)


class StreamProcessor:
    BATCH_SIZE = 500
    FLUSH_INTERVAL = 5.0  # seconds
    ANOMALY_CHECK_INTERVAL = 5.0  # seconds

    def __init__(self):
        self.consumer = KafkaConsumer(
            settings.kafka_topic,
            bootstrap_servers=settings.kafka_brokers.split(","),
            group_id=settings.kafka_group_id,
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
            auto_offset_reset="latest",
            enable_auto_commit=True,
        )
        self.windows = RollingWindowProcessor()
        self.detector = StreamAnomalyDetector(AnomalyDetector())
        self.alerting = AlertingEngine()
        self.sink = PostgresSink()
        self._redis = redis.Redis.from_url(settings.redis_url)
        self._event_buffer: list[dict] = []
        self._last_flush = time.time()
        self._last_anomaly_check: dict[str, float] = {}

    async def run(self) -> None:
        logger.info("Starting stream processor")
        await self.detector.start_model_watcher()

        try:
            for message in self.consumer:
                event = message.value
                await self._process_event(event)
        except KeyboardInterrupt:
            logger.info("Shutting down stream processor")
        finally:
            self.consumer.close()
            await self.detector.stop()

    async def _process_event(self, event: dict) -> None:
        # Update rolling windows
        metrics = await self.windows.update(event)

        # Buffer event for batch insert
        self._event_buffer.append(event)

        # Check if we should flush
        now = time.time()
        if len(self._event_buffer) >= self.BATCH_SIZE or (now - self._last_flush) >= self.FLUSH_INTERVAL:
            await self._flush()

        # Check anomalies per region on interval
        region = event["cdn_region"]
        last_check = self._last_anomaly_check.get(region, 0)
        if now - last_check >= self.ANOMALY_CHECK_INTERVAL:
            self._last_anomaly_check[region] = now
            await self._check_anomaly(region, metrics)

    async def _flush(self) -> None:
        if not self._event_buffer:
            return
        try:
            self.sink.batch_insert_events(self._event_buffer)
        except Exception:
            logger.exception("Failed to flush events")
        self._event_buffer.clear()
        self._last_flush = time.time()

        # Also persist window metrics for all regions
        for region in settings.simulator_regions_list:
            window_metrics = self.windows.get_current_metrics(region)
            if window_metrics:
                try:
                    self.sink.insert_window_metrics(window_metrics)
                except Exception:
                    logger.exception("Failed to persist window metrics for %s", region)

    async def _check_anomaly(self, region: str, metrics: dict) -> None:
        feature_vector = self.windows.get_feature_vector(region, window=300)
        result = await self.detector.detect(region, feature_vector)

        window_300 = metrics.get(300, {})
        alert_data = self.alerting.generate_alert(region, result, window_300)
        if alert_data:
            try:
                db_alert = self.sink.insert_alert(alert_data)
                alert_data["id"] = db_alert.id
                # Publish alert to Redis for WebSocket broadcast
                self._redis.publish(
                    "streambeat:alerts",
                    json.dumps(alert_data),
                )
                logger.info("Alert generated for %s: %s", region, alert_data["message"])
            except Exception:
                logger.exception("Failed to process alert for %s", region)


def main():
    logging.basicConfig(level=logging.INFO)
    processor = StreamProcessor()
    asyncio.run(processor.run())


if __name__ == "__main__":
    main()
