"""Test-only helpers for the workspace cookie suite."""

import hashlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select

from app.db.models.workspace import Workspace
from app.settings import WORKSPACE_COOKIE_NAME

if TYPE_CHECKING:
    from fastapi import FastAPI


@asynccontextmanager
async def raw_client(app: "FastAPI") -> AsyncIterator[AsyncClient]:
    """Provide a second client with its own cookie jar (lifespan already managed)."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as http:
        yield http


async def _workspace_count(session_factory) -> int:  # noqa: ANN001
    async with session_factory() as session:
        return await session.scalar(select(func.count()).select_from(Workspace))


async def test_first_visit_sets_cookie_and_creates_workspace(client) -> None:  # noqa: ANN001
    response = await client.get("/api/me")
    cookie = response.cookies[WORKSPACE_COOKIE_NAME]
    assert cookie

    set_cookie = response.headers["set-cookie"]
    assert "httponly" in set_cookie.lower()
    assert "samesite=lax" in set_cookie.lower()
    assert "secure=" not in set_cookie.lower()  # local is not production

    app = client._transport.app  # noqa: SLF001  (tests only)
    assert await _workspace_count(app.state.session_factory) == 1


async def test_token_hash_is_stored_not_the_token(client) -> None:  # noqa: ANN001
    await client.get("/api/me")
    cookie = client.cookies[WORKSPACE_COOKIE_NAME]
    app = client._transport.app  # noqa: SLF001
    async with app.state.session_factory() as session:
        stored = (await session.scalars(select(Workspace.token_hash))).all()
    assert stored == [_sha256_cookie(cookie)]


def _sha256_cookie(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def test_same_cookie_reuses_workspace(client) -> None:  # noqa: ANN001
    first = (await client.get("/api/me")).json()["workspace_id"]
    second = (await client.get("/api/me")).json()["workspace_id"]
    assert first == second


async def test_separate_clients_get_separate_workspaces(client, app) -> None:  # noqa: ANN001
    async with raw_client(app) as other:
        # First request of `client` created a workspace; `other` starts fresh.
        mine = (await client.get("/api/me")).json()["workspace_id"]
        theirs = (await other.get("/api/me")).json()["workspace_id"]
        assert mine != theirs
        assert await _workspace_count(app.state.session_factory) == 2


async def test_unknown_cookie_token_is_replaced(client) -> None:  # noqa: ANN001
    client.cookies.set(WORKSPACE_COOKIE_NAME, "forged-token-with-no-row")
    first = (await client.get("/api/me")).json()["workspace_id"]
    second = (await client.get("/api/me")).json()["workspace_id"]
    assert first == second  # replacement workspace is sticky via the new cookie
