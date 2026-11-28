"""Pytest fixtures: Postgres via migrations, one app per test, clean tables.

The test database is migrated with the same Alembic env the app uses (no
metadata.create_all shortcut), so migrations stay honest.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

from app.settings import Settings

# Follow the configured server (api/.env) and swap in the dedicated test database,
# so a local Postgres on a non-default port does not need a second env var.
os.environ.setdefault(
    "DATABASE_URL",
    Settings().database_url.rsplit("/", 1)[0] + "/authguard_test",
)

import pytest
from alembic import command
from alembic.config import Config
from asgi_lifespan import LifespanManager
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.db.session import create_engine
from app.main import create_app

TEST_DATABASE_URL = os.environ["DATABASE_URL"]


def _run_migrations() -> None:
    config = Config("alembic.ini")
    command.upgrade(config, "head")


@pytest.fixture(scope="session", autouse=True)
def _migrated_database() -> None:
    _run_migrations()


@pytest.fixture(autouse=True)
async def _clean_tables() -> AsyncIterator[None]:
    yield
    engine = create_engine(TEST_DATABASE_URL)
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE workspace, subscription, stripe_event, usage_event, prior_auth, "
                "payer_config, check_run, audit_event CASCADE"
            )
        )
    await engine.dispose()


@pytest.fixture
def app() -> FastAPI:
    return create_app(
        Settings(
            app_env="local",
            database_url=TEST_DATABASE_URL,
            extractor="fake",
            stripe_secret_key=None,
            stripe_price_id=None,
            stripe_webhook_secret=None,
            groq_api_key=None,
        )
    )


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with (
        LifespanManager(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as async_client,
    ):
        yield async_client
