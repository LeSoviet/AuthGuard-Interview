"""Fictional payer rules used by the deterministic check engine (global config).

Not tenant data: rows are seeded by api/scripts/seed_payer_config.py with
synthetic payers only (AGENTS.md hard rule 1). Missing config raises WARN R8,
never a silent guess.
"""

from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PayerConfig(Base):
    __tablename__ = "payer_config"

    payer: Mapped[str] = mapped_column(String(255), primary_key=True)
    cpt_code: Mapped[str] = mapped_column(String(8), primary_key=True)
    daily_max_units: Mapped[int] = mapped_column()
    rounding_min_remainder: Mapped[int] = mapped_column()
