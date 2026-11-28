"""Fixture extractor: returns known payloads for committed sample letters.

E2E and offline development run with EXTRACTOR=fake so no Groq quota is spent
(AGENTS.md hard rule 11: refuses to construct under APP_ENV=production).
"""

from __future__ import annotations

from app.extraction.provider import ExtractedField, ExtractedLine, ExtractedPayload
from app.extraction.verify import normalize

_GOLDEN_AUTH_NUMBER = "AU-2026-441707"

_GOLDEN_HEADER = "Sunrise Health - Behavioral Health Network"
_GOLDEN_PATIENT_QUOTE = "Patient reference: PT-1001"
_GOLDEN_AUTH_QUOTE = f"Authorization number: {_GOLDEN_AUTH_NUMBER}"
_GOLDEN_PERIOD_QUOTE = "Coverage period: 2026-09-01 through 2027-02-28"
_GOLDEN_LINE_97153_QUOTE = "CPT 97153 (Adaptive Behavior Treatment by Protocol): 40 units per week"
_GOLDEN_LINE_97155_QUOTE = (
    "CPT 97155 (Adaptive Behavior Treatment with Family): 100 units per authorization"
)


def _field(value: str | int | None, quote: str | None) -> ExtractedField:
    return ExtractedField(value=value, quote=quote)


def _null_field() -> ExtractedField:
    return ExtractedField(value=None, quote=None)


def golden_payload() -> ExtractedPayload:
    """Return the golden demo letter, fully extracted."""
    return ExtractedPayload(
        patient_ref=_field("PT-1001", _GOLDEN_PATIENT_QUOTE),
        payer=_field("Sunrise Health", _GOLDEN_HEADER),
        auth_number=_field(_GOLDEN_AUTH_NUMBER, _GOLDEN_AUTH_QUOTE),
        start_date=_field("2026-09-01", _GOLDEN_PERIOD_QUOTE),
        end_date=_field("2027-02-28", _GOLDEN_PERIOD_QUOTE),
        lines=[
            ExtractedLine(
                cpt_code=_field("97153", _GOLDEN_LINE_97153_QUOTE),
                units_approved=_field(40, _GOLDEN_LINE_97153_QUOTE),
                period=_field("per_week", "40 units per week"),
            ),
            ExtractedLine(
                cpt_code=_field("97155", _GOLDEN_LINE_97155_QUOTE),
                units_approved=_field(100, _GOLDEN_LINE_97155_QUOTE),
                period=_field("per_auth", "100 units per authorization"),
            ),
        ],
    )


def empty_payload() -> ExtractedPayload:
    """Nothing recognized: every value null, never guessed."""
    return ExtractedPayload(
        patient_ref=_null_field(),
        payer=_null_field(),
        auth_number=_null_field(),
        start_date=_null_field(),
        end_date=_null_field(),
        lines=[],
    )


class FakeExtractor:
    def __init__(self, *, app_env: str) -> None:
        # Hard rule 11: the fake extractor must refuse to run in production.
        if app_env == "production":
            message = "FakeExtractor refuses to run in production."
            raise RuntimeError(message)
        self._golden_marker = normalize(_GOLDEN_AUTH_NUMBER)

    async def extract(self, text: str) -> ExtractedPayload:
        # "EXTRACTOR=fake returns fixtures for the sample letters" (PLAN.md, Testing).
        if self._golden_marker in normalize(text):
            return golden_payload()
        return empty_payload()
