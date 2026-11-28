"""Tenant root: one workspace per browser, identified by a hashed cookie token.

No login: the first visit creates the workspace (see app/dependencies.py).
Only the SHA-256 hash of the cookie token is stored, never the token itself.
"""

from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAt, UUIDPk


class Workspace(Base):
    __tablename__ = "workspace"

    id: Mapped[UUIDPk]
    # SHA-256 hex digest of the cookie token (fixed 64 chars).
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # Written only by the Stripe webhook after verifying the customer.
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    created_at: Mapped[CreatedAt]
