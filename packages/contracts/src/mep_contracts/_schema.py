"""Helpers that publish cross-field rules in the exported JSON Schema (ADR-0007, review C-05).

Pydantic validators enforce the rules for Python callers. The same rules are added to the published schema as
JSON Schema 2020-12 `if`/`then` blocks, so a producer in another language that validates against
`schemas/contracts/v1` is held to them too. Rules JSON Schema cannot express (comparing two fields, magnitudes after
unit conversion, uniqueness of tuples, model context) stay Python-only and are listed in ADR-0007.
"""
from __future__ import annotations

from typing import Any, Callable

Schema = dict[str, Any]


def when(field: str, value: Any) -> Schema:
    """Condition: `field` is present and equals `value`."""
    return {"properties": {field: {"const": value}}, "required": [field]}


def when_in(field: str, values: list[Any]) -> Schema:
    """Condition: `field` is present and one of `values`."""
    return {"properties": {field: {"enum": values}}, "required": [field]}


def rule(if_: Schema, then: Schema) -> Schema:
    return {"if": if_, "then": then}


def non_empty(field: str) -> Schema:
    """`field` is present and is a non-empty string or list."""
    return {"required": [field], "properties": {field: {"not": {"type": "null"}, "minLength": 1, "minItems": 1}}}


def present(*fields: str) -> Schema:
    """Each field is present and not null."""
    return {"required": list(fields), "properties": {f: {"not": {"type": "null"}} for f in fields}}


def absent_or_null(field: str) -> Schema:
    return {"properties": {field: {"type": "null"}}}


def rules(*items: Schema) -> Callable[[Schema, type], None]:
    """`json_schema_extra` hook that appends the rules to the model's `allOf`."""
    def extend(schema: Schema, _model: type) -> None:
        schema.setdefault("allOf", []).extend(items)
    return extend
