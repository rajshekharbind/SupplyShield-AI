"""Integration tests for spoilage-risk preview, shipment scoring, and org isolation."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import pytest
from fastapi.testclient import TestClient

import ml.predictor as predictor_module
from ml.heuristic import SAFETY_NOTICE
from ml.schema import FEATURE_NAMES


def _register(client: TestClient, slug: str, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Org {slug}",
            "organization_slug": slug,
            "full_name": f"Admin {slug}",
            "email": email,
            "password": "StrongPassword1",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_risk_preview_and_shipment_scoring(client: TestClient) -> None:
    org_a = _register(client, "risk-a", "a@risk.example.com")
    org_b = _register(client, "risk-b", "b@risk.example.com")
    tok_a = org_a["tokens"]["access_token"]
    tok_b = org_b["tokens"]["access_token"]

    low = client.post(
        "/api/v1/risk/preview",
        headers=_hdr(tok_a),
        json={"product_name": "Tomato", "temp_mean_c": 11.5, "travel_hours": 4.0},
    )
    high = client.post(
        "/api/v1/risk/preview",
        headers=_hdr(tok_a),
        json={
            "product_name": "Tomato",
            "temp_mean_c": 21.0,
            "travel_hours": 10.0,
            "delay_hours": 9.5,
            "humidity_mean_pct": 62.0,
            "reefer_fault": True,
        },
    )
    assert low.status_code == 200 and high.status_code == 200
    assert high.json()["risk_score"] > low.json()["risk_score"] + 40.0
    assert high.json()["is_safety_guarantee"] is False

    prod = client.post(
        "/api/v1/products",
        headers=_hdr(tok_a),
        json={
            "name": "Tomato",
            "category": "vegetable",
            "temp_zone": "cool",
            "optimal_temp_min_c": 10.0,
            "optimal_temp_max_c": 13.0,
            "optimal_humidity_min_pct": 85.0,
            "optimal_humidity_max_pct": 95.0,
            "typical_shelf_life_hours": 168,
        },
    ).json()
    shipment = client.post(
        "/api/v1/shipments",
        headers=_hdr(tok_a),
        json={
            "shipment_code": "SHP-RISK-01",
            "origin_name": "Vaishali Hub",
            "origin_lat": 25.68,
            "origin_lng": 85.15,
            "destination_name": "Patna Mandi",
            "destination_lat": 25.59,
            "destination_lng": 85.14,
            "eta_original": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
            "items": [{"product_id": prod["id"], "quantity_kg": 5000.0}],
        },
    ).json()

    # Inject high-risk telemetry then score shipment
    client.post(
        f"/api/v1/shipments/{shipment['id']}/telemetry",
        headers=_hdr(tok_a),
        json={
            "latitude": 25.63,
            "longitude": 85.20,
            "temperature_c": 19.5,
            "humidity_pct": 70.0,
            "reefer_fault": True,
            "eta_current": (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat(),
        },
    )

    scored = client.post(
        f"/api/v1/shipments/{shipment['id']}/risk/score",
        headers=_hdr(tok_a),
    )
    assert scored.status_code == 201, scored.text
    assert scored.json()["risk_level"] in {"medium", "high", "critical"}
    assert scored.json()["is_safety_guarantee"] is False

    hist = client.get(
        f"/api/v1/shipments/{shipment['id']}/risk/history",
        headers=_hdr(tok_a),
    )
    assert hist.status_code == 200
    assert len(hist.json()) == 1

    # Cross-org isolation on risk endpoints
    assert (
        client.post(
            f"/api/v1/shipments/{shipment['id']}/risk/score",
            headers=_hdr(tok_b),
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/shipments/{shipment['id']}/risk/history",
            headers=_hdr(tok_b),
        ).status_code
        == 403
    )


def test_risk_model_info_requires_auth(client: TestClient) -> None:
    resp = client.get("/api/v1/risk/model-info")
    assert resp.status_code == 401


def test_risk_model_info_heuristic_fallback(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org = _register(client, "risk-info-fallback", "fallback@risk.example.com")
    token = org["tokens"]["access_token"]

    missing_path = tmp_path / "missing_model.joblib"
    monkeypatch.setattr(predictor_module, "DEFAULT_MODEL_PATH", missing_path)
    predictor_module._load_bundle.cache_clear()

    resp = client.get("/api/v1/risk/model-info", headers=_hdr(token))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["model_version"] == "heuristic-v0.1"
    assert body["dataset_type"] == "synthetic_demo"
    assert body["is_fallback"] is True
    assert body["is_safety_guarantee"] is False
    assert body["feature_names"] == list(FEATURE_NAMES)
    assert body["disclaimer"] == SAFETY_NOTICE


def test_risk_model_info_loaded_artifact(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org = _register(client, "risk-info-artifact", "artifact@risk.example.com")
    token = org["tokens"]["access_token"]

    model_path = tmp_path / "spoilage_model.joblib"
    joblib.dump(
        {
            "model": {"stub": True},
            "model_version": "xgb-synthetic-v0.1",
            "feature_names": list(FEATURE_NAMES),
            "data_source": "synthetic_demo",
            "is_safety_guarantee": False,
        },
        model_path,
    )
    monkeypatch.setattr(predictor_module, "DEFAULT_MODEL_PATH", model_path)
    predictor_module._load_bundle.cache_clear()

    resp = client.get("/api/v1/risk/model-info", headers=_hdr(token))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["model_version"] == "xgb-synthetic-v0.1"
    assert body["dataset_type"] == "synthetic_demo"
    assert body["is_fallback"] is False
    assert body["is_safety_guarantee"] is False
    assert body["feature_names"] == list(FEATURE_NAMES)
    assert body["disclaimer"] == SAFETY_NOTICE


def test_risk_model_info_corrupt_artifact_falls_back(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    org = _register(client, "risk-info-corrupt", "corrupt@risk.example.com")
    token = org["tokens"]["access_token"]

    corrupt_path = tmp_path / "corrupt_model.joblib"
    corrupt_path.write_text("not-a-valid-joblib-binary", encoding="utf-8")
    monkeypatch.setattr(predictor_module, "DEFAULT_MODEL_PATH", corrupt_path)
    predictor_module._load_bundle.cache_clear()

    resp = client.get("/api/v1/risk/model-info", headers=_hdr(token))
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["model_version"] == "heuristic-v0.1"
    assert body["dataset_type"] == "synthetic_demo"
    assert body["is_fallback"] is True
    assert body["is_safety_guarantee"] is False
    assert body["disclaimer"] == SAFETY_NOTICE
