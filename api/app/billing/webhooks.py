"""Webhook event processing: one transaction, order-tolerant, Stripe-truthful.

Invariants (PLAN.md, Billing):
- the event id insert and its effects share one transaction (idempotency);
- the workspace is resolved by customer id; unknown workspaces are accepted
  (200) so retries do not poison the queue;
- the subscription row is upserted from a **fresh listing** of that customer's
  subscriptions, so out-of-order events converge on the current state;
- any error rolls back and surfaces as 500 so Stripe retries.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Protocol, cast

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.billing.gateway import SubscriptionSummary
from app.db.models.stripe_event import StripeEvent
from app.db.models.subscription import Subscription
from app.db.models.workspace import Workspace

_HANDLED_TYPES = frozenset(
    {
        "checkout.session.completed",
        "customer.subscription.created",
        "customer.subscription.updated",
        "customer.subscription.deleted",
        "invoice.paid",
        "invoice.payment_failed",
    }
)
_PRO_STATUSES = frozenset({"active", "trialing"})


class SubscriptionReader(Protocol):
    """The webhook only needs the fresh listing (tests fake this)."""

    def list_subscriptions(self, *, customer_id: str) -> Sequence[SubscriptionSummary]: ...


async def process_stripe_event(
    session: AsyncSession,
    gateway: SubscriptionReader,
    *,
    event_type: str,
    data: dict,
) -> bool:
    """Apply one verified event (the id went into the ledger before this call)."""
    if event_type not in _HANDLED_TYPES:
        return False
    if event_type == "checkout.session.completed":
        linked = await _link_customer(session, data)
        customer_id = str(data.get("customer", ""))
        # The subscription event may have arrived before this link existed
        # (out-of-order refresh found no workspace): pull the fresh listing now.
        if linked and customer_id:
            await _refresh_subscription(session, gateway, customer_id=customer_id)
        return linked
    return await _refresh_subscription(session, gateway, customer_id=str(data.get("customer", "")))


async def _link_customer(session: AsyncSession, data: dict) -> bool:
    """Store the Stripe customer id on the workspace (by reference id first).

    A customer owned by another workspace is never stolen: the unique
    constraint would raise, the webhook would 500, and Stripe would retry
    forever. The claimant stays unlinked (200, no state change) while the
    owner keeps converging.
    """
    customer_id = str(data.get("customer", ""))
    if not customer_id:
        return False
    workspace: Workspace | None = None
    reference_id = str(data.get("client_reference_id", ""))
    if reference_id:
        try:
            workspace = await session.get(Workspace, uuid.UUID(reference_id))
        except ValueError:
            workspace = None
    if workspace is None:
        workspace = await session.scalar(
            select(Workspace).where(Workspace.stripe_customer_id == customer_id)
        )
    if workspace is None:
        return False  # unknown workspace: accepted (200), Stripe may retry state elsewhere
    owner_id = await session.scalar(
        select(Workspace.id).where(Workspace.stripe_customer_id == customer_id)
    )
    if owner_id is not None and owner_id != workspace.id:
        return False  # owned elsewhere: accepted (200), never steal the link
    workspace.stripe_customer_id = customer_id
    # autoflush is off: the refresh below must see the linked customer in-transaction.
    await session.flush()
    return True


async def _refresh_subscription(
    session: AsyncSession,
    gateway: SubscriptionReader,
    *,
    customer_id: str,
) -> bool:
    """Upsert (or drop) the subscription row from a fresh Stripe listing."""
    # The plan locks the workspace row before the read/list/upsert trio.
    workspace_id = await session.scalar(
        select(Workspace.id).where(Workspace.stripe_customer_id == customer_id).with_for_update()
    )
    if workspace_id is None:
        return False

    summaries = list(gateway.list_subscriptions(customer_id=customer_id))
    chosen = _choose_subscription(summaries)
    if chosen is None:
        # No live subscription remains: back to the free plan.
        await session.execute(delete(Subscription).where(Subscription.workspace_id == workspace_id))
        return True
    values = {
        "stripe_subscription_id": chosen.id,
        "status": chosen.status,
        "price_id": chosen.price_id,
        "period_start": chosen.period_start,
        "period_end": chosen.period_end,
    }
    statement = (
        pg_insert(Subscription)
        .values(workspace_id=workspace_id, **values)
        .on_conflict_do_update(index_elements=["workspace_id"], set_=values)
    )
    await session.execute(statement)
    return True


def _choose_subscription(
    summaries: Sequence[SubscriptionSummary],
) -> SubscriptionSummary | None:
    """Active or trialing first; otherwise the newest by creation time."""
    active = [s for s in summaries if s.status in _PRO_STATUSES]
    if active:
        return max(active, key=lambda s: s.created)
    if summaries:
        return max(summaries, key=lambda s: s.created)
    return None


async def record_event(session: AsyncSession, *, event_id: str, event_type: str) -> bool:
    """Insert the event id in the ledger; False if it was already processed."""
    result = await session.execute(
        pg_insert(StripeEvent)
        .values(id=event_id, type=event_type)
        .on_conflict_do_nothing(index_elements=["id"])
    )
    # DML statements execute as cursor results; rowcount is the conflict signal.
    return cast("CursorResult", result).rowcount > 0
