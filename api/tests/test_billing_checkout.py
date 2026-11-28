"""Checkout and portal routes: gateway wiring without any Stripe network call."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, cast

from pydantic import SecretStr

from app.billing.gateway import RealStripeGateway, SubscriptionSummary
from app.db.models.subscription import Subscription
from app.db.models.workspace import Workspace

_PRICE_ID = "price_test_1"


@dataclass
class CheckoutGatewayStub:
    """Records what the route would have asked Stripe to do."""

    customers: dict[str, str] = field(default_factory=dict)
    emails: dict[str, str | None] = field(default_factory=dict)
    subscriptions: list[SubscriptionSummary] = field(default_factory=list)
    open_url: str | None = None
    last_checkout: dict | None = None
    last_portal: dict | None = None

    def create_customer(self, *, workspace_id: str, email: str | None = None) -> str:
        customer_id = f"cus_{len(self.customers) + 1}"
        self.customers[workspace_id] = customer_id
        self.emails[customer_id] = email
        return customer_id

    def list_subscriptions(self, *, customer_id: str) -> list[SubscriptionSummary]:  # noqa: ARG002
        return self.subscriptions

    def find_open_checkout_url(self, *, customer_id: str) -> str | None:  # noqa: ARG002
        return self.open_url

    def create_checkout_session(self, **kwargs) -> str:  # noqa: ANN003
        self.last_checkout = kwargs
        return "https://checkout.stripe.com/test-session"

    def create_portal_session(self, *, customer_id: str, return_url: str) -> str:
        self.last_portal = {"customer_id": customer_id, "return_url": return_url}
        return f"https://billing.stripe.com/test/{customer_id}"


def _configure(client) -> CheckoutGatewayStub:  # noqa: ANN001
    app = client._transport.app  # noqa: SLF001
    app.state.stripe_gateway = CheckoutGatewayStub()
    app.state.settings.stripe_price_id = _PRICE_ID
    app.state.settings.stripe_secret_key = SecretStr("sk_test_wired")
    return app.state.stripe_gateway


def _live_subscription(status: str) -> SubscriptionSummary:
    return SubscriptionSummary(
        id="sub_live",
        status=status,
        price_id=_PRICE_ID,
        created=1,
        period_start=None,
        period_end=None,
    )


async def _workspace_id(client) -> str:  # noqa: ANN001
    me = await client.get("/api/me")
    return me.json()["workspace_id"]


async def _customer_id(client, workspace_id: str) -> str | None:  # noqa: ANN001
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        workspace = await session.get(Workspace, uuid.UUID(workspace_id))
    return None if workspace is None else workspace.stripe_customer_id


async def test_checkout_without_gateway_is_501(client) -> None:  # noqa: ANN001
    response = await client.post("/api/billing/checkout")
    assert response.status_code == 501
    assert response.json()["detail"] == "stripe_not_configured"


async def test_checkout_creates_customer_and_returns_url(client) -> None:  # noqa: ANN001
    gateway = _configure(client)
    workspace_id = await _workspace_id(client)
    response = await client.post("/api/billing/checkout")
    assert response.status_code == 200
    assert response.json()["url"] == "https://checkout.stripe.com/test-session"
    # A subscription-mode session for this workspace's own customer.
    assert gateway.last_checkout is not None
    assert gateway.last_checkout["customer_id"] == "cus_1"
    assert gateway.last_checkout["price_id"] == _PRICE_ID
    assert "CHECKOUT_SESSION_ID" in gateway.last_checkout["success_url"]
    # The customer id is stored on the workspace for later events.
    assert await _customer_id(client, workspace_id) == "cus_1"


async def test_checkout_reuses_a_stored_customer(client) -> None:  # noqa: ANN001
    gateway = _configure(client)
    workspace_id = await _workspace_id(client)
    assert (await client.post("/api/billing/checkout")).status_code == 200
    assert (await client.post("/api/billing/checkout")).status_code == 200
    assert list(gateway.customers) == [workspace_id]  # exactly one customer ever


async def test_checkout_with_live_active_subscription_goes_to_portal(client) -> None:  # noqa: ANN001
    gateway = _configure(client)
    gateway.subscriptions = [_live_subscription("active")]

    response = await client.post("/api/billing/checkout")

    assert response.status_code == 200
    assert response.json()["url"].startswith("https://billing.stripe.com/")
    assert gateway.last_checkout is None  # never opens a second checkout


async def test_checkout_with_pending_subscription_conflicts(client) -> None:  # noqa: ANN001
    gateway = _configure(client)
    gateway.subscriptions = [_live_subscription("incomplete")]

    response = await client.post("/api/billing/checkout")

    assert response.status_code == 409
    assert response.json()["detail"] == "subscription_pending"
    assert gateway.last_checkout is None


async def test_checkout_reuses_an_open_session(client) -> None:  # noqa: ANN001
    gateway = _configure(client)
    gateway.open_url = "https://checkout.stripe.com/existing"

    response = await client.post("/api/billing/checkout")

    assert response.status_code == 200
    assert response.json()["url"] == "https://checkout.stripe.com/existing"
    assert gateway.last_checkout is None


async def test_checkout_for_pro_goes_to_the_portal(client) -> None:  # noqa: ANN001
    gateway = _configure(client)
    workspace_id = await _workspace_id(client)
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        session.add(
            Subscription(
                workspace_id=uuid.UUID(workspace_id),
                stripe_subscription_id="sub_1",
                status="active",
                price_id=_PRICE_ID,
            )
        )
        # In the real flow the customer was linked before the upgrade.
        workspace = await session.get(Workspace, uuid.UUID(workspace_id))
        workspace.stripe_customer_id = "cus_prior"
        await session.commit()
    response = await client.post("/api/billing/checkout")
    assert response.status_code == 200
    assert response.json()["url"] == "https://billing.stripe.com/test/cus_prior"
    assert gateway.last_checkout is None  # never opened a new checkout


async def test_portal_without_customer_conflicts(client) -> None:  # noqa: ANN001
    _configure(client)
    response = await client.post("/api/billing/portal")
    assert response.status_code == 409
    assert response.json()["detail"] == "no_customer"


async def test_portal_with_customer_returns_url(client) -> None:  # noqa: ANN001
    _configure(client)
    assert (await client.post("/api/billing/checkout")).status_code == 200
    portal = await client.post("/api/billing/portal")
    assert portal.status_code == 200
    assert portal.json()["url"].startswith("https://billing.stripe.com/")


def test_real_customer_create_sends_only_supported_params() -> None:
    class Customers:
        params: dict[str, object] | None = None

        def create(self, *, params: dict[str, object]) -> SimpleNamespace:
            self.params = params
            return SimpleNamespace(id="cus_real")

    gateway = object.__new__(RealStripeGateway)
    customers = Customers()
    cast("Any", gateway)._client = SimpleNamespace(customers=customers)  # noqa: SLF001

    assert gateway.create_customer(workspace_id="ws_1") == "cus_real"
    assert customers.params is not None
    assert "client_reference_id" not in customers.params
    assert customers.params["metadata"] == {"workspace_id": "ws_1", "source": "authguard"}


def test_real_list_subscriptions_converts_sdk_objects() -> None:
    class Subscription:
        def to_dict(self) -> dict[str, object]:
            return {
                "id": "sub_1",
                "status": "active",
                "created": 10,
                "items": {
                    "data": [
                        {
                            "id": "si_1",
                            "price": {"id": "price_1"},
                            "current_period_start": 1_700_000_000,
                            "current_period_end": 1_702_000_000,
                        }
                    ]
                },
            }

    class Subscriptions:
        def list(self, *, params: dict[str, object]) -> SimpleNamespace:
            assert params["customer"] == "cus_1"
            return SimpleNamespace(data=[Subscription()])

    gateway = object.__new__(RealStripeGateway)
    cast("Any", gateway)._client = SimpleNamespace(subscriptions=Subscriptions())  # noqa: SLF001

    summaries = gateway.list_subscriptions(customer_id="cus_1")
    assert summaries[0].id == "sub_1"
    assert summaries[0].status == "active"
    assert summaries[0].price_id == "price_1"
