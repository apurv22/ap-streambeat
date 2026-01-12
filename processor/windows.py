import asyncio
import bisect
import time
from collections import defaultdict, deque

import numpy as np

from models.features import BASELINE_SESSION_COUNTS, FEATURE_NAMES


class RollingWindowProcessor:
    WINDOWS = [60, 300, 3600]  # seconds

    def __init__(self):
        self._windows: dict[str, dict[int, deque]] = defaultdict(
            lambda: {w: deque() for w in self.WINDOWS}
        )
        self._lock = asyncio.Lock()

    async def update(self, event: dict) -> dict:
        async with self._lock:
            region = event["cdn_region"]
            ts = event.get("timestamp", int(time.time() * 1000))

            for w in self.WINDOWS:
                dq = self._windows[region][w]
                dq.append((ts, event))
                # Evict entries older than window
                cutoff = ts - w * 1000
                while dq and dq[0][0] < cutoff:
                    dq.popleft()

            return self._compute_metrics(region)

    def _percentile(self, sorted_values: list[float], p: float) -> float:
        if not sorted_values:
            return 0.0
        idx = p * (len(sorted_values) - 1)
        lo = int(idx)
        hi = min(lo + 1, len(sorted_values) - 1)
        frac = idx - lo
        return sorted_values[lo] * (1 - frac) + sorted_values[hi] * frac

    def _compute_window_metrics(self, events: list[dict]) -> dict:
        if not events:
            return {
                "buffer_ratio_mean": 0.0,
                "buffer_ratio_p50": 0.0,
                "buffer_ratio_p95": 0.0,
                "buffer_ratio_p99": 0.0,
                "error_rate": 0.0,
                "startup_ms_p50": 0.0,
                "startup_ms_p95": 0.0,
                "rebuffer_rate": 0.0,
                "bitrate_switches_mean": 0.0,
                "dropped_frames_rate": 0.0,
                "active_sessions": 0,
            }

        n = len(events)
        buffer_ratios = sorted(e["buffer_ratio"] for e in events)
        startup_values = sorted(e["startup_time_ms"] for e in events if e.get("startup_time_ms", 0) > 0)

        error_count = sum(e.get("error_count", 0) for e in events)
        rebuffer_count = sum(1 for e in events if e.get("rebuffer_count", 0) > 0)
        bitrate_switches_total = sum(e.get("bitrate_switches", 0) for e in events)
        dropped_total = sum(e.get("dropped_frames", 0) for e in events)

        return {
            "buffer_ratio_mean": sum(buffer_ratios) / n,
            "buffer_ratio_p50": self._percentile(buffer_ratios, 0.50),
            "buffer_ratio_p95": self._percentile(buffer_ratios, 0.95),
            "buffer_ratio_p99": self._percentile(buffer_ratios, 0.99),
            "error_rate": error_count / n,
            "startup_ms_p50": self._percentile(startup_values, 0.50) if startup_values else 0.0,
            "startup_ms_p95": self._percentile(startup_values, 0.95) if startup_values else 0.0,
            "rebuffer_rate": rebuffer_count / n,
            "bitrate_switches_mean": bitrate_switches_total / n,
            "dropped_frames_rate": dropped_total / n,
            "active_sessions": n,
        }

    def _compute_metrics(self, region: str) -> dict:
        result = {}
        for w in self.WINDOWS:
            events = [e for _, e in self._windows[region][w]]
            result[w] = self._compute_window_metrics(events)
            result[w]["cdn_region"] = region
            result[w]["window_seconds"] = w
        return result

    def get_feature_vector(self, region: str, window: int = 300) -> np.ndarray:
        """Return 8-dim feature vector for anomaly detection."""
        events = [e for _, e in self._windows[region].get(window, deque())]
        metrics = self._compute_window_metrics(events)
        metrics["cdn_region"] = region

        baseline_count = BASELINE_SESSION_COUNTS.get(region, 400.0)
        session_count_norm = metrics["active_sessions"] / baseline_count

        return np.array([
            metrics["buffer_ratio_mean"],
            metrics["buffer_ratio_p95"],
            metrics["error_rate"],
            metrics["startup_ms_p95"],
            metrics["bitrate_switches_mean"],
            metrics["rebuffer_rate"],
            session_count_norm,
            metrics["dropped_frames_rate"],
        ], dtype=np.float64)

    def get_current_metrics(self, region: str) -> dict | None:
        """Get latest 300s window metrics for a region."""
        if region not in self._windows:
            return None
        events = [e for _, e in self._windows[region][300]]
        if not events:
            return None
        metrics = self._compute_window_metrics(events)
        metrics["cdn_region"] = region
        metrics["window_seconds"] = 300
        return metrics
