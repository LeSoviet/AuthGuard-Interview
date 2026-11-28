"""Deterministic rules engine R0-R8: pure, self-contained history per run.

Every rule carries a passing case, a failing case and its boundary; the golden
demo scenario ties the whole engine to the committed fixtures (hard rule 9).
"""

from __future__ import annotations

import csv
import io
from datetime import date
from typing import TYPE_CHECKING

import pytest

from app.rules.engine import (
    AuthorizationSnapshot,
    LineSnapshot,
    PayerConfigSnapshot,
    SessionCheck,
    SessionRecord,
    evaluate_sessions,
)
from app.rules.types import CheckOutcome, RuleId
from app.samples.golden import golden_csv, golden_expected

if TYPE_CHECKING:
    from collections.abc import Sequence


def _sunrise_auth(
    *,
    start: date = date(2026, 9, 1),
    end: date = date(2027, 2, 28),
    lines: Sequence[LineSnapshot] | None = None,
    approved_at: str = "2026-10-01T00:00:00+00:00",
    patient: str = "PT-1001",
    payer: str = "Sunrise Health",
) -> AuthorizationSnapshot:
    return AuthorizationSnapshot(
        id="auth-1",
        patient_ref=patient,
        payer=payer,
        start_date=start,
        end_date=end,
        approved_at=approved_at,
        lines=lines
        if lines is not None
        else (
            LineSnapshot(cpt_code="97153", units_approved=40, period="per_week"),
            LineSnapshot(cpt_code="97155", units_approved=100, period="per_auth"),
        ),
    )


SUNRISE_CONFIGS = (
    PayerConfigSnapshot(
        payer="Sunrise Health", cpt_code="97153", daily_max_units=32, rounding_min_remainder=8
    ),
    PayerConfigSnapshot(
        payer="Sunrise Health", cpt_code="97155", daily_max_units=24, rounding_min_remainder=8
    ),
    PayerConfigSnapshot(
        payer="Sunrise Health", cpt_code="97156", daily_max_units=16, rounding_min_remainder=8
    ),
)


def _session(
    row_number: int,
    session_date: date,
    cpt: str = "97153",
    minutes: int = 60,
    *,
    payer: str = "Sunrise Health",
    patient: str = "PT-1001",
    supervisor: str | None = "SUP-1",
    note_signed: bool = True,
) -> SessionRecord:
    return SessionRecord(
        row_number=row_number,
        patient_ref=patient,
        payer=payer,
        cpt_code=cpt,
        date=session_date,
        minutes=minutes,
        provider_role="RBT",
        supervisor_ref=supervisor,
        note_signed=note_signed,
    )


def _run(
    sessions: Sequence[SessionRecord],
    authorizations: Sequence[AuthorizationSnapshot] = (_sunrise_auth(),),
    payer_configs: Sequence[PayerConfigSnapshot] = SUNRISE_CONFIGS,
) -> list[SessionCheck]:
    return evaluate_sessions(list(sessions), list(authorizations), list(payer_configs))


def _rules(check: SessionCheck) -> list[RuleId]:
    return check.rule_ids


# --- R0: units equal 0 -------------------------------------------------------


def test_r0_blocks_zero_unit_sessions() -> None:
    checks = _run([_session(1, date(2026, 11, 2), minutes=0)])
    assert _rules(checks[0]) == [RuleId.R0]
    assert checks[0].outcome is CheckOutcome.BLOCK
    assert checks[0].units == 0


def test_r0_one_minute_still_zero_units_blocks() -> None:
    checks = _run([_session(1, date(2026, 11, 2), minutes=1)])
    assert RuleId.R0 in _rules(checks[0])


# --- R1: no approved authorization covers the session ------------------------


def test_r1_blocks_sessions_outside_the_range() -> None:
    checks = _run([_session(1, date(2027, 3, 1))])
    assert _rules(checks[0]) == [RuleId.R1]


def test_r1_skips_r2_r3_r6_r7() -> None:
    checks = _run([_session(1, date(2027, 3, 1), minutes=600)])
    listed = {r.value for r in _rules(checks[0])}
    assert not listed & {"R2", "R3", "R6", "R7"}


def test_r1_day_before_start_is_not_covered() -> None:
    # Dates are inclusive: the day before start has no coverage.
    checks = _run([_session(1, date(2026, 8, 31))])
    assert _rules(checks[0]) == [RuleId.R1]


