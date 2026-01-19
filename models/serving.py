import asyncio
from dataclasses import dataclass, field

import numpy as np

from models.features import FEATURE_NAMES


@dataclass
class AnomalyResult:
    is_anomaly: bool
    score: float
    severity: str
    contributing_features: list[str] = field(default_factory=list)


ANOMALY_THRESHOLD = -0.1


class AnomalyDetector:
    def __init__(self):
        self._model = None  # IsolationForest
        self._scaler = None  # StandardScaler
        self._version: str | None = None
        self._lock = asyncio.Lock()
        self._thresholds = {
            "buffer_ratio_p95": 0.15,
            "error_rate": 0.05,
            "startup_ms_p95": 2000,
        }

    @property
    def version(self) -> str | None:
        return self._version

    @property
    def has_model(self) -> bool:
        return self._model is not None

    def predict(self, region: str, feature_vector: np.ndarray) -> AnomalyResult:
        if self._model is None:
            return self._threshold_fallback(feature_vector)

        X = self._scaler.transform(feature_vector.reshape(1, -1))
        score = float(self._model.score_samples(X)[0])
        is_anomaly = score < ANOMALY_THRESHOLD
        severity = self._score_to_severity(score)
        contributing = self._top_contributing_features(X)

        return AnomalyResult(
            is_anomaly=is_anomaly,
            score=score,
            severity=severity,
            contributing_features=contributing,
        )

    def _threshold_fallback(self, feature_vector: np.ndarray) -> AnomalyResult:
        """Fallback when no model is loaded — use simple thresholds."""
        # Feature order: buffer_ratio_mean, buffer_ratio_p95, error_rate,
        #   startup_ms_p95, bitrate_switches_mean, rebuffer_rate,
        #   session_count_norm, dropped_frames_rate
        breaches = []
        if feature_vector[1] > self._thresholds["buffer_ratio_p95"]:
            breaches.append("buffer_ratio_p95")
        if feature_vector[2] > self._thresholds["error_rate"]:
            breaches.append("error_rate")
        if feature_vector[3] > self._thresholds["startup_ms_p95"]:
            breaches.append("startup_ms_p95")

        if not breaches:
            return AnomalyResult(
                is_anomaly=False, score=0.0, severity="low", contributing_features=[]
            )

        # Severity based on number of thresholds breached
        if len(breaches) >= 3:
            severity = "critical"
        elif len(breaches) >= 2:
            severity = "high"
        else:
            severity = "medium"

        return AnomalyResult(
            is_anomaly=True,
            score=-0.5,
            severity=severity,
            contributing_features=breaches,
        )

    @staticmethod
    def _score_to_severity(score: float) -> str:
        if score > -0.05:
            return "low"
        if score > -0.15:
            return "medium"
        if score > -0.30:
            return "high"
        return "critical"

    @staticmethod
    def _top_contributing_features(X_scaled: np.ndarray, top_n: int = 3) -> list[str]:
        """Identify features with highest absolute scaled values."""
        abs_values = np.abs(X_scaled.flatten())
        top_indices = np.argsort(abs_values)[-top_n:][::-1]
        return [FEATURE_NAMES[i] for i in top_indices if i < len(FEATURE_NAMES)]

    async def hot_swap(self, new_model, new_scaler, version: str) -> None:
        async with self._lock:
            self._model = new_model
            self._scaler = new_scaler
            self._version = version
