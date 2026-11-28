"""Draft assembling: payload -> columns, jsonb evidence and API responses.

Pure helpers shared by the extraction, authorizations and approve routes. The
stored `extraction` jsonb keeps {value, quote, confirmed} per field; verification
flags and the final Evidence shapes are recomputed on read so edits can never
leave stale flags.
"""

import re
import uuid
from datetime import date
from typing import Any, Literal, NoReturn, TypedDict, cast

from app.extraction.provider import ExtractedPayload
from app.extraction.verify import quote_matches_source, value_in_quote
from app.schemas.common import Evidence
from app.schemas.extraction import AuthorizationPatch, DraftAuthorization, LineEvidence

DraftStatus = Literal["draft", "approved", "superseded"]


class EvidenceData(TypedDict):
    """JSONB evidence shape for one field."""

    value: str | int | None
    quote: str | None
    confirmed: bool


def parse_date_value(value: str | int | None) -> date | None:
    """Parse ISO dates from model strings; anything else stays null (never guess)."""
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def parse_units_value(value: str | int | None) -> int | None:
    return value if isinstance(value, int) else None


class DraftLineValues(TypedDict):
    cpt_code: str | None
    units_approved: int | None
    period: str | None


class DraftValues(TypedDict):
    """Typed column values for a PriorAuth draft built from an extraction."""

    patient_ref: str | None
    payer: str | None
    auth_number: str | None
    start_date: date | None
    end_date: date | None
    lines: list[DraftLineValues]


def parse_draft_values(payload: ExtractedPayload) -> DraftValues:
    """Project the raw payload into draft column values; nothing is ever guessed."""
    lines: list[DraftLineValues] = [
        {
            "cpt_code": _as_str(line.cpt_code.value),
            "units_approved": parse_units_value(line.units_approved.value),
            "period": _as_period(line.period.value),
        }
        for line in payload.lines
    ]
    return {
        "patient_ref": _as_str(payload.patient_ref.value),
        "payer": _as_str(payload.payer.value),
        "auth_number": _as_str(payload.auth_number.value),
        "start_date": parse_date_value(payload.start_date.value),
        "end_date": parse_date_value(payload.end_date.value),
        "lines": lines,
    }


def _as_str(value: str | int | None) -> str | None:
    return value if isinstance(value, str) or value is None else str(value)


def _as_period(value: str | int | None) -> str | None:
    if value not in ("per_auth", "per_week"):
        return None
    return str(value)


def extract_data_from_payload(payload: ExtractedPayload) -> dict[str, Any]:
    """Return the jsonb serialization for the prior_auth extraction column."""
    lines = [
        {
            "cpt_code": {"value": line.cpt_code.value, "quote": line.cpt_code.quote},
            "units_approved": {
                "value": line.units_approved.value,
                "quote": line.units_approved.quote,
            },
            "period": {"value": line.period.value, "quote": line.period.quote},
        }
        for line in payload.lines
    ]
    return {
        "patient_ref": {"value": payload.patient_ref.value, "quote": payload.patient_ref.quote},
        "payer": {"value": payload.payer.value, "quote": payload.payer.quote},
        "auth_number": {
            "value": payload.auth_number.value,
            "quote": payload.auth_number.quote,
        },
        "start_date": {"value": payload.start_date.value, "quote": payload.start_date.quote},
        "end_date": {"value": payload.end_date.value, "quote": payload.end_date.quote},
        "lines": lines,
    }


def _verified_flagged(
    value: str | int | None,
    quote: str | None,
    *,
    confirmed: bool,
    source: str,
    value_must_be_in_quote: bool,
) -> tuple[bool, bool]:
    verified = quote_matches_source(quote, source) and (
        not value_must_be_in_quote or bool(value_in_quote(value, quote))
    )
    return verified, value is not None and not verified and not confirmed


def _str_field(data: dict[str, Any], source: str, *, literal_value: bool) -> Evidence[str]:
    """Build string evidence: a non-string stored value is refused (typed by column)."""
    raw_value: str | int | None = data.get("value")
    value = raw_value if isinstance(raw_value, str) else None
    verified, flagged = _verified_flagged(
        value,
        data.get("quote"),
        confirmed=bool(data.get("confirmed", False)),
        source=source,
        value_must_be_in_quote=literal_value,
    )
    return Evidence[str](value=value, quote=data.get("quote"), verified=verified, flagged=flagged)


def _date_field(data: dict[str, Any], source: str) -> Evidence[date]:
    """Build date evidence: the quote must exist in the letter; dates are normalized."""
    verified, flagged = _verified_flagged(
        data.get("value"),
        data.get("quote"),
        confirmed=bool(data.get("confirmed", False)),
        source=source,
        value_must_be_in_quote=False,
    )
    return Evidence[date](
        value=parse_date_value(data.get("value")),
        quote=data.get("quote"),
        verified=verified,
        flagged=flagged,
    )


def _int_field(data: dict[str, Any], source: str) -> Evidence[int]:
    """Build units evidence: the value must be the exact number found in the letter."""
    verified, flagged = _verified_flagged(
        data.get("value"),
        data.get("quote"),
        confirmed=bool(data.get("confirmed", False)),
        source=source,
        value_must_be_in_quote=True,
    )
    return Evidence[int](
        value=parse_units_value(data.get("value")),
        quote=data.get("quote"),
        verified=verified,
        flagged=flagged,
    )


