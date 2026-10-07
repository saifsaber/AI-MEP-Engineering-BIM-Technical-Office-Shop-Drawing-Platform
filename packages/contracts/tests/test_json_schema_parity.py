"""The published JSON Schemas enforce the same rules as the Python models (review C-05, ADR-0007).

Each case is a JSON document. It is validated twice: by the Pydantic model (JSON mode) and by the committed schema in
`schemas/contracts/v1` with a JSON Schema 2020-12 validator, as a producer in another language would. Both must give
the expected answer. The few rules JSON Schema cannot express are listed in PYTHON_ONLY (and in ADR-0007).
"""
import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from mep_contracts import export

SCHEMA_DIR = Path(__file__).resolve().parents[3] / "schemas" / "contracts" / "v1"
H = "sha256:" + "a" * 64
T = "2026-10-05T12:00:00Z"
V230 = {"value": 230, "unit": "V", "basis": "line_to_neutral"}


def schema_valid(model: str, doc: dict) -> bool:
    schema = json.loads((SCHEMA_DIR / f"{model}.schema.json").read_text(encoding="utf-8"))
    return Draft202012Validator(schema).is_valid(doc)


def model_valid(model: str, doc: dict) -> bool:
    try:
        export.MODELS[model].model_validate_json(json.dumps(doc))
        return True
    except ValidationError:
        return False


def edit(base: dict, **changes) -> dict:
    """Copy `base` with changes; a value of `...` deletes the key."""
    doc = copy.deepcopy(base)
    for key, value in changes.items():
        if value is ...:
            doc.pop(key, None)
        else:
            doc[key] = value
    return doc


QTY = {"value": 40, "unit": "W", "basis": "rated"}
CHECK = {"check_id": "c1", "object_ids": ["circuit-1"], "outcome": "PASS", "verification": "VERIFIED",
         "required_for_issue": True, "gate": "ENGINEERING_COMPLIANCE", "input_revision": "r7",
         "baseline_set_id": "b3"}
OBJ = {"object_id": "obj_" + "1" * 32, "project_id": "p", "revision": 1, "category": "LightingFixture",
       "stage": "DETAILED_DESIGN", "design": {"load": QTY}, "provenance": {"created_by": "u", "created_at": T},
       "valid_from": T}
AS_BUILT = {"evidence_ids": ["photo-1"], "accepted_by": "eng-1", "verified_at": T}
CMD = {"command_id": "cmd-1", "idempotency_key": "idem-0001", "project_id": "p", "model_id": "m",
       "expected_model_revision": "r6", "actor_id": "u", "operation": "PlaceFixture", "object_id": "obj-L1",
       "family_version_id": "fam", "type_id": "T-600", "host_object_id": "ceiling-205",
       "position": {"x": 1, "y": 2, "z": 3, "unit": "mm", "coordinate_system_id": "cs"}, "level_id": "L2",
       "rule_baseline_id": "b", "correlation_id": "wf"}
BLOCKING = {"check_id": "f", "object_ids": ["o"], "outcome": "BLOCKED", "verification": "VERIFIED",
            "required_for_issue": False, "reason_code": "HOST_NOT_FOUND"}
RESULT = {"status": "APPLIED", "command_id": "cmd-1", "before_revision": "r6", "after_revision": "r7",
          "evidence_refs": ["readback"], "changed_object_ids": ["obj-L1"]}
PACK = {"id": "KSA-ELEC", "version": "2026.1"}
REQ = {"project_id": "p", "revision_id": "r7", "input_snapshot_hash": H, "engine": {"id": "e", "version": "1"},
       "rule_pack": PACK, "baseline_set_id": "b3", "mode": "professional", "entities": ["c1"]}
PROV = {"input_snapshot_hash": H, "engine": {"id": "e", "version": "1"}, "method": {"id": "m", "version": "1"},
        "rule_pack": PACK, "limitations": []}
BLOCKER = {"code": "SOURCE_MISSING", "severity": "blocker", "required_field": "source.fault_level"}
ENG_RESULT = {"run_id": "run-1", "status": "completed", "provenance": PROV,
              "results": [{"entity_id": "c1", "name": "design_current", "quantity": {"value": 16.0, "unit": "A"}}]}
