"""In-memory organization-scoped WebSocket broadcast hub for live telemetry."""

import asyncio
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class TelemetryBroadcastHub:
    """Routes live shipment updates strictly to connections in the same organization."""

    def __init__(self) -> None:
        self._channels: dict[str, set[WebSocket]] = defaultdict(set)
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        """Bind the ASGI event loop used for cross-thread broadcasts."""
        self._loop = loop

    async def connect(self, organization_id: str, websocket: WebSocket) -> None:
        # Capture the live ASGI loop so sync threadpool endpoints can broadcast safely.
        self._loop = asyncio.get_running_loop()
        await websocket.accept()
        self._channels[organization_id].add(websocket)

    def disconnect(self, organization_id: str, websocket: WebSocket) -> None:
        channel = self._channels.get(organization_id)
        if channel is not None:
            channel.discard(websocket)
            if not channel:
                self._channels.pop(organization_id, None)

    async def broadcast(self, organization_id: str, message: dict[str, Any]) -> None:
        sockets = list(self._channels.get(organization_id, ()))
        stale: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_json(message)
            except Exception as exc:
                logger.warning(
                    "Dropping broken WebSocket connection for org=%s: %s",
                    organization_id,
                    type(exc).__name__,
                )
                stale.append(ws)
        for ws in stale:
            self.disconnect(organization_id, ws)

    def broadcast_threadsafe(self, organization_id: str, message: dict[str, Any]) -> bool:
        """Schedule a broadcast safely from either an async coroutine or sync worker thread.

        Returns True when the broadcast coroutine was scheduled, False otherwise.
        """
        if not self._channels.get(organization_id):
            return False

        try:
            running_loop = asyncio.get_running_loop()
        except RuntimeError:
            running_loop = None

        target_loop = self._loop
        if running_loop is not None and (target_loop is None or running_loop is target_loop):
            running_loop.create_task(self.broadcast(organization_id, message))
            return True

        if target_loop is None or target_loop.is_closed():
            logger.warning(
                "No open ASGI event loop bound; dropping telemetry broadcast for org=%s",
                organization_id,
            )
            return False

        try:
            asyncio.run_coroutine_threadsafe(
                self.broadcast(organization_id, message),
                target_loop,
            )
            return True
        except Exception as exc:
            logger.warning(
                "Failed to schedule thread-safe telemetry broadcast for org=%s: %s",
                organization_id,
                type(exc).__name__,
            )
            return False


telemetry_hub = TelemetryBroadcastHub()