def _period_field(data: dict[str, Any], source: str) -> Evidence[str]:
    """Build period evidence with the semantic mapping (per week -> per_week).

    The value itself is not required to appear verbatim inside the quote.
    """
    raw_value: str | int | None = data.get("value")
    value = str(raw_value) if raw_value in ("per_auth", "per_week") else None
    verified, flagged = _verified_flagged(
        value,
        data.get("quote"),
        confirmed=bool(data.get("confirmed", False)),
        source=source,
        value_must_be_in_quote=False,
    )
    return Evidence[str](value=value, quote=data.get("quote"), verified=verified, flagged=flagged)


def build_response(
    *,
    auth_id: uuid.UUID,
    status: str,
    data: dict[str, Any],
    source_text: str,
) -> DraftAuthorization:
    """Rebuild the API shape from stored evidence; verification is recomputed."""
    lines: list[dict[str, Any]] = data.get("lines", [])
    return DraftAuthorization(
        id=auth_id,
        status=cast("DraftStatus", status),
        patient_ref=_str_field(data.get("patient_ref", {}), source_text, literal_value=True),
        payer=_str_field(data.get("payer", {}), source_text, literal_value=True),
        auth_number=_str_field(data.get("auth_number", {}), source_text, literal_value=True),
        start_date=_date_field(data.get("start_date", {}), source_text),
        end_date=_date_field(data.get("end_date", {}), source_text),
        lines=[
            LineEvidence(
                cpt_code=_str_field(line.get("cpt_code", {}), source_text, literal_value=True),
                units_approved=_int_field(line.get("units_approved", {}), source_text),
                period=_period_field(line.get("period", {}), source_text),
            )
            for line in lines
        ],
    )


REQUIRED_FIELD_PATHS = ("patient_ref", "payer", "auth_number", "start_date", "end_date")


def missing_required_fields(data: dict[str, Any]) -> list[str]:
    """Draft fields are nullable; approval requires them (PLAN.md, Tables)."""
    missing = [path for path in REQUIRED_FIELD_PATHS if data.get(path, {}).get("value") is None]
    lines: list[dict[str, Any]] = data.get("lines", [])
    if not lines:
        missing.append("lines")
        return missing
    missing.extend(
        f"lines[{index}].{key}"
        for index, line in enumerate(lines)
        for key in ("cpt_code", "units_approved", "period")
        if line.get(key, {}).get("value") is None
    )
    return missing


def apply_patch(data: dict[str, Any], patch: AuthorizationPatch) -> DraftValues:
    """Apply manual edits to the stored evidence and recompute column values.

    Setting a value explicitly also counts as human confirmation; `confirm`
    covers fields whose evidence stays as-is.
    """
    field_entries: dict[str, Any] = {
        "patient_ref": patch.patient_ref,
        "payer": patch.payer,
        "auth_number": patch.auth_number,
        "start_date": patch.start_date,
        "end_date": patch.end_date,
    }
    for key, field_patch in field_entries.items():
        if field_patch is None:
            continue
        confirmed = field_patch.confirm or field_patch.value is not None
        data[key] = {"value": field_patch.value, "quote": field_patch.quote, "confirmed": confirmed}
    if patch.lines is not None:
        data["lines"] = [
            {
                "cpt_code": {"value": line.cpt_code.value, "quote": line.cpt_code.quote},
                "units_approved": {
                    "value": line.units_approved.value,
                    "quote": line.units_approved.quote,
                },
                "period": {"value": line.period.value, "quote": line.period.quote},
            }
            for line in patch.lines
        ]
    for path in patch.confirm:
        _mark_confirmed(data, path)
    return recompute_draft_values(data)


def recompute_draft_values(data: dict[str, Any]) -> DraftValues:
    """Column values straight from the evidence jsonb (single source of truth)."""
    return {
        "patient_ref": _as_str(data.get("patient_ref", {}).get("value")),
        "payer": _as_str(data.get("payer", {}).get("value")),
        "auth_number": _as_str(data.get("auth_number", {}).get("value")),
        "start_date": parse_date_value(data.get("start_date", {}).get("value")),
        "end_date": parse_date_value(data.get("end_date", {}).get("value")),
        "lines": [
            DraftLineValues(
                cpt_code=_as_str(line.get("cpt_code", {}).get("value")),
                units_approved=parse_units_value(line.get("units_approved", {}).get("value")),
                period=_as_period(line.get("period", {}).get("value")),
            )
            for line in data.get("lines", [])
        ],
    }


_LINE_CONFIRM_PATH = re.compile(r"^lines\[(\d+)\]\.(cpt_code|units_approved|period)$")


def _mark_confirmed(data: dict[str, Any], path: str) -> None:
    if "lines" not in path:
        if path not in data:
            _raise_unknown_path(path)
        data[path]["confirmed"] = True
        return
    match = _LINE_CONFIRM_PATH.match(path)
    if match is None:
        _raise_unknown_path(path)
    line = data.get("lines", [])[int(match[1])]
    key = match[2]
    if key not in line:
        _raise_unknown_path(path)
    line[key]["confirmed"] = True


def _raise_unknown_path(path: str) -> NoReturn:
    message = f"unknown field path: {path}"
    raise ValueError(message)
