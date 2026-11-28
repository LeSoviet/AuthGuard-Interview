"""Pure deterministic check engine: R0-R8 over one self-contained CSV history.

No I/O, no clock, no database (AGENTS.md layout): everything arrives as
immutable snapshots and leaves as plain data. Processing order: by date, then
row order; all matching violations are reported and the worst outcome wins;
only sessions without a BLOCK consume units (PLAN.md, Rules).

Demo assumptions (stated in the README, not payer policy): the R7 projection
formula and the Monday-Sunday weekly buckets are fictional simplifications.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from app.rules.types import CheckOutcome, RuleId, worst_outcome

DEFAULT_ROUNDING_MIN_REMAINDER = 8
_R6_WINDOW_DAYS = 30
_R7_MIN_DAYS_ELAPSED = 14

_97153_CPT = "97153"


def _normalize_ref(value: str) -> str:
    """Trim, collapse whitespace and casefold: the plan's match contract."""
    return " ".join(value.split()).casefold()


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

    def units_for(self, cpt_code: str) -> int:
        """Sum of approved units across lines that list this CPT (never None)."""
        return sum(
            line.units_approved
            for line in self.lines
            if _normalize_ref(line.cpt_code) == _normalize_ref(cpt_code)
        )

    def lists_cpt(self, cpt_code: str) -> bool:
        return self.units_for(cpt_code) > 0

    def line_for(self, cpt_code: str) -> LineSnapshot | None:
        return next(
            (
                line
                for line in self.lines
                if _normalize_ref(line.cpt_code) == _normalize_ref(cpt_code)
            ),
            None,
        )


@dataclass(frozen=True)
class PayerConfigSnapshot:
    """Daily cap and rounding rule for one payer + CPT pair."""

    payer: str
    cpt_code: str
    daily_max_units: int
    rounding_min_remainder: int


@dataclass(frozen=True)
class SessionRecord:
    """One CSV row, normalized at the edges: trimmed refs are compared below."""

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
        return worst_outcome([result.outcome for result in self.results])

    @property
    def rule_ids(self) -> list[RuleId]:
        return [result.rule_id for result in self.results]


def compute_units(minutes: int, *, rounding_min_remainder: int) -> int:
    """Units per session: minutes // 15, plus 1 when the remainder >= threshold.

    Without a payer config the caller must pass the default remainder and raise
    R8 separately (PLAN.md, Rules).
    """
    return minutes // 15 + (1 if minutes % 15 >= rounding_min_remainder else 0)


def _monday_start(day: date) -> date:
    """Return the Monday of the week containing this day (Monday-Sunday buckets)."""
    return day - timedelta(days=day.weekday())


def evaluate_sessions(
    sessions: Sequence[SessionRecord],
    authorizations: Sequence[AuthorizationSnapshot],
    payer_configs: Sequence[PayerConfigSnapshot],
) -> list[SessionCheck]:
    """Run R0-R8 over a self-contained CSV history."""
    ordered = sorted(sessions, key=lambda record: (record.date, record.row_number))
    history = _RunHistory(authorizations, payer_configs)
    return [history.process(record) for record in ordered]


@dataclass
class _RunLedgers:
    """Usage state of exactly one CSV run: nothing leaks across runs."""

    auth_units: dict[str, int] = field(default_factory=dict)
    week_units: dict[tuple[str, date], int] = field(default_factory=dict)
    day_units: dict[tuple[str, str, date], int] = field(default_factory=dict)

    def used_before(
        self, authorization: AuthorizationSnapshot, line: LineSnapshot, day: date
    ) -> int:
        if line.period == "per_week":
            return self.week_units.get((authorization.id, _monday_start(day)), 0)
        return self.auth_units.get(authorization.id, 0)

    def consume(
        self,
        authorization: AuthorizationSnapshot,
        line: LineSnapshot,
        record: SessionRecord,
        units: int,
    ) -> None:
        if line.period == "per_week":
            key = (authorization.id, _monday_start(record.date))
            self.week_units[key] = self.week_units.get(key, 0) + units
        else:
            self.auth_units[authorization.id] = self.auth_units.get(authorization.id, 0) + units
        day_key = (_normalize_ref(record.patient_ref), record.cpt_code, record.date)
        self.day_units[day_key] = self.day_units.get(day_key, 0) + units


