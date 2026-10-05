"""Published JSON Schemas stay in sync with the models, and breaking changes are detected (plan p.27, ADR-0007)."""
import copy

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
                           "c": {"$ref": "#/$defs/Mode"}},
            "$defs": {"Mode": {"enum": ["x", "y"], "type": "string", "title": "Mode"}}}


def test_additive_optional_field_is_not_breaking():
    new = _base()
    new["properties"]["d"] = {"type": "string"}
    assert export.breaking_changes(_base(), new) == []


def test_removed_field_new_required_field_and_narrowed_type_are_breaking():
    removed = _base(); del removed["properties"]["b"]
    required = _base(); required["required"].append("b")
    narrowed = _base(); narrowed["properties"]["b"] = {"type": "integer"}
    assert any("removed" in m for m in export.breaking_changes(_base(), removed))
    assert any("became required" in m for m in export.breaking_changes(_base(), required))
    assert any("narrowed" in m for m in export.breaking_changes(_base(), narrowed))


def test_removed_enum_value_and_removed_definition_are_breaking():
    enum_cut = _base(); enum_cut["$defs"]["Mode"]["enum"] = ["x"]
    def_cut = copy.deepcopy(_base()); del def_cut["$defs"]["Mode"]
    assert any("enum values removed" in m for m in export.breaking_changes(_base(), enum_cut))
    assert any("$defs.Mode removed" in m for m in export.breaking_changes(_base(), def_cut))


def test_widening_a_type_is_not_breaking():
    wider = _base(); wider["properties"]["a"] = {"anyOf": [{"type": "string"}, {"type": "null"}]}
    assert export.breaking_changes(_base(), wider) == []
