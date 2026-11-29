"""GET /healthz and GET /api/me contract checks."""

from fastapi import FastAPI
from httpx import AsyncClient

from app.billing import commit_usage, reserve_usage
from app.db.models.subscription import Subscription
from app.settings import FREE_EXTRACTION_LIMIT


async def test_healthz(client) -> None:  # noqa: ANN001
    response = await client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_health_alias(client) -> None:  # noqa: ANN001
    """Local dev tools probe /health; it must answer exactly like /healthz."""
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_me_defaults_to_free_plan(client: AsyncClient) -> None:
    response = await client.get("/api/me")
    assert response.status_code == 200
    body = response.json()
    assert body["plan"] == "free"
    assert body["usage"] == 0
    assert body["limit"] == FREE_EXTRACTION_LIMIT
    assert body["workspace_id"]


async def test_me_reflects_pro_subscription_and_usage(client: AsyncClient, app: FastAPI) -> None:
    response = await client.get("/api/me")
    workspace_id = response.json()["workspace_id"]
    session_factory = app.state.session_factory

    async with session_factory() as session:
        session.add(
            Subscription(
                workspace_id=workspace_id,
                stripe_subscription_id="sub_test_1",
                status="active",
                price_id="price_test_1",
            )
        )
        reservation = await reserve_usage(session, workspace_id)
        await session.commit()
    async with session_factory() as session:
        await commit_usage(session, reservation)
        await session.commit()

    me = (await client.get("/api/me")).json()
    assert me["plan"] == "pro"
    assert me["usage"] == 1
    assert me["limit"] == 100
