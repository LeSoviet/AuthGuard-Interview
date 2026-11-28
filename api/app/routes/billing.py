"""Stripe checkout and billing portal.

Checkout: reuse or create the Stripe customer for the workspace, then a
mode=subscription session. A workspace already on Pro goes to the portal
instead (hard rule 6: paid access comes from the subscription row, never from
the redirect).
"""

from fastapi import APIRouter, HTTPException, Request

from app.billing import plan_for_workspace
from app.billing.gateway import RealStripeGateway
from app.db.session import SessionDep
from app.dependencies import WorkspaceDep
from app.schemas.billing import CheckoutResponse, PortalResponse

router = APIRouter(prefix="/billing", tags=["billing"])


def _gateway(request: Request) -> RealStripeGateway | None:
    return getattr(request.app.state, "stripe_gateway", None)


@router.post("/checkout")
async def create_checkout_session(
    request: Request,
    workspace: WorkspaceDep,
    session: SessionDep,
) -> CheckoutResponse:
    settings = request.app.state.settings
    gateway = _gateway(request)
    if gateway is None or settings.stripe_price_id is None:
        raise HTTPException(status_code=501, detail="stripe_not_configured")

    plan = await plan_for_workspace(session, workspace.id)
    if plan.value == "pro":
        # Already active: the portal is the only sensible destination.
        return CheckoutResponse(
            url=_portal_url(gateway, workspace.stripe_customer_id, settings.app_url)
        )

    customer_id = workspace.stripe_customer_id
    if customer_id is None:
        customer_id = gateway.create_customer(workspace_id=str(workspace.id))
        workspace.stripe_customer_id = customer_id
    url = gateway.create_checkout_session(
        customer_id=customer_id,
        price_id=settings.stripe_price_id,
        workspace_id=str(workspace.id),
        success_url=f"{settings.app_url}/billing/success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{settings.app_url}/pricing",
    )
    return CheckoutResponse(url=url)


@router.post("/portal")
async def create_portal_session(
    request: Request,
    workspace: WorkspaceDep,
) -> PortalResponse:
    settings = request.app.state.settings
    gateway = _gateway(request)
    if gateway is None:
        raise HTTPException(status_code=501, detail="stripe_not_configured")
    if workspace.stripe_customer_id is None:
        raise HTTPException(status_code=409, detail="no_customer")
    return PortalResponse(url=_portal_url(gateway, workspace.stripe_customer_id, settings.app_url))


def _portal_url(gateway, customer_id: str | None, app_url: str) -> str:  # noqa: ANN001
    if customer_id is None:
        raise HTTPException(status_code=409, detail="no_customer")
    return gateway.create_portal_session(
        customer_id=customer_id,
        return_url=f"{app_url}/pricing",
    )
