# ap-streambeat

Real-time video CDN streaming quality monitor with ML-based anomaly detection and WebSocket alerting.

## Overview

StreamBeat ingests CDN telemetry events via Kafka, computes rolling-window quality metrics, detects QoE degradation using Isolation Forest anomaly detection, and alerts operators through a REST API and live WebSocket feed.

## Architecture

```
Simulator → Kafka → Processor → PostgreSQL
                        ↓
                  Anomaly Detector → Alerts → Redis → WebSocket → Clients
```

**Components:**
- **CDN Event Simulator** — generates realistic streaming telemetry with degradation profiles
- **Stream Processor** — Kafka consumer computing 60s/300s/3600s rolling-window metrics
- **Anomaly Detection** — Isolation Forest model with atomic hot-swap and threshold fallback
- **FastAPI** — REST metrics/alerts + WebSocket live streaming
- **Celery Workers** — daily model retraining and data cleanup

## Quick Start

```bash
# Start infrastructure
docker compose up -d

# Install dependencies
uv sync

# Run database migrations
uv run alembic upgrade head

# Start the API server
uv run uvicorn api.main:app --reload

# In another terminal, start the event simulator
uv run python -m simulator.kafka_producer

# In another terminal, start the stream processor
uv run python -m processor.consumer
```

## Tech Stack

- Python 3.11+, kafka-python, scikit-learn, FastAPI, Celery, Redis
- PostgreSQL 15, boto3/S3, SQLAlchemy 2.0, Alembic
- WebSocket live streaming via FastAPI

## Testing

```bash
uv run pytest
```

## Documentation

- [Architecture](docs/architecture.md)
- [Model Card](docs/model-card.md)
