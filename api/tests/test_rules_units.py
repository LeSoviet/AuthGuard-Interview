"""Pure units rule: minutes // 15 plus the rounding bump (PLAN.md, Rules)."""

from app.rules.engine import compute_units


def test_exact_multiples_never_round() -> None:
    assert compute_units(120, rounding_min_remainder=8) == 8
    assert compute_units(135, rounding_min_remainder=8) == 9
    assert compute_units(480, rounding_min_remainder=8) == 32


def test_reminder_bumps_only_at_threshold() -> None:
    # 7 units (105) + 8 spare minutes: bump (8 >= 8).
    assert compute_units(113, rounding_min_remainder=8) == 8
    # 105 + 7 spare minutes: no bump (7 < 8).
    assert compute_units(112, rounding_min_remainder=8) == 7


def test_zero_minutes_is_zero_units() -> None:
    assert compute_units(0, rounding_min_remainder=8) == 0
    assert compute_units(1, rounding_min_remainder=8) == 0


def test_custom_remainder_threshold() -> None:
    assert compute_units(112, rounding_min_remainder=4) == 8
    assert compute_units(112, rounding_min_remainder=8) == 7
