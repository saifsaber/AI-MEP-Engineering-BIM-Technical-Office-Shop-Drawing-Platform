from __future__ import annotations

import json
import unittest
from pathlib import Path

from engines.rules.baseline_registry import BaselineError, RulePackRegistry, snapshot_rule_pack
from engines.rules.evaluator import (
    CODE_VERIFICATION_REQUIRED,
    PackageProfile,
    Rule,
    engineering_gate,
    evaluate,
    issue_decision,
    package_gate,
)
from engines.rules.jurisdiction import JurisdictionProfile, JurisdictionRegistry

ROOT = Path(__file__).resolve().parents[2]


def load_rules():
    raw = json.loads((ROOT / "rules/demo/DEMO_NON_REGULATORY.json").read_text())
    return [Rule(**r) for r in raw["rules"]]


class DemoRuleTests(unittest.TestCase):
    def test_pack_is_explicitly_non_regulatory(self):
        raw = json.loads((ROOT / "rules/demo/DEMO_NON_REGULATORY.json").read_text())
        self.assertFalse(raw["professional_use_allowed"])
        self.assertIn("Fictional", raw["notice"])

    def test_compatible_rules_can_pass(self):
        rules = load_rules()[:2]
        result = evaluate(rules, {"demo.target_a": 350, "demo.target_b": 8})
        self.assertTrue(result.passed)
        self.assertEqual(result.findings, ())

    def test_mandatory_conflict_blocks_instead_of_last_wins(self):
        rules = load_rules()[2:4]
        result = evaluate(rules, {"demo.conflict": 1000})
        self.assertFalse(result.passed)
        self.assertEqual([f.code for f in result.findings], ["REQUIREMENT_CONFLICT"])
        self.assertIn("authority", result.findings[0].detail)
        self.assertIn("client", result.findings[0].detail)
        self.assertIn("manual resolution/waiver required", result.findings[0].detail)

    def test_unverified_fake_clause_requires_verification(self):
        result = evaluate([load_rules()[4]], {"demo.fake": "X"})
        self.assertFalse(result.passed)
        self.assertEqual(result.findings[0].code, CODE_VERIFICATION_REQUIRED)

    def test_missing_is_not_zero(self):
        result = evaluate([load_rules()[0]], {})
        self.assertFalse(result.passed)
        self.assertEqual(result.findings[0].code, "MISSING_INPUT")

    def test_authority_packages_are_independent(self):
        utility = json.loads((ROOT / "authorities/demo/UTILITY-DEMO.json").read_text())
        fire = json.loads((ROOT / "authorities/demo/FIRE-DEMO.json").read_text())
        artifacts = {"single_line_demo", "load_schedule_demo"}
        ug = package_gate(PackageProfile(utility["package_id"], frozenset(utility["required_artifacts"])), artifacts)
        fg = package_gate(PackageProfile(fire["package_id"], frozenset(fire["required_artifacts"])), artifacts)
        self.assertTrue(ug.ready)
        self.assertFalse(fg.ready)
        self.assertEqual(set(fg.missing), {"fire_matrix_demo", "device_schedule_demo"})

    def test_two_gates_never_average_away_a_missing_package(self):
        engineering = engineering_gate(evaluate(load_rules()[:2], {"demo.target_a": 350, "demo.target_b": 8}))
        package = package_gate(PackageProfile("PKG-DEMO", frozenset({"form-a", "form-b"})), {"form-a"})
        decision = issue_decision(engineering, package)
        self.assertTrue(decision.engineering_ready)
        self.assertFalse(decision.package_ready)
        self.assertFalse(decision.ready)

    def test_approved_demo_baseline_is_immutable_and_replayable(self):
        payload = json.loads((ROOT / "rules/demo/DEMO_NON_REGULATORY.json").read_text())
        original = snapshot_rule_pack(payload)
        registry = RulePackRegistry()
        registry.register(original)
        replayed = registry.replay(original.pack_id, original.version, original.content_hash)
        self.assertEqual(replayed.content_hash, original.content_hash)

        changed = json.loads(json.dumps(payload))
        changed["rules"][0]["value"] = 999999
        with self.assertRaisesRegex(BaselineError, "APPROVED_BASELINE_IMMUTABLE"):
            registry.register(snapshot_rule_pack(changed))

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
