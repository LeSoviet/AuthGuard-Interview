"""Extraction quota: reserve / commit / release (lane C implements in phase 1).

The API keeps paid access and limits honest with this ledger: reserve antes de
llamar al modelo, commit tras éxito, release en fallo. Reserved + committed
events count against the limit (PLAN.md, Billing).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.common import Plan
from app.settings import FREE_EXTRACTION_LIMIT, PRO_EXTRACTION_LIMIT


class QuotaExceededError(Exception):
    """Raised on reserve when the workspace reached its plan limit."""


class DailyCapExceededError(Exception):
    """Raised on reserve when the deployment's daily cap was reached."""


@dataclass(frozen=True)
class UsageReservation:
    usage_event_id: uuid.UUID


def limit_for_plan(plan: Plan) -> int:
    return FREE_EXTRACTION_LIMIT if plan is Plan.free else PRO_EXTRACTION_LIMIT


_NOT_IMPLEMENTED = "quota implemented by lane C (phase 1)"


async def reserve_usage(
    session: AsyncSession,
    workspace_id: uuid.UUID,
) -> UsageReservation:
    """Lock the workspace row and insert a reserved usage_event atomically.

    The caller keeps its transaction open so commit/release share it.
    Implemented by lane C (phase 1).
    """
    raise NotImplementedError(_NOT_IMPLEMENTED)


async def commit_usage(session: AsyncSession, reservation: UsageReservation) -> None:
    """Mark the reservation committed after a successful extraction."""
    raise NotImplementedError(_NOT_IMPLEMENTED)


async def release_usage(session: AsyncSession, reservation: UsageReservation) -> None:
    """Release the reservation when the extraction failed: it must not count."""
    raise NotImplementedError(_NOT_IMPLEMENTED)
