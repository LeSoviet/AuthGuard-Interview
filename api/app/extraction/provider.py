"""Extraction providers.

The model extracts; it never decides. Every value comes back with the quote it
came from, and code verifies the quote against the letter (app/extraction/verify.py)
before anything is marked reviewed.
"""

from __future__ import annotations

import enum
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

ExtractedValue = str | int | None

_QUOTE_DESCRIPTION = (
    "Exact, contiguous text copied from the letter that contains this value. "
    "Never paraphrase, shorten with an ellipsis or add words."
)


class Period(enum.StrEnum):
    per_auth = "per_auth"
    per_week = "per_week"


class ExtractedField(BaseModel):
    """One value plus the exact quote it was found in. Missing or ambiguous -> null."""

    # Field without defaults so the Groq strict JSON schema is flat.
    value: str | int | None
    quote: str | None = Field(description=_QUOTE_DESCRIPTION)


class UnitsField(BaseModel):
    """Units are integers: a numeric string would be dropped when the draft is built."""

    value: int | None = Field(
        description="Number of units approved in this line, as a JSON integer.",
    )
    quote: str | None = Field(description=_QUOTE_DESCRIPTION)


class PeriodField(BaseModel):
    """Billing bucket of one line; the schema pins the two values the rules accept."""

    value: Period | None = Field(
        description=(
            "per_week when the units are a weekly bucket, per_auth when they are "
            "one bucket for the whole authorization."
        ),
    )
    quote: str | None = Field(description=_QUOTE_DESCRIPTION)


class ExtractedLine(BaseModel):
    model_config = ConfigDict(frozen=True)

    cpt_code: ExtractedField = Field(
        description="Five-digit CPT code of the service line, as text.",
    )
    units_approved: UnitsField = Field(description="Units approved for this CPT code.")
    period: PeriodField = Field(description="Billing bucket of this service line.")


class ExtractedPayload(BaseModel):
    """Full extraction result, validated against Pydantic before any I/O."""

    model_config = ConfigDict(frozen=True)

    patient_ref: ExtractedField = Field(
        description="Patient reference or member identifier as printed. Never a patient name.",
    )
    payer: ExtractedField = Field(
        description=(
            "Primary payer organization named on the letterhead, without a network, "
            "plan, division or department descriptor and without parenthetical notes."
        ),
    )
    auth_number: ExtractedField = Field(
        description="Authorization number from the letter's authorization number line.",
    )
    start_date: ExtractedField = Field(
        description="First covered day as an ISO 8601 date (YYYY-MM-DD).",
    )
    end_date: ExtractedField = Field(
        description="Last covered day as an ISO 8601 date (YYYY-MM-DD).",
    )
    lines: list[ExtractedLine] = Field(
        description="One entry per CPT code with an approved unit count, in letter order.",
    )


class Extractor(Protocol):
    """Common interface for the Groq extractor and the fake fixture extractor."""

    async def extract(self, text: str) -> ExtractedPayload:
        """Extract structured fields from untrusted letter text.

        Never raises on missing data: missing or ambiguous values are null.
        """
        ...
