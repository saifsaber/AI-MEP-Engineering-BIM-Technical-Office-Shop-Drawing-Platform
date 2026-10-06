from __future__ import annotations

import json
import unittest
from pathlib import Path

from mep_contracts.commands import (
    BimCommand,
    BimOperation,
    CircuitInfo,
    CommandStatus,
)
from mep_contracts.objects import Point3
from mep_contracts.quantities import Quantity

from adapters.revit.capability import HostCapability, require_native_host
from adapters.revit.host_interface import (
    InMemoryFakeRevitAdapter,
    NativeEvidenceBlocked,
    execute_native,
    require_native_acceptance,
)
from domain.content.manifest import FamilyContentManifest
from engines.bim.content_validator import (
    ParameterWriteIntent,
    build_context,
    validate_bim_intent,
)

H = "sha256:" + "a" * 64
ROOT = Path(__file__).resolve().parents[2]


def manifest(**over) -> FamilyContentManifest:
    base = dict(
        content_id="fam-light-demo",
        family_guid="guid-demo-1",
        version="3",
        approved=True,
        supported_hosts=frozenset({"2025", "2026"}),
        type_ids=frozenset({"T-600", "T-1200"}),
        parameter_bindings={"MountingHeight": "instance", "Wattage": "type"},
        connector_voltage=Quantity(value=230.0, unit="V", basis="line_to_neutral"),
        connector_phases=1,
        content_hash=H,
    )
    base.update(over)
    return FamilyContentManifest(**base)


def command(**over) -> BimCommand:
    base = dict(
        command_id="cmd-place-1",
        idempotency_key="command-0001",
        project_id="project-1",
        model_id="model-1",
        expected_model_revision="rev-1",
        actor_id="actor-a",
        operation=BimOperation.PLACE_FIXTURE,
        object_id="obj-light-1",
        family_version_id="fam-light-demo@3",
        type_id="T-600",
        host_object_id="host-1",
        position=Point3(
            x=1.0,
            y=2.0,
            z=3.0,
            unit="m",
            coordinate_system_id="shared-1",
        ),
        level_id="level-1",
        circuit_id="circuit-1",
        rule_baseline_id="baseline-demo-1",
        correlation_id="corr-1",
        dry_run=True,
    )
    base.update(over)
    return BimCommand(**base)


def context(content: FamilyContentManifest | None = None, **over):
    content = content or manifest()
    base = dict(
        model_id="model-1",
        model_revision="rev-1",
        manifest=content,
        host_object_ids={"host-1"},
        level_ids={"level-1"},
        circuits={
            "circuit-1": CircuitInfo(
                circuit_id="circuit-1",
                voltage=Quantity(value=230.0, unit="V", basis="line_to_neutral"),
                phases=1,
            )
        },
    )
    base.update(over)
    return build_context(**base)


