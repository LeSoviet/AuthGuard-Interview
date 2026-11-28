"""Immutable audit trail of human approvals and edits.

IDs and field names only, never values (AGENTS.md hard rule 7).
"""

from __future__ import annotations

import uuid

from sqlalchemy import ForeignKey, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAt, UUIDPk
from app.db.models.workspace import Workspace


class AuditEvent(Base):
    __tablename__ = "audit_event"

    id: Mapped[UUIDPk]
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), ForeignKey(Workspace.id, ondelete="CASCADE")
    )
    action: Mapped[str] = mapped_column(String(64))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid())
    field_names: Mapped[list[str]] = mapped_column(JSONB())
    created_at: Mapped[CreatedAt]
