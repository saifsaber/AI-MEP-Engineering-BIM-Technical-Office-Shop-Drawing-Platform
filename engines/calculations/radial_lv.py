"""Deterministic low-voltage radial software fixture calculations.

This module contains formulas only. It does not contain code/authority limits and does
not size conductors or protection. CALC-DEMO-001 is a DEMO_NON_REGULATORY software
fixture used to prove units, missing-input behavior and recalculation.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import math


@dataclass(frozen=True)
class Radial3PhaseInput:
    circuit_id: str
    active_power_w: float | None
    line_voltage_v: float | None
    power_factor: float | None
    route_length_m: float | None
    resistance_ohm_per_km: float | None
    reactance_ohm_per_km: float | None
    voltage_basis: str = "line_to_line"
    length_basis: str = "route"


@dataclass(frozen=True)
class CalculationResult:
    circuit_id: str
    status: str
    input_hash: str
    current_a: float | None = None
    voltage_drop_v: float | None = None
    missing_fields: tuple[str, ...] = ()
    invalid_fields: tuple[str, ...] = ()


_REQUIRED = (
    "active_power_w",
    "line_voltage_v",
    "power_factor",
    "route_length_m",
    "resistance_ohm_per_km",
    "reactance_ohm_per_km",
)


def _fingerprint(case: Radial3PhaseInput) -> str:
    payload = {
        "circuit_id": case.circuit_id,
        "active_power_w": case.active_power_w,
        "line_voltage_v": case.line_voltage_v,
        "power_factor": case.power_factor,
        "route_length_m": case.route_length_m,
        "resistance_ohm_per_km": case.resistance_ohm_per_km,
        "reactance_ohm_per_km": case.reactance_ohm_per_km,
        "voltage_basis": case.voltage_basis,
        "length_basis": case.length_basis,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return "sha256:" + sha256(raw).hexdigest()


def calculate_radial_3ph(case: Radial3PhaseInput) -> CalculationResult:
    missing = tuple(name for name in _REQUIRED if getattr(case, name) is None)
    fingerprint = _fingerprint(case)
    if missing:
        return CalculationResult(case.circuit_id, "BLOCKED", fingerprint, missing_fields=missing)

    invalid: list[str] = []
    assert case.active_power_w is not None
    assert case.line_voltage_v is not None
    assert case.power_factor is not None
    assert case.route_length_m is not None
    assert case.resistance_ohm_per_km is not None
    assert case.reactance_ohm_per_km is not None

    if case.active_power_w < 0:
        invalid.append("active_power_w")
    if case.line_voltage_v <= 0:
        invalid.append("line_voltage_v")
    if not 0 < case.power_factor <= 1:
        invalid.append("power_factor")
    if case.route_length_m < 0:
        invalid.append("route_length_m")
    if case.resistance_ohm_per_km < 0:
        invalid.append("resistance_ohm_per_km")
    if case.reactance_ohm_per_km < 0:
        invalid.append("reactance_ohm_per_km")
    if case.voltage_basis != "line_to_line":
        invalid.append("voltage_basis")
    if case.length_basis != "route":
        invalid.append("length_basis")
    if invalid:
        return CalculationResult(case.circuit_id, "BLOCKED", fingerprint, invalid_fields=tuple(invalid))

    current = case.active_power_w / (math.sqrt(3.0) * case.line_voltage_v * case.power_factor)
    sin_phi = math.sqrt(max(0.0, 1.0 - case.power_factor**2))
    impedance_term = (
        case.resistance_ohm_per_km * case.power_factor
        + case.reactance_ohm_per_km * sin_phi
    )
    voltage_drop = math.sqrt(3.0) * current * impedance_term * (case.route_length_m / 1000.0)

    if not math.isfinite(current) or not math.isfinite(voltage_drop):
        return CalculationResult(case.circuit_id, "BLOCKED", fingerprint, invalid_fields=("non_finite_result",))

    return CalculationResult(
        circuit_id=case.circuit_id,
        status="SUCCEEDED",
        input_hash=fingerprint,
        current_a=current,
        voltage_drop_v=voltage_drop,
    )


@dataclass(frozen=True)
class RecalculationImpact:
    circuit_id: str
    previous_input_hash: str
    new_input_hash: str
    result: CalculationResult
    stale_dependents: tuple[str, ...]


def recalculate_route(case: Radial3PhaseInput, new_route_length_m: float) -> RecalculationImpact:
    previous = calculate_radial_3ph(case)
    changed = Radial3PhaseInput(
        circuit_id=case.circuit_id,
        active_power_w=case.active_power_w,
        line_voltage_v=case.line_voltage_v,
        power_factor=case.power_factor,
        route_length_m=new_route_length_m,
        resistance_ohm_per_km=case.resistance_ohm_per_km,
        reactance_ohm_per_km=case.reactance_ohm_per_km,
        voltage_basis=case.voltage_basis,
        length_basis=case.length_basis,
    )
    result = calculate_radial_3ph(changed)
    return RecalculationImpact(
        circuit_id=case.circuit_id,
        previous_input_hash=previous.input_hash,
        new_input_hash=result.input_hash,
        result=result,
        stale_dependents=("schedule", "boq", "issue_gate"),
    )