def test_r1_different_patient_is_not_covered() -> None:
    checks = _run([_session(1, date(2026, 11, 2), patient="PT-9999")])
    assert _rules(checks[0]) == [RuleId.R1]


# --- R2: date covered but CPT not listed ------------------------------------


def test_r2_blocks_covered_dates_with_unknown_cpt() -> None:
    checks = _run([_session(1, date(2026, 11, 4), cpt="97156")])
    assert _rules(checks[0]) == [RuleId.R2]


def test_r2_skips_r3_r6_r7() -> None:
    checks = _run([_session(1, date(2026, 11, 4), cpt="97156", minutes=600)])
    listed = {r.value for r in _rules(checks[0])}
    assert not listed & {"R3", "R6", "R7"}


# --- R3: authorization bucket exhausted -------------------------------------


def test_r3_allows_the_exact_last_units_of_a_per_week_bucket() -> None:
    # Week of 2026-11-02 (Monday): 32 then 8 = 40 approved -> PASS.
    checks = _run(
        [
            _session(1, date(2026, 11, 2), minutes=480),
            _session(2, date(2026, 11, 3), minutes=120),
        ]
    )
    assert checks[0].outcome is CheckOutcome.PASS
    assert checks[1].outcome is CheckOutcome.PASS
    assert _rules(checks[1]) == []


def test_r3_blocks_one_unit_over_the_per_week_bucket() -> None:
    checks = _run(
        [
            _session(1, date(2026, 11, 2), minutes=480),
            _session(2, date(2026, 11, 3), minutes=135),
        ]
    )
    assert _rules(checks[1]) == [RuleId.R3]


def test_r3_per_week_buckets_reset_every_monday_sunday_week() -> None:
    # Full bucket the week of 2026-11-02; a fresh week starts on 2026-11-09.
    checks = _run(
        [
            _session(1, date(2026, 11, 2), minutes=480),
            _session(2, date(2026, 11, 3), minutes=120),
            _session(3, date(2026, 11, 9), minutes=60),
        ]
    )
    assert checks[2].outcome is CheckOutcome.PASS


def test_r3_uses_the_per_auth_whole_authorization_bucket() -> None:
    auth = _sunrise_auth(
        start=date(2026, 11, 1),
        end=date(2027, 3, 31),
        lines=(LineSnapshot(cpt_code="97155", units_approved=10, period="per_auth"),),
    )
    checks = _run(
        [
            _session(1, date(2026, 11, 2), cpt="97155", minutes=90),
            _session(2, date(2026, 11, 10), cpt="97155", minutes=75),
        ],
        authorizations=(auth,),
    )
    # 90 min = 6 units; 75 min = 5 units: 6 + 5 = 11 > 10 -> BLOCK the second.
    assert checks[0].outcome is CheckOutcome.PASS
    assert _rules(checks[1]) == [RuleId.R3]


def test_r3_boundary_exactly_exhausted_passes() -> None:
    auth = _sunrise_auth(
        start=date(2026, 11, 1),
        end=date(2027, 3, 31),
        lines=(LineSnapshot(cpt_code="97155", units_approved=11, period="per_auth"),),
    )
    checks = _run(
        [
            _session(1, date(2026, 11, 2), cpt="97155", minutes=90),
            _session(2, date(2026, 11, 10), cpt="97155", minutes=75),
        ],
        authorizations=(auth,),
    )
    assert checks[1].outcome is CheckOutcome.PASS


# --- R4: daily maximum ------------------------------------------------------


def test_r4_blocks_the_second_session_over_the_daily_max() -> None:
    checks = _run(
        [
            _session(1, date(2026, 11, 2), minutes=480),  # 32 units == daily max
            _session(2, date(2026, 11, 2), minutes=60),  # + 4 > 32
        ]
    )
    assert checks[0].outcome is CheckOutcome.PASS
    assert _rules(checks[1]) == [RuleId.R4]


def test_r4_boundary_daily_max_exactly_reached_passes() -> None:
    checks = _run([_session(1, date(2026, 11, 2), minutes=480)])
    assert checks[0].outcome is CheckOutcome.PASS


def test_r4_counts_units_for_the_same_patient_and_cpt_that_day() -> None:
    # Different CPT the same day does not feed the same daily bucket.
    checks = _run(
        [
            _session(1, date(2026, 11, 2), minutes=480),
            _session(2, date(2026, 11, 2), cpt="97155", minutes=60),
        ]
    )
    assert checks[1].outcome is CheckOutcome.PASS


