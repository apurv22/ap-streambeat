import numpy as np
import pytest
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from models.serving import AnomalyDetector, AnomalyResult


class TestAnomalyDetector:
    def test_threshold_fallback_anomalous(self):
        detector = AnomalyDetector()
        # High buffer_ratio_p95, high error_rate
        fv = np.array([0.30, 0.40, 0.10, 300, 0.5, 0.2, 1.0, 0.03])
        result = detector.predict("us-east-1", fv)
        assert result.is_anomaly is True
        assert "buffer_ratio_p95" in result.contributing_features
        assert "error_rate" in result.contributing_features

    def test_threshold_fallback_normal(self):
        detector = AnomalyDetector()
        # Normal values
        fv = np.array([0.02, 0.04, 0.003, 200, 0.3, 0.15, 1.0, 0.02])
        result = detector.predict("us-east-1", fv)
        assert result.is_anomaly is False

    def test_threshold_fallback_single_breach(self):
        detector = AnomalyDetector()
        # Only startup_ms_p95 breached
        fv = np.array([0.02, 0.04, 0.003, 3000, 0.3, 0.15, 1.0, 0.02])
        result = detector.predict("us-east-1", fv)
        assert result.is_anomaly is True
        assert result.severity == "medium"
        assert "startup_ms_p95" in result.contributing_features

    def test_score_to_severity(self):
        assert AnomalyDetector._score_to_severity(0.0) == "low"
        assert AnomalyDetector._score_to_severity(-0.05) == "medium"
        assert AnomalyDetector._score_to_severity(-0.10) == "medium"
        assert AnomalyDetector._score_to_severity(-0.15) == "high"
        assert AnomalyDetector._score_to_severity(-0.30) == "critical"
        assert AnomalyDetector._score_to_severity(-0.50) == "critical"

    def test_with_fitted_model(self):
        detector = AnomalyDetector()

        # Train on synthetic normal data
        rng = np.random.default_rng(42)
        X_normal = rng.normal(
            loc=[0.02, 0.04, 0.003, 200, 0.3, 0.15, 1.0, 0.02],
            scale=[0.005, 0.01, 0.001, 40, 0.1, 0.05, 0.2, 0.01],
            size=(500, 8),
        )

        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(X_normal)
        model = IsolationForest(n_estimators=100, contamination=0.05, random_state=42)
        model.fit(X_scaled)

        import asyncio
        asyncio.run(detector.hot_swap(model, scaler, "v1.0.0"))

        # Test extreme outlier should be flagged as anomalous
        outlier_fv = np.array([0.50, 0.80, 0.20, 5000, 5.0, 0.90, 5.0, 0.50])
        result = detector.predict("us-east-1", outlier_fv)
        assert result.is_anomaly is True
        assert result.severity in ("high", "critical")

        # Outlier score should be more negative than a near-mean sample
        normal_fv = np.array([0.02, 0.04, 0.003, 200, 0.3, 0.15, 1.0, 0.02])
        normal_result = detector.predict("us-east-1", normal_fv)
        assert result.score < normal_result.score

    def test_has_model_property(self):
        detector = AnomalyDetector()
        assert detector.has_model is False
        assert detector.version is None

    def test_top_contributing_features(self):
        X = np.array([[0.1, 5.0, 0.2, 3.0, 0.1, 0.1, 0.1, 0.1]])
        features = AnomalyDetector._top_contributing_features(X, top_n=3)
        assert len(features) == 3
        assert features[0] == "buffer_ratio_p95"  # Highest absolute value