LOAD = {"load_id": "l", "object_id": "o", "active_power": {"value": 900, "unit": "W", "basis": "connected"},
        "power_factor": 0.9, "phases": 3, "voltage": {"value": 400, "unit": "V", "basis": "line_to_line"}}
TRACE = {"trace_id": "t", "workflow_run": "w", "step_id": "s", "attempt": 1, "execution_class": "B", "outcome": "ok"}
HASHES = {k: H for k in ("code_snapshot", "authority_profile", "template_set", "bim_standard", "workflow_version")}
BASELINE = {"baseline_set_id": "b", "project_id": "p", "code_snapshot_id": "c", "authority_profile_id": "a",
            "template_set_id": "t", "bim_standard_id": "s", "workflow_version": "w"}
CONNECTOR = {"connector_id": "c", "object_id": "o", "domain": "ELECTRICAL", "system_type": "power", "direction": "IN",
             "voltage": V230, "phases": 1}
ARTIFACT = {"artifact_id": "a", "project_id": "p", "revision_id": "r", "kind": "k", "file_format": "PDF", "sha256": H,
            "size_bytes": 1}
JOB = {"job_id": "j", "project_id": "p", "tenant_id": "t", "kind": "import", "idempotency_key": "idem-0001",
       "input_hash": H, "engine_version": "1", "actor_id": "u"}
REVISION = {"revision_id": "r1", "project_id": "p", "number": 1, "created_at": T}

