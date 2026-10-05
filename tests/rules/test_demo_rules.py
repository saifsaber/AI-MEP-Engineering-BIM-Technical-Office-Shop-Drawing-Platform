from __future__ import annotations

import json
import unittest
from pathlib import Path

from engines.rules.evaluator import (CODE_VERIFICATION_REQUIRED, PackageProfile, Rule, evaluate, package_gate)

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


if __name__ == "__main__":
    unittest.main()
