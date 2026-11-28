"""Pure deterministic check engine (lane A implements R0-R8 in phase 1).

This module must stay free of I/O, clocks and the database: everything the rules
need arrives as immutable snapshots, everything they decide comes back as plain
data. "The model extracts. Deterministic rules decide. A human approves."
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

from app.rules.types import CheckOutcome, RuleId, worst_outcome


@dataclass(frozen=True)
class LineSnapshot:
    """Approved units for one CPT code inside an authorization."""

    cpt_code: str
    units_approved: int
    period: str  # "per_auth" | "per_week"


@dataclass(frozen=True)
class AuthorizationSnapshot:
    """An approved prior authorization, already filtered to one workspace."""

    id: str
    patient_ref: str
    payer: str
    start_date: date
    end_date: date
    approved_at: str
    lines: Sequence[LineSnapshot] = field(default_factory=tuple)


@dataclass(frozen=True)
class PayerConfigSnapshot:
    """Daily cap and rounding rule for one payer + CPT pair."""

    payer: str
    cpt_code: str
    daily_max_units: int
    rounding_min_remainder: int


@dataclass(frozen=True)
class SessionRecord:
    """One CSV row, normalized: trimmed, single-spaced, case-insensitive refs."""

    row_number: int
    patient_ref: str
    payer: str
    cpt_code: str
    date: date
    minutes: int
    provider_role: str
    supervisor_ref: str | None
    note_signed: bool


@dataclass(frozen=True)
class RuleResult:
    """One reason attached to a session outcome."""

    rule_id: RuleId
    outcome: CheckOutcome
    message: str


@dataclass(frozen=True)
class SessionCheck:
    """Final outcome for one session: computed units plus every matching rule."""

    record: SessionRecord
    units: int
    results: Sequence[RuleResult] = field(default_factory=tuple)

    @property
    def outcome(self) -> CheckOutcome:
        return worst_outcome([r.outcome for r in self.results])

    @property
    def rule_ids(self) -> list[RuleId]:
        return [r.rule_id for r in self.results]


def compute_units(
    minutes: int,
    *,
    rounding_min_remainder: int,
) -> int:
    """Units per session: minutes // 15, plus 1 if the remainder >= threshold.

    Without a payer config the caller must pass the default remainder and raise
    R8 separately (PLAN.md, Rules).
    """
    return minutes // 15 + (1 if minutes % 15 >= rounding_min_remainder else 0)


def evaluate_sessions(
    sessions: Sequence[SessionRecord],
    authorizations: Sequence[AuthorizationSnapshot],
    payer_configs: Sequence[PayerConfigSnapshot],
) -> list[SessionCheck]:
    """Run R0-R8 over a self-contained CSV history. Lane A implements in phase 1."""
    message = "rules engine implemented by lane A (phase 1)"
    raise NotImplementedError(message)
