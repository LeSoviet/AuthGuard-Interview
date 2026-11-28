"""Extraction providers.

The model extracts; it never decides. Every value comes back with the quote it
came from, and code verifies the quote against the letter (app/extraction/verify.py)
before anything is marked reviewed.
"""

from __future__ import annotations

import enum
from typing import Protocol

from pydantic import BaseModel, ConfigDict

ExtractedValue = str | int | None


class ExtractedField(BaseModel):
    """One value plus the exact quote it was found in. Missing or ambiguous -> null."""

    # Field without defaults so the Groq strict JSON schema is flat.
    value: str | int | None
    quote: str | None


class ExtractedLine(BaseModel):
    model_config = ConfigDict(frozen=True)

    cpt_code: ExtractedField
    units_approved: ExtractedField
    period: ExtractedField


class ExtractedPayload(BaseModel):
    """Full extraction result, validated against Pydantic before any I/O."""

    model_config = ConfigDict(frozen=True)

    patient_ref: ExtractedField
    payer: ExtractedField
    auth_number: ExtractedField
    start_date: ExtractedField  # ISO date string; parsed by verify.py
    end_date: ExtractedField
    lines: list[ExtractedLine]


class Period(enum.StrEnum):
    per_auth = "per_auth"
    per_week = "per_week"


class Extractor(Protocol):
    """Common interface for the Groq extractor and the fake fixture extractor."""

    async def extract(self, text: str) -> ExtractedPayload:
        """Extract structured fields from untrusted letter text.

        Never raises on missing data: missing or ambiguous values are null.
        """
        ...
