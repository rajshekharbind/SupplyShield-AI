"""Tests for configurable, privacy-preserving slow HTTP request warnings."""

import asyncio
import json
import logging
from collections.abc import Generator
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.responses import Response

from app.core import middleware
from app.core.config import Settings, get_settings
from app.core.logging import JsonLogFormatter, request_id_ctx


@pytest.fixture
def request_app(monkeypatch: pytest.MonkeyPatch) -> Generator[FastAPI, None, None]:
    """Test a real middleware stack with a deterministic monotonic clock."""
    get_settings.cache_clear()
    monkeypatch.delenv("SLOW_REQUEST_THRESHOLD_MS", raising=False)
    app = FastAPI()
    app.add_middleware(middleware.RequestContextMiddleware)

    @app.get("/probe")
    async def probe() -> Response:
        return Response(status_code=202)

    yield app
    get_settings.cache_clear()


def set_elapsed_ms(monkeypatch: pytest.MonkeyPatch, elapsed_ms: int) -> None:
    readings = iter((0.0, elapsed_ms / 1000))
    monkeypatch.setattr(middleware, "time", SimpleNamespace(perf_counter=lambda: next(readings)))


def test_slow_request_warning_excludes_query(
    request_app: FastAPI, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("SLOW_REQUEST_THRESHOLD_MS", "100")
    set_elapsed_ms(monkeypatch, 250)
    with (
        TestClient(request_app) as client,
        caplog.at_level(logging.WARNING, logger=middleware.__name__),
    ):
        response = client.get("/probe?token=private-value", headers={"X-Request-ID": "req-162"})

    assert response.status_code == 202
    assert response.headers["X-Request-ID"] == "req-162"
    assert response.headers["X-Process-Time-Ms"] == "250.00"
    records = [r for r in caplog.records if r.name == middleware.__name__]
    assert len(records) == 1
    payload = json.loads(JsonLogFormatter().format(records[0]))
    assert payload["level"] == "WARNING"
    assert payload["method"] == "GET"
    assert payload["path"] == "/probe"
    assert payload["status_code"] == 202
    assert payload["elapsed_ms"] == 250.0
    assert payload["request_id"] == "req-162"
    assert "private-value" not in json.dumps(payload)
    assert "?token=" not in json.dumps(payload)


@pytest.mark.parametrize("elapsed_ms", [50, 100])
def test_requests_within_budget_do_not_warn(
    request_app: FastAPI,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    elapsed_ms: int,
) -> None:
    monkeypatch.setenv("SLOW_REQUEST_THRESHOLD_MS", "100")
    set_elapsed_ms(monkeypatch, elapsed_ms)
    with (
        TestClient(request_app) as client,
        caplog.at_level(logging.WARNING, logger=middleware.__name__),
    ):
        response = client.get("/probe")

    assert response.status_code == 202
    assert response.headers["X-Request-ID"]
    assert response.headers["X-Process-Time-Ms"] == f"{elapsed_ms:.2f}"
    assert not [r for r in caplog.records if r.name == middleware.__name__]


def test_slow_request_threshold_defaults_to_one_second(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SLOW_REQUEST_THRESHOLD_MS", raising=False)
    assert Settings(_env_file=None).slow_request_threshold_ms == 1000


def test_request_context_reset_on_exception(
    request_app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    set_elapsed_ms(monkeypatch, 250)
    request = Request({"type": "http", "headers": [(b"x-request-id", b"error-id")]})
    instance = middleware.RequestContextMiddleware(request_app)

    async def fail(_request: Request) -> Response:
        assert request_id_ctx.get() == "error-id"
        raise RuntimeError("test error")

    async def dispatch() -> None:
        token = request_id_ctx.set("outer")
        try:
            with pytest.raises(RuntimeError, match="test error"):
                await instance.dispatch(request, fail)
            assert request_id_ctx.get() == "outer"
        finally:
            request_id_ctx.reset(token)

    asyncio.run(dispatch())
