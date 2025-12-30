import math

# Timezone offsets from UTC for each region
REGION_UTC_OFFSETS: dict[str, int] = {
    "us-east-1": -5,
    "eu-west-1": 0,
    "ap-southeast-1": 8,
}


def diurnal_multiplier(local_hour: float) -> float:
    """Sinusoidal traffic multiplier based on local hour.

    Peak of 2.5x at 21:00 (9pm), trough of 0.2x at 4:00 (4am).
    Uses sin wave: mean=1.35, amplitude=1.15, phase shifted for peak at 21h.
    """
    # sin peaks at pi/2. We want peak at hour=21.
    # sin(2*pi*(hour - phase)/24) = 1 when hour = phase + 6
    # So phase = 21 - 6 = 15
    phase = 15.0
    mean = 1.35
    amplitude = 1.15
    value = mean + amplitude * math.sin(2 * math.pi * (local_hour - phase) / 24.0)
    return max(0.1, value)


def get_multiplier(region: str, utc_hour: float) -> float:
    """Get the diurnal traffic multiplier for a region at a given UTC hour."""
    offset = REGION_UTC_OFFSETS.get(region, 0)
    local_hour = (utc_hour + offset) % 24
    return diurnal_multiplier(local_hour)
