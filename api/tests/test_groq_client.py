"""Groq client contract: strict schema, capped input, parsed validation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from types import SimpleNamespace

import pytest
from pydantic import SecretStr, ValidationError

from app.extraction.groq_client import GroqExtractor
from app.settings import INPUT_MAX_CHARS, Settings

_VALID_PAYLOAD = {
    "patient_ref": {"value": "PT-2001", "quote": "Patient reference: PT-2001"},
    "payer": {"value": "Sunrise Health", "quote": "Sunrise Health"},
    "auth_number": {
        "value": "AU-2026-441711",
        "quote": "Authorization number: AU-2026-441711",
    },
    "start_date": {
        "value": "2026-10-01",
        "quote": "Coverage period: 2026-10-01 through 2026-12-31",
    },
    "end_date": {
        "value": "2026-12-31",
        "quote": "Coverage period: 2026-10-01 through 2026-12-31",
    },
    "lines": [],
}


@dataclass
class _FakeMessage:
    content: str


@dataclass
class _FakeChoice:
    message: _FakeMessage


@dataclass
class _FakeResponse:
    choices: list[_FakeChoice]


@dataclass
class _FakeCompletions:
    calls: list[dict] = field(default_factory=list)
    content: str = json.dumps(_VALID_PAYLOAD)

    async def create(self, **kwargs) -> _FakeResponse:  # noqa: ANN003
        self.calls.append(kwargs)
        return _FakeResponse([_FakeChoice(_FakeMessage(self.content))])


class _FakeGroq:
    """Duck-typed AsyncGroq: records call kwargs, replays a canned response."""

    def __init__(self) -> None:
        self.completions = _FakeCompletions()
        self.chat = SimpleNamespace(completions=self.completions)


def _settings() -> Settings:
    return Settings(groq_api_key=SecretStr("gsk_test_key"), extractor="groq")


def _extractor(content: str | None = None) -> tuple[GroqExtractor, _FakeCompletions]:
    fake = _FakeGroq()
    if content is not None:
        fake.completions.content = content
    return GroqExtractor(_settings(), client=fake), fake.completions


async def test_strict_schema_is_sent_and_response_validated() -> None:
    extractor, completions = _extractor()
    payload = await extractor.extract("any letter body")

    [call] = completions.calls
    assert call["model"] == Settings().groq_model
    assert call["temperature"] == 0
    assert call["response_format"]["type"] == "json_schema"
    assert call["response_format"]["json_schema"]["strict"] is True
    schema = call["response_format"]["json_schema"]["schema"]
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    assert payload.patient_ref.value == "PT-2001"
    # Dates stay strings here; drafting parses them downstream.
    assert payload.start_date.value == "2026-10-01"


async def test_request_reserves_room_for_reasoning_tokens() -> None:
    # A truncated JSON answer comes back as 400 json_validate_failed, so the
    # thinking budget and the answer must both fit in max_completion_tokens.
    extractor, completions = _extractor()
    await extractor.extract("any letter body")
    [call] = completions.calls
    assert call["reasoning_effort"] == "low"
    assert call["include_reasoning"] is False
    assert call["max_completion_tokens"] >= 4096


async def test_units_must_be_an_integer() -> None:
    numeric_string = json.loads(json.dumps(_VALID_PAYLOAD))
    numeric_string["lines"] = [
        {
            "cpt_code": {"value": "97153", "quote": "CPT 97153: 40 units per week"},
            "units_approved": {"value": "40", "quote": "CPT 97153: 40 units per week"},
            "period": {"value": "per_week", "quote": "40 units per week"},
        }
    ]
    extractor, _completions = _extractor(content=json.dumps(numeric_string))
    payload = await extractor.extract("letter")
    # The schema asks for an integer; a numeric string is coerced, not dropped.
    assert payload.lines[0].units_approved.value == 40


async def test_input_is_capped_before_leaving_the_process() -> None:
    extractor, completions = _extractor()
    await extractor.extract("x" * (INPUT_MAX_CHARS + 500))
    [call] = completions.calls
    letter = call["messages"][1]["content"]
    # The wrapper text is fixed; the capped letter contributes exactly the cap.
    body = re.search(r"<letter>\n(.*)\n</letter>", letter, re.DOTALL)
    assert body is not None
    assert len(body[1]) == INPUT_MAX_CHARS


async def test_unparseable_model_output_raises_for_the_caller() -> None:
    extractor, _completions = _extractor(content="<not json>")
    with pytest.raises(json.JSONDecodeError):
        await extractor.extract("letter")


async def test_model_output_missing_fields_fails_validation() -> None:
    incomplete = json.dumps({"patient_ref": {"value": None, "quote": None}})
    extractor, _completions = _extractor(content=incomplete)
    with pytest.raises(ValidationError, match="lines"):
        await extractor.extract("letter")


def test_client_requires_the_api_key() -> None:
    with pytest.raises(RuntimeError):
        GroqExtractor(Settings(extractor="groq", groq_api_key=None))
