import numpy as np

from simulator.profiles.base_profile import REGION_BASELINES

FEATURE_NAMES = [
    "buffer_ratio_mean",
    "buffer_ratio_p95",
    "error_rate",
    "startup_ms_p95",
    "bitrate_switches_mean",
    "rebuffer_rate",
    "session_count_norm",
    "dropped_frames_rate",
]

# Expected session counts per region per 300s window (baseline)
BASELINE_SESSION_COUNTS: dict[str, float] = {
    "us-east-1": 500.0,
    "eu-west-1": 400.0,
    "ap-southeast-1": 300.0,
}


def extract_features(metrics: dict, region: str) -> np.ndarray:
    """Extract 8-dim feature vector from window metrics dict."""
    baseline_count = BASELINE_SESSION_COUNTS.get(region, 400.0)
    session_count_norm = metrics.get("active_sessions", 0) / baseline_count

    return np.array([
        metrics.get("buffer_ratio_mean", 0.0),
        metrics.get("buffer_ratio_p95", 0.0),
        metrics.get("error_rate", 0.0),
        metrics.get("startup_ms_p95", 0.0),
        metrics.get("bitrate_switches_mean", 0.0),
        metrics.get("rebuffer_rate", 0.0),
        session_count_norm,
        metrics.get("dropped_frames_rate", 0.0),
    ], dtype=np.float64)


def build_feature_matrix(rows: list[dict], regions: list[str] | None = None) -> np.ndarray:
    """Build feature matrix from a list of window metrics dicts.

    Each row should have a 'cdn_region' key if regions normalization is desired.
    """
    vectors = []
    for row in rows:
        region = row.get("cdn_region", "us-east-1")
        vectors.append(extract_features(row, region))
    return np.vstack(vectors) if vectors else np.empty((0, len(FEATURE_NAMES)))
