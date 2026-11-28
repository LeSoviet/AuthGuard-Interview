"""Seed fictional payer configs (synthetic data only, AGENTS.md hard rule 1).

Refuses to run in production (hard rule 11). Idempotent upserts, safe to re-run.
Usage: uv run python scripts/seed_payer_config.py [--database-url ...]
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy.dialects.postgresql import insert

from app.db.models.payer_config import PayerConfig
from app.db.session import create_engine, create_session_factory
from app.settings import Settings

# Fictional values for the golden demo scenario plus a second synthetic payer.
PAYER_CONFIGS = [
    ("Sunrise Health", "97153", 32, 8),
    ("Sunrise Health", "97155", 24, 8),
    ("Sunrise Health", "97156", 16, 8),
    ("Northstar Care Coordination", "97153", 24, 4),
    ("Northstar Care Coordination", "97155", 32, 4),
]


async def _seed(settings: Settings) -> None:
    engine = create_engine(settings.database_url)
    factory = create_session_factory(engine)
    async with factory() as session:
        for payer, cpt_code, daily_max, remainder in PAYER_CONFIGS:
            statement = (
                insert(PayerConfig)
                .values(
                    payer=payer,
                    cpt_code=cpt_code,
                    daily_max_units=daily_max,
                    rounding_min_remainder=remainder,
                )
                .on_conflict_do_update(
                    index_elements=["payer", "cpt_code"],
                    set_={
                        "daily_max_units": daily_max,
                        "rounding_min_remainder": remainder,
                    },
                )
            )
            await session.execute(statement)
        await session.commit()
    await engine.dispose()


def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", default=None)
    args = parser.parse_args(argv)
    settings = (
        Settings(database_url=args.database_url) if args.database_url is not None else Settings()
    )
    if settings.is_production:
        _refuse_production()
    asyncio.run(_seed(settings))
    print(f"Seeded {len(PAYER_CONFIGS)} payer_config rows.")


def _refuse_production() -> None:
    message = "Refusing to seed payer configs in production (hard rule 11)."
    raise SystemExit(message)


if __name__ == "__main__":
    main(sys.argv[1:])
