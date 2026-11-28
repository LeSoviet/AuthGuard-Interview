"""Synthetic letter library: fixture cases for the fake extractor and the evals.

One source of truth: api/app/samples/library/ holds the letters (txt) plus an
index with expected values and verbatim quotes. The fake extractor replays these
fixtures; the evals runner (api/scripts/run_evals.py) scores any extractor —
fake or Groq — against the same expectations.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from typing import Any

from app.extraction.verify import normalize

_LIBRARY_PACKAGE = "app.samples"
_LIBRARY_DIR = "library"


@dataclass(frozen=True)
class LibraryCase:
    """One synthetic letter with its expected extraction and verbatim quotes."""

    id: str
    title: str
    category: str
    marker: str
    text: str
    expected: dict[str, Any]
    quotes: dict[str, Any] = field(default_factory=dict)


def _library_root() -> Any:
    return resources.files(_LIBRARY_PACKAGE) / _LIBRARY_DIR


@lru_cache(maxsize=1)
def _index() -> dict[str, Any]:
    return json.loads(_library_root().joinpath("index.json").read_text(encoding="utf-8"))


def library_cases() -> Iterator[LibraryCase]:
    for case in _index()["cases"]:
        text = _library_root().joinpath(case["file"]).read_text(encoding="utf-8")
        yield LibraryCase(
            id=case["id"],
            title=case["title"],
            category=case["category"],
            marker=case["marker"],
            text=text,
            expected=case["expected"],
            quotes=case.get("quotes", {}),
        )


def case_for_text(text: str) -> LibraryCase | None:
    """Match a letter by quote-verified evidence, most hits wins.

    Markers alone are ambiguous (amendments quote the previous auth number), so
    cases are scored by how many of their verbatim quotes appear in the text.
    """
    needle = normalize(text)
    best: tuple[int, LibraryCase] | None = None
    for case in library_cases():
        hits = sum(1 for quote in _case_strings(case) if quote and normalize(quote) in needle)
        if hits and (best is None or hits > best[0]):
            best = (hits, case)
    return best[1] if best else None


def _case_strings(case: LibraryCase) -> list[str]:
    """Marker plus every expected quote, flattened (never empty strings)."""
    strings = [case.marker]
    for value in case.quotes.values():
        if value is None:
            continue
        if isinstance(value, str):
            strings.append(value)
        elif isinstance(value, list):
            for item in value:
                strings.extend(str(part) for part in item.values() if part)
    return [item for item in strings if item]
