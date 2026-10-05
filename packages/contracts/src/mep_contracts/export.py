"""Export the contracts as JSON Schema and guard against breaking changes (ADR-0007).

Pydantic models are the authoring source; the exported files in `schemas/contracts/v1/` are the published contract
for other languages (TypeScript types are generated from them in T-004). CI runs `--check`: the committed files must
match the models, and a change that would break existing consumers needs a new major version folder.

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


def _compare_object(old: dict, new: dict, where: str, out: list[str]) -> None:
    old_props, new_props = old.get("properties", {}), new.get("properties", {})
    for prop in old_props:
        if prop not in new_props:
            out.append(f"{where}: property '{prop}' removed")
    for prop in set(new.get("required", [])) - set(old.get("required", [])):
        out.append(f"{where}: property '{prop}' became required")
    if old.get("additionalProperties", True) is not False and new.get("additionalProperties", True) is False:
        out.append(f"{where}: additionalProperties tightened to false")
    for prop, old_p in old_props.items():
        new_p = new_props.get(prop)
        if new_p is None:
            continue
        old_t, new_t = _types(old_p), _types(new_p)
        if "any" not in new_t and not old_t <= new_t:
            out.append(f"{where}.{prop}: allowed types narrowed {sorted(old_t)} -> {sorted(new_t)}")
    if "enum" in old and "enum" in new:
        removed = set(map(str, old["enum"])) - set(map(str, new["enum"]))
        if removed:
            out.append(f"{where}: enum values removed {sorted(removed)}")


def breaking_changes(old: dict, new: dict) -> list[str]:
    """Changes that would break consumers of the old schema. Additive changes are allowed."""
    out: list[str] = []
    _compare_object(old, new, old.get("title", "root"), out)
    old_defs, new_defs = old.get("$defs", {}), new.get("$defs", {})
    for name, old_def in old_defs.items():
        if name not in new_defs:
            out.append(f"$defs.{name} removed")
        else:
            _compare_object(old_def, new_defs[name], f"$defs.{name}", out)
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
