"""Stripe checkout and portal stubs. Lane C (phase 1) implements the real flow.

Checkout contract (PLAN.md, Billing): lock the workspace, create or reuse the
Stripe customer, create a mode=subscription session; already active -> portal.
The success page only ever polls /api/me; access comes from the subscription
row the webhook writes, never from the redirect (hard rule 6).
"""

from fastapi import APIRouter, HTTPException

from app.dependencies import WorkspaceDep
from app.schemas.billing import CheckoutResponse, PortalResponse

router = APIRouter(prefix="/billing", tags=["billing"])


@router.post("/checkout")
async def create_checkout_session(workspace: WorkspaceDep) -> CheckoutResponse:
    _ = workspace  # lane C: reservation of the customer happens for this workspace
    raise HTTPException(status_code=501, detail="billing implemented in phase 1 (lane C)")


@router.post("/portal")
async def create_portal_session(workspace: WorkspaceDep) -> PortalResponse:
    _ = workspace
    raise HTTPException(status_code=501, detail="billing portal implemented in phase 1 (lane C)")
