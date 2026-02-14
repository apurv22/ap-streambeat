import asyncio
from dataclasses import asdict

import numpy as np
import pytest

from processor.windows import RollingWindowProcessor


@pytest.fixture
def window_processor():
    return RollingWindowProcessor()


class TestRollingWindowProcessor:
    @pytest.mark.asyncio
    async def test_update_returns_metrics(self, window_processor, sample_events):
        for event in sample_events[:100]:
            metrics = await window_processor.update(asdict(event))
        assert 60 in metrics
        assert 300 in metrics
        assert 3600 in metrics

    @pytest.mark.asyncio
    async def test_metrics_structure(self, window_processor, sample_events):
        for event in sample_events[:100]:
            metrics = await window_processor.update(asdict(event))

        m = metrics[300]
        assert "buffer_ratio_mean" in m
        assert "buffer_ratio_p50" in m
        assert "buffer_ratio_p95" in m
        assert "buffer_ratio_p99" in m
        assert "error_rate" in m
        assert "rebuffer_rate" in m
        assert "bitrate_switches_mean" in m
        assert "active_sessions" in m
        assert "dropped_frames_rate" in m

    @pytest.mark.asyncio
    async def test_p95_gte_p50(self, window_processor, sample_events):
        for event in sample_events[:200]:
            metrics = await window_processor.update(asdict(event))

        m = metrics[300]
        assert m["buffer_ratio_p95"] >= m["buffer_ratio_p50"]

    @pytest.mark.asyncio
    async def test_error_rate_in_range(self, window_processor, sample_events):
        for event in sample_events[:100]:
            metrics = await window_processor.update(asdict(event))

        m = metrics[300]
        assert 0.0 <= m["error_rate"] <= 1.0

    @pytest.mark.asyncio
    async def test_feature_vector_shape(self, window_processor, sample_events):
        for event in sample_events[:100]:
            await window_processor.update(asdict(event))

        fv = window_processor.get_feature_vector("us-east-1", window=300)
        assert isinstance(fv, np.ndarray)
        assert fv.shape == (8,)

    @pytest.mark.asyncio
    async def test_window_eviction(self, window_processor):
        """Events older than window size should be evicted."""
        base_ts = 1000000000  # ms
        event_base = {
            "cdn_region": "us-east-1",
            "buffer_ratio": 0.02,
            "startup_time_ms": 0,
            "rebuffer_count": 0,
            "bitrate_switches": 0,
            "dropped_frames": 0,
            "error_code": None,
            "error_count": 0,
        }

        # Add event at t=0
        event1 = {**event_base, "timestamp": base_ts}
        await window_processor.update(event1)

        # Add event at t=120s (should evict event1 from 60s window)
        event2 = {**event_base, "timestamp": base_ts + 120_000}
        metrics = await window_processor.update(event2)

        assert metrics[60]["active_sessions"] == 1  # Only event2
        assert metrics[300]["active_sessions"] == 2  # Both events

    @pytest.mark.asyncio
    async def test_get_current_metrics(self, window_processor, sample_events):
        for event in sample_events[:50]:
            await window_processor.update(asdict(event))

        m = window_processor.get_current_metrics("us-east-1")
        assert m is not None
        assert m["cdn_region"] == "us-east-1"

    @pytest.mark.asyncio
    async def test_get_current_metrics_empty(self, window_processor):
        m = window_processor.get_current_metrics("nonexistent-region")
        assert m is None
