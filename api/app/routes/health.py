"""GET /healthz: used by uptime checks and the production smoke suite.

`/health` is kept as an alias because local dev tooling (the desktop shell that
watches the dev server) probes that path; answering it keeps the API log clean.
"""

from fastapi import APIRouter

health_router = APIRouter()


@health_router.get("/healthz")
@health_router.get("/health")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}
