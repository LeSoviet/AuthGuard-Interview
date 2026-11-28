"""POST /api/extractions: letter text in, a reviewable draft out.

Quota is atomic and honest (PLAN.md, Billing): reserve with a short workspace
lock, release if the model fails, commit on success. Free = 20 lifetime, Pro =
100 per period; the workspace daily cap guards the Groq rate limits.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.billing import (
    DailyCapExceededError,
    QuotaExceededError,
    commit_usage,
    release_usage,
    reserve_usage,
)
from app.db.models.prior_auth import AuthorizationPeriod, PriorAuth, PriorAuthLine, PriorAuthStatus
from app.db.session import SessionDep
from app.dependencies import ExtractorDep, SettingsDep, WorkspaceDep
from app.extraction import drafting
from app.schemas.extraction import DraftAuthorization, ExtractionRequest

router = APIRouter(tags=["extractions"])


@router.post("/extractions", status_code=201)
async def create_extraction(
    body: ExtractionRequest,
    workspace: WorkspaceDep,
    session: SessionDep,
    extractor: ExtractorDep,
    settings: SettingsDep,
) -> DraftAuthorization:
    try:
        # Short transaction: the workspace row lock is held only until commit.
        reservation = await reserve_usage(
            session, workspace.id, daily_cap=settings.daily_extraction_cap
        )
        await session.commit()
    except QuotaExceededError as error:
        raise HTTPException(
            status_code=402,
            detail={
                "error": "quota_exceeded",
                "plan": error.plan.value,
                "usage": error.usage,
                "limit": error.limit,
            },
        ) from error
    except DailyCapExceededError as error:
        raise HTTPException(status_code=429, detail={"error": "daily_cap_exceeded"}) from error

    try:
        payload = await extractor.extract(body.text)
    except Exception as error:
        # The reservation was already persisted: release it so failures are free.
        await release_usage(session, reservation)
        await session.commit()
        raise HTTPException(status_code=503, detail="extraction_unavailable") from error

    try:
        values = drafting.parse_draft_values(payload)
        draft = PriorAuth(
            workspace_id=workspace.id,
            status=PriorAuthStatus.draft,
            patient_ref=values["patient_ref"],
            payer=values["payer"],
            auth_number=values["auth_number"],
            start_date=values["start_date"],
            end_date=values["end_date"],
            source_text=body.text,
            extraction=drafting.extract_data_from_payload(payload),
        )
        draft.lines = [
            PriorAuthLine(
                cpt_code=line["cpt_code"],
                units_approved=line["units_approved"],
                period=AuthorizationPeriod(line["period"]) if line["period"] else None,
            )
            for line in values["lines"]
        ]
        session.add(draft)
        await session.flush()
    except Exception as error:
        # Draft persistence failed: the user must not be charged (fail-closed).
        await release_usage(session, reservation)
        await session.commit()
        raise HTTPException(status_code=503, detail="draft_persist_failed") from error

    await commit_usage(session, reservation)
    return drafting.build_response(
        auth_id=draft.id,
        status=draft.status.value,
        data=draft.extraction or {},
        source_text=body.text,
    )
