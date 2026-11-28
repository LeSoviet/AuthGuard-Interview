"""Quote verification: pure, format-insensitive, no invention allowed."""

from app.extraction.verify import normalize, quote_matches_source, value_in_quote, verify_field

_LETTER = (
    "Patient reference: PT-1001\n"
    "CPT 97153 (Adaptive Behavior Treatment by Protocol): 40 units per week"
)


def test_normalize_is_case_and_whitespace_insensitive() -> None:
    assert normalize("  Patient   REFERENCE:\n pt-1001 ") == "patient reference: pt-1001"


def test_quote_found_with_formatting_noise() -> None:
    assert quote_matches_source("patient  reference: PT-1001", "PATIENT reference:\nPT-1001")
    assert not quote_matches_source("Patient reference: PT-9999", _LETTER)
    assert not quote_matches_source(None, _LETTER)
    assert not quote_matches_source("PT-1001", "")


def test_value_must_be_inside_its_quote() -> None:
    assert value_in_quote("97153", "CPT 97153 (...): 40 units per week")
    assert not value_in_quote("9999", "CPT 97153")
    assert not value_in_quote(40, None)


def test_verify_field_requires_both_checks() -> None:
    quote = "CPT 97153 (Adaptive Behavior Treatment by Protocol): 40 units per week"
    assert verify_field("97153", quote, _LETTER)
    # Value inside a quote that is not in the letter: not verified.
    assert not verify_field("97153", "CPT 97153", "no letter here")
    # Quote present but for a different value: not verified.
    assert not verify_field("9999", quote, _LETTER)
