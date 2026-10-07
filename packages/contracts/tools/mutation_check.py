"""Mutation smoke check for the contract tests (T-002 evidence).

Each mutation breaks one rule the contracts must enforce. The tests must fail ("KILLED") for every mutation.
Runs on a temporary copy, so the repository is never modified. CI runs it (.github/workflows/contracts.yml).

    python -B packages/contracts/tools/mutation_check.py      # exit 1 if any mutation survives
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# (label, file, exact text, replacement). M = author's, R = the reviewer's (reports/reviews/T-002.md, C-09),
# C = rules added for the review findings. Each text must occur exactly once in its file.
MUTATIONS = [
    # --- Check envelope and gate (ADR-0004; C-03) ---
    ("M1 UNVERIFIED may be other than BLOCKED", "checks.py",
     "self.outcome is not Outcome.BLOCKED or self.reason_code != CODE_VERIFICATION_REQUIRED",
     "self.reason_code != CODE_VERIFICATION_REQUIRED"),
    ("R1 UNVERIFIED needs no CODE_VERIFICATION_REQUIRED", "checks.py",
     "self.outcome is not Outcome.BLOCKED or self.reason_code != CODE_VERIFICATION_REQUIRED",
     "self.outcome is not Outcome.BLOCKED"),
    ("R2 gate ignores an unresolved conflict", "checks.py",
     'blockers.append(GateBlocker(check_id=c.check_id, reason="CONFLICT_UNRESOLVED"))', "pass"),
    ("M5 stale check passes the gate", "checks.py",
     'blockers.append(GateBlocker(check_id=c.check_id, reason="STALE"))', "pass"),
    ("C3a check for another revision passes", "checks.py",
     'blockers.append(GateBlocker(check_id=c.check_id, reason="REVISION_MISMATCH"))', "pass"),
    ("C3b check for another baseline passes", "checks.py",
     'blockers.append(GateBlocker(check_id=c.check_id, reason="BASELINE_MISMATCH"))', "pass"),
    ("C3c invalidated approval still counts", "checks.py", "valid += not reasons", "valid += 1"),
    ("C3d the two gates are mixed", "checks.py",
     "required = [c for c in checks if c.required_for_issue and c.gate is gate]",
     "required = [c for c in checks if c.required_for_issue]"),
    ("C3e unresolved conflict may PASS", "checks.py",
     "if self.conflict is Conflict.UNRESOLVED and self.outcome is not Outcome.BLOCKED:", "if False:"),
    ("C3f required check needs no gate or objects", "checks.py",
     "if self.required_for_issue and (self.gate is None or not self.object_ids):", "if False:"),
    ("C3g NOT_APPLICABLE needs no evidence", "checks.py",
     "if self.outcome is Outcome.NOT_APPLICABLE and not self.evidence_refs:", "if False:"),
    ("C5a published NOT_APPLICABLE rule dropped", "checks.py",
     'rule(when("outcome", "NOT_APPLICABLE"), non_empty("evidence_refs")),', ""),
    # --- Quantities (C-05, C-06, C-13) ---
    ("M2 VA treated as W", "quantities.py",
     '"VA": (Dimension.APPARENT_POWER, 1.0),', '"VA": (Dimension.ACTIVE_POWER, 1.0),'),
    ("R19 a basis is accepted where none applies", "quantities.py",
     'elif self.basis is not None:\n            raise UnitError(f"{dim.value} takes no basis")',
     "elif False:\n            pass"),
    ("R20 conversion silently drops the basis", "quantities.py",
     "return Quantity(value=si_value / factor, unit=unit, basis=self.basis)",
     "return Quantity.model_construct(value=si_value / factor, unit=unit, basis=None)"),
    ("C6a numbers may arrive as text or booleans", "quantities.py",
     "value: float = Field(strict=True)", "value: float"),
    ("C6b numeric text accepted", "quantities.py", "if re.match(NUMERIC_TEXT, v):", "if False:"),
    ("C13a negative magnitudes accepted", "quantities.py", "if self.value < 0 and (", "if False and ("),
    # --- Connectors and commands (C-01, C-10) ---
    ("M6 invented 1% voltage tolerance", "connectors.py",
     "return voltage_a.is_close(voltage_b, rel=1e-9)", "return voltage_a.is_close(voltage_b, rel=1e-2)"),
    ("R7 phases ignored in compatibility", "connectors.py",
     "if voltage_a.basis != voltage_b.basis or phases_a != phases_b:", "if voltage_a.basis != voltage_b.basis:"),
    ("R12 phases range unchecked", "connectors.py",
     "Phases = Annotated[int, Field(ge=1, le=3, strict=True)]", "Phases = Annotated[int, Field(strict=True)]"),
    ("M3 circuit compatibility check removed", "commands.py",
     'findings.append(_finding(cmd, "CIRCUIT_INCOMPATIBLE"))', "pass"),
    ("C1a existing element's connector ignored", "commands.py",
     "target = family if cmd.operation is BimOperation.PLACE_FIXTURE else element", "target = family"),
    ("C1b missing connector data passes", "commands.py",
     'findings.append(_finding(cmd, "CONNECTOR_DATA_MISSING", Outcome.BLOCKED))', "pass"),
    ("C1c missing element passes", "commands.py",
     'findings.append(_finding(cmd, "ELEMENT_NOT_FOUND", Outcome.BLOCKED))', "pass"),
    ("R3 MODEL_MISMATCH removed", "commands.py",
     'findings.append(_finding(cmd, "MODEL_MISMATCH", Outcome.BLOCKED))', "pass"),
    ("R4 LEVEL_NOT_FOUND removed", "commands.py",
     'findings.append(_finding(cmd, "LEVEL_NOT_FOUND", Outcome.BLOCKED))', "pass"),
    ("R5 FAMILY_NOT_FOUND removed", "commands.py",
     'findings.append(_finding(cmd, "FAMILY_NOT_FOUND", Outcome.BLOCKED))', "pass"),
    ("R6 CIRCUIT_NOT_FOUND removed", "commands.py",
     'findings.append(_finding(cmd, "CIRCUIT_NOT_FOUND", Outcome.BLOCKED))', "pass"),
    ("C10d dry run defaults to writing", "commands.py",
     "dry_run: bool = Field(default=True, strict=True)", "dry_run: bool = Field(default=False, strict=True)"),
    ("R17 APPLIED needs no readback evidence", "commands.py",
     'if not self.evidence_refs:\n                raise ValueError("APPLIED needs readback evidence")', "pass"),
    ("C10a APPLIED may carry blocking findings", "commands.py",
     "if s in (CommandStatus.DRY_RUN_OK, CommandStatus.APPLIED) and blocking:", "if False:"),
    ("C10b ROLLED_BACK may report a new revision", "commands.py",
     "if rb is not RollbackStatus.COMPLETED or not unchanged or not self.evidence_refs:",
     "if rb is not RollbackStatus.COMPLETED or not self.evidence_refs:"),
    ("C10c OUTCOME_UNKNOWN may claim NOT_NEEDED", "commands.py",
     "if s is CommandStatus.OUTCOME_UNKNOWN and rb not in (RollbackStatus.FAILED, RollbackStatus.UNKNOWN):",
     "if False:"),
    # --- Objects (C-02, C-04) ---
    ("M8 evolve may change object_id", "objects.py",
     '_EVOLVE_FORBIDDEN = ("object_id", ', "_EVOLVE_FORBIDDEN = ("),
    ("R8 As-Built needs no verifier or date", "objects.py",
     "if ab is None or not ab.evidence_ids or not ab.accepted_by or ab.verified_at is None:",
     "if ab is None or not ab.evidence_ids:"),
    ("R9 supersedes_revision rule removed", "objects.py",
     "if self.supersedes_revision is not None and self.supersedes_revision >= self.revision:", "if False:"),
    ("R10 split allows one part", "objects.py", "if len(designs) < 2:", "if len(designs) < 1:"),
    ("R11 new revision keeps the number", "objects.py",
     'data["revision"] = self.revision + 1', 'data["revision"] = self.revision'),
    ("R21/C2a split copies bindings and approvals", "objects.py",
     "stage=stage or self.stage, design=d, rule_baseline_id=self.rule_baseline_id,",
     "stage=stage or self.stage, design=d, rule_baseline_id=self.rule_baseline_id, "
     "native_bindings=self.native_bindings, approval_refs=self.approval_refs,"),
    ("C2b split copies the parent's load", "objects.py",
     "stage=stage or self.stage, design=d,", "stage=stage or self.stage, design=self.design,"),
    ("C2c split leaves the parent open", "objects.py",
     'closed = self.tombstoned(f"{kind.value.lower()} into {ids}", created_by, at)', "closed = self"),
    ("C4a approvals survive a semantic change", "objects.py", 'data["approval_refs"] = []', "pass"),
    ("C4b As-Built stays verified after a change", "objects.py",
     'data["as_built"] = {**evidence.model_dump(), "accepted_by": None, "verified_at": None}', "pass"),
    ("C4c a tombstoned object evolves", "objects.py",
     'if self.tombstone is not None:\n            raise ValueError("a tombstoned object does not evolve',
     'if False:\n            raise ValueError("a tombstoned object does not evolve'),
    ("C4d stage moves back", "objects.py",
     "if STAGE_ORDER.index(new_stage) < STAGE_ORDER.index(old_stage):", "if False:"),
    ("C4e lifecycle moves back", "objects.py",
     "if LIFECYCLE_ORDER.index(new_life) < LIFECYCLE_ORDER.index(old_life) and not downgrade:", "if False:"),
    ("C4f valid_from goes back in time", "objects.py", "if valid_from < self.valid_from:", "if False:"),
    # --- Engine envelopes (C-07) ---
    ("R13 a failed run need not say why", "engine.py",
     "if self.status is RunStatus.FAILED and not self.issues:", "if False:"),
    ("C7a completed run hides a blocker", "engine.py",
     "if self.status is RunStatus.COMPLETED and blockers:", "if False:"),
    ("C7b demo pack check is case-sensitive", "engine.py",
     "DEMO_PACK_MARK in self.id.upper()", "DEMO_PACK_MARK in self.id"),
    ("C7c result item without a value", "engine.py",
     "if self.quantity is None and self.text is None and self.check is None:", "if False:"),
    ("C7d blocked run returns results", "engine.py",
     'if self.results:\n                raise ValueError("a blocked run returns no results',
     'if False:\n                raise ValueError("a blocked run returns no results'),
    # --- Traces, baselines, platform entities, change sets (C-11, C-12, C-13) ---
    ("R14 trace approval needs no reference", "traces.py",
     "if self.human_decision is HumanDecision.APPROVED and not self.approval_ref:", "if False:"),
    ("R15 baseline hash format unchecked", "baselines.py", "if not re.match(SHA256_PATTERN, value):", "if False:"),
    ("R16 approved baseline needs no approver", "baselines.py",
     "if not self.approved_by or self.approved_at is None:", "if False:"),
    ("R18 load phases unchecked", "core.py", "    phases: Phases\n", "    phases: int\n"),
    ("C13b P, PF and S may disagree", "core.py",
     "if self.power_factor is not None and not math.isclose(p, self.power_factor * s, rel_tol=1e-9):",
     "if False:"),
    ("C12a issued artifact without manifest/approval", "core.py",
     "if not self.draft and (not self.manifest_id or not self.approval_refs):", "if False:"),
    ("C12b issued revision without approvals", "core.py",
     'if not self.approval_refs:\n                raise ValueError("approved/issued revisions need',
     'if False:\n                raise ValueError("approved/issued revisions need'),
    ("M4 impact counts not unique", "changes.py",
     '"objects": len(set(self.impacted_object_ids)),', '"objects": len(self.impacted_object_ids),'),
    ("C11 change set target may equal base", "changes.py",
     "if self.target_revision_id is not None and self.target_revision_id == self.base_revision_id:",
     "if False:"),
    # --- Breaking-change detector (C-08) ---
    ("R22 removed enum values not breaking", "export.py",
     'if removed:\n            out.append(f"{where}: enum values removed',
     'if False:\n            out.append(f"{where}: enum values removed'),
    ("R23 additionalProperties tightening not breaking", "export.py",
     'out.append(f"{where}: additionalProperties tightened to false")', "pass"),
    ("C8a default change not breaking", "export.py",
     'if old.get("default", _MISSING) != new.get("default", _MISSING):', "if False:"),
    ("C8b list items not compared", "export.py",
     'if "items" in new:\n        _compare(old.get("items", {}), new["items"], f"{where}[]", out)',
     "if False:\n        pass"),
    ("C8c map values not compared", "export.py", '_compare(old_ap, new_ap, f"{where}{{*}}", out)', "pass"),
    ("C8d tightened constraints not breaking", "export.py",
     "if key in new and (key not in old or tighter(new[key], old[key])):", "if False:"),
    ("C8e added rules not breaking", "export.py", "if added_rules:", "if False:"),
]


def run_tests(work: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-rf", "-p", "no:cacheprovider", "tests"],
                          capture_output=True, text=True, cwd=work / "packages" / "contracts")


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copytree(ROOT / "packages" / "contracts", work / "packages" / "contracts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "schemas" / "contracts", work / "schemas" / "contracts")
        shutil.copy(ROOT / "MASTER.md", work / "MASTER.md")  # export.repo_root() marker
        if run_tests(work).returncode != 0:
            print("baseline: tests fail before any mutation")
            return 1
        src = work / "packages" / "contracts" / "src" / "mep_contracts"
        survived = 0
        for name, file, old, new in MUTATIONS:
            path = src / file
            original = path.read_text(encoding="utf-8")
            if original.count(old) != 1:
                print(f"{name}: target text not found once in {file} (update this tool)")
                return 1
            path.write_text(original.replace(old, new), encoding="utf-8")
            res = run_tests(work)
            path.write_text(original, encoding="utf-8")
            failed = [ln.split(" - ")[0].removeprefix("FAILED ") for ln in res.stdout.splitlines()
                      if ln.startswith("FAILED")]
            if res.returncode == 0:
                survived += 1
            print(f"{name}: {'KILLED by ' + ', '.join(failed) if res.returncode else 'SURVIVED'}")
        print(f"mutation_check: {len(MUTATIONS) - survived}/{len(MUTATIONS)} killed")
        return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
