import random
from dataclasses import dataclass


@dataclass
class RegionBaseline:
    buffer_ratio_mean: float
    buffer_ratio_std: float
    startup_ms_mean: float
    startup_ms_std: float
    error_rate: float
    bitrate_weights: dict[int, float]


REGION_BASELINES: dict[str, RegionBaseline] = {
    "us-east-1": RegionBaseline(
        buffer_ratio_mean=0.02,
        buffer_ratio_std=0.005,
        startup_ms_mean=180,
        startup_ms_std=40,
        error_rate=0.003,
        bitrate_weights={360: 0.02, 480: 0.05, 720: 0.25, 1080: 0.45, 1440: 0.15, 2160: 0.08},
    ),
    "eu-west-1": RegionBaseline(
        buffer_ratio_mean=0.025,
        buffer_ratio_std=0.006,
        startup_ms_mean=220,
        startup_ms_std=50,
        error_rate=0.004,
        bitrate_weights={360: 0.03, 480: 0.06, 720: 0.28, 1080: 0.42, 1440: 0.13, 2160: 0.08},
    ),
    "ap-southeast-1": RegionBaseline(
        buffer_ratio_mean=0.035,
        buffer_ratio_std=0.008,
        startup_ms_mean=310,
        startup_ms_std=70,
        error_rate=0.006,
        bitrate_weights={360: 0.05, 480: 0.08, 720: 0.30, 1080: 0.38, 1440: 0.12, 2160: 0.07},
    ),
}

RESOLUTIONS = {360: "360p", 480: "480p", 720: "720p", 1080: "1080p", 1440: "1440p", 2160: "2160p"}
PLAYER_TYPES = ["web", "ios", "android", "smart_tv"]
CONTENT_TYPES = ["live", "vod"]
ERROR_CODES = ["cdn_timeout", "origin_error", "abr_failure"]


def sample_baseline_event(region: str, rng: random.Random | None = None) -> dict:
    """Sample a single baseline event dict for the given region."""
    r = rng or random.Random()
    baseline = REGION_BASELINES[region]

    bitrate = r.choices(
        list(baseline.bitrate_weights.keys()),
        weights=list(baseline.bitrate_weights.values()),
    )[0]

    buffer_ratio = max(0.0, r.gauss(baseline.buffer_ratio_mean, baseline.buffer_ratio_std))
    buffer_ratio = min(buffer_ratio, 1.0)

    startup_time_ms = max(0, int(r.gauss(baseline.startup_ms_mean, baseline.startup_ms_std)))

    has_error = r.random() < baseline.error_rate
    error_code = r.choice(ERROR_CODES) if has_error else None
    error_count = 1 if has_error else 0

    rebuffer_count = r.choices([0, 1, 2], weights=[0.85, 0.12, 0.03])[0]
    bitrate_switches = r.choices([0, 1, 2], weights=[0.70, 0.25, 0.05])[0]
    dropped_frames = r.choices([0, 1, 2, 3], weights=[0.80, 0.12, 0.06, 0.02])[0]

    return {
        "cdn_region": region,
        "bitrate_kbps": bitrate,
        "buffer_ratio": round(buffer_ratio, 6),
        "startup_time_ms": startup_time_ms,
        "rebuffer_count": rebuffer_count,
        "bitrate_switches": bitrate_switches,
        "dropped_frames": dropped_frames,
        "error_code": error_code,
        "error_count": error_count,
        "resolution": RESOLUTIONS[bitrate],
        "content_type": r.choice(CONTENT_TYPES),
        "player_type": r.choice(PLAYER_TYPES),
    }
