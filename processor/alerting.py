import time
from datetime import datetime, timezone

from models.serving import AnomalyResult
from simulator.profiles.base_profile import REGION_BASELINES


class AlertingEngine:
    TEMPLATES = {
        "buffer_ratio_p95": "Buffer ratio spike detected — p95 at {value:.1%} ({mult:.1f}x baseline)",
        "buffer_ratio_mean": "Buffer ratio elevated — mean at {value:.1%} ({mult:.1f}x baseline)",
        "error_rate": "Error rate elevated — {value:.1%} ({mult:.1f}x baseline)",
        "startup_ms_p95": "Startup time degraded — p95 at {value:.0f}ms ({mult:.1f}x baseline)",
        "rebuffer_rate": "Rebuffer rate elevated — {value:.1%} ({mult:.1f}x baseline)",
        "bitrate_switches_mean": "Excessive bitrate switching — mean {value:.1f} switches ({mult:.1f}x baseline)",
        "dropped_frames_rate": "Dropped frames rate elevated — {value:.1%} ({mult:.1f}x baseline)",
    }

    BASELINE_VALUES = {
        "buffer_ratio_p95": lambda r: REGION_BASELINES[r].buffer_ratio_mean + 2 * REGION_BASELINES[r].buffer_ratio_std,
        "buffer_ratio_mean": lambda r: REGION_BASELINES[r].buffer_ratio_mean,
        "error_rate": lambda r: REGION_BASELINES[r].error_rate,
        "startup_ms_p95": lambda r: REGION_BASELINES[r].startup_ms_mean + 2 * REGION_BASELINES[r].startup_ms_std,
        "rebuffer_rate": lambda _: 0.15,
        "bitrate_switches_mean": lambda _: 0.3,
        "dropped_frames_rate": lambda _: 0.02,
    }

    def generate_alert(
        self,
        region: str,
        anomaly_result: AnomalyResult,
        window_metrics: dict,
    ) -> dict | None:
        """Generate an alert dict if the result is anomalous. Returns None otherwise."""
        if not anomaly_result.is_anomaly:
            return None

        # Find the top contributing feature and build a human-readable message
        top_feature = (
            anomaly_result.contributing_features[0]
            if anomaly_result.contributing_features
            else "buffer_ratio_p95"
        )

        value = window_metrics.get(top_feature, 0.0)
        baseline_fn = self.BASELINE_VALUES.get(top_feature)
        baseline_val = baseline_fn(region) if baseline_fn else 1.0
        mult = value / baseline_val if baseline_val > 0 else 0.0

        template = self.TEMPLATES.get(
            top_feature,
            "Anomaly detected in {feature} — value {value} ({mult:.1f}x baseline)",
        )
        message = template.format(value=value, mult=mult, feature=top_feature)

        return {
            "cdn_region": region,
            "severity": anomaly_result.severity,
            "anomaly_score": anomaly_result.score,
            "contributing_features": anomaly_result.contributing_features,
            "message": message,
            "model_version": None,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
