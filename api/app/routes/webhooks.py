"""POST /api/webhooks/stripe: called by Stripe directly (not through the web proxy).

Invalid signatures get a 400; already-processed event ids get a 200 with no
effects; any processing error rolls back and returns 500 so Stripe retries.
"""

import stripe as stripe_sdk
from fastapi import APIRouter, HTTPException, Request

from app.billing.webhooks import process_stripe_event, record_event
from app.db.session import SessionDep
from app.dependencies import SettingsDep

router = APIRouter(tags=["webhooks"])


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
) -> dict[str, bool]:
    payload = await request.body()
    signature = request.headers.get("stripe-signature")
    # The signature is verified on the raw body, never a reparsed payload.
    if not settings.stripe_webhook_secret or not signature:
        raise HTTPException(status_code=400, detail="webhook_not_configured")
    try:
        event = stripe_sdk.Webhook.construct_event(
            payload,
            signature,
            settings.stripe_webhook_secret.get_secret_value(),
        )
    except (ValueError, stripe_sdk.SignatureVerificationError) as error:
        raise HTTPException(status_code=400, detail="invalid_signature") from error

    fresh = await record_event(session, event_id=event.id, event_type=event.type)
    if not fresh:
        return {"received": True}  # already processed: no duplicate effects

    gateway = getattr(request.app.state, "stripe_gateway", None)
    if gateway is None:
        raise HTTPException(status_code=500, detail="stripe_gateway_missing")

    try:
        await process_stripe_event(
            session,
            gateway,
            event_type=event.type,
            data=_event_data(event),
        )
    except Exception as error:
        # Errors roll back (get_db) and surface as 500 so Stripe retries.
        raise HTTPException(status_code=500, detail="webhook_processing_failed") from error
    return {"received": True}


def _event_data(event: object) -> dict:
    """StripeObject exposes .to_dict(); plain dicts (fakes) pass through."""
    raw = getattr(event, "data").object  # noqa: B009
    if isinstance(raw, dict):
        return raw
    to_dict = getattr(raw, "to_dict", None)
    if not callable(to_dict):
        message = "stripe event object is neither a mapping nor convertible"
        raise TypeError(message)
    payload = to_dict()
    if not isinstance(payload, dict):
        message = "unexpected stripe event payload shape"
        raise TypeError(message)
    return payload
