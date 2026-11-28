"""Extraction quota wiring: 402 paywall, 429 daily cap, releases on failure."""

from __future__ import annotations

import uuid
from typing import Never

from fastapi import FastAPI
from httpx import Response
from sqlalchemy import select

from app.db.models.subscription import Subscription
from app.db.models.usage import UsageEvent, UsageState
from app.dependencies import get_extractor
from app.settings import FREE_EXTRACTION_LIMIT

_TEXT = "Authorization number: AU-2026-441707 / Patient reference: PT-1001 / Sunrise Health"


async def _extract(client, text: str = _TEXT) -> Response:  # noqa: ANN001
    return await client.post("/api/extractions", json={"text": text})


class _Failing:
    """Simulates a provider outage (timeout, rate limit, connection error)."""

    async def extract(self, _text: str) -> Never:
        message = "simulated provider outage"
        raise RuntimeError(message)


def _override(app: FastAPI, *, failing: bool) -> None:
    if failing:
        app.dependency_overrides[get_extractor] = _Failing
    else:
        app.dependency_overrides.clear()


async def test_free_extractions_then_402_paywall(client, app: FastAPI) -> None:  # noqa: ANN001
    _override(app, failing=False)
    for _ in range(FREE_EXTRACTION_LIMIT):
        assert (await _extract(client)).status_code == 201

    exceeded = await _extract(client)
    assert exceeded.status_code == 402
    detail = exceeded.json()["detail"]
    assert detail["error"] == "quota_exceeded"
    assert detail["plan"] == "free"
    assert detail["usage"] == FREE_EXTRACTION_LIMIT
    assert detail["limit"] == FREE_EXTRACTION_LIMIT

    me = (await client.get("/api/me")).json()
    assert (me["usage"], me["limit"], me["plan"]) == (
        FREE_EXTRACTION_LIMIT,
        FREE_EXTRACTION_LIMIT,
        "free",
    )


async def test_daily_cap_returns_429(client, app: FastAPI) -> None:  # noqa: ANN001
    _override(app, failing=False)
    app.state.settings.daily_extraction_cap = 1
    assert (await _extract(client)).status_code == 201
    capped = await _extract(client)
    assert capped.status_code == 429
    assert capped.json()["detail"]["error"] == "daily_cap_exceeded"
    app.state.settings.daily_extraction_cap = 1000


async def test_failed_extraction_releases_the_reservation(client, app: FastAPI) -> None:  # noqa: ANN001

    _override(app, failing=False)
    assert (await _extract(client)).status_code == 201

    _override(app, failing=True)
    failed = await _extract(client)
    assert failed.status_code == 503
    assert failed.json()["detail"] == "extraction_unavailable"

    # A failed extraction must not consume quota: the rest of the free spots remain.
    _override(app, failing=False)
    for _ in range(FREE_EXTRACTION_LIMIT - 1):
        assert (await _extract(client)).status_code == 201
    assert (await _extract(client)).status_code == 402
    me = (await client.get("/api/me")).json()
    assert me["usage"] == FREE_EXTRACTION_LIMIT


async def test_pro_plan_lifts_the_paywall(client, app: FastAPI) -> None:  # noqa: ANN001
    _override(app, failing=False)
    workspace_id = uuid.UUID((await client.get("/api/me")).json()["workspace_id"])
    session_factory = app.state.session_factory

    for _ in range(FREE_EXTRACTION_LIMIT):
        assert (await _extract(client)).status_code == 201
    assert (await _extract(client)).status_code == 402

    # E2E-style: seed the Pro subscription exactly as scripts/seed_subscription.
    async with session_factory() as session:
        session.add(
            Subscription(
                workspace_id=workspace_id,
                stripe_subscription_id="sub_e2e",
                status="active",
                price_id="price_e2e",
            )
        )
        await session.commit()

    # Pro works against its own window (100 per period): the next draft lands.
    assert (await _extract(client)).status_code == 201
    me = (await client.get("/api/me")).json()
    assert (me["plan"], me["limit"], me["usage"]) == (
        "pro",
        100,
        FREE_EXTRACTION_LIMIT + 1,
    )


async def test_released_events_never_count_toward_usage(client, app: FastAPI) -> None:  # noqa: ANN001
    _override(app, failing=False)
    workspace_id = uuid.UUID((await client.get("/api/me")).json()["workspace_id"])
    session_factory = app.state.session_factory
    assert (await _extract(client)).status_code == 201

    async with session_factory() as session:
        reserved = select(UsageEvent).where(
            UsageEvent.workspace_id == workspace_id,
            UsageEvent.state == UsageState.reserved,
        )
        assert (await session.scalars(reserved)).all() == []

    _override(app, failing=True)
    assert (await _extract(client)).status_code == 503
    me = (await client.get("/api/me")).json()
    assert me["usage"] == 1  # the released reservation does not count

    _override(app, failing=False)
    assert (await _extract(client)).status_code == 201
    me = (await client.get("/api/me")).json()
    assert me["usage"] == 2