CASES = [
    # (model, document, expected valid, label)
    ("Quantity", QTY, True, "valid quantity"),
    ("Quantity", edit(QTY, unit="kw"), False, "unknown unit"),
    ("Quantity", {"value": 400, "unit": "V"}, False, "voltage without basis"),
    ("Quantity", {"value": 10, "unit": "A", "basis": "line_to_line"}, False, "basis on a current"),
    ("Quantity", {"value": 400, "unit": "V", "basis": "route"}, False, "basis of another dimension"),
    ("Quantity", edit(QTY, value="40"), False, "number as text"),
    ("Quantity", edit(QTY, value=True), False, "boolean as number"),
    ("Quantity", {"value": -1, "unit": "m", "basis": "route"}, False, "negative route length"),
    ("Quantity", {"value": -1, "unit": "VA", "basis": "measured"}, False, "negative apparent power"),
    ("Quantity", {"value": -2.5, "unit": "m", "basis": "modeled"}, True, "negative modeled elevation"),
    ("Check", CHECK, True, "valid required check"),
    ("Check", edit(CHECK, verification="UNVERIFIED", reason_code="CODE_VERIFICATION_REQUIRED"), False,
     "UNVERIFIED cannot PASS"),
    ("Check", edit(CHECK, outcome="BLOCKED", verification="UNVERIFIED", reason_code="OTHER"), False,
     "UNVERIFIED needs CODE_VERIFICATION_REQUIRED"),
    ("Check", edit(CHECK, outcome="BLOCKED", verification="UNVERIFIED", reason_code="CODE_VERIFICATION_REQUIRED"),
     True, "unverified source mapped to BLOCKED"),
    ("Check", edit(CHECK, conflict="UNRESOLVED"), False, "PASS with an unresolved conflict"),
    ("Check", edit(CHECK, outcome="NOT_APPLICABLE"), False, "NOT_APPLICABLE without evidence"),
    ("Check", edit(CHECK, outcome="FAIL"), False, "FAIL without reason"),
    ("Check", edit(CHECK, gate=...), False, "required check without gate"),
    ("Check", edit(CHECK, object_ids=[]), False, "required check without objects"),
    ("EngineeringObject", OBJ, True, "valid object"),
    ("EngineeringObject", edit(OBJ, stage="AS_BUILT"), False, "As-Built stage without verification"),
    ("EngineeringObject", edit(OBJ, stage="AS_BUILT", as_built=None), False, "As-Built with null facet"),
    ("EngineeringObject", edit(OBJ, lifecycle_state="verified_as_built", as_built=edit(AS_BUILT, evidence_ids=[])),
     False, "verified without evidence"),
    ("EngineeringObject", edit(OBJ, stage="AS_BUILT", as_built=edit(AS_BUILT, accepted_by=...)), False,
     "As-Built without verifier"),
    ("EngineeringObject", edit(OBJ, stage="AS_BUILT", as_built=AS_BUILT), True, "verified As-Built"),
    ("EngineeringObject", edit(OBJ, design={"load": {"value": 40, "unit": "VA", "basis": "rated"}}), False,
     "design load in VA"),
    ("BimCommand", CMD, True, "valid PlaceFixture"),
    ("BimCommand", edit(CMD, host_object_id=None), False, "PlaceFixture without host"),
    ("BimCommand", edit(CMD, operation="AssignCircuit"), False, "AssignCircuit without circuit"),
    ("BimCommand", edit(CMD, operation="AssignCircuit", circuit_id="c"), False,
     "AssignCircuit cannot substitute a family connector"),
    ("BimCommand", edit(CMD, operation="DeleteElement"), False, "delete without approval"),
    ("BimCommand", edit(CMD, parameters={"Wattage": "40"}), False, "numeric text parameter"),
    ("BimCommand", edit(CMD, parameters={"Wattage": 1}), False, "unitless number parameter"),
    ("BimCommand", edit(CMD, parameters={"Wattage": QTY, "Model": "LED-600"}), True, "typed parameters"),
    ("BimCommand", edit(CMD, dry_run="false"), False, "dry_run as text"),
    ("BimCommand", edit(CMD, operation="CreateRoute"), False, "route creation not in v1"),
    ("BimCommandResult", RESULT, True, "valid APPLIED"),
    ("BimCommandResult", edit(RESULT, evidence_refs=[]), False, "APPLIED without readback"),
    ("BimCommandResult", edit(RESULT, changed_object_ids=[]), False, "APPLIED without changed objects"),
    ("BimCommandResult", edit(RESULT, validation_findings=[BLOCKING]), False, "APPLIED with a blocking finding"),
    ("BimCommandResult", edit(RESULT, status="ROLLED_BACK", after_revision=None), False,
     "ROLLED_BACK without rollback status"),
    ("BimCommandResult", edit(RESULT, status="OUTCOME_UNKNOWN", after_revision=None), False,
     "OUTCOME_UNKNOWN with rollback NOT_NEEDED"),
    ("BimCommandResult", edit(RESULT, status="REJECTED", after_revision=None, validation_findings=[BLOCKING]), True,
     "valid REJECTED"),
    ("EngineRequest", REQ, True, "valid professional request"),
    ("EngineRequest", edit(REQ, baseline_set_id=...), False, "professional without baseline"),
    ("EngineRequest", edit(REQ, rule_pack=edit(PACK, non_regulatory_demo=True)), False, "flagged demo pack"),
    ("EngineRequest", edit(REQ, rule_pack={"id": "demo_non_regulatory", "version": "1"}), False,
     "demo pack, lower case"),
    ("EngineResult", ENG_RESULT, True, "valid completed run"),
    ("EngineResult", edit(ENG_RESULT, results=[{"current": 16.04}]), False, "untyped result"),
    ("EngineResult", edit(ENG_RESULT, results=[{"entity_id": "c1", "name": "x"}]), False, "result without value"),
    ("EngineResult", edit(ENG_RESULT, issues=[BLOCKER]), False, "completed with a blocker"),
    ("EngineResult", edit(ENG_RESULT, status="blocked_missing_input", issues=[BLOCKER]), False,
     "blocked run with results"),
    ("EngineResult", edit(ENG_RESULT, status="blocked_missing_input", results=[], issues=[BLOCKER]), True,
     "valid blocked run"),
    ("EngineResult", edit(ENG_RESULT, status="blocked_missing_input", results=[],
                          issues=[edit(BLOCKER, required_field=...)]), False, "blocked without missing field"),
    ("EngineResult", edit(ENG_RESULT, status="failed"), False, "failed without issues"),
    ("EngineResult", edit(ENG_RESULT, provenance=edit(PROV, method=...)), False, "provenance without method"),
    ("EngineResult", edit(ENG_RESULT, provenance=edit(PROV, limitations=...)), False,
     "provenance without limitations"),
    ("Load", LOAD, True, "valid load"),
    ("Load", edit(LOAD, power_factor=...), False, "no power factor and no apparent power"),
    ("Load", edit(LOAD, phases=4), False, "four phases"),
    ("Load", edit(LOAD, active_power={"value": 900, "unit": "VA", "basis": "connected"}), False,
     "active power in VA"),
    ("Revision", edit(REVISION, status="ISSUED", snapshot_hash=H), False, "issued without approvals"),
    ("Revision", edit(REVISION, revision_id="r2", number=2), False, "revision 2 without parent"),
    ("Revision", edit(REVISION, status="ISSUED", snapshot_hash=H, approval_refs=["a"]), True, "valid issued"),
    ("Artifact", edit(ARTIFACT, draft=False), False, "issued artifact without manifest"),
    ("Artifact", edit(ARTIFACT, draft=False, manifest_id="m", approval_refs=["a"]), True, "valid issued artifact"),
    ("Job", edit(JOB, status="RUNNING"), False, "running job without lease"),
    ("TraceRecord", edit(TRACE, ai_invoked=True), False, "AI call without model and prompt"),
    ("TraceRecord", edit(TRACE, execution_class="A", ai_invoked=True, model_ref="m", prompt_version="1"), False,
     "class A calling AI"),
    ("TraceRecord", edit(TRACE, reported_confidence=0.9), False, "confidence without basis"),
    ("TraceRecord", edit(TRACE, human_decision="approved"), False, "approval without reference"),
    ("BaselineSet", edit(BASELINE, status="APPROVED", approved_by="e", approved_at=T), False,
     "approved without hashes"),
    ("BaselineSet", edit(BASELINE, hashes={"fonts": H}), False, "unknown baseline component"),
    ("BaselineSet", edit(BASELINE, hashes={"code_snapshot": "md5:1"}), False, "hash not sha256"),
    ("BaselineSet", edit(BASELINE, hashes={"code_snapshot": None}), False, "null hash"),
    ("BaselineSet", edit(BASELINE, hashes={"code_snapshot": 123}), False, "numeric hash"),
    ("BaselineSet", edit(BASELINE, status="APPROVED", approved_by="e", approved_at=T, hashes=HASHES), True,
     "valid approved baseline"),
    ("Connector", edit(CONNECTOR, voltage=...), False, "electrical connector without voltage"),
    ("Connector", edit(CONNECTOR, phases=True), False, "boolean phases"),
]

