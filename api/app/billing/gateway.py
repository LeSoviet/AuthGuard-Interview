"""Stripe gateway: the only module that touches the Stripe SDK.

The webhook and billing routes depend on :class:`StripeGateway` (a protocol),
so tests swap in fakes and production gets the real SDK client. Live keys are
refused at settings level; this module never sees one.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol, cast

import stripe

_SUBSCRIPTION_ITEM = "items"
_PERIOD_START = "current_period_start"
_PERIOD_END = "current_period_end"


@dataclass(frozen=True)
class SubscriptionSummary:
    """Normalized subscription state the webhook needs (order-tolerant upsert)."""

    id: str
    status: str
    price_id: str
    created: int
    period_start: datetime | None
    period_end: datetime | None


class StripeGateway(Protocol):
    """Everything the billing flow needs from Stripe, nothing else."""

    def create_customer(
        self, *, workspace_id: str, email: str | None = None
    ) -> str:  # returns customer id
        ...

    def create_checkout_session(
        self,
        *,
        customer_id: str,
        price_id: str,
        workspace_id: str,
        success_url: str,
        cancel_url: str,
    ) -> str:  # returns the hosted checkout URL
        ...

    def find_open_checkout_url(self, *, customer_id: str) -> str | None:
        """Return an existing open Checkout URL, so retries reuse it."""
        ...

    def create_portal_session(self, *, customer_id: str, return_url: str) -> str: ...

    def list_subscriptions(self, *, customer_id: str) -> Sequence[SubscriptionSummary]: ...


def _period(value: Any) -> datetime | None:
    if not value:
        return None
    return datetime.fromtimestamp(int(value), tz=UTC)


def _mapping(value: Any) -> Mapping[str, Any]:
    """Stripe SDK objects in this version are not dicts; normalize them."""
    if isinstance(value, Mapping):
        return value
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        converted = to_dict()
        if isinstance(converted, Mapping):
            return converted
    return {}


class RealStripeGateway:
    """Thin wrapper: translate SDK objects into the normalized shapes above."""

    def __init__(self, api_key: str) -> None:
        self._client = stripe.StripeClient(api_key)

    def create_customer(self, *, workspace_id: str, email: str | None = None) -> str:
        customer = self._client.customers.create(
            params=cast(
                "Any",
                {
                    "email": email,
                    "metadata": {"workspace_id": workspace_id, "source": "authguard"},
                },
            )
        )
        return customer.id

    def create_checkout_session(
        self,
        *,
        customer_id: str,
        price_id: str,
        workspace_id: str,
        success_url: str,
        cancel_url: str,
    ) -> str:
        session_ = self._client.checkout.sessions.create(
            params=cast(
                "Any",
                {
                    "mode": "subscription",
                    "customer": customer_id,
                    "client_reference_id": workspace_id,
                    "success_url": success_url,
                    "cancel_url": cancel_url,
                    "line_items": [{"price": price_id, "quantity": 1}],
                },
            )
        )
        return str(session_.url)

    def create_portal_session(self, *, customer_id: str, return_url: str) -> str:
        session_ = self._client.billing_portal.sessions.create(
            params=cast("Any", {"customer": customer_id, "return_url": return_url})
        )
        return str(session_.url)

    def find_open_checkout_url(self, *, customer_id: str) -> str | None:
        sessions = self._client.checkout.sessions.list(
            params=cast(
                "Any",
                {"customer": customer_id, "status": "open", "limit": 1},
            )
        ).data
        if not sessions:
            return None
        return str(sessions[0].url)

    def list_subscriptions(self, *, customer_id: str) -> Sequence[SubscriptionSummary]:
        subscriptions = self._client.subscriptions.list(
            params=cast("Any", {"customer": customer_id, "status": "all", "limit": 20})
        ).data
        return [self._summarize(sub) for sub in subscriptions]

    def _summarize(self, sub: Any) -> SubscriptionSummary:
        data = _mapping(sub)
        items = {
            item.get("id"): item
            for item in _mapping(data.get(_SUBSCRIPTION_ITEM, {})).get("data", [])
        }
        first = next(iter(items.values()), {}) if items else {}
        price = _mapping(first.get("price", {}))
        return SubscriptionSummary(
            id=str(data.get("id", "")),
            status=str(data.get("status", "")),
            price_id=str(price.get("id", "")),
            created=int(data.get("created", 0)),
            period_start=_period(first.get(_PERIOD_START)),
            period_end=_period(first.get(_PERIOD_END)),
        )
