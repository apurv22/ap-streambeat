import json
import random
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from simulator.profiles.base_profile import REGION_BASELINES, sample_baseline_event
from simulator.profiles.diurnal import get_multiplier


@dataclass
class CDNTelemetryEvent:
    event_id: str
    session_id: str
    user_id: str
    cdn_region: str
    cdn_node: str
    timestamp: int  # Unix millis

    # Playback quality
    bitrate_kbps: int
    buffer_ratio: float
    startup_time_ms: int
    rebuffer_count: int
    bitrate_switches: int
    dropped_frames: int

    # Errors
    error_code: str | None
    error_count: int

    # Context
    content_type: str
    resolution: str
    player_type: str
    is_session_start: bool
    is_session_end: bool


class CDNEventGenerator:
    REGIONS = list(REGION_BASELINES.keys())

    def __init__(
        self,
        regions: list[str] | None = None,
        events_per_second: int = 100,
        degraded_profiles: list | None = None,
        seed: int | None = None,
    ):
        self.regions = regions or self.REGIONS
        self.events_per_second = events_per_second
        self.degraded_profiles = degraded_profiles or []
        self.rng = random.Random(seed)
        self._active_sessions: dict[str, list[str]] = {r: [] for r in self.regions}
        self._node_counter: dict[str, int] = {r: 0 for r in self.regions}

    def _get_cdn_node(self, region: str) -> str:
        prefix = region.replace("-", "")[:6]
        node_id = self.rng.randint(1, 50)
        return f"edge-{prefix}-{node_id:03d}"

    def _get_session(self, region: str) -> tuple[str, str, bool, bool]:
        """Return (session_id, user_id, is_start, is_end)."""
        sessions = self._active_sessions[region]

        # 10% chance of new session
        if not sessions or self.rng.random() < 0.10:
            sid = str(uuid.UUID(int=self.rng.getrandbits(128), version=4))
            uid = str(uuid.UUID(int=self.rng.getrandbits(128), version=4))
            sessions.append(sid)
            if len(sessions) > 200:
                sessions.pop(0)
            return sid, uid, True, False

        # 5% chance of ending a session
        if self.rng.random() < 0.05 and sessions:
            sid = sessions.pop(self.rng.randint(0, len(sessions) - 1))
            uid = str(uuid.UUID(int=self.rng.getrandbits(128), version=4))
            return sid, uid, False, True

        # Ongoing session
        sid = self.rng.choice(sessions)
        uid = str(uuid.UUID(int=self.rng.getrandbits(128), version=4))
        return sid, uid, False, False

    def generate_event(self, region: str, current_time: float | None = None) -> CDNTelemetryEvent:
        now = current_time or time.time()
        session_id, user_id, is_start, is_end = self._get_session(region)

        event_dict = sample_baseline_event(region, self.rng)
        event_dict["is_session_start"] = is_start
        event_dict["is_session_end"] = is_end

        # Only set startup_time for session starts
        if not is_start:
            event_dict["startup_time_ms"] = 0

        # Apply active degraded profiles
        for profile in self.degraded_profiles:
            if profile.is_active(now):
                event_dict = profile.modify_event(event_dict, self.rng)

        return CDNTelemetryEvent(
            event_id=str(uuid.UUID(int=self.rng.getrandbits(128), version=4)),
            session_id=session_id,
            user_id=user_id,
            cdn_region=region,
            cdn_node=self._get_cdn_node(region),
            timestamp=int(now * 1000),
            bitrate_kbps=event_dict["bitrate_kbps"],
            buffer_ratio=event_dict["buffer_ratio"],
            startup_time_ms=event_dict["startup_time_ms"],
            rebuffer_count=event_dict["rebuffer_count"],
            bitrate_switches=event_dict["bitrate_switches"],
            dropped_frames=event_dict["dropped_frames"],
            error_code=event_dict["error_code"],
            error_count=event_dict["error_count"],
            content_type=event_dict["content_type"],
            resolution=event_dict["resolution"],
            player_type=event_dict["player_type"],
            is_session_start=event_dict["is_session_start"],
            is_session_end=event_dict["is_session_end"],
        )

    def generate_batch(self, count: int | None = None, current_time: float | None = None) -> list[CDNTelemetryEvent]:
        now = current_time or time.time()
        n = count or self.events_per_second
        utc_hour = datetime.fromtimestamp(now, tz=timezone.utc).hour + datetime.fromtimestamp(now, tz=timezone.utc).minute / 60.0

        # Weight events across regions by diurnal multiplier
        multipliers = {r: get_multiplier(r, utc_hour) for r in self.regions}
        total = sum(multipliers.values())
        region_counts = {r: max(1, int(n * multipliers[r] / total)) for r in self.regions}

        events = []
        for region, rc in region_counts.items():
            for _ in range(rc):
                events.append(self.generate_event(region, now))
        return events

    @staticmethod
    def to_dict(event: CDNTelemetryEvent) -> dict:
        return asdict(event)

    @staticmethod
    def to_json(event: CDNTelemetryEvent) -> str:
        return json.dumps(asdict(event))
