"""Seed an active Pro subscription row for a workspace (test helper, hard rule 11).

Used by E2E to lift the paywall without Stripe network calls. Refuses to run in
production. Usage: uv run python -m scripts.seed_subscription <workspace_id>
"""

from __future__ import annotations

import asyncio
import sys
import uuid

from sqlalchemy import select

from app.db.models.subscription import Subscription
from app.db.models.workspace import Workspace
from app.db.session import create_engine, create_session_factory
from app.settings import Settings


async def _seed(workspace_id: uuid.UUID) -> bool:
    settings = Settings()
    engine = create_engine(settings.database_url)
    factory = create_session_factory(engine)
    async with factory() as session:
        exists = await session.scalar(select(Workspace.id).where(Workspace.id == workspace_id))
        if exists is None:
            await engine.dispose()
            return False
        session.add(
            Subscription(
                workspace_id=workspace_id,
                stripe_subscription_id="sub_seed_e2e",
                status="active",
                price_id="price_seed_e2e",
            )
        )
        await session.commit()
    await engine.dispose()
    return True


def main(argv: list[str]) -> None:
    if len(argv) != 1:
        print("usage: python -m scripts.seed_subscription <workspace_id>")
        raise SystemExit(2)
    if Settings().is_production:
        message = "Refusing to seed subscriptions in production (hard rule 11)."
        raise SystemExit(message)
    try:
        workspace_id = uuid.UUID(argv[0])
    except ValueError as error:
        message = f"invalid workspace id: {argv[0]!r}"
        print(message)
        raise SystemExit(2) from error

    created = asyncio.run(_seed(workspace_id))
    if not created:
        print(f"no workspace {workspace_id}; run the demo first to create one")
        raise SystemExit(1)
    print(f"Seeded active Pro subscription for workspace {workspace_id}.")


if __name__ == "__main__":
    main(sys.argv[1:])