class _RunHistory:
    """Evaluator state machine: one pass over ordered rows."""

    def __init__(
        self,
        authorizations: Sequence[AuthorizationSnapshot],
        payer_configs: Sequence[PayerConfigSnapshot],
    ) -> None:
        self._ledgers = _RunLedgers()
        self._by_person: dict[tuple[str, str], list[AuthorizationSnapshot]] = {}
        for authorization in authorizations:
            key = (_normalize_ref(authorization.patient_ref), _normalize_ref(authorization.payer))
            self._by_person.setdefault(key, []).append(authorization)
        self._configs: dict[tuple[str, str], PayerConfigSnapshot] = {
            (_normalize_ref(config.payer), _normalize_ref(config.cpt_code)): config
            for config in payer_configs
        }

    def process(self, record: SessionRecord) -> SessionCheck:
        results: list[RuleResult] = []
        person_key = (_normalize_ref(record.patient_ref), _normalize_ref(record.payer))
        config = self._configs.get((person_key[1], _normalize_ref(record.cpt_code)))

        units = self._units_and_r8(record, config, results)
        self._r5(record, results)

        covering = self._covering(person_key, record)
        if not covering:
            results.append(self._r1())
            return self._finish(record, units, results)
        listed = [auth for auth in covering if auth.lists_cpt(record.cpt_code)]
        if not listed:
            results.append(self._r2(record))
            return self._finish(record, units, results)

        winner = max(listed, key=lambda auth: auth.approved_at)
        line = winner.line_for(record.cpt_code)
        assert line is not None  # listed guarantees a matching line  # noqa: S101
        blocked = lambda: any(r.outcome is CheckOutcome.BLOCK for r in results)  # noqa: E731

        self._r3(record, units, winner, line, results)
        if not blocked():
            self._r4(record, units, config, results)
        if not blocked() and units > 0:
            self._r7(record, units, winner, line, results)
        self._r6(record, winner, results)

        return self._finish(record, units, results, winner=winner, line=line)

    def _units_and_r8(
        self,
        record: SessionRecord,
        config: PayerConfigSnapshot | None,
        results: list[RuleResult],
    ) -> int:
        remainder = (
            DEFAULT_ROUNDING_MIN_REMAINDER if config is None else config.rounding_min_remainder
        )
        if config is None:
            results.append(
                RuleResult(
                    rule_id=RuleId.R8,
                    outcome=CheckOutcome.WARN,
                    message=(
                        f"no payer config for {record.payer} {record.cpt_code}: "
                        "using default rounding"
                    ),
                )
            )
        units = compute_units(record.minutes, rounding_min_remainder=remainder)
        if units == 0:
            results.append(
                RuleResult(
                    rule_id=RuleId.R0,
                    outcome=CheckOutcome.BLOCK,
                    message=f"{record.minutes} minutes rounds to 0 units",
                )
            )
        return units

    def _r5(self, record: SessionRecord, results: list[RuleResult]) -> None:
        if record.cpt_code == _97153_CPT and (not record.supervisor_ref or not record.note_signed):
            results.append(
                RuleResult(
                    rule_id=RuleId.R5,
                    outcome=CheckOutcome.BLOCK,
                    message="97153 requires a supervisor ref and a signed note",
                )
            )

    def _covering(
        self,
        person_key: tuple[str, str],
        record: SessionRecord,
    ) -> list[AuthorizationSnapshot]:
        """Approved authorizations matching patient and payer, dates inclusive."""
        return [
            auth
            for auth in self._by_person.get(person_key, [])
            if auth.start_date <= record.date <= auth.end_date
        ]

    def _r1(self) -> RuleResult:
        return RuleResult(
            rule_id=RuleId.R1,
            outcome=CheckOutcome.BLOCK,
            message="no approved authorization covers this patient, payer and date",
        )

    def _r2(self, record: SessionRecord) -> RuleResult:
        return RuleResult(
            rule_id=RuleId.R2,
            outcome=CheckOutcome.BLOCK,
            message=(f"authorization covers the date but does not list CPT {record.cpt_code}"),
        )

    def _r3(
        self,
        record: SessionRecord,
        units: int,
        winner: AuthorizationSnapshot,
        line: LineSnapshot,
        results: list[RuleResult],
    ) -> None:
        used_before = self._ledgers.used_before(winner, line, record.date)
        approved_units = winner.units_for(record.cpt_code)
        if used_before + units > approved_units:
            bucket = "week" if line.period == "per_week" else "authorization"
            results.append(
                RuleResult(
                    rule_id=RuleId.R3,
                    outcome=CheckOutcome.BLOCK,
                    message=(
                        f"{bucket} units exceeded: used {used_before} + {units} "
                        f"> approved {approved_units}"
                    ),
                )
            )

    def _r4(
        self,
        record: SessionRecord,
        units: int,
        config: PayerConfigSnapshot | None,
        results: list[RuleResult],
    ) -> None:
        if config is None:
            return  # no daily max without a payer config (demo assumption)
        day_key = (_normalize_ref(record.patient_ref), record.cpt_code, record.date)
        used_today = self._ledgers.day_units.get(day_key, 0)
        if used_today + units > config.daily_max_units:
            results.append(
                RuleResult(
                    rule_id=RuleId.R4,
                    outcome=CheckOutcome.BLOCK,
                    message=(
                        f"daily max exceeded for {record.cpt_code}: {used_today} + {units} "
                        f"> {config.daily_max_units}"
                    ),
                )
            )

    def _r6(
        self,
        record: SessionRecord,
        winner: AuthorizationSnapshot,
        results: list[RuleResult],
    ) -> None:
        days_left = (winner.end_date - record.date).days
        if days_left <= _R6_WINDOW_DAYS:
            results.append(
                RuleResult(
                    rule_id=RuleId.R6,
                    outcome=CheckOutcome.WARN,
                    message=f"authorization ends in {days_left} days",
                )
            )

    def _r7(
        self,
        record: SessionRecord,
        units: int,
        winner: AuthorizationSnapshot,
        line: LineSnapshot,
        results: list[RuleResult],
    ) -> None:
        """Projection over per-auth buckets, only once 14 days have elapsed."""
        if line.period != "per_auth":
            return
        days_elapsed = (record.date - winner.start_date).days + 1
        if days_elapsed < _R7_MIN_DAYS_ELAPSED:
            return
        approved_units = winner.units_for(record.cpt_code)
        used_before = self._ledgers.used_before(winner, line, record.date)
        days_left = (winner.end_date - record.date).days
        projected = (used_before + units) / days_elapsed * days_left
        units_left = approved_units - used_before
        if projected > units_left:
            results.append(
                RuleResult(
                    rule_id=RuleId.R7,
                    outcome=CheckOutcome.WARN,
                    message=(
                        f"projected exhaustion: {used_before + units}/{days_elapsed} days "
                        f"pace exceeds {units_left} units left"
                    ),
                )
            )

    def _finish(
        self,
        record: SessionRecord,
        units: int,
        results: list[RuleResult],
        winner: AuthorizationSnapshot | None = None,
        line: LineSnapshot | None = None,
    ) -> SessionCheck:
        blocked = any(result.outcome is CheckOutcome.BLOCK for result in results)
        # Only sessions without a BLOCK consume units for the rest of the run.
        if winner is not None and line is not None and units > 0 and not blocked:
            self._ledgers.consume(winner, line, record, units)
        return SessionCheck(record=record, units=units, results=tuple(results))
