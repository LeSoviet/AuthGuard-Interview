"""Shared API contract vocabulary. Contracts are frozen after phase 0 (PLAN.md)."""

from __future__ import annotations

import enum

from pydantic import BaseModel, ConfigDict

from app.rules.types import CheckOutcome, RuleId

__all__ = [
    "CheckOutcome",
    "Evidence",
    "Plan",
    "QuotaExceededDetail",
    "RuleId",
]


class Plan(enum.StrEnum):
    free = "free"
    pro = "pro"


class Evidence[ValueT](BaseModel):
    """A reviewed value with the quote it came from.

    - `verified`: the quote was found in the letter and contains the value.
    - `flagged`: verification failed, human confirmation is required.
    """

    model_config = ConfigDict(frozen=True)

    value: ValueT | None = None
    quote: str | None = None
    verified: bool = False
    flagged: bool = False


class QuotaExceededDetail(BaseModel):
    """Body of the 402 response when the extraction quota is exhausted."""

    error: str = "quota_exceeded"
    plan: Plan
    usage: int
    limit: int
