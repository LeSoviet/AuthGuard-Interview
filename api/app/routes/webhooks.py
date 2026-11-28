"""POST /api/webhooks/stripe: called by Stripe directly (not through the web proxy).

Lane C (phase 1) implements the handler: verify the signature on the raw body
(400 otherwise), insert the event id inside the effect transaction, upsert the
subscription from a fresh Stripe listing (order-tolerant), and return 500 on any
error so Stripe retries.
"""

from fastapi import APIRouter, HTTPException, Request

router = APIRouter(tags=["webhooks"])


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request) -> dict[str, str]:
    await request.body()  # the raw body: signature verification must never see a reparsed payload
    raise HTTPException(status_code=501, detail="webhook handling implemented in phase 1 (lane C)")
