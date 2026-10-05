"""Published JSON Schemas stay in sync with the models, and breaking changes are detected (plan p.27, ADR-0007).

Compatibility mode is BACKWARD: documents valid under an older v1 schema must stay valid, with the same meaning."""
import copy

import pytest

from mep_contracts import export


def test_committed_schemas_match_the_models():
    assert export.main(["--check"]) == 0


def test_every_model_has_a_published_schema_with_id():
    schemas = export.build_schemas()
    assert set(schemas) == set(export.MODELS)
    for name, s in schemas.items():
        assert s["$id"] == f"schemas/contracts/v1/{name}.schema.json"


def _base():
    return {"title": "X", "type": "object", "additionalProperties": False, "required": ["a"],
            "properties": {"a": {"type": "string"}, "b": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
                           "c": {"$ref": "#/$defs/Mode"},
                           "dry_run": {"type": "boolean", "default": True},
                           "ids": {"type": "array", "items": {"type": "string"}},
                           "params": {"type": "object", "additionalProperties": {"anyOf": [
                               {"type": "string"}, {"type": "boolean"}]}},
                           "name": {"type": "string", "minLength": 1},
                           "tags": {"anyOf": [{"type": "array", "items": {"type": "string"}}, {"type": "null"}]}},
            "$defs": {"Mode": {"enum": ["x", "y"], "type": "string", "title": "Mode"}}}


def _changed(edit):
    new = copy.deepcopy(_base())
    edit(new)
    return export.breaking_changes(_base(), new)


def _set(path, value):
    def edit(s):
        node = s
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
    return edit


@pytest.mark.parametrize("label, edit", [
    ("additive optional field", _set(["properties", "d"], {"type": "string"})),
    ("widened type", _set(["properties", "a"], {"anyOf": [{"type": "string"}, {"type": "null"}]})),
    ("enum value added", _set(["$defs", "Mode", "enum"], ["x", "y", "z"])),
    ("required made optional", _set(["required"], [])),
    ("constraint relaxed", _set(["properties", "name", "minLength"], 0)),
])
def test_backward_compatible_changes_are_allowed(label, edit):
    assert _changed(edit) == [], label


@pytest.mark.parametrize("label, edit, expect", [
    ("removed field", lambda s: s["properties"].pop("b"), "removed"),
    ("new required field", _set(["required"], ["a", "b"]), "became required"),
    ("narrowed type", _set(["properties", "b"], {"type": "integer"}), "narrowed"),
    ("removed enum value", _set(["$defs", "Mode", "enum"], ["x"]), "enum values removed"),
    ("removed definition", lambda s: s["$defs"].pop("Mode"), "$defs.Mode removed"),
    ("additionalProperties tightened", _set(["properties", "params", "additionalProperties"], False),
     "additionalProperties tightened"),
    # review C-08 / E11a-e
    ("safety default flipped", _set(["properties", "dry_run", "default"], False), "default changed"),
    ("default removed", lambda s: s["properties"]["dry_run"].pop("default"), "default changed"),
    ("list item type narrowed", _set(["properties", "ids", "items"], {"type": "integer"}), "ids[]"),
    ("map value type narrowed", _set(["properties", "params", "additionalProperties"], {"type": "string"}),
     "params{*}"),
    ("constraint tightened", _set(["properties", "name", "minLength"], 3), "minLength tightened"),
    ("pattern added", _set(["properties", "a", "pattern"], "^[a-z]+$"), "'pattern' added"),
    ("rule added", _set(["allOf"], [{"if": {"properties": {"a": {"const": "x"}}}, "then": {"required": ["b"]}}]),
     "rule(s) added"),
    ("item type narrowed inside an optional list", _set(["properties", "tags", "anyOf", 0, "items"],
                                                         {"type": "integer"}), "tags|array[]"),
    ("const changed", _set(["properties", "a"], {"type": "string", "const": "fixed"}), "const"),
])
def test_breaking_changes_are_detected(label, edit, expect):
    found = _changed(edit)
    assert any(expect in m for m in found), (label, found)


def test_committed_contract_safety_default_flip_is_caught():
    """E11a on the real BimCommand schema: dry_run true -> false is breaking."""
    schemas = export.build_schemas()
    old = schemas["BimCommand"]
    new = copy.deepcopy(old)
    new["properties"]["dry_run"]["default"] = False
    assert any("dry_run: default changed" in m for m in export.breaking_changes(old, new))
