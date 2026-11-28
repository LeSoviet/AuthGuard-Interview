"""POST /api/checks: full golden flow, engine-backed results and CSV validation."""

import uuid

from httpx import Response
from sqlalchemy import func, select

from app.db.models.check_run import CheckRun, TherapySession
from app.db.models.payer_config import PayerConfig
from app.samples.golden import golden_csv, golden_expected, golden_letter

_EXPECTED = {row["row_number"]: row for row in golden_expected()["rows"]}

# Same fictional values as scripts/seed_payer_config.py for Sunrise Health.
SUNRISE_SEED = (
    ("Sunrise Health", "97153", 32, 8),
    ("Sunrise Health", "97155", 24, 8),
    ("Sunrise Health", "97156", 16, 8),
)


async def _seed_payer_configs(client) -> None:  # noqa: ANN001
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        for payer, cpt_code, daily_max, remainder in SUNRISE_SEED:
            session.add(
                PayerConfig(
                    payer=payer,
                    cpt_code=cpt_code,
                    daily_max_units=daily_max,
                    rounding_min_remainder=remainder,
                )
            )
        await session.commit()


async def _approve_golden_letter(client) -> None:  # noqa: ANN001
    extracted = await client.post("/api/extractions", json={"text": golden_letter()})
    assert extracted.status_code == 201
    approved = await client.post(f"/api/authorizations/{extracted.json()['id']}/approve")
    assert approved.status_code == 200


async def _approve_and_check(client) -> Response:  # noqa: ANN001
    await _seed_payer_configs(client)
    await _approve_golden_letter(client)
    return await client.post("/api/checks", json={"csv": golden_csv()})


async def test_golden_csv_returns_the_full_expected_history(client) -> None:  # noqa: ANN001
    response = await _approve_and_check(client)
    assert response.status_code == 201
    results = response.json()["results"]
    assert len(results) == 8
    for result in results:
        expected = _EXPECTED[result["row_number"]]
        assert result["result"] == expected["result"], result["row_number"]
        assert result["rules"] == expected["rules"], result["row_number"]
        assert result["units"] == expected["units"], result["row_number"]

    # Spot-check the demo beats and their human-readable reasons.
    block_note = results[1]
    assert block_note["rules"] == ["R5"]
    assert "supervisor" in block_note["reasons"][0]["message"]
    block_unknown_cpt = results[2]
    assert block_unknown_cpt["rules"] == ["R2"]
    block_bucket = results[4]
    assert block_bucket["rules"] == ["R3"]
    warn_expiry = results[6]
    assert warn_expiry["result"] == "WARN"
    assert warn_expiry["rules"] == ["R6"]
    block_no_auth = results[7]
    assert block_no_auth["rules"] == ["R1"]


async def test_checks_without_an_approved_authorization_block_on_r1(client) -> None:  # noqa: ANN001
    await _seed_payer_configs(client)
    response = await client.post("/api/checks", json={"csv": golden_csv()})
    assert response.status_code == 201
    results = response.json()["results"]
    # Nothing approved in THIS workspace: every row blocks on R1, R5 still
    # applies (R1 only skips R2/R3/R6/R7), and no other rule fires.
    assert all(result["result"] == "BLOCK" for result in results)
    assert all("R1" in result["rules"] for result in results)
    assert all(not set(result["rules"]) & {"R2", "R3", "R6", "R7"} for result in results)
    assert results[1]["rules"] == ["R5", "R1"]


async def test_rows_are_persisted_for_the_workspace(client) -> None:  # noqa: ANN001
    response = await _approve_and_check(client)
    run_id = response.json()["id"]
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        runs = (await session.scalars(select(CheckRun.id))).all()
        assert runs == [uuid.UUID(run_id)]
        assert await session.scalar(select(func.count()).select_from(TherapySession)) == 8


async def test_bad_header_is_rejected_with_row_error(client) -> None:  # noqa: ANN001
    response = await client.post("/api/checks", json={"csv": "wrong,header\nx,y\n"})
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["error"] == "invalid_csv"
    assert detail["errors"][0]["row"] == 1


async def test_row_level_errors_report_row_numbers(client) -> None:  # noqa: ANN001
    header = "patient_ref,payer,cpt_code,date,minutes,provider_role,supervisor_ref,note_signed"
    bad_date = "PT-1001,Sunrise Health,97153,not-a-date,60,RBT,SUP-1,true"
    response = await client.post("/api/checks", json={"csv": f"{header}\n{bad_date}\n"})
    assert response.status_code == 422
    errors = response.json()["detail"]["errors"]
    assert len(errors) == 1
    assert errors[0]["row"] == 2


async def test_empty_body_is_rejected(client) -> None:  # noqa: ANN001
    assert (await client.post("/api/checks", json={"csv": ""})).status_code == 422
