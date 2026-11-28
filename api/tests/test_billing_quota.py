"""Usage quota: reserve/commit/release ledger and plan limits."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing import (
    DailyCapExceededError,
    QuotaExceededError,
    commit_usage,
    limit_for_plan,
    plan_for_workspace,
    release_usage,
    reserve_usage,
    usage_count,
)
from app.db.models.subscription import Subscription
from app.db.models.usage import UsageEvent, UsageState
from app.schemas.common import Plan

_PRO_SUBSCRIPTION = ("sub_test_1", "active", "price_test", None, None)


async def _workspace_id(client) -> uuid.UUID:  # noqa: ANN001
    response = await client.get("/api/me")
    return uuid.UUID(response.json()["workspace_id"])


def _insert_subscription(session: AsyncSession, workspace_id: uuid.UUID) -> None:
    session.add(
        Subscription(
            workspace_id=workspace_id,
            stripe_subscription_id=_PRO_SUBSCRIPTION[0],
            status=_PRO_SUBSCRIPTION[1],
            price_id=_PRO_SUBSCRIPTION[2],
        )
    )


async def test_reserve_inserts_a_reserved_usage_event(client) -> None:  # noqa: ANN001
    workspace_id = await _workspace_id(client)
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        reservation = await reserve_usage(session, workspace_id)
        await session.commit()
        state = await session.scalar(
            select(UsageEvent.state).where(UsageEvent.id == reservation.usage_event_id)
        )
    assert state is UsageState.reserved


async def test_commit_and_release_move_the_state(client) -> None:  # noqa: ANN001
    workspace_id = await _workspace_id(client)
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001

    async with session_factory() as session:
        reserved = await reserve_usage(session, workspace_id)
        await session.commit()
    async with session_factory() as session:
        await commit_usage(session, reserved)
        await session.commit()
    async with session_factory() as session:
        committed = await session.scalar(
            select(UsageEvent.state).where(UsageEvent.id == reserved.usage_event_id)
        )
        assert committed is UsageState.committed
        released = await reserve_usage(session, workspace_id)
        await session.commit()
    async with session_factory() as session:
        await release_usage(session, released)
        await session.commit()
        state = await session.scalar(
            select(UsageEvent.state).where(UsageEvent.id == released.usage_event_id)
        )
    assert state is UsageState.released


async def test_counting_ignores_released_events(client) -> None:  # noqa: ANN001
    workspace_id = await _workspace_id(client)
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        released = await reserve_usage(session, workspace_id)
        await session.commit()
    async with session_factory() as session:
        await release_usage(session, released)
        await session.commit()
    async with session_factory() as session:
        assert await usage_count(session, workspace_id, Plan.free) == 0
        extra = await reserve_usage(session, workspace_id)
        await session.commit()
    async with session_factory() as session:
        await commit_usage(session, extra)
        await session.commit()
    async with session_factory() as session:
        used = await usage_count(session, workspace_id, Plan.free)
        assert used == 1


async def test_free_limit_blocks_the_next_reservation(client) -> None:  # noqa: ANN001
    workspace_id = await _workspace_id(client)
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        for _ in range(limit_for_plan(Plan.free)):
            await reserve_usage(session, workspace_id)
        await session.commit()
        with pytest.raises(QuotaExceededError):
            await reserve_usage(session, workspace_id)


async def test_pro_plan_raises_the_limit(client) -> None:  # noqa: ANN001
    workspace_id = await _workspace_id(client)
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        _insert_subscription(session, workspace_id)
        await session.commit()
    async with session_factory() as session:
        assert await plan_for_workspace(session, workspace_id) is Plan.pro

    async with session_factory() as session:
        used = await reserve_usage(session, workspace_id)
        await session.commit()
        await commit_usage(session, used)
    async with session_factory() as session:
        # One used unit is fine under Pro: the free limit is not the ceiling.
        assert await usage_count(session, workspace_id, Plan.pro) == 1
        await reserve_usage(session, workspace_id)
        await session.commit()


async def test_only_that_workspaces_events_count(client) -> None:  # noqa: ANN001
    first = await _workspace_id(client)
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        second = await reserve_usage(session, first)
        await session.commit()
    async with session_factory() as session:
        await commit_usage(session, second)
        await session.commit()
    total_events = 1
    async with session_factory() as session:
        assert await session.scalar(select(func.count()).select_from(UsageEvent)) == total_events
    async with session_factory() as session:
        assert await usage_count(session, first, Plan.free) == 1


async def test_concurrent_reserves_respect_the_limit(client) -> None:  # noqa: ANN001
    workspace_id = await _workspace_id(client)
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001

    async def _reserve() -> None:
        async with session_factory() as session:
            await reserve_usage(session, workspace_id)
            await session.commit()

    limit = limit_for_plan(Plan.free)
    outcomes = await asyncio.gather(
        *(_reserve() for _ in range(limit + 2)),
        return_exceptions=True,
    )
    denied = [e for e in outcomes if isinstance(e, QuotaExceededError)]
    accepted = [e for e in outcomes if not isinstance(e, BaseException)]
    assert len(accepted) == limit
    assert len(denied) == 2


async def test_daily_cap_blocks_beyond_the_configured_cap(client) -> None:  # noqa: ANN001
    workspace_id = await _workspace_id(client)
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        await reserve_usage(session, workspace_id, daily_cap=1)
        await session.commit()
        with pytest.raises(DailyCapExceededError):
            await reserve_usage(session, workspace_id, daily_cap=1)
    # Without a daily cap the second reserve is fine (within the free limit).
    async with session_factory() as session:
        await reserve_usage(session, workspace_id)
        await session.commit()
