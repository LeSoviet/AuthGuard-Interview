"""The Groq strict JSON schema contract, pinned with tests.

Groq structured outputs (strict: true) demand: no $refs, every object closed
with additionalProperties: false, every property required, no defaults, and
nullability expressed as ["type","null"]. A Pydantic upgrade must not break this.
"""

import json
from typing import Any

from app.extraction.provider import ExtractedPayload
from app.extraction.transform import to_strict_json_schema


def _objects(node: Any) -> list[dict[str, Any]]:
    if isinstance(node, list):
        return [obj for item in node for obj in _objects(item)]
    if not isinstance(node, dict):
        return []
    found = [node] if node.get("type") == "object" and "properties" in node else []
    return found + [obj for value in node.values() for obj in _objects(value)]


def test_schema_is_flat_strict_and_fully_required() -> None:
    schema = to_strict_json_schema(ExtractedPayload)
    dumped = json.dumps(schema)

    assert "$defs" not in dumped
    assert "$ref" not in dumped
    assert "default" not in dumped
    for obj in _objects(schema):
        assert obj["additionalProperties"] is False
        assert set(obj["required"]) == set(obj["properties"])


def test_optional_fields_stay_nullable() -> None:
    schema = to_strict_json_schema(ExtractedPayload)
    # ExtractedField.value is str|int|None: null must remain an explicit option.
    value_schema = schema["properties"]["patient_ref"]["properties"]["value"]
    variants = value_schema.get("anyOf", [value_schema])
    assert "null" in {variant.get("type") for variant in variants}


def test_lines_items_are_strict_objects() -> None:
    schema = to_strict_json_schema(ExtractedPayload)
    lines_schema = schema["properties"]["lines"]
    items_schema = lines_schema["items"]
    assert items_schema["additionalProperties"] is False
    assert set(items_schema["required"]) == {"cpt_code", "units_approved", "period"}
