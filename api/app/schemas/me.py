"""Response contract of /api/me (plan and quota snapshot)."""

from __future__ import annotations

import uuid

from pydantic import BaseModel

from app.schemas.common import Plan


class MeResponse(BaseModel):
    workspace_id: uuid.UUID
    plan: Plan
    usage: int
    limit: int
