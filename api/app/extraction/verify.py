"""Quote verification: pure functions, testable without any network or DB.

Letter text is untrusted input (AGENTS.md hard rule 8). A value is only marked
verified when its quote is found in the letter AND the value itself appears in
the quote. Failures keep the value but flag it for explicit human confirmation.
"""

from __future__ import annotations

import re

_WS = re.compile(r"\s+")


def normalize(value: str) -> str:
    """Casefold and collapse whitespace so formatting noise cannot hide matches."""
    return _WS.sub(" ", value).strip().casefold()


def quote_matches_source(quote: str | None, source: str) -> bool:
    """Check that the quote is present in the (normalized) letter."""
    if not quote or not source:
        return False
    return normalize(quote) in normalize(source)


def value_in_quote(value: str | int | None, quote: str | None) -> bool:
    """Require the value to appear verbatim inside its own quote (no invention)."""
    if value is None or not quote:
        return False
    return normalize(str(value)) in normalize(quote)


def verify_field(
    value: str | int | None,
    quote: str | None,
    source: str,
) -> bool:
    """Verify a field only when both checks hold."""
    return value_in_quote(value, quote) and quote_matches_source(quote, source)
