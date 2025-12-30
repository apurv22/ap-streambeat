import random
import time
from dataclasses import dataclass, field


@dataclass
class BufferingSpike:
    """buffer_ratio: 0.02 -> 0.15-0.45, rebuffer_count: 0-1 -> 3-8, duration 5-15 min."""

    start_time: float = field(default_factory=time.time)
    duration_seconds: float = field(default_factory=lambda: random.uniform(300, 900))

    def is_active(self, current_time: float | None = None) -> bool:
        t = current_time or time.time()
        return self.start_time <= t < self.start_time + self.duration_seconds

    def modify_event(self, event: dict, rng: random.Random | None = None) -> dict:
        r = rng or random.Random()
        event["buffer_ratio"] = round(r.uniform(0.15, 0.45), 6)
        event["rebuffer_count"] = r.randint(3, 8)
        return event


@dataclass
class ErrorStorm:
    """error_rate: 0.3% -> 5-20%, error_code: cdn_timeout or origin_error."""

    start_time: float = field(default_factory=time.time)
    duration_seconds: float = field(default_factory=lambda: random.uniform(300, 900))

    def is_active(self, current_time: float | None = None) -> bool:
        t = current_time or time.time()
        return self.start_time <= t < self.start_time + self.duration_seconds

    def modify_event(self, event: dict, rng: random.Random | None = None) -> dict:
        r = rng or random.Random()
        error_rate = r.uniform(0.05, 0.20)
        if r.random() < error_rate:
            event["error_code"] = r.choice(["cdn_timeout", "origin_error"])
            event["error_count"] = r.randint(1, 3)
        return event


@dataclass
class BitrateCollapse:
    """80% of sessions drop to 360p/480p, elevated bitrate_switches."""

    start_time: float = field(default_factory=time.time)
    duration_seconds: float = field(default_factory=lambda: random.uniform(300, 900))

    def is_active(self, current_time: float | None = None) -> bool:
        t = current_time or time.time()
        return self.start_time <= t < self.start_time + self.duration_seconds

    def modify_event(self, event: dict, rng: random.Random | None = None) -> dict:
        r = rng or random.Random()
        if r.random() < 0.80:
            bitrate = r.choice([360, 480])
            event["bitrate_kbps"] = bitrate
            event["resolution"] = f"{bitrate}p"
        event["bitrate_switches"] = r.randint(3, 6)
        return event


@dataclass
class StartupDegradation:
    """startup_time_ms: 200ms -> 2000-5000ms for session starts only."""

    start_time: float = field(default_factory=time.time)
    duration_seconds: float = field(default_factory=lambda: random.uniform(300, 900))

    def is_active(self, current_time: float | None = None) -> bool:
        t = current_time or time.time()
        return self.start_time <= t < self.start_time + self.duration_seconds

    def modify_event(self, event: dict, rng: random.Random | None = None) -> dict:
        r = rng or random.Random()
        if event.get("is_session_start"):
            event["startup_time_ms"] = r.randint(2000, 5000)
        return event


DEGRADATION_PROFILES = [BufferingSpike, ErrorStorm, BitrateCollapse, StartupDegradation]
