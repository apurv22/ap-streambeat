# Model Card: QoE Anomaly Detector

## Model Details

- **Model type:** Isolation Forest (unsupervised anomaly detection)
- **Implementation:** scikit-learn `IsolationForest`
- **Version scheme:** `v{YYYYMMDD}.{sequence}` (e.g., `v20260325.1`)
- **Training frequency:** Daily at 03:00 UTC via Celery beat
- **Serving:** In-process with atomic hot-swap via `asyncio.Lock`

## Intended Use

Detect quality-of-experience (QoE) degradation in CDN video streaming by identifying anomalous patterns in aggregated telemetry metrics. Designed for real-time monitoring dashboards where operators need to be alerted to service degradation.

**Primary users:** SRE/operations teams monitoring CDN health.

**Out of scope:** Root cause diagnosis, user-level troubleshooting, content recommendation.

## Training Data

- **Source:** `window_metrics` table in PostgreSQL (300-second window aggregates)
- **Training window:** Rolling 30-day period
- **Regions:** us-east-1, eu-west-1, ap-southeast-1 (combined model, not per-region)
- **Sample size:** Varies with traffic; typically 15,000–25,000 samples per 30-day period

### Features (8 dimensions)

| Feature | Description | Typical Range |
|---------|-------------|---------------|
| `buffer_ratio_mean` | Mean buffering ratio in window | 0.01–0.04 |
| `buffer_ratio_p95` | 95th percentile buffering ratio | 0.02–0.08 |
| `error_rate` | Error count / total events | 0.001–0.01 |
| `startup_ms_p95` | 95th percentile startup time (ms) | 150–400 |
| `bitrate_switches_mean` | Mean ABR switches per event | 0.1–0.5 |
| `rebuffer_rate` | Fraction of events with rebuffering | 0.05–0.20 |
| `session_count_norm` | Active sessions / regional baseline | 0.5–2.0 |
| `dropped_frames_rate` | Mean dropped frames per event | 0.01–0.05 |

### Preprocessing

- `StandardScaler` (zero mean, unit variance) fitted on training data
- Scaler is stored alongside the model and used at inference time

## Model Parameters

| Parameter | Value |
|-----------|-------|
| `n_estimators` | 200 |
| `contamination` | 0.05 |
| `random_state` | 42 |
| Anomaly threshold | -0.1 (on `score_samples` output) |

## Evaluation

### Methodology

Since the model is unsupervised, evaluation uses synthetic anomalous samples generated from known degradation profile parameters:

- **BufferingSpike:** buffer_ratio 0.15–0.45, rebuffer_rate 0.3–0.8
- **ErrorStorm:** error_rate 0.05–0.20
- **BitrateCollapse:** bitrate_switches 3.0–6.0
- **StartupDegradation:** startup_ms_p95 2000–5000

### Promotion Criteria

A model is only promoted to production when:
- **Recall > 0.80** — at least 80% of synthetic anomalies detected
- **False Positive Rate < 0.10** — at most 10% of normal samples flagged

### Severity Mapping

| Score Range | Severity |
|-------------|----------|
| > -0.05 | low |
| -0.05 to -0.15 | medium |
| -0.15 to -0.30 | high |
| < -0.30 | critical |

## Fallback Behavior

When no trained model is available (cold start), the system uses static thresholds:
- `buffer_ratio_p95 > 0.15` → anomaly
- `error_rate > 0.05` → anomaly
- `startup_ms_p95 > 2000` → anomaly

## Known Limitations

1. **Region-agnostic model** — A single model is trained across all regions. Region-specific degradation patterns may be diluted. Consider per-region models for higher sensitivity.

2. **Diurnal sensitivity** — Traffic naturally varies 10x between peak and trough. The `session_count_norm` feature helps, but rapid traffic changes during peak transitions can trigger false positives.

3. **Cold start** — Before 30 days of data accumulate, the model trains on synthetic baseline data, which may not capture environment-specific patterns. The threshold fallback is active until the first successful model training.

4. **Slow-onset degradation** — Isolation Forest detects point anomalies. Gradual degradation over hours may not trigger detection until metrics exceed the learned distribution boundary.

5. **Contamination assumption** — The 5% contamination parameter assumes roughly 5% of training data contains anomalies. If the true anomaly rate differs significantly, detection performance degrades.

6. **Feature correlation** — Features are not independent (e.g., buffering spikes often co-occur with rebuffering). The model implicitly captures correlations, but the contributing feature attribution may overcount correlated features.

## Ethical Considerations

- No personally identifiable information (PII) is used as model features
- Session and user IDs are used only for event correlation, never as features
- Model decisions affect alert visibility, not user-facing service behavior
- False positives create alert noise; false negatives delay incident response
