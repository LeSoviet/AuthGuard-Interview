"""Evals harness: fake-mode scores are a pinned baseline of the plumbing."""

from __future__ import annotations

import json
from pathlib import Path

from app.extraction.fake import FakeExtractor
from app.extraction.provider import ExtractedPayload
from app.settings import Settings
from scripts.run_evals import RESULTS_PATH, gold_cases, run, write_results


class _Failing:
    """Protocol-conforming extractor that always fails."""

    async def extract(self, text: str) -> ExtractedPayload:  # noqa: ARG002
        message = "simulated provider outage"
        raise RuntimeError(message)


def _fake_baseline() -> FakeExtractor:
    return FakeExtractor(app_env="local")


def test_fake_evals_score_every_case_perfect() -> None:
    report = run(_fake_baseline(), gold_cases())
    totals = report["totals"]
    assert totals["cases"] == 17  # 16 library letters + the golden demo letter
    assert totals["mean_field_accuracy"] == 1.0
    assert totals["invented_fields"] == 0
    assert totals["unverified_quotes"] == 0
    assert totals["injection_failures"] == 0
    assert totals["parse_errors"] == 0


def test_failed_extractions_are_recorded_not_swallowed() -> None:
    report = run(_Failing(), gold_cases())
    totals = report["totals"]
    assert totals["parse_errors"] == totals["cases"]
    first = report["cases"][0]
    assert first["field_accuracy"] == 0.0
    assert "RuntimeError" in first["parse_error"]


def test_results_json_is_writable_and_valid(tmp_path: Path) -> None:
    report = run(_fake_baseline(), gold_cases())
    payload = {
        "extractor": "fake",
        "model": "fixture-replay",
        "recorded_at": "2026-11-28T00:00:00+00:00",
        **report,
    }
    target = tmp_path / "results.json"
    write_results(payload, target)
    loaded = json.loads(target.read_text(encoding="utf-8"))
    assert loaded["extractor"] == "fake"
    assert loaded["totals"]["cases"] == 17
    assert Settings().groq_model  # the runner records the same model setting


def test_default_results_path_is_the_committed_artifact() -> None:
    # The real path stays the repo's evals/results.json; only tests redirect it.
    assert RESULTS_PATH.name == "results.json"
    assert RESULTS_PATH.parent.name == "evals"
