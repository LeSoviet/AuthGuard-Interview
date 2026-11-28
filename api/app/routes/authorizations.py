"""Review screen API: GET / PATCH /api/authorizations/{id} and approve.

Only the workspace that owns a draft can see or edit it (every query filters by
workspace_id, AGENTS.md hard rule 3). Approvals and edits write audit events
with IDs and field names only (rule 7).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.audit import record_audit_event
from app.db.models.prior_auth import AuthorizationPeriod, PriorAuth, PriorAuthLine, PriorAuthStatus
from app.db.session import SessionDep
from app.dependencies import WorkspaceDep
from app.extraction import drafting
from app.schemas.extraction import AuthorizationPatch, DraftAuthorization

router = APIRouter(prefix="/authorizations", tags=["authorizations"])


async def _get_owned_draft(
    session: SessionDep,
    workspace_id: uuid.UUID,
    auth_id: uuid.UUID,
) -> PriorAuth:
    draft = await session.scalar(
        select(PriorAuth)
        .options(selectinload(PriorAuth.lines))
        .where(PriorAuth.id == auth_id, PriorAuth.workspace_id == workspace_id)
    )
    if draft is None:
        raise HTTPException(status_code=404, detail="authorization_not_found")
    return draft


def _draft_response(draft: PriorAuth) -> DraftAuthorization:
    return drafting.build_response(
        auth_id=draft.id,
        status=draft.status.value,
        data=draft.extraction or {},
        source_text=draft.source_text or "",
    )


@router.get("/{auth_id}")
async def get_authorization(
    auth_id: uuid.UUID,
    workspace: WorkspaceDep,
    session: SessionDep,
) -> DraftAuthorization:
    draft = await _get_owned_draft(session, workspace.id, auth_id)
    return _draft_response(draft)


@router.patch("/{auth_id}")
async def patch_authorization(
    auth_id: uuid.UUID,
    body: AuthorizationPatch,
    workspace: WorkspaceDep,
    session: SessionDep,
) -> DraftAuthorization:
    draft = await _get_owned_draft(session, workspace.id, auth_id)
    if draft.status is not PriorAuthStatus.draft:
        raise HTTPException(status_code=409, detail="authorization_not_editable")
    data = dict(draft.extraction or {})
    try:
        values = drafting.apply_patch(data, body)
    except ValueError as error:
        raise HTTPException(
            status_code=422, detail={"error": "invalid_confirm_path", "message": str(error)}
        ) from error
    draft.patient_ref = values["patient_ref"]
    draft.payer = values["payer"]
    draft.auth_number = values["auth_number"]
    draft.start_date = values["start_date"]
    draft.end_date = values["end_date"]
    if body.lines is not None:
        draft.lines = [
            PriorAuthLine(
                cpt_code=line["cpt_code"],
                units_approved=line["units_approved"],
                period=AuthorizationPeriod(line["period"]) if line["period"] else None,
            )
            for line in values["lines"]
        ]
    draft.extraction = data
    await session.flush()

    # Every approval or edit writes an audit event: IDs and field names only
    # (AGENTS.md hard rule 7), never the edited values.
    edited_fields = [
        key
        for key, patch in (
            ("patient_ref", body.patient_ref),
            ("payer", body.payer),
            ("auth_number", body.auth_number),
            ("start_date", body.start_date),
            ("end_date", body.end_date),
        )
        if patch is not None
    ]
    if body.lines is not None:
        edited_fields.extend(f"lines[{index}]" for index in range(len(body.lines)))
    edited_fields.extend(body.confirm)
    if edited_fields:
        await record_audit_event(
            session,
            workspace_id=workspace.id,
            action="edit_prior_auth",
            entity_type="prior_auth",
            entity_id=draft.id,
            field_names=edited_fields,
        )
    return _draft_response(draft)


@router.post("/{auth_id}/approve")
async def approve_authorization(
    auth_id: uuid.UUID,
    workspace: WorkspaceDep,
    session: SessionDep,
) -> DraftAuthorization:
    draft = await _get_owned_draft(session, workspace.id, auth_id)
    if draft.status is PriorAuthStatus.approved:
        raise HTTPException(status_code=409, detail="already_approved")
    data = draft.extraction or {}
    missing = drafting.missing_required_fields(data)
    if missing:
        raise HTTPException(
            status_code=422, detail={"error": "incomplete_authorization", "missing_fields": missing}
        )
    draft.status = PriorAuthStatus.approved
    draft.approved_at = datetime.now(tz=UTC)
    field_names = [
        *drafting.REQUIRED_FIELD_PATHS,
        *(f"lines[{i}]" for i in range(len(draft.lines))),
    ]
    await record_audit_event(
        session,
        workspace_id=workspace.id,
        action="approve_prior_auth",
        entity_type="prior_auth",
        entity_id=draft.id,
        field_names=field_names,
    )
    return _draft_response(draft)
