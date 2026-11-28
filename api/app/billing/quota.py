"""Extraction quota: reserve / commit / release ledger.

Paid access and limits are honest with this ledger: reserve before calling the
model, commit after success, release on failure. Reserved + committed events
count against the limit (PLAN.md, Billing). The workspace row is locked with
SELECT ... FOR UPDATE so concurrent requests cannot race past the limit.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, time

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.subscription import Subscription
from app.db.models.usage import UsageEvent, UsageState
from app.db.models.workspace import Workspace
from app.schemas.common import Plan
from app.settings import FREE_EXTRACTION_LIMIT, PRO_EXTRACTION_LIMIT

_PLAN_PRO_STATUSES = frozenset({"active", "trialing"})


class QuotaExceededError(Exception):
    """Raised on reserve when the workspace reached its plan limit."""

    def __init__(self, *, plan: Plan, usage: int, limit: int) -> None:
        self.plan = plan
        self.usage = usage
        self.limit = limit
        super().__init__(f"quota exceeded: {usage}/{limit} on plan {plan}")


class DailyCapExceededError(Exception):
    """Raised on reserve when the workspace's daily extraction cap was reached."""


@dataclass(frozen=True)
class UsageReservation:
    usage_event_id: uuid.UUID


def limit_for_plan(plan: Plan) -> int:
    return FREE_EXTRACTION_LIMIT if plan is Plan.free else PRO_EXTRACTION_LIMIT


async def plan_for_workspace(session: AsyncSession, workspace_id: uuid.UUID) -> Plan:
    """Read the plan from the subscription row written by the webhook (rule 6)."""
    status = await session.scalar(
        select(Subscription.status).where(Subscription.workspace_id == workspace_id)
    )
    return Plan.pro if status in _PLAN_PRO_STATUSES else Plan.free


async def _period_start(session: AsyncSession, workspace_id: uuid.UUID) -> datetime | None:
    return await session.scalar(
        select(Subscription.period_start).where(Subscription.workspace_id == workspace_id)
    )


async def usage_count(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    plan: Plan,
) -> int:
    """Free: lifetime ledger. Pro: reserved + committed since the period start."""
    query = (
        select(func.count())
        .select_from(UsageEvent)
        .where(
            UsageEvent.workspace_id == workspace_id,
            UsageEvent.state.in_([UsageState.reserved, UsageState.committed]),
        )
    )
    if plan is Plan.pro:
        since = await _period_start(session, workspace_id)
        if since is not None:
            query = query.where(UsageEvent.created_at >= since)
    return int(await session.scalar(query) or 0)


async def reserve_usage(
    session: AsyncSession,
    workspace_id: uuid.UUID,
    *,
    daily_cap: int | None = None,
) -> UsageReservation:
    """Lock the workspace row and insert a reserved usage_event atomically.

    The caller keeps its transaction open so commit/release share it.
    `daily_cap` comes from settings at the call site (no hidden config reads).
    """
    workspace = await session.scalar(
        select(Workspace).where(Workspace.id == workspace_id).with_for_update()
    )
    if workspace is None:
        message = f"unknown workspace: {workspace_id}"
        raise ValueError(message)

    plan = await plan_for_workspace(session, workspace_id)
    used = await usage_count(session, workspace_id, plan)
    limit = limit_for_plan(plan)
    if used >= limit:
        raise QuotaExceededError(plan=plan, usage=used, limit=limit)
    if daily_cap is not None and await _day_used(session, workspace_id) >= daily_cap:
        message = "daily extraction cap reached for this workspace today"
        raise DailyCapExceededError(message)

    event = UsageEvent(workspace_id=workspace_id, state=UsageState.reserved)
    session.add(event)
    await session.flush()
    return UsageReservation(usage_event_id=event.id)


async def _day_used(session: AsyncSession, workspace_id: uuid.UUID) -> int:
    # Pure-UTC window: local dates would shift the cap on non-UTC hosts.
    day_start = datetime.combine(datetime.now(tz=UTC).date(), time.min, tzinfo=UTC)
    return int(
        await session.scalar(
            select(func.count())
            .select_from(UsageEvent)
            .where(
                UsageEvent.workspace_id == workspace_id,
                UsageEvent.state != UsageState.released,
                UsageEvent.created_at >= day_start,
            )
        )
        or 0
    )


async def commit_usage(session: AsyncSession, reservation: UsageReservation) -> None:
    """Mark the reservation committed after a successful extraction."""
    await session.execute(
        update(UsageEvent)
        .where(UsageEvent.id == reservation.usage_event_id)
        .values(state=UsageState.committed)
    )


async def release_usage(session: AsyncSession, reservation: UsageReservation) -> None:
    """Release the reservation when the extraction failed: it must not count."""
    await session.execute(
        update(UsageEvent)
        .where(UsageEvent.id == reservation.usage_event_id)
        .values(state=UsageState.released)
    )
