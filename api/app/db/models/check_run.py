"""One CSV upload per check run; sessions are immutable results.

Each run is a self-contained history: usage counts only sessions in that run
(PLAN.md, Rules). Processing order: by date, then row order.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import Date, ForeignKey, Integer, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedAt, UUIDPk
from app.db.models.workspace import Workspace


class CheckRun(Base):
    __tablename__ = "check_run"

    id: Mapped[UUIDPk]
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), ForeignKey(Workspace.id, ondelete="CASCADE")
    )
    created_at: Mapped[CreatedAt]

    sessions: Mapped[list[TherapySession]] = relationship(
        back_populates="check_run",
        cascade="all, delete-orphan",
        order_by="TherapySession.row_number",
    )


class TherapySession(Base):
    """Row of the uploaded CSV plus the deterministic outcome (R0-R8)."""

    __tablename__ = "therapy_session"

    id: Mapped[UUIDPk]
    check_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), ForeignKey(CheckRun.id, ondelete="CASCADE")
    )
    row_number: Mapped[int] = mapped_column(Integer())
    patient_ref: Mapped[str] = mapped_column(String(255))
    payer: Mapped[str] = mapped_column(String(255))
    cpt_code: Mapped[str] = mapped_column(String(8))
    session_date: Mapped[date] = mapped_column("date", Date())
    minutes: Mapped[int] = mapped_column(Integer())
    provider_role: Mapped[str] = mapped_column(String(64))
    supervisor_ref: Mapped[str | None] = mapped_column(String(255))
    note_signed: Mapped[bool] = mapped_column()
    units: Mapped[int] = mapped_column(Integer())
    result: Mapped[str] = mapped_column(String(16))
    reasons: Mapped[list[dict[str, Any]]] = mapped_column(JSONB())

    check_run: Mapped[CheckRun] = relationship(back_populates="sessions")
