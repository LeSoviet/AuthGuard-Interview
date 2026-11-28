"""GET /healthz and GET /api/me contract checks."""


async def test_healthz(client) -> None:  # noqa: ANN001
    response = await client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_me_defaults_to_free_plan(client) -> None:  # noqa: ANN001
    response = await client.get("/api/me")
    assert response.status_code == 200
    body = response.json()
    assert body["plan"] == "free"
    assert body["usage"] == 0
    assert body["limit"] == 3
    assert body["workspace_id"]
