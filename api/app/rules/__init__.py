"""Pure deterministic rules engine: no I/O, no clock, no database (AGENTS.md layout)."""

from app.rules.engine import (
    AuthorizationSnapshot,
    LineSnapshot,
    PayerConfigSnapshot,
    RuleResult,
    SessionCheck,
    SessionRecord,
    compute_units,
    evaluate_sessions,
)
from app.rules.types import (
    OUTCOME_SEVERITY,
    CheckOutcome,
    RuleId,
    worst_outcome,
)

__all__ = [
    "OUTCOME_SEVERITY",
    "AuthorizationSnapshot",
    "CheckOutcome",
    "LineSnapshot",
    "PayerConfigSnapshot",
    "RuleId",
    "RuleResult",
    "SessionCheck",
    "SessionRecord",
    "compute_units",
    "evaluate_sessions",
    "worst_outcome",
]
