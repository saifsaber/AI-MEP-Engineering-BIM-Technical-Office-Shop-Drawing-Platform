from __future__ import annotations

import math
import unittest

from mep_contracts.checks import CODE_VERIFICATION_REQUIRED, Outcome, Verification
from mep_contracts.core import Load
from mep_contracts.engine import RunStatus
from mep_contracts.quantities import Quantity

from engines.calculations.radial_lv import (
    Radial3PhaseInput,
    calculate_radial_3ph,
    recalculate_route,
)
from engines.design.distribution.assignment import AssignmentBlocked, DistributionAssignments
from engines.geometry.normalize import Transform2D


def demo_case(**changes) -> Radial3PhaseInput:
    values = dict(
        circuit_id="circuit-demo-001",
        active_power=Quantity(value=10_000.0, unit="W", basis="connected"),
        line_voltage=Quantity(value=400.0, unit="V", basis="line_to_line"),
        power_factor=0.9,
        route_length=Quantity(value=50.0, unit="m", basis="route"),
        resistance_per_length=Quantity(value=0.8, unit="ohm/km"),
        reactance_per_length=Quantity(value=0.08, unit="ohm/km"),
    )
    values.update(changes)
    return Radial3PhaseInput(**values)


def result_quantity(result, name: str) -> Quantity:
    for item in result.results:
        if item.name == name and item.quantity is not None:
            return item.quantity
    raise AssertionError(f"missing result quantity {name}")


def result_check(result, name: str):
    for item in result.results:
        if item.name == name and item.check is not None:
            return item.check
    raise AssertionError(f"missing result check {name}")


def load(load_id: str, watts: float) -> Load:
    return Load(
        load_id=load_id,
        object_id=f"obj-{load_id}",
        active_power=Quantity(value=watts, unit="W", basis="connected"),
        power_factor=1.0,
        apparent_power=Quantity(value=watts, unit="VA", basis="connected"),
        phases=1,
        voltage=Quantity(value=230.0, unit="V", basis="line_to_neutral"),
    )


class CalcDemo001Tests(unittest.TestCase):
    def test_golden_current_and_voltage_drop_use_canonical_engine_result(self):
        result = calculate_radial_3ph(demo_case(), revision_id="rev-1")
        self.assertEqual(result.status, RunStatus.COMPLETED)

        current = result_quantity(result, "current")
        drop = result_quantity(result, "voltage_drop")
        self.assertEqual(current.unit, "A")
        self.assertEqual(drop.unit, "V")
        self.assertEqual(drop.basis, "line_to_line")
        self.assertAlmostEqual(current.value, 16.037507477, delta=1e-6)
        self.assertAlmostEqual(drop.value, 1.048432210, delta=1e-6)

        compliance = result_check(result, "compliance")
        self.assertEqual(compliance.outcome, Outcome.BLOCKED)
        self.assertEqual(compliance.verification, Verification.UNVERIFIED)
        self.assertEqual(compliance.reason_code, CODE_VERIFICATION_REQUIRED)
        self.assertEqual(compliance.input_revision, "rev-1")

    def test_independent_oracle_uses_separate_algebra(self):
        case = demo_case()
        p_w = case.active_power.to("W").value
        v_ll = case.line_voltage.to("V").value
        route_m = case.route_length.to("m").value
        r_ohm_per_m = case.resistance_per_length.to("ohm/m").value
        x_ohm_per_m = case.reactance_per_length.to("ohm/m").value

        apparent_va = p_w / case.power_factor
        oracle_current = apparent_va / (math.sqrt(3.0) * v_ll)
        phi = math.acos(case.power_factor)
        projected_ohm_per_m = (
            r_ohm_per_m * math.cos(phi)
            + x_ohm_per_m * math.sin(phi)
        )
        oracle_drop = math.sqrt(3.0) * oracle_current * projected_ohm_per_m * route_m

        result = calculate_radial_3ph(case)
        self.assertAlmostEqual(result_quantity(result, "current").value, oracle_current, delta=1e-12)
        self.assertAlmostEqual(result_quantity(result, "voltage_drop").value, oracle_drop, delta=1e-12)

    def test_missing_input_is_typed_blocked_with_no_results(self):
        result = calculate_radial_3ph(demo_case(route_length=None))
        self.assertEqual(result.status, RunStatus.BLOCKED_MISSING_INPUT)
        self.assertEqual(result.results, [])
        self.assertEqual(len(result.issues), 1)
        self.assertEqual(result.issues[0].code, "MISSING_INPUT")
        self.assertEqual(result.issues[0].required_field, "route_length")

    def test_invalid_voltage_basis_is_typed_failure_not_zero_or_nan(self):
        result = calculate_radial_3ph(
            demo_case(
                line_voltage=Quantity(
                    value=400.0,
                    unit="V",
                    basis="line_to_neutral",
                )
            )
        )
        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.results, [])
        self.assertEqual(result.issues[0].code, "INVALID_INPUT")
        self.assertEqual(result.issues[0].required_field, "line_voltage")

    def test_t005_transform_can_supply_route_length_evidence(self):
        transform = Transform2D(metres_per_drawing_unit=0.001)
        start = transform.apply((0.0, 0.0))
        end = transform.apply((50_000.0, 0.0))
        route_m = math.dist(start, end)
        self.assertAlmostEqual(route_m, 50.0, delta=1e-12)

        result = calculate_radial_3ph(
            demo_case(route_length=Quantity(value=route_m, unit="m", basis="route"))
        )
        self.assertAlmostEqual(result_quantity(result, "current").value, 16.037507477, delta=1e-6)
        self.assertAlmostEqual(result_quantity(result, "voltage_drop").value, 1.048432210, delta=1e-6)

    def test_route_change_preserves_circuit_and_marks_dependents_stale(self):
        case = demo_case()
        old = calculate_radial_3ph(case)
        impact = recalculate_route(
            case,
            Quantity(value=65.0, unit="m", basis="route"),
        )
        self.assertEqual(impact.circuit_id, case.circuit_id)
        self.assertNotEqual(impact.previous_input_hash, impact.new_input_hash)
        self.assertGreater(
            result_quantity(impact.result, "voltage_drop").value,
            result_quantity(old, "voltage_drop").value,
        )
        self.assertEqual(set(impact.stale_dependents), {"schedule", "boq", "issue_gate"})

    def test_assignment_is_idempotent_but_duplicate_cross_circuit_is_blocked(self):
        assignments = DistributionAssignments()
        fixture = load("load-1", 2500.0)
        assignments.assign(fixture, "circuit-a")
        assignments.assign(fixture, "circuit-a")
        self.assertEqual(assignments.circuit_total_w("circuit-a"), 2500.0)

        with self.assertRaisesRegex(AssignmentBlocked, "duplicate assignment blocked"):
            assignments.assign(fixture, "circuit-b")

    def test_panel_total_counts_each_canonical_load_once(self):
        assignments = DistributionAssignments()
        assignments.assign(load("load-1", 2500.0), "circuit-a")
        assignments.assign(load("load-2", 1500.0), "circuit-b")
        self.assertEqual(assignments.panel_total_w({"circuit-a", "circuit-b"}), 4000.0)


if __name__ == "__main__":
    unittest.main()
