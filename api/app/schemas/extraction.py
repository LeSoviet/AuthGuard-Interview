"""Contracts for review/edit of an extracted authorization draft."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.common import Evidence
from app.settings import INPUT_MAX_CHARS

__all__ = [
    "AuthorizationPatch",
    "DraftAuthorization",
    "ExtractionRequest",
    "IntFieldPatch",
    "LineEvidence",
    "LinePatch",
    "PeriodFieldPatch",
    "TextFieldPatch",
]


class LineEvidence(BaseModel):
    cpt_code: Evidence[str]
    units_approved: Evidence[int]
    period: Evidence[str]


class ExtractionRequest(BaseModel):
    text: Annotated[
        str,
        Field(min_length=1, max_length=INPUT_MAX_CHARS, description="Untrusted letter text."),
    ]


class DraftAuthorization(BaseModel):
    """A prior authorization draft: every field carries its quote and flags."""

    id: uuid.UUID
    status: Literal["draft", "approved", "superseded"]
    supersedes_id: uuid.UUID | None = None
    patient_ref: Evidence[str]
    payer: Evidence[str]
    auth_number: Evidence[str]
    start_date: Evidence[date]
    end_date: Evidence[date]
    lines: list[LineEvidence]


class TextFieldPatch(BaseModel):
    value: str | None = None
    quote: str | None = None
    confirm: bool = False


class IntFieldPatch(BaseModel):
    value: int | None = None
    quote: str | None = None
    confirm: bool = False


class PeriodFieldPatch(BaseModel):
    value: Literal["per_auth", "per_week"] | None = None
    quote: str | None = None
    confirm: bool = False


class LinePatch(BaseModel):
    cpt_code: TextFieldPatch
    units_approved: IntFieldPatch
    period: PeriodFieldPatch


class AuthorizationPatch(BaseModel):
    """Partial edit of a draft. `confirm` lists evidence paths to mark reviewed.

    Paths: "patient_ref", "payer", "auth_number", "start_date", "end_date",
    "lines[0].cpt_code", ...
    """

    patient_ref: TextFieldPatch | None = None
    payer: TextFieldPatch | None = None
    auth_number: TextFieldPatch | None = None
    start_date: TextFieldPatch | None = None
    end_date: TextFieldPatch | None = None
    supersedes_id: uuid.UUID | None = None
    lines: list[LinePatch] | None = None
    confirm: list[str] = Field(default_factory=list)
