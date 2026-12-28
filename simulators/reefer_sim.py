"""Reproducible synthetic GPS + cold-chain telemetry generator."""

import random
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from simulators.corridors import BIHAR_PATNA_CORRIDOR, Waypoint, interpolate_corridor

SimulationScenario = Literal["normal", "gradual_drift", "reefer_fault", "traffic_delay"]
SUPPORTED_SCENARIOS = ("normal", "gradual_drift", "reefer_fault", "traffic_delay")


def generate_telemetry_frames(
    *,
    steps: int = 12,
    scenario: SimulationScenario = "reefer_fault",
    base_temp_c: float = 11.5,
    base_humidity_pct: float = 89.0,
    start_time: datetime | None = None,
    step_minutes: int = 15,
    seed: int = 42,
    corridor: tuple[Waypoint, ...] = BIHAR_PATNA_CORRIDOR,
) -> list[dict[str, Any]]:
    """Produce telemetry dicts compatible with `POST /api/v1/shipments/{id}/telemetry`."""
    if steps < 1:
        raise ValueError("steps must be >= 1")
    if scenario not in SUPPORTED_SCENARIOS:
        supported = ", ".join(SUPPORTED_SCENARIOS)
        raise ValueError(f"Unsupported scenario {scenario!r}. Supported scenarios: {supported}.")

    rng = random.Random(seed)
    t0 = start_time or datetime(2026, 12, 22, 6, 0, tzinfo=timezone.utc)
    eta_original = t0 + timedelta(minutes=steps * step_minutes)
    frames: list[dict[str, Any]] = []

    for i in range(steps):
        progress = 0.0 if steps == 1 else i / (steps - 1)
        if scenario == "traffic_delay" and i >= steps // 3:
            progress = min(progress, 0.35 + (i - steps // 3) * 0.01)
            speed_kmh = round(rng.uniform(4.0, 12.0), 1)
            eta_current = eta_original + timedelta(hours=6 + i * 0.5)
        else:
            speed_kmh = round(rng.uniform(34.0, 48.0), 1)
            eta_current = eta_original

        lat, lng = interpolate_corridor(corridor, progress)
        jitter = rng.uniform(-0.25, 0.25)
        reefer_fault = False

        if scenario == "normal":
            temp = base_temp_c + jitter
            humidity = base_humidity_pct + rng.uniform(-1.5, 1.5)
        elif scenario == "gradual_drift":
            temp = base_temp_c + (i * 0.55) + jitter
            humidity = base_humidity_pct - (i * 0.6)
        elif scenario == "reefer_fault":
            if i >= steps // 3:
                reefer_fault = True
                temp = base_temp_c + 2.5 + ((i - steps // 3) * 1.1) + jitter
                humidity = max(50.0, base_humidity_pct - 6.0 - (i * 0.5))
            else:
                temp = base_temp_c + jitter
                humidity = base_humidity_pct + rng.uniform(-1.0, 1.0)
        else:  # traffic_delay
            temp = base_temp_c + 0.6 + jitter
            humidity = base_humidity_pct - 1.0

        frames.append(
            {
                "latitude": lat,
                "longitude": lng,
                "speed_kmh": speed_kmh,
                "temperature_c": round(temp, 2),
                "humidity_pct": round(humidity, 2),
                "reefer_fault": reefer_fault,
                "eta_current": eta_current.isoformat(),
                "recorded_at": (t0 + timedelta(minutes=i * step_minutes)).isoformat(),
                "data_source": "synthetic_demo",
            }
        )

    return frames
