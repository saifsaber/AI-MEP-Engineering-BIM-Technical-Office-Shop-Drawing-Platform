from __future__ import annotations

import importlib.util
import math
import unittest
from importlib.metadata import version

from engines.calculations.radial_lv import Radial3PhaseInput, calculate_radial_3ph

HAVE_PANDAPOWER = importlib.util.find_spec("pandapower") is not None


@unittest.skipUnless(HAVE_PANDAPOWER, "pinned pandapower witness is not installed")
class PandapowerWitnessTests(unittest.TestCase):
    def test_calc_demo_001_agrees_with_independent_ac_load_flow(self):
        import pandapower as pp

        self.assertEqual(version("pandapower"), "3.5.5")

        case = Radial3PhaseInput(
            circuit_id="circuit-demo-001",
            active_power_w=10_000.0,
            line_voltage_v=400.0,
            power_factor=0.9,
            route_length_m=50.0,
            resistance_ohm_per_km=0.8,
            reactance_ohm_per_km=0.08,
        )
        product = calculate_radial_3ph(case)
        self.assertEqual(product.status, "SUCCEEDED")

        net = pp.create_empty_network(sn_mva=1.0)
        source_bus = pp.create_bus(net, vn_kv=0.4, name="source")
        load_bus = pp.create_bus(net, vn_kv=0.4, name="load")
        pp.create_ext_grid(net, source_bus, vm_pu=1.0)
        pp.create_line_from_parameters(
            net,
            source_bus,
            load_bus,
            length_km=case.route_length_m / 1000.0,
            r_ohm_per_km=case.resistance_ohm_per_km,
            x_ohm_per_km=case.reactance_ohm_per_km,
            c_nf_per_km=0.0,
            max_i_ka=1.0,
        )
        q_mvar = (case.active_power_w / 1_000_000.0) * math.tan(math.acos(case.power_factor))
        pp.create_load(
            net,
            load_bus,
            p_mw=case.active_power_w / 1_000_000.0,
            q_mvar=q_mvar,
        )
        pp.runpp(net, calculate_voltage_angles=False)

        witness_current_a = float(net.res_line.loc[0, "i_from_ka"]) * 1000.0
        witness_load_voltage_v = float(net.res_bus.loc[load_bus, "vm_pu"]) * case.line_voltage_v
        witness_drop_v = case.line_voltage_v - witness_load_voltage_v

        # The product formula is the deterministic radial approximation; pandapower solves
        # the nonlinear AC load flow including line losses. They should agree closely but
        # are not expected to be bit-identical.
        self.assertAlmostEqual(product.current_a or 0.0, witness_current_a, delta=0.10)
        self.assertAlmostEqual(product.voltage_drop_v or 0.0, witness_drop_v, delta=0.10)


if __name__ == "__main__":
    unittest.main()
