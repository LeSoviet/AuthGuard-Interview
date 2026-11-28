"""POST /api/extractions: draft creation, quote verification and input limits."""

from httpx import Response

from app.samples.golden import golden_letter


async def _extract(client, text: str) -> Response:  # noqa: ANN001
    return await client.post("/api/extractions", json={"text": text})


async def test_golden_text_creates_fully_verified_draft(client) -> None:  # noqa: ANN001
    response = await _extract(client, golden_letter())
    assert response.status_code == 201
    draft = response.json()

    assert draft["status"] == "draft"
    assert draft["patient_ref"] == {
        "value": "PT-1001",
        "quote": "Patient reference: PT-1001",
        "verified": True,
        "flagged": False,
    }
    assert draft["payer"]["value"] == "Sunrise Health"
    assert draft["auth_number"]["value"] == "AU-2026-441707"
    assert draft["start_date"]["value"] == "2026-09-01"
    assert draft["end_date"]["value"] == "2027-02-28"

    [line_97153, line_97155] = draft["lines"]
    assert line_97153["cpt_code"]["value"] == "97153"
    assert line_97153["units_approved"]["value"] == 40
    assert line_97153["period"]["value"] == "per_week"
    assert line_97155["units_approved"]["value"] == 100
    assert line_97155["period"]["value"] == "per_auth"
    assert all(
        evidence["verified"] and not evidence["flagged"]
        for line in draft["lines"]
        for evidence in line.values()
    )


async def test_tampered_text_flags_unverifiable_quotes(client) -> None:  # noqa: ANN001
    # Change the units in the letter: the stored quote no longer matches, so the
    # fields of that line must be flagged for human confirmation.
    tampered = golden_letter().replace("40 units per week", "45 units per week")
    draft = (await _extract(client, tampered)).json()
    line = draft["lines"][0]
    assert line["cpt_code"]["flagged"] is True
    assert line["units_approved"]["flagged"] is True
    assert line["period"]["flagged"] is True
    # Untouched fields stay verified.
    assert draft["patient_ref"]["verified"] is True


async def test_unknown_text_returns_never_guessed_nulls(client) -> None:  # noqa: ANN001
    draft = (await _extract(client, "this is not a recognizable letter")).json()
    assert draft["patient_ref"] == {
        "value": None,
        "quote": None,
        "verified": False,
        "flagged": False,
    }
    assert draft["lines"] == []


async def test_request_validation_bounds_text(client) -> None:  # noqa: ANN001
    too_long = "a" * 20_001
    assert (await _extract(client, "")).status_code == 422
    assert (await _extract(client, too_long)).status_code == 422
