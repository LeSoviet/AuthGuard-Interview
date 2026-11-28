"""GET /api/me: plan and quota snapshot for the workspace."""

from fastapi import APIRouter

from app.billing import limit_for_plan
from app.dependencies import WorkspaceDep
from app.schemas.common import Plan
from app.schemas.me import MeResponse

router = APIRouter(tags=["me"])


@router.get("/me")
async def get_me(workspace: WorkspaceDep) -> MeResponse:
    # TODO(lane C, phase 1): plan comes from the subscription row (webhook only,
    # hard rule 6) and usage counts reserved + committed usage events.
    return MeResponse(
        workspace_id=workspace.id,
        plan=Plan.free,
        usage=0,
        limit=limit_for_plan(Plan.free),
    )
