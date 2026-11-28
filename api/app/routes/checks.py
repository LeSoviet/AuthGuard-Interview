"""POST /api/checks: an uploaded CSV is one self-contained session history.

Phase 0 stub: rows are validated and persisted, but results come from the
golden fixtures so the web lane works with realistic data. Lane A replaces the
stub with the pure rules engine in phase 1.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date

from fastapi import APIRouter, HTTPException

from app.db.models.check_run import CheckRun as CheckRunModel
from app.db.models.check_run import TherapySession
from app.db.session import SessionDep
from app.dependencies import WorkspaceDep
from app.rules.types import CheckOutcome, RuleId
from app.samples.golden import golden_expected
from app.schemas.check import (
    CheckRequest,
    CheckRowResult,
    CheckRun,
    CsvRowError,
    RuleReason,
)

router = APIRouter(tags=["checks"])

_COLUMNS = (
    "patient_ref",
    "payer",
    "cpt_code",
    "date",
    "minutes",
    "provider_role",
    "supervisor_ref",
    "note_signed",
)


@dataclass(frozen=True)
class CsvRow:
    row_number: int
    patient_ref: str
    payer: str
    cpt_code: str
    session_date: date
    minutes: int
    provider_role: str
    supervisor_ref: str | None
    note_signed: bool


def _strip_values(raw: dict[str, str]) -> dict[str, str]:
    return {key: (raw.get(key) or "").strip() for key in _COLUMNS}


def _parse_required_fields(values: dict[str, str]) -> list[str]:
    return [
        f"{field} is required"
        for field in ("patient_ref", "payer", "cpt_code")
        if not values[field]
    ]


def _parse_date(values: dict[str, str], row_errors: list[str]) -> date | None:
    try:
        return date.fromisoformat(values["date"])
    except ValueError:
        row_errors.append("date must be YYYY-MM-DD")
        return None


def _parse_minutes(values: dict[str, str], row_errors: list[str]) -> int | None:
    try:
        minutes = int(values["minutes"])
    except ValueError:
        row_errors.append("minutes must be an integer")
        return None
    if minutes < 0:
        row_errors.append("minutes must be >= 0")
        return None
    return minutes


def _parse_note_signed(values: dict[str, str], row_errors: list[str]) -> bool | None:
    note_signed = values["note_signed"].casefold()
    if note_signed not in {"true", "false"}:
        row_errors.append("note_signed must be true or false")
        return None
    return note_signed == "true"


def _parse_row(row_index: int, raw: dict[str, str]) -> tuple[CsvRow | None, CsvRowError | None]:
    values = _strip_values(raw)
    row_errors = _parse_required_fields(values)
    session_date = _parse_date(values, row_errors)
    minutes = _parse_minutes(values, row_errors)
    note_signed = _parse_note_signed(values, row_errors)
    if row_errors:
        return None, CsvRowError(row=row_index, message="; ".join(row_errors))
    return (
        CsvRow(
            row_number=row_index - 1,
            patient_ref=values["patient_ref"],
            payer=values["payer"],
            cpt_code=values["cpt_code"],
            session_date=session_date or date.min,
            minutes=minutes or 0,
            provider_role=values["provider_role"],
            supervisor_ref=values["supervisor_ref"] or None,
            note_signed=bool(note_signed),
        ),
        None,
    )


def _parse_csv(text: str) -> tuple[list[CsvRow], list[CsvRowError]]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or tuple(reader.fieldnames) != _COLUMNS:
        header = ",".join(_COLUMNS)
        return [], [CsvRowError(row=1, message=f"expected header: {header}")]
    rows: list[CsvRow] = []
    errors: list[CsvRowError] = []
    parsed = [_parse_row(row_index, raw) for row_index, raw in enumerate(reader, start=2)]
    rows = [row for row, _ in parsed if row is not None]
    errors = [error for _, error in parsed if error is not None]
    return rows, errors


def _fixture_reasons(raw: list[dict[str, object]]) -> list[RuleReason]:
    """Rebuild reason DTOs from stored/stub data."""
    return [
        RuleReason(rule=RuleId(str(reason["rule"])), message=str(reason["message"]))
        for reason in raw
    ]


@router.post("/checks", status_code=201)
async def create_check(
    body: CheckRequest,
    workspace: WorkspaceDep,
    session: SessionDep,
) -> CheckRun:
    rows, errors = _parse_csv(body.csv)
    if errors:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "invalid_csv",
                "errors": [error.model_dump() for error in errors],
            },
        )
    # TODO(lane A, phase 1): replace this stub with the pure rules engine
    # (app.rules.engine.evaluate_sessions) over this self-contained history.
    # Phase 0: golden expected results so the web lane has realistic data.
    expected_rows = golden_expected()["rows"]
    run = CheckRunModel(workspace_id=workspace.id)
    session.add(run)
    await session.flush()
    results: list[CheckRowResult] = []
    for row, expected in zip(rows, expected_rows, strict=False):
        result = CheckRowResult(
            row_number=row.row_number,
            patient_ref=row.patient_ref,
            payer=row.payer,
            cpt_code=row.cpt_code,
            date=row.session_date,
            minutes=row.minutes,
            units=int(expected["units"]),
            result=CheckOutcome(str(expected["result"])),
            rules=[RuleId(rule_id) for rule_id in expected["rules"]],
            reasons=_fixture_reasons(expected["reasons"]),
        )
        results.append(result)
        session.add(
            TherapySession(
                check_run_id=run.id,
                row_number=row.row_number,
                patient_ref=row.patient_ref,
                payer=row.payer,
                cpt_code=row.cpt_code,
                session_date=row.session_date,
                minutes=row.minutes,
                provider_role=row.provider_role,
                supervisor_ref=row.supervisor_ref,
                note_signed=row.note_signed,
                units=result.units,
                result=result.result.value,
                reasons=[reason.model_dump() for reason in result.reasons],
            )
        )
    return CheckRun(id=run.id, results=results)
