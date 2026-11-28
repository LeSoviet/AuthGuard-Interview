"""Fixture extractor: replays committed fixture letters (library + golden).

E2E and offline development run with EXTRACTOR=fake: no Groq quota is spent
and every fixture letter yields the exact expected fields and quotes, so quote
verification behaves like the real flow (hard rule 11: refuses production).
"""

from __future__ import annotations

from app.extraction.provider import (
    ExtractedField,
    ExtractedLine,
    ExtractedPayload,
    Period,
    PeriodField,
    UnitsField,
)
from app.extraction.verify import normalize
from app.samples.library import LibraryCase, case_for_text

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


def _units(value: int, quote: str | None) -> UnitsField:
    return UnitsField(value=value, quote=quote)


def _period(value: str, quote: str | None) -> PeriodField:
    return PeriodField(value=Period(value), quote=quote)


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
                units_approved=_units(40, _GOLDEN_LINE_97153_QUOTE),
                period=_period("per_week", "40 units per week"),
            ),
            ExtractedLine(
                cpt_code=_field("97155", _GOLDEN_LINE_97155_QUOTE),
                units_approved=_units(100, _GOLDEN_LINE_97155_QUOTE),
                period=_period("per_auth", "100 units per authorization"),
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


def _case_payload(case: LibraryCase) -> ExtractedPayload:
    expected = case.expected
    quotes = case.quotes

    def line(index: int) -> ExtractedLine:
        expected_line = expected["lines"][index]
        line_quote = quotes.get("lines", [])[index] if quotes.get("lines") else {}
        return ExtractedLine(
            cpt_code=_field(expected_line["cpt_code"], line_quote.get("cpt_code")),
            units_approved=_units(
                expected_line["units_approved"], line_quote.get("units_approved")
            ),
            period=_period(expected_line["period"], line_quote.get("period")),
        )

    return ExtractedPayload(
        patient_ref=_field(expected["patient_ref"], quotes.get("patient_ref")),
        payer=_field(expected["payer"], quotes.get("payer")),
        auth_number=_field(expected["auth_number"], quotes.get("auth_number")),
        start_date=_field(expected["start_date"], quotes.get("start_date")),
        end_date=_field(expected["end_date"], quotes.get("end_date")),
        lines=[line(index) for index in range(len(expected["lines"]))],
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
        case = case_for_text(text)
        if case is not None:
            return _case_payload(case)
        return empty_payload()
