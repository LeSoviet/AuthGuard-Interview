"""Golden demo fixtures: one letter and CSV that always work together.

Used by the demo UI, API tests and E2E (PLAN.md, "Golden demo scenario"). Loaded
with importlib.resources so it works both as source tree and inside a wheel.
"""

from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources
from typing import Any

GOLDEN_PACKAGE = "app.samples"
GOLDEN_DIR = "golden"

GOLDEN_LETTER_ID = "sunrise-golden"
GOLDEN_CSV_ID = "sunrise-golden"

GOLDEN_LETTER_TITLE = "Sunrise Health - prior authorization letter"
GOLDEN_CSV_TITLE = "Sunrise Health - therapy sessions (golden scenario)"

# Payer config seeded for the golden scenario (fictional values, PLAN.md).
GOLDEN_PAYER = "Sunrise Health"


def _read(name: str) -> str:
    return (resources.files(GOLDEN_PACKAGE) / GOLDEN_DIR / name).read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def golden_letter() -> str:
    return _read("letter.txt")


@lru_cache(maxsize=1)
def golden_csv() -> str:
    return _read("sessions.csv")


@lru_cache(maxsize=1)
def golden_expected() -> dict[str, Any]:
    return json.loads(_read("expected_results.json"))
