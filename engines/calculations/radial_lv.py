"""Deterministic low-voltage radial software-fixture calculations for T-008.

No code/authority limits live here. Numeric engineering outputs use the canonical T-002
EngineResult/Quantity contracts. Compliance is a separate Check and remains blocked when
there is no verified project rule baseline.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import math

from mep_contracts.checks import (
    CODE_VERIFICATION_REQUIRED,
    Check,
    GateKind,
    Outcome,
    Verification,
)
from mep_contracts.engine import (
    EngineResult,
    Issue,
    Provenance,
    ResultItem,
    RulePackRef,
    RunStatus,
    Severity,
    VersionRef,
)
from mep_contracts.quantities import Dimension, Quantity, require_dimension


ENGINE = VersionRef(id="radial_lv", version="0.1.0-spec")
METHOD = VersionRef(id="balanced_3ph_radial", version="CALC-DEMO-001")
DEMO_RULE_PACK = RulePackRef(
    id="DEMO_NON_REGULATORY-CALC-DEMO-001",
    version="1",
    non_regulatory_demo=True,
)


@dataclass(frozen=True)
class Radial3PhaseInput:
    circuit_id: str
    active_power: Quantity | None
    line_voltage: Quantity | None
    power_factor: float | None
    route_length: Quantity | None
    resistance_per_length: Quantity | None
    reactance_per_length: Quantity | None

    def __post_init__(self) -> None:
        require_dimension(self.active_power, Dimension.ACTIVE_POWER, "active_power")
        require_dimension(self.line_voltage, Dimension.VOLTAGE, "line_voltage")
        require_dimension(self.route_length, Dimension.LENGTH, "route_length")
        require_dimension(
            self.resistance_per_length,
            Dimension.IMPEDANCE_PER_LENGTH,
            "resistance_per_length",
        )
        require_dimension(
            self.reactance_per_length,
            Dimension.IMPEDANCE_PER_LENGTH,
            "reactance_per_length",
        )


_REQUIRED = (
    "active_power",
    "line_voltage",
    "power_factor",
    "route_length",
    "resistance_per_length",
    "reactance_per_length",
)


def _case_payload(case: Radial3PhaseInput) -> dict[str, object]:
    def q(value: Quantity | None) -> dict[str, object] | None:
        return value.model_dump(mode="json") if value is not None else None

    return {
        "circuit_id": case.circuit_id,
        "active_power": q(case.active_power),
        "line_voltage": q(case.line_voltage),
        "power_factor": case.power_factor,
        "route_length": q(case.route_length),
        "resistance_per_length": q(case.resistance_per_length),
        "reactance_per_length": q(case.reactance_per_length),
    }


def input_snapshot_hash(case: Radial3PhaseInput) -> str:
    raw = json.dumps(
        _case_payload(case),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()
    return "sha256:" + sha256(raw).hexdigest()


def _provenance(
    case: Radial3PhaseInput,
    *,
    baseline_set_id: str | None,
) -> Provenance:
    return Provenance(
        input_snapshot_hash=input_snapshot_hash(case),
        engine=ENGINE,
        method=METHOD,
        rule_pack=DEMO_RULE_PACK,
        baseline_set_id=baseline_set_id,
        limitations=[
            "DEMO_NON_REGULATORY software fixture",
            "balanced three-phase formula only",
            "no conductor sizing or protection selection",
            "no compliance threshold evaluated without a verified baseline",
        ],
    )


def _blocked_missing(
    case: Radial3PhaseInput,
    *,
    run_id: str,
    missing: tuple[str, ...],
    baseline_set_id: str | None,
) -> EngineResult:
    return EngineResult(
        run_id=run_id,
        status=RunStatus.BLOCKED_MISSING_INPUT,
        results=[],
        issues=[
            Issue(
                code="MISSING_INPUT",
                entity_id=case.circuit_id,
                severity=Severity.BLOCKER,
                required_field=field,
                message="missing is not zero; provide the required calculation input",
            )
            for field in missing
        ],
        provenance=_provenance(case, baseline_set_id=baseline_set_id),
    )


def _failed(
    case: Radial3PhaseInput,
    *,
    run_id: str,
    invalid: tuple[str, ...],
    baseline_set_id: str | None,
) -> EngineResult:
    return EngineResult(
        run_id=run_id,
        status=RunStatus.FAILED,
        results=[],
        issues=[
            Issue(
                code="INVALID_INPUT",
                entity_id=case.circuit_id,
                severity=Severity.ERROR,
                required_field=field,
                message="input is incompatible with CALC-DEMO-001",
            )
            for field in invalid
        ],
        provenance=_provenance(case, baseline_set_id=baseline_set_id),
    )


def calculate_radial_3ph(
    case: Radial3PhaseInput,
    *,
    run_id: str = "calc-run-demo-001",
    baseline_set_id: str | None = None,
    compliance_verified: bool = False,
    revision_id: str = "rev-demo-1",
) -> EngineResult:
    """Calculate current and voltage drop; never invent a compliance threshold."""
    missing = tuple(name for name in _REQUIRED if getattr(case, name) is None)
    if missing:
        return _blocked_missing(
            case,
            run_id=run_id,
            missing=missing,
            baseline_set_id=baseline_set_id,
        )

    assert case.active_power is not None
    assert case.line_voltage is not None
    assert case.power_factor is not None
    assert case.route_length is not None
    assert case.resistance_per_length is not None
    assert case.reactance_per_length is not None

    invalid: list[str] = []
    if case.active_power.value < 0:
        invalid.append("active_power")
    if case.line_voltage.value <= 0 or case.line_voltage.basis != "line_to_line":
        invalid.append("line_voltage")
    if not 0 < case.power_factor <= 1:
        invalid.append("power_factor")
    if case.route_length.value < 0 or case.route_length.basis != "route":
        invalid.append("route_length")
    if case.resistance_per_length.value < 0:
        invalid.append("resistance_per_length")
    if case.reactance_per_length.value < 0:
        invalid.append("reactance_per_length")
    if invalid:
        return _failed(
            case,
            run_id=run_id,
            invalid=tuple(invalid),
            baseline_set_id=baseline_set_id,
        )

    p_w = case.active_power.to("W").value
    v_ll = case.line_voltage.to("V").value
    route_m = case.route_length.to("m").value
    r_ohm_per_m = case.resistance_per_length.to("ohm/m").value
    x_ohm_per_m = case.reactance_per_length.to("ohm/m").value

    current = p_w / (math.sqrt(3.0) * v_ll * case.power_factor)
    sin_phi = math.sqrt(max(0.0, 1.0 - case.power_factor**2))
    impedance_term_ohm_per_m = (
        r_ohm_per_m * case.power_factor
        + x_ohm_per_m * sin_phi
    )
    voltage_drop = math.sqrt(3.0) * current * impedance_term_ohm_per_m * route_m

    if not math.isfinite(current) or not math.isfinite(voltage_drop):
        return _failed(
            case,
            run_id=run_id,
            invalid=("non_finite_result",),
            baseline_set_id=baseline_set_id,
        )

    if compliance_verified and baseline_set_id:
        compliance_check = Check(
            check_id=f"{run_id}:compliance",
            object_ids=[case.circuit_id],
            outcome=Outcome.PASS,
            verification=Verification.VERIFIED,
            required_for_issue=True,
            gate=GateKind.ENGINEERING_COMPLIANCE,
            baseline_set_id=baseline_set_id,
            input_revision=revision_id,
            evidence_refs=[f"baseline:{baseline_set_id}"],
        )
    else:
        compliance_check = Check(
            check_id=f"{run_id}:compliance",
            object_ids=[case.circuit_id],
            outcome=Outcome.BLOCKED,
            verification=Verification.UNVERIFIED,
            required_for_issue=True,
            gate=GateKind.ENGINEERING_COMPLIANCE,
            reason_code=CODE_VERIFICATION_REQUIRED,
            baseline_set_id=baseline_set_id,
            input_revision=revision_id,
            evidence_refs=["DEMO_NON_REGULATORY:no_verified_limit"],
        )

    return EngineResult(
        run_id=run_id,
        status=RunStatus.COMPLETED,
        results=[
            ResultItem(
                entity_id=case.circuit_id,
                name="current",
                quantity=Quantity(value=current, unit="A"),
            ),
            ResultItem(
                entity_id=case.circuit_id,
                name="voltage_drop",
                quantity=Quantity(value=voltage_drop, unit="V", basis="line_to_line"),
            ),
            ResultItem(
                entity_id=case.circuit_id,
                name="compliance",
                check=compliance_check,
            ),
        ],
        issues=[],
        provenance=_provenance(case, baseline_set_id=baseline_set_id),
    )


@dataclass(frozen=True)
class RecalculationImpact:
    circuit_id: str
    previous_input_hash: str
    new_input_hash: str
    result: EngineResult
    stale_dependents: tuple[str, ...]


def recalculate_route(
    case: Radial3PhaseInput,
    new_route_length: Quantity,
    *,
    run_id: str = "calc-run-demo-001-route-change",
) -> RecalculationImpact:
    require_dimension(new_route_length, Dimension.LENGTH, "new_route_length")
    if new_route_length.basis != "route":
        raise ValueError("new_route_length must use route basis")

    previous_hash = input_snapshot_hash(case)
    changed = Radial3PhaseInput(
        circuit_id=case.circuit_id,
        active_power=case.active_power,
        line_voltage=case.line_voltage,
        power_factor=case.power_factor,
        route_length=new_route_length,
        resistance_per_length=case.resistance_per_length,
        reactance_per_length=case.reactance_per_length,
    )
    result = calculate_radial_3ph(changed, run_id=run_id)
    return RecalculationImpact(
        circuit_id=case.circuit_id,
        previous_input_hash=previous_hash,
        new_input_hash=input_snapshot_hash(changed),
        result=result,
        stale_dependents=("schedule", "boq", "issue_gate"),
    )
