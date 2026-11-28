"""Subscription state mirrored from Stripe by the webhook only.

Access to paid features comes from this row, never from a redirect or any
client-provided value (AGENTS.md hard rule 6). Pro = status active or trialing.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models.workspace import Workspace


class Subscription(Base):
    __tablename__ = "subscription"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(),
        ForeignKey(Workspace.id, ondelete="CASCADE"),
        primary_key=True,
    )
    stripe_subscription_id: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32))
    price_id: Mapped[str] = mapped_column(String(255))
    # Billing period lives on the subscription item in Stripe (items.data[0]).
    period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
