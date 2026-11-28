"""Audit trail writer: IDs and field names only, never values (hard rule 7)."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.audit import AuditEvent


async def record_audit_event(
    session: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    field_names: Sequence[str],
) -> None:
    session.add(
        AuditEvent(
            workspace_id=workspace_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            field_names=list(field_names),
        )
    )
