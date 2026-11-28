"""One router per resource (PLAN.md section 3). Mounted under /api by the app factory."""

from fastapi import APIRouter

from app.routes import (
    authorizations,
    billing,
    checks,
    extractions,
    me,
    samples,
    webhooks,
)

api_router = APIRouter(prefix="/api")
api_router.include_router(me.router)
api_router.include_router(samples.router)
api_router.include_router(extractions.router)
api_router.include_router(authorizations.router)
api_router.include_router(checks.router)
api_router.include_router(billing.router)
api_router.include_router(webhooks.router)
