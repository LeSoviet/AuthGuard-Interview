"""Usage ledger for the extraction quota.

Reserve (before calling the model) / commit (after success) / release (on failure)
states let the quota be atomic under concurrency. Reserved + committed events
count against the limit; released ones do not.
"""

from __future__ import annotations

import enum
import uuid

from sqlalchemy import Enum, ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAt, UUIDPk
from app.db.models.workspace import Workspace


class UsageState(enum.StrEnum):
    reserved = "reserved"
    committed = "committed"
    released = "released"


class UsageEvent(Base):
    __tablename__ = "usage_event"

    id: Mapped[UUIDPk]
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), ForeignKey(Workspace.id, ondelete="CASCADE")
    )
    state: Mapped[UsageState] = mapped_column(
        Enum(UsageState, native_enum=False, name="usage_state")
    )
    created_at: Mapped[CreatedAt]