# Rules JSON Schema cannot express (comparisons between fields, magnitudes after unit conversion, uniqueness of
# tuples). They hold for Python callers only; ADR-0007 lists them. The published schema accepts these documents.
PYTHON_ONLY = [
    ("Load", edit(LOAD, apparent_power={"value": 800, "unit": "VA", "basis": "connected"}, power_factor=...),
     "P greater than S"),
    ("Load", edit(LOAD, apparent_power={"value": 5, "unit": "kVA", "basis": "connected"}), "P != PF x S"),
    ("EngineeringObject", edit(OBJ, revision=2, supersedes_revision=2), "supersedes_revision not earlier"),
    ("BimCommandResult", edit(RESULT, after_revision="r6"), "APPLIED without a new revision"),
    ("ChangeSet", {"change_id": "c", "project_id": "p", "base_revision_id": "r6", "target_revision_id": "r6"},
     "target equals base revision"),
    ("EngineeringObject", edit(OBJ, native_bindings=[{"host": "REVIT", "native_document_id": "d",
                                                      "native_unique_id": "u", "model_revision": "r"}] * 2),
     "duplicate native binding"),
]


@pytest.mark.parametrize("model, doc, expected, label", CASES, ids=[c[3] for c in CASES])
def test_model_and_published_schema_agree(model, doc, expected, label):
    assert model_valid(model, doc) is expected, f"Pydantic: {label}"
    assert schema_valid(model, doc) is expected, f"JSON Schema: {label}"


@pytest.mark.parametrize("model, doc, label", PYTHON_ONLY, ids=[c[2] for c in PYTHON_ONLY])
def test_python_only_rules_are_known_and_listed(model, doc, label):
    assert not model_valid(model, doc), label
    assert schema_valid(model, doc), f"{label} is now expressible: move it to CASES and update ADR-0007"


def test_every_published_schema_is_a_valid_2020_12_schema():
    for path in SCHEMA_DIR.glob("*.schema.json"):
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))
