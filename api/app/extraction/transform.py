"""Pydantic -> Groq strict JSON schema.

Groq structured outputs with strict: true require (console.groq.com/docs/structured-outputs):
- every object sets additionalProperties: false;
- every property is listed in required;
- no defaults: optional data must be nullable instead.

Pydantic's model_json_schema does none of that by default, so this module
post-processes it. Tests pin the invariants so a Pydantic upgrade cannot quietly
break the schema contract.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

_JSON_SCHEMA_REF = "$ref"
_DEFS_KEY = "$defs"
_REF_PATH_PREFIX = "#/$defs/"


def _inline_ref(node: dict[str, Any], defs: dict[str, Any]) -> dict[str, Any]:
    ref = node[_JSON_SCHEMA_REF]
    name = ref.removeprefix(_REF_PATH_PREFIX)
    target: dict[str, Any] = defs[name]
    # Inline the referenced definition, keeping sibling keys (description etc.).
    merged: dict[str, Any] = {**target, **{k: v for k, v in node.items() if k != _JSON_SCHEMA_REF}}
    return _strictify(merged, defs)


def _strictify(node: Any, defs: dict[str, Any]) -> Any:
    if isinstance(node, list):
        return [_strictify(item, defs) for item in node]
    if not isinstance(node, dict):
        return node
    if _JSON_SCHEMA_REF in node:
        return _inline_ref(node, defs)
    return {key: _strictify(value, defs) for key, value in node.items()}


def _close_objects(node: Any) -> Any:
    if isinstance(node, list):
        return [_close_objects(item) for item in node]
    if not isinstance(node, dict):
        return node
    closed = {key: _close_objects(value) for key, value in node.items()}
    if closed.get("type") == "object" and "properties" in closed:
        # Groq strict: every object closed, every property required.
        properties: dict[str, Any] = closed["properties"]
        closed["additionalProperties"] = False
        closed["required"] = list(properties)
    return closed


def _strip_defaults(node: Any) -> Any:
    """Defaults are not allowed under strict schema: everything is required/nullable."""
    if isinstance(node, list):
        return [_strip_defaults(item) for item in node]
    if not isinstance(node, dict):
        return node
    return {key: _strip_defaults(value) for key, value in node.items() if key != "default"}


def to_strict_json_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Flatten $defs, strip defaults, require every property and close all objects.

    The resulting dict is the schema for response_format json_schema (strict).
    """
    schema = model.model_json_schema()
    defs: dict[str, Any] = dict(schema.pop(_DEFS_KEY, {}))
    schema = _strip_defaults(schema)
    flattened = _strictify(schema, defs)
    return _close_objects(flattened)
