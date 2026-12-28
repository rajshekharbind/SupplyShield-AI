"""Integration tests for products, shipments CRUD, telemetry, RBAC, and org isolation."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient


def _register_admin(client: TestClient, slug: str, email: str) -> dict:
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


def _create_tomato(client: TestClient, token: str) -> str:
    resp = client.post(
        "/api/v1/products",
        headers=_hdr(token),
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
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_shipment_lifecycle_and_telemetry_auto_risk(client: TestClient) -> None:
    admin = _register_admin(client, "bihar-ops", "ops@bihar.example.com")
    token = admin["tokens"]["access_token"]
    tomato_id = _create_tomato(client, token)

    eta_orig = (datetime.now(timezone.utc) + timedelta(hours=8)).isoformat()
    created = client.post(
        "/api/v1/shipments",
        headers=_hdr(token),
        json={
            "shipment_code": "SHP-TEST-1042",
            "origin_name": "Vaishali Hub",
            "origin_lat": 25.6892,
            "origin_lng": 85.1489,
            "destination_name": "Patna Mandi",
            "destination_lat": 25.5941,
            "destination_lng": 85.1376,
            "eta_original": eta_orig,
            "items": [{"product_id": tomato_id, "quantity_kg": 5000.0}],
        },
    )
    assert created.status_code == 201, created.text
    shipment_id = created.json()["id"]

    # Invalid jump draft -> delivered must fail with 422
    bad_jump = client.patch(
        f"/api/v1/shipments/{shipment_id}/status",
        headers=_hdr(token),
        json={"status": "delivered"},
    )
    assert bad_jump.status_code == 422

    # Valid path: draft -> dispatched -> in_transit
    assert (
        client.patch(
            f"/api/v1/shipments/{shipment_id}/status",
            headers=_hdr(token),
            json={"status": "dispatched"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/shipments/{shipment_id}/status",
            headers=_hdr(token),
            json={"status": "in_transit"},
        ).status_code
        == 200
    )

    # Inject reefer fault telemetry -> should return alerts and auto-mark AT_RISK
    eta_late = (datetime.now(timezone.utc) + timedelta(hours=18)).isoformat()
    ingested = client.post(
        f"/api/v1/shipments/{shipment_id}/telemetry",
        headers=_hdr(token),
        json={
            "latitude": 25.6355,
            "longitude": 85.2055,
            "speed_kmh": 8.0,
            "temperature_c": 18.5,
            "humidity_pct": 78.0,
            "reefer_fault": True,
            "eta_current": eta_late,
        },
    )
    assert ingested.status_code == 201, ingested.text
    body = ingested.json()
    assert body["shipment_status"] == "at_risk"
    assert any(a["code"] == "reefer_fault" for a in body["alerts"])
    assert any(a["code"] == "temp_above_range" for a in body["alerts"])

    detail = client.get(f"/api/v1/shipments/{shipment_id}", headers=_hdr(token))
    assert detail.status_code == 200
    assert detail.json()["latest_sensor"]["temperature_c"] == 18.5

    history = client.get(f"/api/v1/shipments/{shipment_id}/telemetry", headers=_hdr(token))
    assert history.status_code == 200
    assert len(history.json()["gps_events"]) == 1


def test_shipment_org_isolation_and_rbac(client: TestClient) -> None:
    org_a = _register_admin(client, "ship-a", "a@ship.example.com")
    org_b = _register_admin(client, "ship-b", "b@ship.example.com")
    token_a = org_a["tokens"]["access_token"]
    token_b = org_b["tokens"]["access_token"]
    tomato_id = _create_tomato(client, token_a)

    shipment_resp = client.post(
        "/api/v1/shipments",
        headers=_hdr(token_a),
        json={
            "shipment_code": "SHP-ISO-01",
            "origin_name": "Vaishali Hub",
            "origin_lat": 25.6,
            "origin_lng": 85.1,
            "destination_name": "Patna Mandi",
            "destination_lat": 25.5,
            "destination_lng": 85.2,
            "items": [{"product_id": tomato_id, "quantity_kg": 1000.0}],
        },
    )
    assert shipment_resp.status_code == 201, shipment_resp.text
    shipment = shipment_resp.json()

    assert (
        client.get(f"/api/v1/shipments/{shipment['id']}", headers=_hdr(token_b)).status_code == 403
    )
    assert client.get("/api/v1/shipments", headers=_hdr(token_b)).json() == []

    # Viewer cannot create shipments or post telemetry
    client.post(
        "/api/v1/users",
        headers=_hdr(token_a),
        json={
            "full_name": "Viewer",
            "email": "viewer@ship.example.com",
            "password": "ViewerPassword1",
            "role": "viewer",
        },
    )
    viewer_token = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@ship.example.com", "password": "ViewerPassword1"},
    ).json()["tokens"]["access_token"]

    assert (
        client.post(
            f"/api/v1/shipments/{shipment['id']}/telemetry",
            headers=_hdr(viewer_token),
            json={"latitude": 25.6, "longitude": 85.1, "temperature_c": 11.0},
        ).status_code
        == 403
    )


def test_product_bands_and_creation_audit(client: TestClient) -> None:
    admin = _register_admin(client, "product-test", "admin@product-test.example.com")
    headers = _hdr(admin["tokens"]["access_token"])
    product = {
        "name": "Demo product",
        "category": "test",
        "temp_zone": "cool",
        "optimal_temp_min_c": 2.0,
        "optimal_temp_max_c": 5.0,
        "optimal_humidity_min_pct": 70.0,
        "optimal_humidity_max_pct": 70.0,
        "typical_shelf_life_hours": 48,
    }
    for invalid in (
        {"optimal_temp_min_c": 5.0},
        {"optimal_temp_min_c": 6.0},
        {"optimal_humidity_max_pct": 69.0},
    ):
        response = client.post("/api/v1/products", headers=headers, json=product | invalid)
        assert response.status_code == 422, response.text

    created = client.post("/api/v1/products", headers=headers, json=product)
    assert created.status_code == 201, created.text
    duplicate = client.post("/api/v1/products", headers=headers, json=product)
    assert duplicate.status_code == 409

    response = client.get(
        "/api/v1/audit-logs", headers=headers, params={"action": "product.created"}
    )
    assert response.status_code == 200
    (event,) = response.json()
    assert event["entity_type"] == "product"
    assert event["entity_id"] == created.json()["id"]
    assert event["organization_id"] == admin["organization"]["id"]
    assert event["actor_user_id"] == admin["user"]["id"]