# --- R5: 97153 requires supervisor and note ---------------------------------


@pytest.mark.parametrize(
    ("supervisor", "note_signed"),
    [(None, True), ("SUP-1", False), (None, False)],
)
def test_r5_blocks_97153_without_supervisor_or_signed_note(
    supervisor: str | None,
    *,
    note_signed: bool,
) -> None:
    checks = _run([_session(1, date(2026, 11, 2), supervisor=supervisor, note_signed=note_signed)])
    assert _rules(checks[0]) == [RuleId.R5]
    assert checks[0].outcome is CheckOutcome.BLOCK


def test_r5_passes_97153_with_supervisor_and_note() -> None:
    checks = _run([_session(1, date(2026, 11, 2), supervisor="SUP-1", note_signed=True)])
    assert _rules(checks[0]) == []


def test_r5_does_not_apply_to_other_cpt_codes() -> None:
    auth = _sunrise_auth(
        lines=(LineSnapshot(cpt_code="97155", units_approved=10, period="per_auth"),)
    )
    checks = _run(
        [_session(1, date(2026, 11, 2), cpt="97155", supervisor=None)],
        authorizations=(auth,),
    )
    assert _rules(checks[0]) == []


# --- R6: within 30 days of the end date -------------------------------------


def test_r6_warns_when_within_thirty_days_of_end() -> None:
    checks = _run([_session(1, date(2027, 2, 10))])  # end - date = 18 days
    assert _rules(checks[0]) == [RuleId.R6]
    assert checks[0].outcome is CheckOutcome.WARN


def test_r6_boundary_day_thirty_warns() -> None:
    # 2027-02-28 - 2027-01-29 = 30 days -> WARN.
    checks = _run([_session(1, date(2027, 1, 29))])
    assert _rules(checks[0]) == [RuleId.R6]


def test_r6_boundary_day_thirty_one_passes() -> None:
    checks = _run([_session(1, date(2027, 1, 28))])
    assert _rules(checks[0]) == []


# --- R7: projected exhaustion of per-auth buckets ---------------------------


def test_r7_warns_on_pace_to_exhaust_a_per_auth_bucket() -> None:
    auth = _sunrise_auth(
        start=date(2026, 9, 1),
        end=date(2027, 2, 28),
        lines=(LineSnapshot(cpt_code="97155", units_approved=100, period="per_auth"),),
    )
    # Elapsed by 2026-10-01: 31 days; used_incl = 24 -> projected 24/31 * 150
    # = 116 > units_left 100 -> WARN. 24 units stay within the daily max.
    checks = _run(
        [_session(1, date(2026, 10, 1), cpt="97155", minutes=360)],
        authorizations=(auth,),
    )
    assert RuleId.R7 in _rules(checks[0])
    assert checks[0].outcome is CheckOutcome.WARN


def test_r7_is_silent_before_fourteen_days_elapsed() -> None:
    auth = _sunrise_auth(
        start=date(2026, 11, 10),
        end=date(2027, 2, 28),
        lines=(LineSnapshot(cpt_code="97155", units_approved=10, period="per_auth"),),
    )
    # 2026-11-18 - 2026-11-10 + 1 = 9 days elapsed -> R7 never runs.
    checks = _run(
        [_session(1, date(2026, 11, 18), cpt="97155", minutes=600)],
        authorizations=(auth,),
    )
    assert RuleId.R7 not in _rules(checks[0])


def test_r7_boundary_day_fourteen_is_evaluated() -> None:
    auth = _sunrise_auth(
        start=date(2026, 11, 5),
        end=date(2027, 2, 28),
        lines=(LineSnapshot(cpt_code="97155", units_approved=10, period="per_auth"),),
    )
    # 2026-11-18 is day 14. All 10 units at once: pace 10/14*86 > 10 -> WARN.
    checks = _run(
        [_session(1, date(2026, 11, 18), cpt="97155", minutes=150)],
        authorizations=(auth,),
    )
    assert RuleId.R7 in _rules(checks[0])


def test_r7_does_not_apply_to_per_week_buckets() -> None:
    checks = _run([_session(1, date(2026, 11, 18), minutes=480)])  # 32/40 weekly
    assert RuleId.R7 not in _rules(checks[0])


# --- R8: missing payer config ----------------------------------------------


