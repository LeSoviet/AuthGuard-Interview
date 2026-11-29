"""Stripe webhook: signature, idempotency, ordering, customer states.

Signed payloads use the documented HMAC scheme; the gateway is a fake so no
Stripe call leaves these tests (AGENTS.md rule 12).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from httpx import ASGITransport, AsyncClient, Response
from pydantic import SecretStr
from sqlalchemy import select

from app.db.models.stripe_event import StripeEvent
from app.db.models.subscription import Subscription
from app.db.models.workspace import Workspace

_WEBHOOK_SECRET = "whsec_test_secret"
_PRICE_ID = "price_test_1"


def _sign(payload: bytes, secret: str = _WEBHOOK_SECRET, timestamp: int | None = None) -> str:
    """Sign a payload with the standard Stripe v1 HMAC scheme (t + v1)."""
    timestamp = timestamp or int(time.time())
    signed = f"{timestamp}.".encode() + payload
    v1 = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={v1}"


def _event_payload(event_id: str, event_type: str, data_object: dict) -> bytes:
    return json.dumps(
        {"id": event_id, "type": event_type, "data": {"object": data_object}}
    ).encode()


@dataclass
class SubscriptionStub:
    """Duck-typed subscription summary returned by the gateway listing."""

    id: str
    status: str
    price_id: str = _PRICE_ID
    created: int = 1000
    period_start: datetime | None = None
    period_end: datetime | None = None


@dataclass
class StripeGatewayStub:
    """Fake subscription listing; simulates Stripe as the source of truth."""

    subscriptions: dict[str, list[SubscriptionStub]] = field(default_factory=dict)

    def list_subscriptions(self, *, customer_id: str) -> list[SubscriptionStub]:
        return list(self.subscriptions.get(customer_id, []))


def _gateway(client) -> StripeGatewayStub:  # noqa: ANN001
    return client._transport.app.state.stripe_gateway  # noqa: SLF001


async def _post_event(client, payload: bytes, *, signature: str | None = None) -> Response:  # noqa: ANN001
    headers = {"stripe-signature": signature or _sign(payload)}
    return await client.post("/api/webhooks/stripe", content=payload, headers=headers)


async def _link_customer(client, workspace_id: str, customer_id: str) -> None:  # noqa: ANN001
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001

    async with session_factory() as session:
        workspace = await session.get(Workspace, uuid.UUID(workspace_id))
        assert workspace is not None
        workspace.stripe_customer_id = customer_id
        await session.commit()


def _configure(client) -> None:  # noqa: ANN001
    """Enable the webhook path with a test secret and the fake gateway."""
    app = client._transport.app  # noqa: SLF001
    app.state.settings.stripe_webhook_secret = SecretStr(_WEBHOOK_SECRET)
    app.state.stripe_gateway = StripeGatewayStub()


async def test_webhook_requires_signature(client) -> None:  # noqa: ANN001
    _configure(client)
    response = await client.post("/api/webhooks/stripe", content=b"{}", headers={})
    assert response.status_code == 400


async def test_webhook_rejects_invalid_signature(client) -> None:  # noqa: ANN001
    _configure(client)
    payload = _event_payload("evt_bad", "invoice.paid", {"customer": "cus_1"})
    response = await _post_event(client, payload, signature="t=1,v1=deadbeef")
    assert response.status_code == 400
    assert response.json()["detail"] == "invalid_signature"


async def test_webhook_accepts_valid_signature(client) -> None:  # noqa: ANN001
    _configure(client)
    payload = _event_payload("evt_ok", "invoice.paid", {"customer": "cus_unknown"})
    assert (await _post_event(client, payload)).status_code == 200


async def test_duplicate_event_has_no_second_effect(client) -> None:  # noqa: ANN001
    _configure(client)
    workspace_id = (await client.get("/api/me")).json()["workspace_id"]
    customer = "cus_dup"
    await _link_customer(client, workspace_id, customer)
    _gateway(client).subscriptions[customer] = [
        SubscriptionStub(id="sub_1", status="active", created=10)
    ]
    payload = _event_payload("evt_dup", "customer.subscription.updated", {"customer": customer})
    assert (await _post_event(client, payload)).status_code == 200
    assert (await _post_event(client, payload)).status_code == 200

    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        events = (await session.scalars(select(StripeEvent.id))).all()
        subs = (await session.scalars(select(Subscription.stripe_subscription_id))).all()
    assert events == ["evt_dup"]  # ledger has one entry only
    assert subs == ["sub_1"]


async def test_subscription_upsert_is_order_tolerant(client) -> None:  # noqa: ANN001
    _configure(client)
    workspace_id = (await client.get("/api/me")).json()["workspace_id"]
    customer = "cus_order"
    await _link_customer(client, workspace_id, customer)
    _gateway(client).subscriptions[customer] = [
        SubscriptionStub(id="sub_new", status="active", created=200)
    ]

    newer = _event_payload("evt_new", "customer.subscription.updated", {"customer": customer})
    assert (await _post_event(client, newer)).status_code == 200
    # An OLD event arrives AFTER the newer state: the handler must upsert from
    # the fresh listing (Stripe truth), never from the stale event payload.
    stale = _event_payload(
        "evt_old",
        "customer.subscription.updated",
        {"customer": customer, "id": "sub_stale", "status": "canceled"},
    )
    assert (await _post_event(client, stale)).status_code == 200

    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        status = await session.scalar(select(Subscription.status))
        sub_id = await session.scalar(select(Subscription.stripe_subscription_id))
    me = (await client.get("/api/me")).json()
    assert (sub_id, status) == ("sub_new", "active")
    assert me["plan"] == "pro"


async def test_failed_payment_reverts_to_free(client) -> None:  # noqa: ANN001
    _configure(client)
    workspace_id = (await client.get("/api/me")).json()["workspace_id"]
    customer = "cus_fail"
    await _link_customer(client, workspace_id, customer)
    _gateway(client).subscriptions[customer] = [
        SubscriptionStub(id="sub_1", status="active", created=10)
    ]
    paid = _event_payload("evt_inv_paid", "invoice.paid", {"customer": customer})
    assert (await _post_event(client, paid)).status_code == 200

    _gateway(client).subscriptions[customer] = [
        SubscriptionStub(id="sub_1", status="canceled", created=10)
    ]
    declined = _event_payload("evt_inv_failed", "invoice.payment_failed", {"customer": customer})
    assert (await _post_event(client, declined)).status_code == 200
    me = (await client.get("/api/me")).json()
    assert me["plan"] == "free"


async def test_cancellation_deletes_the_subscription(client) -> None:  # noqa: ANN001
    _configure(client)
    workspace_id = (await client.get("/api/me")).json()["workspace_id"]
    customer = "cus_cancel"
    await _link_customer(client, workspace_id, customer)
    _gateway(client).subscriptions[customer] = [
        SubscriptionStub(id="sub_1", status="active", created=10)
    ]
    activated = _event_payload("evt_up", "customer.subscription.updated", {"customer": customer})
    assert (await _post_event(client, activated)).status_code == 200

    _gateway(client).subscriptions[customer] = []
    canceled = _event_payload("evt_del", "customer.subscription.deleted", {"customer": customer})
    assert (await _post_event(client, canceled)).status_code == 200

    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        stored = await session.scalar(select(Subscription.workspace_id))
    me = (await client.get("/api/me")).json()
    assert (me["plan"], stored) == ("free", None)


async def test_unknown_workspace_is_accepted_silently(client) -> None:  # noqa: ANN001
    _configure(client)
    payload = _event_payload(
        "evt_unknown",
        "customer.subscription.updated",
        {"customer": "cus_nobody"},
    )
    response = await _post_event(client, payload)
    assert response.status_code == 200


async def test_late_checkout_link_refreshes_the_subscription(client) -> None:  # noqa: ANN001
    """A subscription event arriving before the customer link must not be lost.

    Linking the checkout session pulls the fresh listing immediately.
    """
    _configure(client)
    customer = "cus_late"
    _gateway(client).subscriptions[customer] = [
        SubscriptionStub(id="sub_late", status="active", created=10)
    ]

    early = _event_payload("evt_early", "customer.subscription.created", {"customer": customer})
    assert (await _post_event(client, early)).status_code == 200
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        assert (await session.scalars(select(Subscription.stripe_subscription_id))).all() == []

    workspace_id = (await client.get("/api/me")).json()["workspace_id"]
    checkout = _event_payload(
        "evt_checkout",
        "checkout.session.completed",
        {"customer": customer, "client_reference_id": workspace_id},
    )
    assert (await _post_event(client, checkout)).status_code == 200

    async with session_factory() as session:
        stored = await session.scalar(select(Subscription.stripe_subscription_id))
    me = (await client.get("/api/me")).json()
    assert (stored, me["plan"]) == ("sub_late", "pro")


async def test_webhook_failure_rolls_back_and_500s(client) -> None:  # noqa: ANN001
    """A gateway crash must 500 (Stripe retries) and leave no ledger row."""

    class _ExplodingGateway(StripeGatewayStub):
        def list_subscriptions(self, *, customer_id: str) -> list[SubscriptionStub]:  # noqa: ARG002
            message = "stripe listing failed"
            raise RuntimeError(message)

    _configure(client)
    client._transport.app.state.stripe_gateway = _ExplodingGateway()  # noqa: SLF001
    workspace_id = (await client.get("/api/me")).json()["workspace_id"]
    await _link_customer(client, workspace_id, "cus_explode")

    payload = _event_payload(
        "evt_boom", "customer.subscription.updated", {"customer": "cus_explode"}
    )
    response = await _post_event(client, payload)
    assert response.status_code == 500

    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        events = (await session.scalars(select(StripeEvent.id))).all()
        subs = (await session.scalars(select(Subscription.stripe_subscription_id))).all()
    assert events == []  # the ledger insert rolled back with the effects
    assert subs == []


async def test_shared_customer_is_not_stolen(client, app) -> None:  # noqa: ANN001
    """A customer owned by one workspace is never re-linked to another.

    Regression: the link overwrote unconditionally, so a second workspace
    claiming the same customer hit the unique constraint, returned 500, and
    Stripe retried forever. The first owner keeps converging; the claimant
    stays on the free plan with no subscription row.
    """
    _configure(client)
    workspace_a = (await client.get("/api/me")).json()["workspace_id"]
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as other:
        workspace_b = (await other.get("/api/me")).json()["workspace_id"]
        assert workspace_a != workspace_b

        customer = "cus_shared"
        await _link_customer(client, workspace_a, customer)
        _gateway(client).subscriptions[customer] = [
            SubscriptionStub(id="sub_1", status="active", created=10)
        ]
        first = _event_payload(
            "evt_first",
            "checkout.session.completed",
            {"customer": customer, "client_reference_id": workspace_a},
        )
        assert (await _post_event(client, first)).status_code == 200
        assert (await client.get("/api/me")).json()["plan"] == "pro"

        # A later checkout event naming the same customer for workspace B
        # must not steal the link and must not 500 (no retry storm).
        steal = _event_payload(
            "evt_steal",
            "checkout.session.completed",
            {"customer": customer, "client_reference_id": workspace_b},
        )
        assert (await _post_event(client, steal)).status_code == 200
        assert (await other.get("/api/me")).json()["plan"] == "free"

    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        linked = await session.scalar(
            select(Workspace.stripe_customer_id).where(Workspace.id == uuid.UUID(workspace_b))
        )
        rows = (await session.scalars(select(Subscription.status))).all()
    assert linked is None
    assert rows == ["active"]


async def test_checkout_session_links_the_customer(client) -> None:  # noqa: ANN001
    _configure(client)
    workspace_id = (await client.get("/api/me")).json()["workspace_id"]
    payload = _event_payload(
        "evt_checkout",
        "checkout.session.completed",
        {"customer": "cus_from_checkout", "client_reference_id": workspace_id},
    )
    response = await _post_event(client, payload)
    assert response.status_code == 200

    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        row = await session.get(Workspace, uuid.UUID(workspace_id))
    assert row is not None
    assert row.stripe_customer_id == "cus_from_checkout"
