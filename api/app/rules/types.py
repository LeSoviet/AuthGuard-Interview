"""Rule identifiers and outcomes: the vocabulary shared by engine, API and UI.

Pure domain types only: no FastAPI, no SQLAlchemy, no clock, no I/O.
"""

from __future__ import annotations

import enum


class RuleId(enum.StrEnum):
    """Deterministic rule identifiers from PLAN.md. Worst outcome wins."""

    R0 = "R0"  # units == 0
    R1 = "R1"  # no approved authorization covers patient, payer, date
    R2 = "R2"  # date covered but CPT not listed
    R3 = "R3"  # authorization bucket exhausted
    R4 = "R4"  # daily max exceeded
    R5 = "R5"  # 97153 without supervisor or signed note
    R6 = "R6"  # within 30 days of the end date
    R7 = "R7"  # projected exhaustion of a per-auth bucket
    R8 = "R8"  # missing payer config


class CheckOutcome(enum.StrEnum):
    """Worst outcome wins: BLOCK > WARN > PASS."""

    PASS = "PASS"  # noqa: S105
    WARN = "WARN"
    BLOCK = "BLOCK"


OUTCOME_SEVERITY: dict[CheckOutcome, int] = {
    CheckOutcome.PASS: 0,
    CheckOutcome.WARN: 1,
    CheckOutcome.BLOCK: 2,
}


def worst_outcome(outcomes: list[CheckOutcome]) -> CheckOutcome:
    """All matching violations are reported; the worst one wins (PLAN.md, Rules)."""
    if not outcomes:
        return CheckOutcome.PASS
    return max(outcomes, key=lambda outcome: OUTCOME_SEVERITY[outcome])
