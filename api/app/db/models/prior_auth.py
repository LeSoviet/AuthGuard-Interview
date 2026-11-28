"""Prior authorization drafts and their approved state.

Draft fields are nullable: the human's approval requires every field to be
present (validated in the approve route). The raw `extraction` payload keeps the
model output (values plus quotes) for the review screen.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, DateTime, Enum, ForeignKey, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAt, UUIDPk
from app.db.models.workspace import Workspace


class PriorAuthStatus(enum.StrEnum):
    """Lifecycle: draft until a human approves; superseded by amendments."""

    draft = "draft"
    approved = "approved"
    superseded = "superseded"


class AuthorizationPeriod(enum.StrEnum):
    per_auth = "per_auth"
    per_week = "per_week"


class PriorAuth(Base):
    __tablename__ = "prior_auth"

    id: Mapped[UUIDPk]
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), ForeignKey(Workspace.id, ondelete="CASCADE")
    )
    patient_ref: Mapped[str | None] = mapped_column(String(255))
    payer: Mapped[str | None] = mapped_column(String(255))
    auth_number: Mapped[str | None] = mapped_column(String(255))
    start_date: Mapped[date | None] = mapped_column(Date())
    end_date: Mapped[date | None] = mapped_column(Date())
    status: Mapped[PriorAuthStatus] = mapped_column(
        Enum(PriorAuthStatus, native_enum=False, name="prior_auth_status"),
        default=PriorAuthStatus.draft,
        nullable=False,
    )
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(Uuid())
    # Untrusted letter text: stored as data, never used as instructions.
    source_text: Mapped[str | None] = mapped_column(Text())
    # Raw extraction payload: every value with its quote and verification flags.
    extraction: Mapped[dict[str, Any] | None] = mapped_column(JSONB())
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[CreatedAt]

    lines: Mapped[list[PriorAuthLine]] = relationship(
        back_populates="authorization",
        cascade="all, delete-orphan",
        order_by="PriorAuthLine.cpt_code",
    )


class PriorAuthLine(Base):
    __tablename__ = "prior_auth_line"

    id: Mapped[UUIDPk]
    prior_auth_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), ForeignKey(PriorAuth.id, ondelete="CASCADE")
    )
    # Nullable while the draft is under review; approval requires them all.
    cpt_code: Mapped[str | None] = mapped_column(String(8))
    units_approved: Mapped[int | None] = mapped_column()
    period: Mapped[AuthorizationPeriod | None] = mapped_column(
        Enum(AuthorizationPeriod, native_enum=False, name="authorization_period")
    )

    authorization: Mapped[PriorAuth] = relationship(back_populates="lines")
