"""Tests for authenticated, organization-isolated WebSocket live telemetry."""

import asyncio
import inspect
import logging
import threading

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.api.v1.shipments import ingest_telemetry_endpoint
from app.services.realtime_hub import TelemetryBroadcastHub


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
    assert resp.status_code == 201
    return resp.json()


def test_websocket_rejects_missing_or_invalid_token(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/shipments/live"):
            pass

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/shipments/live?token=invalid.jwt.token"):
            pass


def test_websocket_receives_same_org_telemetry_only(client: TestClient) -> None:
    org_a = _register(client, "ws-org-a", "wsa@org.example.com")
    org_b = _register(client, "ws-org-b", "wsb@org.example.com")
    tok_a = org_a["tokens"]["access_token"]
    tok_b = org_b["tokens"]["access_token"]

    prod = client.post(
        "/api/v1/products",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={
            "name": "Potato",
            "category": "vegetable",
            "temp_zone": "cool",
            "optimal_temp_min_c": 7.0,
            "optimal_temp_max_c": 10.0,
            "typical_shelf_life_hours": 720,
        },
    ).json()
    shipment = client.post(
        "/api/v1/shipments",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={
            "shipment_code": "SHP-WS-01",
            "origin_name": "Vaishali",
            "origin_lat": 25.68,
            "origin_lng": 85.15,
            "destination_name": "Patna",
            "destination_lat": 25.59,
            "destination_lng": 85.14,
            "items": [{"product_id": prod["id"], "quantity_kg": 2000.0}],
        },
    ).json()

    with client.websocket_connect(f"/ws/shipments/live?token={tok_a}") as ws_a:
        resp = client.post(
            f"/api/v1/shipments/{shipment['id']}/telemetry",
            headers={"Authorization": f"Bearer {tok_a}"},
            json={
                "latitude": 25.64,
                "longitude": 85.20,
                "temperature_c": 14.2,
                "reefer_fault": True,
            },
        )
        assert resp.status_code == 201
        event = ws_a.receive_json()
        assert event["event"] == "shipment.telemetry"
        assert event["data"]["shipment_id"] == shipment["id"]
        assert event["data"]["sensor_reading"]["temperature_c"] == 14.2

    # Ensure Org B cannot post telemetry to Org A's shipment
    assert (
        client.post(
            f"/api/v1/shipments/{shipment['id']}/telemetry",
            headers={"Authorization": f"Bearer {tok_b}"},
            json={"latitude": 25.64, "longitude": 85.20, "temperature_c": 10.0},
        ).status_code
        == 403
    )


def test_ingest_telemetry_endpoint_is_sync_threadpool_safe() -> None:
    assert not inspect.iscoroutinefunction(ingest_telemetry_endpoint)


def test_broadcast_threadsafe_delivers_from_worker_thread() -> None:
    hub = TelemetryBroadcastHub()
    received: list[dict] = []

    class _FakeWS:
        async def accept(self) -> None:
            return None

        async def send_json(self, message: dict) -> None:
            received.append(message)

    async def _run() -> None:
        ws = _FakeWS()
        await hub.connect("org-thread", ws)  # type: ignore[arg-type]
        scheduled: list[bool] = []

        def _worker() -> None:
            scheduled.append(hub.broadcast_threadsafe("org-thread", {"event": "ping"}))

        thread = threading.Thread(target=_worker)
        thread.start()
        thread.join(timeout=2.0)

        # Yield briefly so the loop runs the scheduled coroutine.
        await asyncio.sleep(0.05)
        assert scheduled == [True]
        assert received == [{"event": "ping"}]

    asyncio.run(_run())


def test_broadcast_threadsafe_warns_without_bound_loop(caplog: pytest.LogCaptureFixture) -> None:
    hub = TelemetryBroadcastHub()

    class _FakeWS:
        async def send_json(self, _message: dict) -> None:
            return None

    hub._channels["org-no-loop"].add(_FakeWS())  # type: ignore[arg-type]
    with caplog.at_level(logging.WARNING):
        ok = hub.broadcast_threadsafe("org-no-loop", {"event": "dropped"})

    assert ok is False
    assert "No open ASGI event loop bound" in caplog.text


def test_broadcast_logs_and_disconnects_broken_socket(caplog: pytest.LogCaptureFixture) -> None:
    hub = TelemetryBroadcastHub()

    class _BrokenWS:
        async def accept(self) -> None:
            return None

        async def send_json(self, _message: dict) -> None:
            raise RuntimeError("connection reset")

    async def _run() -> None:
        ws = _BrokenWS()
        await hub.connect("org-broken", ws)  # type: ignore[arg-type]
        with caplog.at_level(logging.WARNING):
            await hub.broadcast("org-broken", {"event": "test"})
        assert "org-broken" not in hub._channels
        assert "Dropping broken WebSocket connection" in caplog.text

    asyncio.run(_run())
