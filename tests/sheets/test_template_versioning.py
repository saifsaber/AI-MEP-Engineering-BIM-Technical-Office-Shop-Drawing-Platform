from __future__ import annotations

import unittest

from services.publishing.templates import (
    TemplateError,
    TemplateSpec,
    calculation_run_for_change,
    compare_templates,
)


def template(version: str, *, semantic=None, visual=None) -> TemplateSpec:
    return TemplateSpec(
        template_id="UTILITY-DEMO-FORM",
        version=version,
        semantic=semantic or {
            "required_fields": ["project_id", "revision_id", "connected_load_w"],
            "units": {"connected_load_w": "W"},
        },
        visual=visual or {
            "title": "Demo Utility Form",
            "column_widths": [20, 30, 20],
            "logo_slot": "top-right",
        },
    )


class TemplateVersioningTests(unittest.TestCase):
    def test_caller_mutation_cannot_hide_semantic_change(self):
        fields = {"units": {"load": "W"}}
        old = template("1", semantic=fields)
        original = old.semantic_hash
        fields["units"]["load"] = "kW"
        current = template("2", semantic=fields)
        self.assertEqual(old.semantic_hash, original)
        self.assertEqual(compare_templates(old, current).kind, "SEMANTIC")
        with self.assertRaises(TypeError):
            old.semantic["units"]["load"] = "kW"

    def test_visual_change_keeps_same_calculation_run(self):
        old = template("1")
        new = template(
            "2",
            visual={
                "title": "Demo Utility Form — refreshed layout",
                "column_widths": [24, 28, 18],
                "logo_slot": "top-left",
            },
        )
        change = compare_templates(old, new)
        self.assertEqual(change.kind, "VISUAL_ONLY")
        self.assertFalse(change.requires_new_calculation_run)
        self.assertEqual(calculation_run_for_change(change, "calc-run-001"), "calc-run-001")

    def test_semantic_change_requires_new_calculation_run(self):
        old = template("1")
        new = template(
            "2",
            semantic={
                "required_fields": ["project_id", "revision_id", "connected_load_w", "demand_load_w"],
                "units": {"connected_load_w": "W", "demand_load_w": "W"},
            },
        )
        change = compare_templates(old, new)
        self.assertEqual(change.kind, "SEMANTIC")
        self.assertTrue(change.requires_new_calculation_run)
        with self.assertRaisesRegex(TemplateError, "requires a new calculation run"):
            calculation_run_for_change(change, "calc-run-001")
        self.assertEqual(
            calculation_run_for_change(change, "calc-run-001", new_run_id="calc-run-002"),
            "calc-run-002",
        )

    def test_identical_template_is_noop(self):
        change = compare_templates(template("1"), template("1"))
        self.assertEqual(change.kind, "NO_CHANGE")
        self.assertEqual(calculation_run_for_change(change, "calc-run-001"), "calc-run-001")


if __name__ == "__main__":
    unittest.main()
