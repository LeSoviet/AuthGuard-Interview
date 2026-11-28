"""Stripe checkout and billing portal.

Checkout: reuse or create the Stripe customer for the workspace, then a
mode=subscription session; the workspace row is locked so concurrent checkouts
cannot mint two customers. A workspace already on Pro goes to the portal
instead (hard rule 6: paid access comes from the subscription row, never from
the redirect).
"""

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from app.billing import plan_for_workspace
from app.billing.gateway import RealStripeGateway
from app.db.models.workspace import Workspace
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

    # Lock the workspace row across the customer create/store (PLAN.md, Billing).
    locked = await session.scalar(
        select(Workspace).where(Workspace.id == workspace.id).with_for_update()
    )
    if locked is None:
        raise HTTPException(status_code=404, detail="workspace_not_found")
    customer_id = locked.stripe_customer_id
    if customer_id is None:
        customer_id = gateway.create_customer(workspace_id=str(locked.id))
        locked.stripe_customer_id = customer_id

    # Stripe is the source of truth here: the webhook may not have confirmed the
    # subscription yet, but a second checkout must never create a second one.
    live_state = _live_subscription_state(gateway, customer_id)
    if live_state == "active":
        return CheckoutResponse(url=_portal_url(gateway, customer_id, settings.app_url))
    open_url = gateway.find_open_checkout_url(customer_id=customer_id)
    if open_url is not None:
        return CheckoutResponse(url=open_url)
    if live_state == "pending":
        raise HTTPException(status_code=409, detail="subscription_pending")

    url = gateway.create_checkout_session(
        customer_id=customer_id,
        price_id=settings.stripe_price_id,
        workspace_id=str(locked.id),
        success_url=f"{settings.app_url}/billing/success?session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{settings.app_url}/pricing",
    )
    return CheckoutResponse(url=url)


def _live_subscription_state(gateway: RealStripeGateway, customer_id: str) -> str | None:
    statuses = {sub.status for sub in gateway.list_subscriptions(customer_id=customer_id)}
    if statuses & {"active", "trialing"}:
        return "active"
    if statuses & {"incomplete", "past_due", "unpaid"}:
        return "pending"
    return None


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
