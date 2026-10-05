from __future__ import annotations

import math
import unittest

from engines.calculations.radial_lv import Radial3PhaseInput, calculate_radial_3ph, recalculate_route
from engines.design.distribution.assignment import AssignmentBlocked, DistributionAssignments, Load


def demo_case(**changes):
    values = dict(
        circuit_id="circuit-demo-001",
        active_power_w=10_000.0,
        line_voltage_v=400.0,
        power_factor=0.9,
        route_length_m=50.0,
        resistance_ohm_per_km=0.8,
        reactance_ohm_per_km=0.08,
        voltage_basis="line_to_line",
        length_basis="route",
    )
    values.update(changes)
    return Radial3PhaseInput(**values)


class CalcDemo001Tests(unittest.TestCase):
    def test_golden_current_and_voltage_drop(self):
        result = calculate_radial_3ph(demo_case())
        self.assertEqual(result.status, "SUCCEEDED")
        self.assertAlmostEqual(result.current_a or 0.0, 16.037507477, delta=1e-6)
        self.assertAlmostEqual(result.voltage_drop_v or 0.0, 1.048432210, delta=1e-6)

    def test_independent_oracle_uses_separate_algebra(self):
        case = demo_case()
        # Independent test oracle: apparent power first, then current; drop uses
        # impedance projection written separately from the production function.
        apparent_va = case.active_power_w / case.power_factor
        oracle_current = apparent_va / (math.sqrt(3.0) * case.line_voltage_v)
        phi = math.acos(case.power_factor)
        projected_ohm_per_km = (
            case.resistance_ohm_per_km * math.cos(phi)
            + case.reactance_ohm_per_km * math.sin(phi)
        )
        oracle_drop = math.sqrt(3.0) * oracle_current * projected_ohm_per_km * case.route_length_m / 1000.0
        result = calculate_radial_3ph(case)
        self.assertAlmostEqual(result.current_a or 0.0, oracle_current, delta=1e-12)
        self.assertAlmostEqual(result.voltage_drop_v or 0.0, oracle_drop, delta=1e-12)

    def test_missing_input_is_typed_blocked_not_zero_or_nan(self):
        result = calculate_radial_3ph(demo_case(route_length_m=None))
        self.assertEqual(result.status, "BLOCKED")
        self.assertEqual(result.missing_fields, ("route_length_m",))
        self.assertIsNone(result.current_a)
        self.assertIsNone(result.voltage_drop_v)

    def test_invalid_basis_is_blocked(self):
        result = calculate_radial_3ph(demo_case(voltage_basis="line_to_neutral"))
        self.assertEqual(result.status, "BLOCKED")
        self.assertIn("voltage_basis", result.invalid_fields)

    def test_route_change_preserves_circuit_and_marks_dependents_stale(self):
        case = demo_case()
        old = calculate_radial_3ph(case)
        impact = recalculate_route(case, 65.0)
        self.assertEqual(impact.circuit_id, case.circuit_id)
        self.assertNotEqual(impact.previous_input_hash, impact.new_input_hash)
        self.assertGreater(impact.result.voltage_drop_v or 0.0, old.voltage_drop_v or 0.0)
        self.assertEqual(set(impact.stale_dependents), {"schedule", "boq", "issue_gate"})

    def test_assignment_is_idempotent_but_duplicate_cross_circuit_is_blocked(self):
        d = DistributionAssignments()
        load = Load("load-1", 2500.0)
        d.assign(load, "circuit-a")
        d.assign(load, "circuit-a")
        self.assertEqual(d.circuit_total_w("circuit-a"), 2500.0)
        with self.assertRaisesRegex(AssignmentBlocked, "duplicate assignment blocked"):
            d.assign(load, "circuit-b")

    def test_panel_total_counts_each_load_once(self):
        d = DistributionAssignments()
        d.assign(Load("load-1", 2500.0), "circuit-a")
        d.assign(Load("load-2", 1500.0), "circuit-b")
        self.assertEqual(d.panel_total_w({"circuit-a", "circuit-b"}), 4000.0)


if __name__ == "__main__":
    unittest.main()
