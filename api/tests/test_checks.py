"""POST /api/checks: CSV validation, golden stub results and persistence."""

import uuid

from httpx import Response
from sqlalchemy import func, select

from app.db.models.check_run import CheckRun, TherapySession
from app.samples.golden import golden_csv, golden_expected

_EXPECTED = {row["row_number"]: row for row in golden_expected()["rows"]}


async def _post_csv(client, csv_text: str) -> Response:  # noqa: ANN001
    return await client.post("/api/checks", json={"csv": csv_text})


async def test_golden_csv_returns_the_full_expected_history(client) -> None:  # noqa: ANN001
    response = await _post_csv(client, golden_csv())
    assert response.status_code == 201
    results = response.json()["results"]
    assert len(results) == 8
    for result in results:
        expected = _EXPECTED[result["row_number"]]
        assert result["result"] == expected["result"], result["row_number"]
        assert result["rules"] == expected["rules"], result["row_number"]
        assert result["units"] == expected["units"], result["row_number"]
    # Spot-check the demo beats: R5 block, per-week pacing, end-of-auth warning.
    block_missing_note = results[1]
    assert block_missing_note["result"] == "BLOCK"
    assert block_missing_note["rules"] == ["R5"]
    block_bucket = results[4]
    assert block_bucket["result"] == "BLOCK"
    assert block_bucket["rules"] == ["R3"]
    warn_expiry = results[6]
    assert warn_expiry["result"] == "WARN"
    assert warn_expiry["rules"] == ["R6"]
    block_no_auth = results[7]
    assert block_no_auth["result"] == "BLOCK"
    assert block_no_auth["rules"] == ["R1"]


async def test_rows_are_persisted_for_the_workspace(client) -> None:  # noqa: ANN001
    response = await _post_csv(client, golden_csv())
    run_id = response.json()["id"]
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        runs = (await session.scalars(select(CheckRun.id))).all()
        assert runs == [uuid.UUID(run_id)]
        assert await session.scalar(select(func.count()).select_from(TherapySession)) == 8


async def test_bad_header_is_rejected_with_row_error(client) -> None:  # noqa: ANN001
    response = await _post_csv(client, "wrong,header\nx,y\n")
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["error"] == "invalid_csv"
    assert detail["errors"][0]["row"] == 1


async def test_row_level_errors_report_row_numbers(client) -> None:  # noqa: ANN001
    header = "patient_ref,payer,cpt_code,date,minutes,provider_role,supervisor_ref,note_signed"
    bad_date = "PT-1001,Sunrise Health,97153,not-a-date,60,RBT,SUP-1,true"
    response = await _post_csv(client, f"{header}\n{bad_date}\n")
    assert response.status_code == 422
    errors = response.json()["detail"]["errors"]
    assert len(errors) == 1
    assert errors[0]["row"] == 2


async def test_empty_body_is_rejected(client) -> None:  # noqa: ANN001
    assert (await _post_csv(client, "")).status_code == 422
