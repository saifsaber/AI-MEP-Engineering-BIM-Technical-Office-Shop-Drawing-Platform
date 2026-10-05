from __future__ import annotations

import unittest

from adapters.revit.capability import HostCapability, require_native_host
from domain.content.manifest import ConnectorSpec, FamilyContentManifest
from engines.bim.content_validator import CircuitSnapshot, validate_content_request

H = "sha256:" + "a" * 64


def manifest(**over):
    base = dict(content_id="fam-light-demo", family_guid="guid-demo-1", version="3", approved=True,
                supported_hosts=frozenset({"2025", "2026"}), type_ids=frozenset({"T-600", "T-1200"}),
                parameter_bindings={"MountingHeight": "instance", "Wattage": "type"},
                connector=ConnectorSpec(voltage=230, unit="V", basis="line_to_neutral", phases=1), content_hash=H)
    base.update(over)
    return FamilyContentManifest(**base)


def request(**over):
    base = dict(family_version_id="fam-light-demo@3", type_id="T-600", parameter_writes=[])
    base.update(over)
    return base


class T007SpecTests(unittest.TestCase):
    def test_valid_preflight_has_no_findings(self):
        c = CircuitSnapshot(230, "V", "line_to_neutral", 1)
        self.assertEqual(validate_content_request(request(), manifest(), "2026", c), ())

    def test_same_name_or_wrong_version_does_not_bypass_identity(self):
        codes = {f.code for f in validate_content_request(request(family_version_id="fam-light-demo@2"), manifest(), "2026", None)}
        self.assertIn("CONTENT_VERSION_MISMATCH", codes)

    def test_parameter_binding_mismatch_is_rejected(self):
        req = request(parameter_writes=[{"name": "MountingHeight", "binding": "type"}])
        codes = {f.code for f in validate_content_request(req, manifest(), "2026", None)}
        self.assertEqual(codes, {"PARAMETER_BINDING_MISMATCH"})

    def test_voltage_basis_or_phase_mismatch_is_rejected(self):
        c = CircuitSnapshot(230, "V", "line_to_line", 3)
        codes = {f.code for f in validate_content_request(request(), manifest(), "2026", c)}
        self.assertEqual(codes, {"CIRCUIT_INCOMPATIBLE"})

    def test_unapproved_content_and_host_version_are_rejected(self):
        codes = {f.code for f in validate_content_request(request(), manifest(approved=False), "2024", None)}
        self.assertEqual(codes, {"CONTENT_NOT_APPROVED", "HOST_VERSION_UNSUPPORTED"})

    def test_no_host_is_blocked_not_faked_as_pass(self):
        with self.assertRaisesRegex(RuntimeError, "BLOCKED_HOST_UNAVAILABLE"):
            require_native_host(HostCapability(False, False, None, "no Revit installed"))
        with self.assertRaisesRegex(RuntimeError, "BLOCKED_HOST_UNLICENSED"):
            require_native_host(HostCapability(True, False, "2026"))


if __name__ == "__main__":
    unittest.main()