def test_r8_warns_and_uses_defaults_without_config() -> None:
    checks = _run([_session(1, date(2026, 11, 2), minutes=113)], payer_configs=())
    assert RuleId.R8 in _rules(checks[0])
    assert checks[0].outcome is CheckOutcome.WARN
    # Default rounding remainder (8) applies: 113 -> 8 units.
    assert checks[0].units == 8


def test_r8_does_not_fire_when_config_exists() -> None:
    checks = _run([_session(1, date(2026, 11, 2))])
    assert RuleId.R8 not in _rules(checks[0])


# --- Cross-rule behavior ----------------------------------------------------


def test_only_sessions_without_a_block_consume_units() -> None:
    # Day 1 blocks on R5 -> its units must not count; day 2 has a fresh bucket.
    checks = _run(
        [
            _session(1, date(2026, 11, 2), minutes=480, note_signed=False),  # BLOCK R5
            _session(2, date(2026, 11, 4), minutes=480),  # 32 <= 40 weekly: PASS
        ]
    )
    assert checks[0].outcome is CheckOutcome.BLOCK
    assert checks[1].outcome is CheckOutcome.PASS


def test_ref_match_is_case_and_space_insensitive() -> None:
    # The letter's payer/patient must match the CSV rows regardless of case/spacing.
    checks = _run([_session(1, date(2026, 11, 2), payer="SUNRISE   health", patient="pt-1001")])
    assert _rules(checks[0]) == []


def test_multiple_authorizations_latest_approval_wins() -> None:
    older = _sunrise_auth(
        approved_at="2026-10-01T00:00:00+00:00",
        lines=(LineSnapshot(cpt_code="97153", units_approved=40, period="per_auth"),),
    )
    newer = _sunrise_auth(
        approved_at="2026-10-15T00:00:00+00:00",
        lines=(LineSnapshot(cpt_code="97153", units_approved=2, period="per_auth"),),
    )
    checks = _run(
        [_session(1, date(2026, 11, 2), minutes=120)],
        authorizations=(older, newer),
    )
    # The newest authorization (2 units) wins: 8 > 2 -> R3.
    assert _rules(checks[0]) == [RuleId.R3]


def test_sessions_are_processed_by_date_then_row_order() -> None:
    # The 2026-11-02 row (row 3) runs first by date, then the 2026-11-09 rows
    # (an all-new week) by row order: the second one overflows the daily max.
    earlier = _session(3, date(2026, 11, 2), minutes=480)
    later_row1 = _session(1, date(2026, 11, 9), minutes=480)
    later_row2 = _session(2, date(2026, 11, 9), minutes=60)
    checks = _run([later_row1, later_row2, earlier])
    assert [check.record.row_number for check in checks] == [3, 1, 2]
    assert [_rules(checks[0]), _rules(checks[1])] == [[], []]
    assert _rules(checks[2]) == [RuleId.R4]  # daily overflow, evaluated last


def test_all_matching_rules_are_reported_worst_wins() -> None:
    # 97153 without note AND inside the 30-day window -> BLOCK R5 + WARN R6.
    checks = _run([_session(1, date(2027, 2, 10), note_signed=False)])
    assert {RuleId.R5, RuleId.R6}.issubset(set(_rules(checks[0])))
    assert checks[0].outcome is CheckOutcome.BLOCK


# --- Golden demo scenario ---------------------------------------------------


def _golden_sessions() -> list[SessionRecord]:
    rows = list(csv.DictReader(io.StringIO(golden_csv())))
    sessions = []
    for index, raw in enumerate(rows, start=1):
        sessions.append(
            SessionRecord(
                row_number=index,
                patient_ref=raw["patient_ref"],
                payer=raw["payer"],
                cpt_code=raw["cpt_code"],
                date=date.fromisoformat(raw["date"]),
                minutes=int(raw["minutes"]),
                provider_role=raw["provider_role"],
                supervisor_ref=raw["supervisor_ref"] or None,
                note_signed=raw["note_signed"].casefold() == "true",
            )
        )
    return sessions


def test_golden_scenario_matches_expected_results() -> None:
    expected = {row["row_number"]: row for row in golden_expected()["rows"]}
    checks = _run(_golden_sessions())
    assert len(checks) == 8
    for check in checks:
        want = expected[check.record.row_number]
        assert check.units == want["units"], check.record.row_number
        assert check.outcome.value == want["result"], check.record.row_number
        assert [rule.value for rule in _rules(check)] == want["rules"], check.record.row_number
