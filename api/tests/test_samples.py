"""GET /api/samples returns the golden fixtures verbatim."""

from app.samples.golden import golden_csv, golden_letter


async def test_samples_include_golden_letter_and_csv(client) -> None:  # noqa: ANN001
    response = await client.get("/api/samples")
    assert response.status_code == 200
    body = response.json()
    assert body["letters"][0]["text"] == golden_letter()
    assert body["csvs"][0]["content"] == golden_csv()
    # The golden auth number must be extractable from the served letter.
    assert "AU-2026-441707" in body["letters"][0]["text"]
