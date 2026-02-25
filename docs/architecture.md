# StreamBeat Architecture

## System Overview

StreamBeat is a real-time CDN streaming quality monitor with ML-based anomaly detection. It ingests telemetry from CDN edge nodes, computes rolling-window quality metrics, detects degradation via Isolation Forest, and alerts operators through REST API and WebSocket.

## Data Flow

```
CDN Edge Nodes
      │
      ▼
┌─────────────┐     ┌──────────┐     ┌─────────────────┐
│  Simulator   │────▶│  Kafka   │────▶│   Processor     │
│  (Producer)  │     │  Topic   │     │  - Windows      │
└─────────────┘     └──────────┘     │  - Anomaly Det. │
                                      │  - Alerting     │
                                      │  - Sink         │
                                      └────────┬────────┘
                                               │
                          ┌────────────────────┼────────────────┐
                          │                    │                │
                          ▼                    ▼                ▼
                    ┌──────────┐        ┌──────────┐    ┌──────────┐
                    │ Postgres │        │  Redis   │    │    S3    │
                    │ raw_events│       │ pub/sub  │    │ models   │
                    │ metrics  │        │          │    │          │
                    │ alerts   │        └────┬─────┘    └──────────┘
                    └────┬─────┘             │
                         │                   │
                         ▼                   ▼
                    ┌──────────┐        ┌──────────┐
                    │ FastAPI  │◀───────│ WebSocket│
                    │  REST    │        │   Hub    │
                    └──────────┘        └──────────┘
                                              │
                                              ▼
                                        Browser/Client
```

## Components

### Simulator (`simulator/`)

Generates realistic CDN telemetry events with:
- **Region baselines** — per-region quality distributions (us-east-1, eu-west-1, ap-southeast-1)
- **Diurnal patterns** — sinusoidal traffic shaping (peak 2.5x at 9pm, trough 0.2x at 4am)
- **Degradation profiles** — BufferingSpike, ErrorStorm, BitrateCollapse, StartupDegradation
- **Kafka producer** — publishes JSON events partitioned by region

### Processor (`processor/`)

Kafka consumer that orchestrates:
1. **Rolling windows** — deque-based 60s/300s/3600s windows with eviction, computing mean/p50/p95/p99 metrics
2. **Anomaly detection** — delegates to ML model (Isolation Forest) or threshold fallback
3. **Alerting** — template-based human-readable alerts with severity scoring
4. **Sink** — batch Postgres inserts for raw events, window metrics, and alerts
5. **Redis pub/sub** — publishes alerts for WebSocket broadcast, subscribes to model reload signals

### ML Models (`models/`)

- **Feature engineering** — 8-dimensional vector: buffer_ratio_mean, buffer_ratio_p95, error_rate, startup_ms_p95, bitrate_switches_mean, rebuffer_rate, session_count_norm, dropped_frames_rate
- **Training** — IsolationForest (200 estimators, 0.05 contamination) trained on 300s window metrics
- **Serving** — atomic hot-swap via asyncio.Lock, threshold fallback when no model loaded
- **Registry** — S3-backed versioned model artifacts serialized with joblib

### API (`api/`)

- **REST endpoints** — metrics queries, alert management (acknowledge/resolve/export), model version control
- **WebSocket** — live metrics streaming per-region, immediate alert push
- **Lifespan** — Redis subscriber for alert broadcast relay

### Workers (`workers/`)

Celery beat tasks:
- **Retrain** (daily 3am) — train model on 30-day window, evaluate (recall > 0.80, FPR < 0.10), promote if qualified
- **Cleanup** (daily 2am) — delete raw events > 7 days, window metrics > 30 days

### Database (`db/`)

PostgreSQL 15 with tables:
- `raw_events` — CDN telemetry, indexed by (region, timestamp)
- `window_metrics` — rolling window computations, indexed by (region, computed_at)
- `alerts` — anomaly alerts with severity and contributing features (JSON)
- `model_versions` — training metadata and promotion status

## Configuration

All settings via environment variables (see `.env.example`), managed by pydantic-settings in `config/settings.py`.

## Running

```bash
docker compose up -d                          # Infrastructure
uv run alembic upgrade head                   # Migrations
uv run python -m simulator.kafka_producer     # Generate events
uv run python -m processor.consumer           # Process events
uv run uvicorn api.main:app --reload          # API server
uv run celery -A workers.celery_app worker -B # Workers + beat
```
