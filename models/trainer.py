import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sqlalchemy import select

from config.settings import settings
from db.models import WindowMetrics
from db.session import SessionLocal
from models.features import FEATURE_NAMES, build_feature_matrix

logger = logging.getLogger(__name__)


@dataclass
class TrainingResult:
    model: IsolationForest
    scaler: StandardScaler
    version: str
    precision_score: float
    recall: float
    fpr: float
    feature_names: list[str]
    n_samples: int
    training_start: date
    training_end: date


class QoEModelTrainer:
    def __init__(self):
        pass

    def _load_features(self, start: date, end: date) -> pd.DataFrame:
        """Load window metrics from Postgres and convert to feature dataframe."""
        session = SessionLocal()
        try:
            stmt = (
                select(WindowMetrics)
                .where(WindowMetrics.window_seconds == 300)
                .where(WindowMetrics.computed_at >= datetime.combine(start, datetime.min.time()))
                .where(WindowMetrics.computed_at <= datetime.combine(end, datetime.max.time()))
                .order_by(WindowMetrics.computed_at)
            )
            results = session.execute(stmt).scalars().all()

            rows = []
            for r in results:
                rows.append({
                    "cdn_region": r.cdn_region,
                    "buffer_ratio_mean": r.buffer_ratio_mean,
                    "buffer_ratio_p95": r.buffer_ratio_p95,
                    "error_rate": r.error_rate,
                    "startup_ms_p95": r.startup_ms_p95,
                    "bitrate_switches_mean": r.bitrate_switches_mean,
                    "rebuffer_rate": r.rebuffer_rate,
                    "active_sessions": r.active_sessions,
                    "dropped_frames_rate": r.dropped_frames_rate,
                })
            return pd.DataFrame(rows)
        finally:
            session.close()

    def _generate_synthetic_anomalies(self, n: int = 100, rng: np.random.Generator | None = None) -> np.ndarray:
        """Generate synthetic anomalous feature vectors based on degraded profile ranges."""
        gen = rng or np.random.default_rng(42)
        anomalies = []
        for _ in range(n):
            # Randomly pick a degradation type
            deg_type = gen.integers(0, 4)
            vec = np.zeros(len(FEATURE_NAMES))

            if deg_type == 0:  # BufferingSpike
                vec[0] = gen.uniform(0.15, 0.45)  # buffer_ratio_mean
                vec[1] = gen.uniform(0.20, 0.50)  # buffer_ratio_p95
                vec[5] = gen.uniform(0.3, 0.8)    # rebuffer_rate
            elif deg_type == 1:  # ErrorStorm
                vec[2] = gen.uniform(0.05, 0.20)  # error_rate
            elif deg_type == 2:  # BitrateCollapse
                vec[4] = gen.uniform(3.0, 6.0)    # bitrate_switches_mean
            else:  # StartupDegradation
                vec[3] = gen.uniform(2000, 5000)   # startup_ms_p95

            # Fill normal values for non-degraded features
            vec[6] = gen.uniform(0.5, 1.5)  # session_count_norm
            vec[7] = gen.uniform(0.0, 0.05)  # dropped_frames_rate
            anomalies.append(vec)

        return np.vstack(anomalies)

    def train(
        self,
        start_date: date,
        end_date: date,
        contamination: float = 0.05,
        n_estimators: int = 200,
    ) -> TrainingResult:
        """Train IsolationForest on window metrics data."""
        df = self._load_features(start_date, end_date)

        if len(df) < 10:
            logger.warning("Insufficient training data: %d samples", len(df))
            # Use synthetic normal data if DB is empty
            rng = np.random.default_rng(42)
            X = rng.normal(loc=[0.02, 0.04, 0.003, 200, 0.3, 0.15, 1.0, 0.02], scale=[0.005, 0.01, 0.001, 40, 0.1, 0.05, 0.2, 0.01], size=(500, len(FEATURE_NAMES)))
        else:
            X = build_feature_matrix(df.to_dict("records"))

        # Fit scaler and model
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X)

        model = IsolationForest(
            n_estimators=n_estimators,
            contamination=contamination,
            random_state=42,
        )
        model.fit(X_scaled)

        # Evaluate on synthetic anomalies
        anomalies = self._generate_synthetic_anomalies(100)
        normal_sample = X[:min(100, len(X))]

        anomaly_scores = model.score_samples(scaler.transform(anomalies))
        normal_scores = model.score_samples(scaler.transform(normal_sample))

        anomaly_detected = np.sum(anomaly_scores < settings.anomaly_threshold)
        normal_flagged = np.sum(normal_scores < settings.anomaly_threshold)

        recall = anomaly_detected / len(anomalies) if len(anomalies) > 0 else 0.0
        fpr = normal_flagged / len(normal_sample) if len(normal_sample) > 0 else 0.0
        precision = (
            anomaly_detected / (anomaly_detected + normal_flagged)
            if (anomaly_detected + normal_flagged) > 0
            else 0.0
        )

        version = f"v{end_date.isoformat().replace('-', '')}.1"

        logger.info(
            "Training complete: n=%d, recall=%.3f, fpr=%.3f, precision=%.3f",
            len(X), recall, fpr, precision,
        )

        return TrainingResult(
            model=model,
            scaler=scaler,
            version=version,
            precision_score=precision,
            recall=recall,
            fpr=fpr,
            feature_names=FEATURE_NAMES,
            n_samples=len(X),
            training_start=start_date,
            training_end=end_date,
        )
