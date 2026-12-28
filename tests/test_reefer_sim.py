"""Unit tests for the reproducible Bihar -> Patna IoT reefer simulator."""

import pytest

from app.schemas.shipments import TelemetryIngestRequest
from simulators.corridors import BIHAR_PATNA_CORRIDOR, interpolate_corridor
from simulators.reefer_sim import generate_telemetry_frames


def test_corridor_interpolation_endpoints() -> None:
    start = interpolate_corridor(BIHAR_PATNA_CORRIDOR, 0.0)
    end = interpolate_corridor(BIHAR_PATNA_CORRIDOR, 1.0)
    assert start == (BIHAR_PATNA_CORRIDOR[0].lat, BIHAR_PATNA_CORRIDOR[0].lng)
    assert end == (BIHAR_PATNA_CORRIDOR[-1].lat, BIHAR_PATNA_CORRIDOR[-1].lng)


def test_simulator_deterministic_and_schema_valid() -> None:
    f1 = generate_telemetry_frames(steps=10, scenario="reefer_fault", seed=7)
    f2 = generate_telemetry_frames(steps=10, scenario="reefer_fault", seed=7)
    assert f1 == f2
    assert len(f1) == 10

    for frame in f1:
        parsed = TelemetryIngestRequest.model_validate(frame)
        assert parsed.data_source.value == "synthetic_demo"


def test_simulator_rejects_unknown_scenario() -> None:
    with pytest.raises(ValueError, match=r"Unsupported scenario 'unknown'"):
        generate_telemetry_frames(steps=3, scenario="unknown")


@pytest.mark.parametrize("scenario", ["normal", "gradual_drift", "reefer_fault", "traffic_delay"])
def test_simulator_scenarios_behave_as_expected(scenario: str) -> None:
    frames = generate_telemetry_frames(steps=12, scenario=scenario, seed=42)
    if scenario == "normal":
        assert all(not f["reefer_fault"] for f in frames)
        assert all(10.5 <= f["temperature_c"] <= 12.5 for f in frames)
    elif scenario == "gradual_drift":
        assert frames[-1]["temperature_c"] > frames[0]["temperature_c"] + 4.0
    elif scenario == "reefer_fault":
        assert not frames[0]["reefer_fault"]
        assert any(f["reefer_fault"] for f in frames)
        assert frames[-1]["temperature_c"] > 17.0
    elif scenario == "traffic_delay":
        assert frames[-1]["speed_kmh"] < 15.0
        assert frames[-1]["eta_current"] > frames[0]["eta_current"]
