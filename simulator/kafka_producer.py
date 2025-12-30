import json
import logging
import time

from kafka import KafkaProducer

from config.settings import settings
from simulator.event_generator import CDNEventGenerator, CDNTelemetryEvent

logger = logging.getLogger(__name__)


class CDNKafkaProducer:
    def __init__(
        self,
        bootstrap_servers: str | None = None,
        topic: str | None = None,
    ):
        self.topic = topic or settings.kafka_topic
        self.producer = KafkaProducer(
            bootstrap_servers=(bootstrap_servers or settings.kafka_brokers).split(","),
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
        )

    def produce(self, event: CDNTelemetryEvent) -> None:
        self.producer.send(
            self.topic,
            key=event.cdn_region,
            value=CDNEventGenerator.to_dict(event),
        )

    def run(self, generator: CDNEventGenerator) -> None:
        logger.info(
            "Starting producer: %d events/s to topic '%s'",
            generator.events_per_second,
            self.topic,
        )
        try:
            while True:
                batch = generator.generate_batch()
                for event in batch:
                    self.produce(event)
                self.producer.flush()
                time.sleep(1.0)
        except KeyboardInterrupt:
            logger.info("Shutting down producer")
        finally:
            self.producer.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    gen = CDNEventGenerator(
        regions=settings.simulator_regions_list,
        events_per_second=settings.simulator_events_per_second,
    )
    CDNKafkaProducer().run(gen)
