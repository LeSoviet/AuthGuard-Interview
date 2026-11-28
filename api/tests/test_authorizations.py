"""Review API: GET/PATCH ownership, drafting completeness, approve + audit."""

import uuid

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.db.models.audit import AuditEvent
from app.samples.golden import golden_letter

_EMPTY_TEXT = "this is not a recognizable letter"


async def _create_draft(client, text: str) -> dict:  # noqa: ANN001
    response = await client.post("/api/extractions", json={"text": text})
    assert response.status_code == 201
    return response.json()


async def test_get_owned_draft_round_trips(client) -> None:  # noqa: ANN001
    draft = await _create_draft(client, golden_letter())
    fetched = await client.get(f"/api/authorizations/{draft['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["patient_ref"]["value"] == "PT-1001"


async def test_cross_workspace_access_is_denied(client, app) -> None:  # noqa: ANN001
    draft = await _create_draft(client, golden_letter())

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as other:
        fetched = await other.get(f"/api/authorizations/{draft['id']}")
        assert fetched.status_code == 404
        patched = await other.patch(
            f"/api/authorizations/{draft['id']}",
            json={"patient_ref": {"value": "PT-9999"}},
        )
        assert patched.status_code == 404
        approved = await other.post(f"/api/authorizations/{draft['id']}/approve")
        assert approved.status_code == 404
    # Nothing leaked: the draft is still intact.
    got_back = await client.get(f"/api/authorizations/{draft['id']}")
    assert got_back.json()["patient_ref"]["value"] == "PT-1001"


async def test_patch_updates_value_and_columns_stay_consistent(client) -> None:  # noqa: ANN001
    draft = await _create_draft(client, golden_letter())
    patched = await client.patch(
        f"/api/authorizations/{draft['id']}",
        json={"patient_ref": {"value": "PT-2002", "quote": "manual edit"}},
    )
    assert patched.status_code == 200
    body = patched.json()
    assert body["patient_ref"]["value"] == "PT-2002"
    # Manual edits are human-confirmed by definition.
    assert body["patient_ref"]["flagged"] is False

    # The edit survives a full round trip (persisted, not just echoed).
    fetched = await client.get(f"/api/authorizations/{draft['id']}")
    assert fetched.json()["patient_ref"]["value"] == "PT-2002"


async def test_confirm_clears_flagged_fields(client) -> None:  # noqa: ANN001
    tampered = golden_letter().replace("40 units per week", "45 units per week")
    draft = await _create_draft(client, tampered)
    confirmed = await client.patch(
        f"/api/authorizations/{draft['id']}",
        json={"confirm": [f"lines[0].{key}" for key in ("cpt_code", "units_approved", "period")]},
    )
    assert confirmed.status_code == 200
    for key in ("cpt_code", "units_approved", "period"):
        assert confirmed.json()["lines"][0][key]["flagged"] is False


async def test_partial_draft_cannot_be_approved(client) -> None:  # noqa: ANN001
    draft = await _create_draft(client, _EMPTY_TEXT)
    response = await client.post(f"/api/authorizations/{draft['id']}/approve")
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["error"] == "incomplete_authorization"
    assert "patient_ref" in detail["missing_fields"]
    assert "lines" in detail["missing_fields"]


async def test_approve_completes_and_writes_audit(client) -> None:  # noqa: ANN001
    draft = await _create_draft(client, golden_letter())
    approved = await client.post(f"/api/authorizations/{draft['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    async with session_factory() as session:
        events = (await session.scalars(select(AuditEvent))).all()
        assert len(events) == 1
        assert events[0].action == "approve_prior_auth"
        assert events[0].field_names[:5] == [
            "patient_ref",
            "payer",
            "auth_number",
            "start_date",
            "end_date",
        ]
        assert events[0].entity_id == uuid.UUID(draft["id"])

    # Approving twice is rejected.
    again = await client.post(f"/api/authorizations/{draft['id']}/approve")
    assert again.status_code == 409


async def test_patch_writes_an_audit_event_with_field_names_only(client) -> None:  # noqa: ANN001
    """Hard rule 7: every approval OR edit writes an audit event (IDs+fields)."""
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    draft = await _create_draft(client, golden_letter())

    assert (await client.get("/api/me")).status_code == 200
    patched = await client.patch(
        f"/api/authorizations/{draft['id']}",
        json={"patient_ref": {"value": "PT-2002"}},
    )
    assert patched.status_code == 200

    async with session_factory() as session:
        events = (await session.scalars(select(AuditEvent))).all()
    assert len(events) == 1
    assert events[0].action == "edit_prior_auth"
    assert events[0].field_names == ["patient_ref"]  # names only, never values
    assert events[0].entity_id == uuid.UUID(draft["id"])


async def test_confirm_only_patch_audits_the_confirmed_path(client) -> None:  # noqa: ANN001
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    tampered = golden_letter().replace("40 units per week", "45 units per week")
    draft = await _create_draft(client, tampered)
    confirmed = await client.patch(
        f"/api/authorizations/{draft['id']}",
        json={"confirm": ["lines[0].units_approved"]},
    )
    assert confirmed.status_code == 200

    async with session_factory() as session:
        actions = (await session.scalars(select(AuditEvent.action))).all()
        fields = (await session.scalars(select(AuditEvent.field_names))).first()
    assert actions == ["edit_prior_auth"]
    assert fields == ["lines[0].units_approved"]


async def test_noop_patch_writes_no_audit_event(client) -> None:  # noqa: ANN001
    session_factory = client._transport.app.state.session_factory  # noqa: SLF001
    draft = await _create_draft(client, golden_letter())
    response = await client.patch(f"/api/authorizations/{draft['id']}", json={})
    assert response.status_code == 200

    async with session_factory() as session:
        assert (await session.scalars(select(AuditEvent.id))).all() == []


async def test_unknown_id_is_404(client) -> None:  # noqa: ANN001
    random_id = uuid.uuid4()
    assert (await client.get(f"/api/authorizations/{random_id}")).status_code == 404
    assert (await client.post(f"/api/authorizations/{random_id}/approve")).status_code == 404
