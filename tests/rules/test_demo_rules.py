from __future__ import annotations

import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from mep_contracts.checks import (
    Approval,
    CODE_VERIFICATION_REQUIRED,
    Conflict,
    GateKind,
    Outcome,
    Verification,
    evaluate_gate,
)

from engines.rules.baseline_registry import (
    BaselineError,
    BaselineSetRegistry,
    RulePackRegistry,
    build_demo_baseline,
    snapshot_rule_pack,
)
from engines.rules.evaluator import PackageProfile, Rule, engineering_checks, package_check
from engines.rules.jurisdiction import JurisdictionProfile, JurisdictionRegistry

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOT = "sha256:" + "a" * 64


def load_rules() -> list[Rule]:
    raw = json.loads((ROOT / "rules/demo/DEMO_NON_REGULATORY.json").read_text())
    return [Rule(**rule) for rule in raw["rules"]]


def approval(gate: GateKind) -> Approval:
    return Approval(
        approval_id=f"approval:{gate.value.lower()}",
        gate=gate,
        approved_by="demo-reviewer",
        approved_at=datetime(2026, 10, 6, 8, 0, tzinfo=timezone.utc),
        revision_id="rev-1",
        baseline_set_id="baseline-demo-1",
        input_snapshot_hash=SNAPSHOT,
    )


