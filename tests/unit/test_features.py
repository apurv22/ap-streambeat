import numpy as np

from models.features import FEATURE_NAMES, build_feature_matrix, extract_features


class TestFeatures:
    def test_extract_features_shape(self):
        metrics = {
            "buffer_ratio_mean": 0.02,
            "buffer_ratio_p95": 0.04,
            "error_rate": 0.003,
            "startup_ms_p95": 200,
            "bitrate_switches_mean": 0.3,
            "rebuffer_rate": 0.15,
            "active_sessions": 500,
            "dropped_frames_rate": 0.02,
        }
        fv = extract_features(metrics, "us-east-1")
        assert isinstance(fv, np.ndarray)
        assert fv.shape == (8,)

    def test_session_count_normalization(self):
        metrics = {
            "buffer_ratio_mean": 0.0,
            "buffer_ratio_p95": 0.0,
            "error_rate": 0.0,
            "startup_ms_p95": 0.0,
            "bitrate_switches_mean": 0.0,
            "rebuffer_rate": 0.0,
            "active_sessions": 500,
            "dropped_frames_rate": 0.0,
        }
        fv = extract_features(metrics, "us-east-1")
        # us-east-1 baseline is 500, so normalized should be 1.0
        assert fv[6] == pytest.approx(1.0)

    def test_session_count_normalization_different_region(self):
        metrics = {
            "buffer_ratio_mean": 0.0,
            "buffer_ratio_p95": 0.0,
            "error_rate": 0.0,
            "startup_ms_p95": 0.0,
            "bitrate_switches_mean": 0.0,
            "rebuffer_rate": 0.0,
            "active_sessions": 300,
            "dropped_frames_rate": 0.0,
        }
        fv = extract_features(metrics, "ap-southeast-1")
        # ap-southeast-1 baseline is 300, so normalized should be 1.0
        assert fv[6] == pytest.approx(1.0)

    def test_build_feature_matrix(self):
        rows = [
            {
                "cdn_region": "us-east-1",
                "buffer_ratio_mean": 0.02,
                "buffer_ratio_p95": 0.04,
                "error_rate": 0.003,
                "startup_ms_p95": 200,
                "bitrate_switches_mean": 0.3,
                "rebuffer_rate": 0.15,
                "active_sessions": 500,
                "dropped_frames_rate": 0.02,
            }
            for _ in range(10)
        ]
        X = build_feature_matrix(rows)
        assert X.shape == (10, 8)

    def test_build_feature_matrix_empty(self):
        X = build_feature_matrix([])
        assert X.shape == (0, 8)

    def test_feature_names_count(self):
        assert len(FEATURE_NAMES) == 8


import pytest
