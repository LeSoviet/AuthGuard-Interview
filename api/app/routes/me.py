"""GET /api/me: plan and quota snapshot for the workspace.

The plan comes only from the subscription row the webhook writes (hard rule 6);
usage counts reserved + committed events of the current plan window.
"""

from fastapi import APIRouter

from app.billing import limit_for_plan, plan_for_workspace, usage_count
from app.db.session import SessionDep
from app.dependencies import WorkspaceDep
from app.schemas.me import MeResponse

router = APIRouter(tags=["me"])


@router.get("/me")
async def get_me(workspace: WorkspaceDep, session: SessionDep) -> MeResponse:
    plan = await plan_for_workspace(session, workspace.id)
    usage = await usage_count(session, workspace.id, plan)
    return MeResponse(
        workspace_id=workspace.id,
        plan=plan,
        usage=usage,
        limit=limit_for_plan(plan),
    )