class T007SpecTests(unittest.TestCase):
    def test_family_manifest_schema_matches_connector_shape(self):
        raw = json.loads((ROOT / "schemas/families/FamilyContentManifest.schema.json").read_text())
        self.assertIn("connector_voltage", raw["properties"])
        self.assertIn("connector_phases", raw["properties"])
        self.assertNotIn("connector", raw["properties"])

    def test_one_valid_place_fixture_passes_canonical_and_content_preflight(self):
        findings = validate_bim_intent(
            command(),
            context(),
            manifest(),
            host_version="2026",
            parameter_writes=(ParameterWriteIntent("MountingHeight", "instance"),),
        )
        self.assertEqual(findings, [])

    def test_invalid_revision_is_blocked_by_canonical_validator(self):
        bad = command(expected_model_revision="rev-stale")
        codes = {
            finding.reason_code
            for finding in validate_bim_intent(
                bad,
                context(),
                manifest(),
                host_version="2026",
            )
        }
        self.assertIn("MODEL_REVISION_CONFLICT", codes)

    def test_missing_host_is_blocked(self):
        codes = {
            finding.reason_code
            for finding in validate_bim_intent(
                command(),
                context(host_object_ids=set()),
                manifest(),
                host_version="2026",
            )
        }
        self.assertIn("HOST_NOT_FOUND", codes)

    def test_circuit_incompatibility_is_blocked(self):
        ctx = context(
            circuits={
                "circuit-1": CircuitInfo(
                    circuit_id="circuit-1",
                    voltage=Quantity(value=400.0, unit="V", basis="line_to_line"),
                    phases=3,
                )
            }
        )
        codes = {
            finding.reason_code
            for finding in validate_bim_intent(
                command(),
                ctx,
                manifest(),
                host_version="2026",
            )
        }
        self.assertIn("CIRCUIT_INCOMPATIBLE", codes)

    def test_parameter_binding_and_host_version_are_content_findings(self):
        findings = validate_bim_intent(
            command(),
            context(),
            manifest(),
            host_version="2024",
            parameter_writes=(ParameterWriteIntent("MountingHeight", "type"),),
        )
        codes = {finding.reason_code for finding in findings}
        self.assertIn("HOST_VERSION_UNSUPPORTED", codes)
        self.assertIn("PARAMETER_BINDING_MISMATCH", codes)

    def test_connector_pair_and_voltage_dimension_fail_closed(self):
        with self.assertRaises(Exception):
            manifest(connector_phases=None)
        with self.assertRaises(Exception):
            manifest(
                connector_voltage=Quantity(value=10.0, unit="kW", basis="connected"),
                connector_phases=1,
            )

    def test_no_host_is_blocked_not_faked_as_pass(self):
        with self.assertRaisesRegex(RuntimeError, "BLOCKED_HOST_UNAVAILABLE"):
            require_native_host(HostCapability(False, False, None, "no Revit installed"))
        with self.assertRaisesRegex(RuntimeError, "BLOCKED_HOST_UNLICENSED"):
            require_native_host(HostCapability(True, False, "2026"))

    def test_invalid_command_returns_canonical_rejected_before_native_host(self):
        fake = InMemoryFakeRevitAdapter()
        result = execute_native(
            fake,
            command(expected_model_revision="rev-stale"),
            context(),
        )
        self.assertEqual(result.status, CommandStatus.REJECTED)
        self.assertIsNone(result.after_revision)
        self.assertIn(
            "MODEL_REVISION_CONFLICT",
            {finding.reason_code for finding in result.validation_findings},
        )

    def test_valid_command_cannot_use_simulation_as_native_evidence(self):
        fake = InMemoryFakeRevitAdapter()
        with self.assertRaisesRegex(RuntimeError, "BLOCKED_HOST_UNAVAILABLE"):
            execute_native(fake, command(), context())

        fake.capability = HostCapability(
            True,
            True,
            "2026",
            "simulated capability for evidence-class test",
        )
        with self.assertRaisesRegex(NativeEvidenceBlocked, "BLOCKED_NON_NATIVE_EVIDENCE"):
            execute_native(fake, command(), context())

    def test_simulation_lifecycle_never_returns_canonical_applied_status(self):
        fake = InMemoryFakeRevitAdapter()
        cmd = command(dry_run=False)

        before = fake.snapshot()
        dry = fake.simulate_dry_run(cmd)
        after_dry = fake.snapshot()
        self.assertEqual(dry.status, "SIM_DRY_RUN_OK")
        self.assertEqual(before.state_hash, after_dry.state_hash)
        self.assertEqual(before.revision, after_dry.revision)

        applied = fake.simulate_apply(cmd)
        self.assertEqual(applied.status, "SIM_APPLIED")
        self.assertNotEqual(applied.after_hash, before.state_hash)
        self.assertIn(cmd.object_id, fake.snapshot().object_ids)

        readback = fake.readback(cmd.command_id)
        self.assertEqual(readback.after_hash, applied.after_hash)

        rolled = fake.simulate_rollback(cmd.command_id)
        self.assertEqual(rolled.status, "SIM_ROLLED_BACK")
        self.assertEqual(rolled.after_hash, before.state_hash)
        self.assertNotIn(cmd.object_id, fake.snapshot().object_ids)

    def test_fake_adapter_is_never_native_acceptance_witness(self):
        fake = InMemoryFakeRevitAdapter()
        with self.assertRaisesRegex(RuntimeError, "BLOCKED_HOST_UNAVAILABLE"):
            require_native_acceptance(fake)

        fake.capability = HostCapability(True, True, "2026", "simulated only")
        with self.assertRaisesRegex(NativeEvidenceBlocked, "BLOCKED_NON_NATIVE_EVIDENCE"):
            require_native_acceptance(fake)


if __name__ == "__main__":
    unittest.main()
