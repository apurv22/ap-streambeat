import asyncio
import random

import pytest

from simulator.event_generator import CDNEventGenerator
from simulator.profiles.degraded_profile import (
    BitrateCollapse,
    BufferingSpike,
    ErrorStorm,
    StartupDegradation,
)


@pytest.fixture
def event_generator():
    return CDNEventGenerator(seed=42)


@pytest.fixture
def sample_events(event_generator):
    """Generate 1000 baseline events."""
    return [
        event_generator.generate_event("us-east-1", current_time=1000000.0 + i)
        for i in range(1000)
    ]


@pytest.fixture
def degraded_buffering_events():
    """Generate events with BufferingSpike active."""
    now = 1000000.0
    profile = BufferingSpike(start_time=now - 10, duration_seconds=600)
    gen = CDNEventGenerator(degraded_profiles=[profile], seed=123)
    return [gen.generate_event("us-east-1", current_time=now + i) for i in range(500)]


@pytest.fixture
def degraded_error_events():
    """Generate events with ErrorStorm active."""
    now = 1000000.0
    profile = ErrorStorm(start_time=now - 10, duration_seconds=600)
    gen = CDNEventGenerator(degraded_profiles=[profile], seed=124)
    return [gen.generate_event("us-east-1", current_time=now + i) for i in range(500)]


@pytest.fixture
def degraded_bitrate_events():
    """Generate events with BitrateCollapse active."""
    now = 1000000.0
    profile = BitrateCollapse(start_time=now - 10, duration_seconds=600)
    gen = CDNEventGenerator(degraded_profiles=[profile], seed=125)
    return [gen.generate_event("us-east-1", current_time=now + i) for i in range(500)]


@pytest.fixture
def degraded_startup_events():
    """Generate events with StartupDegradation active."""
    now = 1000000.0
    profile = StartupDegradation(start_time=now - 10, duration_seconds=600)
    gen = CDNEventGenerator(degraded_profiles=[profile], seed=126)
    return [gen.generate_event("us-east-1", current_time=now + i) for i in range(500)]
