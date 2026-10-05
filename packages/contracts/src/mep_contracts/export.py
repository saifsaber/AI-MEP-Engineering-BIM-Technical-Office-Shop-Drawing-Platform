"""Export the contracts as JSON Schema and guard against breaking changes (ADR-0007).

Pydantic models are the authoring source; the exported files in `schemas/contracts/v1/` are the published contract
for other languages (TypeScript types are generated from them in T-004). CI runs `--check`: the committed files must
match the models, and a change that would break existing consumers needs a new major version folder.

Compatibility mode (ADR-0007): BACKWARD. Every document valid under an older v1 schema must stay valid, and mean the
same, under a newer v1 schema, because stored records and events are read by newer code. So these are breaking:
removing a property, making a property required, narrowing a type (also inside list items, map values and anyOf
branches), removing enum values, changing a const or a default, tightening a constraint (pattern, format, length,
range, item count, additionalProperties) and adding a rule (allOf). Adding an optional property, widening a type,
adding an enum value and making a property optional are allowed.

Usage:
  python -m mep_contracts.export          # write schemas (refuses breaking changes to v1)
  python -m mep_contracts.export --check  # exit 1 if committed schemas are out of date or a change is breaking
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import BaseModel

from . import baselines, changes, checks, commands, connectors, core, engine, objects, quantities, traces

VERSION = "v1"
MODELS: dict[str, type[BaseModel]] = {
    "Quantity": quantities.Quantity,
    "Check": checks.Check,
    "GateResult": checks.GateResult,
    "EngineeringObject": objects.EngineeringObject,
    "Connector": connectors.Connector,
    "BaselineSet": baselines.BaselineSet,
    "BimCommand": commands.BimCommand,
    "BimCommandResult": commands.BimCommandResult,
    "ModelContext": commands.ModelContext,
    "ChangeSet": changes.ChangeSet,
    "DomainEvent": changes.DomainEvent,
    "EngineRequest": engine.EngineRequest,
    "EngineResult": engine.EngineResult,
    "TraceRecord": traces.TraceRecord,
    "Approval": checks.Approval,
    "Project": core.Project,
    "Revision": core.Revision,
    "Space": core.Space,
    "Load": core.Load,
    "Job": core.Job,
    "Artifact": core.Artifact,
}


def repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "MASTER.md").is_file():
            return parent
    raise RuntimeError("repository root (MASTER.md) not found")


def schema_dir(root: Path | None = None) -> Path:
    return (root or repo_root()) / "schemas" / "contracts" / VERSION


def build_schemas() -> dict[str, dict]:
    out = {}
    for name, model in MODELS.items():
        schema = model.model_json_schema(mode="validation")
        schema = {"$schema": "https://json-schema.org/draft/2020-12/schema",
                  "$id": f"schemas/contracts/{VERSION}/{name}.schema.json", **schema}
        out[name] = schema
    return out


def _types(s: dict) -> set[str]:
    """Allowed JSON types / referenced definitions of one schema node."""
    if "$ref" in s:
        return {"ref:" + s["$ref"].rsplit("/", 1)[-1]}
    if "anyOf" in s:
        result: set[str] = set()
        for option in s["anyOf"]:
            result |= _types(option)
        return result
    t = s.get("type")
    if isinstance(t, list):
        return set(t)
    if isinstance(t, str):
        return {t}
    if "enum" in s or "const" in s:
        return {"enum"}
    return {"any"}


_MISSING = object()
# keyword -> True when the new value is tighter than the old one
_TIGHTER = {
    "minimum": lambda new, old: new > old, "exclusiveMinimum": lambda new, old: new > old,
    "minLength": lambda new, old: new > old, "minItems": lambda new, old: new > old,
    "minProperties": lambda new, old: new > old,
    "maximum": lambda new, old: new < old, "exclusiveMaximum": lambda new, old: new < old,
    "maxLength": lambda new, old: new < old, "maxItems": lambda new, old: new < old,
    "maxProperties": lambda new, old: new < old,
}


def _canon(x: object) -> str:
    return json.dumps(x, sort_keys=True)


def _compare(old: dict, new: dict, where: str, out: list[str]) -> None:
    """Report changes in `new` that would reject or reinterpret documents valid under `old` (BACKWARD mode)."""
    old_t, new_t = _types(old), _types(new)
    if "any" not in new_t and not old_t <= new_t:
        out.append(f"{where}: allowed types narrowed {sorted(old_t)} -> {sorted(new_t)}")
    if old.get("default", _MISSING) != new.get("default", _MISSING):
        out.append(f"{where}: default changed {old.get('default', '<none>')!r} -> {new.get('default', '<none>')!r}")
    if "enum" in old and "enum" in new:
        removed = set(map(_canon, old["enum"])) - set(map(_canon, new["enum"]))
        if removed:
            out.append(f"{where}: enum values removed {sorted(removed)}")
    elif "enum" in new and "enum" not in old and new_t != {"enum"}:
        out.append(f"{where}: enum added (values restricted)")
    if "const" in new and old.get("const", _MISSING) != new["const"]:
        out.append(f"{where}: const changed or added")
    for key in ("pattern", "format", "propertyNames", "not", "if", "then", "contains"):
        if key in new and _canon(old.get(key)) != _canon(new[key]):
            out.append(f"{where}: '{key}' added or changed")
    for key, tighter in _TIGHTER.items():
        if key in new and (key not in old or tighter(new[key], old[key])):
            out.append(f"{where}: {key} tightened to {new[key]}")
    added_rules = {_canon(r) for r in new.get("allOf", [])} - {_canon(r) for r in old.get("allOf", [])}
    if added_rules:
        out.append(f"{where}: {len(added_rules)} rule(s) added to allOf")
    # objects
    old_props, new_props = old.get("properties", {}), new.get("properties", {})
    for prop in old_props:
        if prop not in new_props:
            out.append(f"{where}: property '{prop}' removed")
    for prop in set(new.get("required", [])) - set(old.get("required", [])):
        out.append(f"{where}: property '{prop}' became required")
    for prop, old_p in old_props.items():
        if prop in new_props:
            _compare(old_p, new_props[prop], f"{where}.{prop}", out)
    old_ap, new_ap = old.get("additionalProperties", True), new.get("additionalProperties", True)
    if new_ap is False and old_ap is not False:
        out.append(f"{where}: additionalProperties tightened to false")
    elif isinstance(new_ap, dict) and old_ap is True:
        out.append(f"{where}: additionalProperties restricted")
    elif isinstance(new_ap, dict) and isinstance(old_ap, dict):
        _compare(old_ap, new_ap, f"{where}{{*}}", out)
    # arrays
    if "items" in new:
        _compare(old.get("items", {}), new["items"], f"{where}[]", out)
    # anyOf branches with the same type are compared pairwise (e.g. list[str] | None)
    if "anyOf" in old and "anyOf" in new:
        for o in old["anyOf"]:
            same = [n for n in new["anyOf"] if _types(n) == _types(o) and "$ref" not in o]
            if same:
                _compare(o, same[0], f"{where}|{sorted(_types(o))[0]}", out)


def breaking_changes(old: dict, new: dict) -> list[str]:
    """Changes that would break documents valid under the old schema. See the module docstring for the policy."""
    out: list[str] = []
    _compare(old, new, old.get("title", "root"), out)
    old_defs, new_defs = old.get("$defs", {}), new.get("$defs", {})
    for name, old_def in old_defs.items():
        if name not in new_defs:
            out.append(f"$defs.{name} removed")
        else:
            _compare(old_def, new_defs[name], f"$defs.{name}", out)
    return out


def _dump(schema: dict) -> str:
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    check_only = "--check" in argv
    target = schema_dir()
    generated = build_schemas()
    problems: list[str] = []
    breaking: list[str] = []
    for name, schema in generated.items():
        path = target / f"{name}.schema.json"
        if path.is_file():
            committed = json.loads(path.read_text(encoding="utf-8"))
            breaking += [f"{name}: {b}" for b in breaking_changes(committed, schema)]
            if _dump(committed) != _dump(schema):
                problems.append(f"{name}: committed schema differs from the model")
        else:
            problems.append(f"{name}: schema file missing")
    stale = {p.stem.replace(".schema", "") for p in target.glob("*.schema.json")} - set(generated) if target.is_dir() else set()
    problems += [f"{s}: schema file has no model (removed contract is a breaking change)" for s in sorted(stale)]
    if breaking:
        print("BREAKING changes against the committed v1 contract (needs a new major version and consumer migration):")
        for b in breaking:
            print(f"  - {b}")
        return 2
    if check_only:
        if problems:
            print("contracts out of date; run: python -m mep_contracts.export")
            for p in problems:
                print(f"  - {p}")
            return 1
        print(f"contracts OK ({len(generated)} schemas, {VERSION})")
        return 0
    target.mkdir(parents=True, exist_ok=True)
    for name, schema in generated.items():
        (target / f"{name}.schema.json").write_text(_dump(schema), encoding="utf-8")
    print(f"wrote {len(generated)} schemas to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
