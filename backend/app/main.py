"""FastAPI application factory for SupplyShield AI."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.api.ws import ws_router
from app.core.config import get_settings
from app.core.handlers import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.services.realtime_hub import telemetry_hub


@asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Bind the active ASGI event loop for cross-thread WebSocket broadcasts."""
    telemetry_hub.bind_loop(asyncio.get_running_loop())
    try:
        yield
    finally:
        telemetry_hub.bind_loop(None)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Open-source Agentic AI platform for perishable food supply-chain monitoring, "
            "spoilage-risk prediction, warehouse/buyer matching, and human-approved rescue."
        ),
        license_info={"name": "Apache-2.0", "url": "https://www.apache.org/licenses/LICENSE-2.0"},
        lifespan=_lifespan,
    )

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    app.include_router(ws_router)

    @app.get("/", tags=["root"])
    def root() -> dict[str, object]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "demo_mode": settings.demo_mode,
            "docs": "/docs",
            "health": f"{settings.api_v1_prefix}/health/live",
        }

    return app


app = create_app()
