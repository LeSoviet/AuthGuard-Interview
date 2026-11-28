"""Contracts for POST /api/checks: CSV in, per-row outcomes out."""

from __future__ import annotations

import uuid
from datetime import date

from pydantic import BaseModel, Field

from app.rules.types import CheckOutcome, RuleId

# A run is a small self-contained history; refuse larger uploads early.
CSV_MAX_CHARS = 200_000

__all__ = ["CheckRequest", "CheckRowResult", "CheckRun", "CsvRowError", "RuleReason"]


class CheckRequest(BaseModel):
    csv: str = Field(min_length=1, max_length=CSV_MAX_CHARS)


class RuleReason(BaseModel):
    rule: RuleId
    message: str


class CheckRowResult(BaseModel):
    row_number: int
    patient_ref: str
    payer: str
    cpt_code: str
    date: date
    minutes: int
    units: int
    result: CheckOutcome
    rules: list[RuleId]
    reasons: list[RuleReason]


class CheckRun(BaseModel):
    id: uuid.UUID
    results: list[CheckRowResult]


class CsvRowError(BaseModel):
    row: int
    message: str