class DemoRuleTests(unittest.TestCase):
    def test_pack_is_explicitly_non_regulatory(self):
        raw = json.loads((ROOT / "rules/demo/DEMO_NON_REGULATORY.json").read_text())
        self.assertFalse(raw["professional_use_allowed"])
        self.assertIn("Fictional", raw["notice"])
        self.assertEqual(raw["status"], "APPROVED")

    def test_compatible_rules_emit_one_canonical_engineering_pass_check(self):
        checks = engineering_checks(
            load_rules()[:2],
            {"demo.target_a": 350, "demo.target_b": 8},
            object_id="object-1",
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
        )
        self.assertEqual(len(checks), 1)
        check = checks[0]
        self.assertEqual(check.outcome, Outcome.PASS)
        self.assertEqual(check.verification, Verification.VERIFIED)
        self.assertEqual(check.gate, GateKind.ENGINEERING_COMPLIANCE)
        self.assertEqual(check.input_revision, "rev-1")
        self.assertEqual(check.baseline_set_id, "baseline-demo-1")

    def test_mandatory_client_authority_conflict_blocks_and_requires_review(self):
        checks = engineering_checks(
            load_rules()[2:4],
            {"demo.conflict": 1000},
            object_id="object-1",
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
        )
        self.assertEqual(len(checks), 1)
        check = checks[0]
        self.assertEqual(check.outcome, Outcome.BLOCKED)
        self.assertEqual(check.verification, Verification.REQUIRES_REVIEW)
        self.assertEqual(check.conflict, Conflict.UNRESOLVED)
        self.assertEqual(check.reason_code, "REQUIREMENT_CONFLICT")
        self.assertIn("demo:client", check.evidence_refs)
        self.assertIn("demo:authority", check.evidence_refs)

    def test_unverified_fake_clause_maps_to_canonical_code_verification_block(self):
        checks = engineering_checks(
            [load_rules()[4]],
            {"demo.fake": "X"},
            object_id="object-1",
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
        )
        check = checks[0]
        self.assertEqual(check.outcome, Outcome.BLOCKED)
        self.assertEqual(check.verification, Verification.UNVERIFIED)
        self.assertEqual(check.reason_code, CODE_VERIFICATION_REQUIRED)

    def test_missing_is_not_zero(self):
        checks = engineering_checks(
            [load_rules()[0]],
            {},
            object_id="object-1",
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
        )
        self.assertEqual(checks[0].outcome, Outcome.BLOCKED)
        self.assertEqual(checks[0].reason_code, "MISSING_INPUT")

    def test_authority_packages_are_independent_canonical_checks(self):
        utility = json.loads((ROOT / "authorities/demo/UTILITY-DEMO.json").read_text())
        fire = json.loads((ROOT / "authorities/demo/FIRE-DEMO.json").read_text())
        artifacts = {"single_line_demo", "load_schedule_demo"}

        utility_check = package_check(
            PackageProfile(utility["package_id"], frozenset(utility["required_artifacts"])),
            artifacts,
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
        )
        fire_check = package_check(
            PackageProfile(fire["package_id"], frozenset(fire["required_artifacts"])),
            artifacts,
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
        )

        self.assertEqual(utility_check.outcome, Outcome.PASS)
        self.assertEqual(fire_check.outcome, Outcome.BLOCKED)
        self.assertEqual(utility_check.gate, GateKind.PACKAGE_COMPLETENESS)
        self.assertEqual(fire_check.reason_code, "PACKAGE_INCOMPLETE")

    def test_two_canonical_gates_never_average_each_other(self):
        engineering = engineering_checks(
            load_rules()[:2],
            {"demo.target_a": 350, "demo.target_b": 8},
            object_id="object-1",
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
        )
        package = package_check(
            PackageProfile("PKG-DEMO", frozenset({"form-a", "form-b"})),
            {"form-a"},
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
        )

        engineering_gate = evaluate_gate(
            engineering + [package],
            gate=GateKind.ENGINEERING_COMPLIANCE,
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
            input_snapshot_hash=SNAPSHOT,
            approvals=[approval(GateKind.ENGINEERING_COMPLIANCE)],
        )
        package_gate = evaluate_gate(
            engineering + [package],
            gate=GateKind.PACKAGE_COMPLETENESS,
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
            input_snapshot_hash=SNAPSHOT,
            approvals=[approval(GateKind.PACKAGE_COMPLETENESS)],
        )

        self.assertTrue(engineering_gate.passed)
        self.assertFalse(package_gate.passed)
        self.assertEqual(package_gate.blockers[0].reason, "OUTCOME_BLOCKED")

    def test_approved_demo_baseline_is_immutable_and_replayable(self):
        payload = json.loads((ROOT / "rules/demo/DEMO_NON_REGULATORY.json").read_text())
        original = snapshot_rule_pack(payload)
        pack_registry = RulePackRegistry()
        pack_registry.register(original)
        replayed = pack_registry.replay(original.pack_id, original.version, original.content_hash)
        self.assertEqual(replayed.content_hash, original.content_hash)

        baseline = build_demo_baseline(
            project_id="project-1",
            baseline_set_id="baseline-demo-1",
            rule_pack=original,
            authority_profile_id="DEMO-LAB-01",
            template_set_id="template-demo-1",
            bim_standard_id="bim-demo-1",
            workflow_version="workflow-demo-1",
            approved_by="demo-reviewer",
            approved_at=datetime(2026, 10, 6, 8, 0, tzinfo=timezone.utc),
        )
        self.assertTrue(baseline.non_regulatory_demo)
        self.assertFalse(baseline.professional_use_allowed)
        self.assertEqual(baseline.hashes["code_snapshot"], original.content_hash)

        baseline_registry = BaselineSetRegistry()
        baseline_registry.register(baseline)
        self.assertEqual(baseline_registry.get("baseline-demo-1"), baseline)

        changed_baseline = baseline.model_copy(update={"workflow_version": "workflow-demo-2"})
        with self.assertRaisesRegex(BaselineError, "APPROVED_BASELINE_IMMUTABLE"):
            baseline_registry.register(changed_baseline)

        changed = json.loads(json.dumps(payload))
        changed["rules"][0]["value"] = 999999
        with self.assertRaisesRegex(BaselineError, "APPROVED_BASELINE_IMMUTABLE"):
            pack_registry.register(snapshot_rule_pack(changed))

    def test_unsupported_jurisdiction_has_no_hidden_fallback(self):
        payload = json.loads((ROOT / "jurisdictions/demo/DEMO-LAB-01.json").read_text())
        profile = JurisdictionProfile(
            payload["jurisdiction_id"],
            payload["rule_pack_id"],
            payload["non_regulatory_demo"],
            payload["professional_mode_allowed"],
        )
        registry = JurisdictionRegistry((profile,))

        demo = registry.resolve("DEMO-LAB-01")
        self.assertTrue(demo.supported)
        self.assertEqual(demo.code, "NON_REGULATORY_DEMO_ONLY")

        unknown = registry.resolve("KSA-UNCONFIGURED")
        self.assertFalse(unknown.supported)
        self.assertIsNone(unknown.profile)
        self.assertEqual(unknown.code, "UNSUPPORTED_JURISDICTION")


if __name__ == "__main__":
    unittest.main()
