"""GET /healthz: used by uptime checks and the production smoke suite."""

from fastapi import APIRouter

health_router = APIRouter()


@health_router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}
