"""POST /api/checks: an uploaded CSV is one self-contained session history.

Approved authorizations and payer configs feed the pure rules engine
(app.rules.engine). Results are persisted so the run is auditable later.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.models.check_run import CheckRun as CheckRunModel
from app.db.models.check_run import TherapySession
from app.db.models.payer_config import PayerConfig
from app.db.models.prior_auth import PriorAuth, PriorAuthStatus
from app.db.session import SessionDep
from app.dependencies import WorkspaceDep
from app.rules.engine import (
    AuthorizationSnapshot,
    LineSnapshot,
    PayerConfigSnapshot,
    SessionRecord,
    evaluate_sessions,
)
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
    parsed = [_parse_row(row_index, raw) for row_index, raw in enumerate(reader, start=2)]
    rows = [row for row, _ in parsed if row is not None]
    errors = [error for _, error in parsed if error is not None]
    return rows, errors


def _authorization_snapshot(auth: PriorAuth) -> AuthorizationSnapshot:
    return AuthorizationSnapshot(
        id=str(auth.id),
        patient_ref=auth.patient_ref or "",
        payer=auth.payer or "",
        start_date=auth.start_date or date.min,
        end_date=auth.end_date or date.max,
        approved_at=(auth.approved_at or auth.created_at).isoformat(),
        lines=[
            LineSnapshot(
                cpt_code=line.cpt_code or "",
                units_approved=line.units_approved or 0,
                period=line.period.value if line.period else "",
            )
            for line in auth.lines
        ],
    )


def _payer_config_snapshot(config: PayerConfig) -> PayerConfigSnapshot:
    return PayerConfigSnapshot(
        payer=config.payer,
        cpt_code=config.cpt_code,
        daily_max_units=config.daily_max_units,
        rounding_min_remainder=config.rounding_min_remainder,
    )


def _session_record(row: CsvRow) -> SessionRecord:
    return SessionRecord(
        row_number=row.row_number,
        patient_ref=row.patient_ref,
        payer=row.payer,
        cpt_code=row.cpt_code,
        date=row.session_date,
        minutes=row.minutes,
        provider_role=row.provider_role,
        supervisor_ref=row.supervisor_ref,
        note_signed=row.note_signed,
    )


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
    approved = (
        await session.scalars(
            select(PriorAuth)
            .options(selectinload(PriorAuth.lines))
            .where(
                PriorAuth.workspace_id == workspace.id,
                PriorAuth.status == PriorAuthStatus.approved,
            )
        )
    ).all()
    authorizations = [_authorization_snapshot(auth) for auth in approved]
    payer_configs = [
        _payer_config_snapshot(config)
        for config in (await session.scalars(select(PayerConfig))).all()
    ]
    checks = evaluate_sessions(
        [_session_record(row) for row in rows], authorizations, payer_configs
    )

    run = CheckRunModel(workspace_id=workspace.id)
    session.add(run)
    await session.flush()

    results: list[CheckRowResult] = []
    for row, check in zip(rows, checks, strict=True):
        result = CheckRowResult(
            row_number=row.row_number,
            patient_ref=row.patient_ref,
            payer=row.payer,
            cpt_code=row.cpt_code,
            date=row.session_date,
            minutes=row.minutes,
            units=check.units,
            result=check.outcome,
            rules=[result_2.rule_id for result_2 in check.results],
            reasons=[
                RuleReason(rule=result_2.rule_id, message=result_2.message)
                for result_2 in check.results
            ],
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
                units=check.units,
                result=check.outcome.value,
                reasons=[reason.model_dump() for reason in result.reasons],
            )
        )
    return CheckRun(id=run.id, results=results)
