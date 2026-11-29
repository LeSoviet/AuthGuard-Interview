"""App factory with the async engine lifecycle. uvicorn target: app.main:app."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.billing.gateway import RealStripeGateway
from app.db.session import create_engine, create_session_factory
from app.routes import api_router
from app.routes.health import health_router
from app.settings import Settings


class _ProbeAccessLogFilter(logging.Filter):
    """Drop dev-tool probes from the uvicorn access log.

    Local tooling polls /health (/healthz) and an OpenAI-style /v1/models
    probe hits the API port; both are noise, never product traffic.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        return '"GET /health' not in message and '"GET /v1/models' not in message


def _silence_probe_logs() -> None:
    logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _ProbeAccessLogFilter) for f in logger.filters):
        logger.addFilter(_ProbeAccessLogFilter())


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    _silence_probe_logs()
    settings: Settings = app.state.settings
    engine = create_engine(settings.database_url)
    app.state.session_factory = create_session_factory(engine)
    # Billing is optional in development: without a test key the routes answer 501.
    if settings.stripe_secret_key is not None:
        app.state.stripe_gateway = RealStripeGateway(settings.stripe_secret_key.get_secret_value())
    yield
    await engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    _silence_probe_logs()
    app = FastAPI(title="AuthGuard API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.include_router(health_router)
    app.include_router(api_router)
    return app


app = create_app()
