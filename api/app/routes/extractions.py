"""POST /api/extractions: letter text in, a reviewable draft out.

Quota (402 quota_exceeded, 429 daily cap) is enforced by lane C in phase 1 with
the reserve/commit/release ledger; the stub below always succeeds so the web
lane has realistic data.
"""

from fastapi import APIRouter

from app.db.models.prior_auth import AuthorizationPeriod, PriorAuth, PriorAuthLine, PriorAuthStatus
from app.db.session import SessionDep
from app.dependencies import ExtractorDep, WorkspaceDep
from app.extraction import drafting
from app.schemas.extraction import DraftAuthorization, ExtractionRequest

router = APIRouter(tags=["extractions"])


@router.post("/extractions", status_code=201)
async def create_extraction(
    body: ExtractionRequest,
    workspace: WorkspaceDep,
    session: SessionDep,
    extractor: ExtractorDep,
) -> DraftAuthorization:
    # TODO(lane B/C, phase 1): reserve usage before the model call (402/429 when
    # over quota or daily cap), commit on success, release on failure.
    payload = await extractor.extract(body.text)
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
    return drafting.build_response(
        auth_id=draft.id,
        status=draft.status.value,
        data=draft.extraction or {},
        source_text=body.text,
    )
