"""Deterministic load-to-circuit assignment for the T-008 software fixture."""
from __future__ import annotations

from dataclasses import dataclass, field


class AssignmentBlocked(ValueError):
    pass


@dataclass(frozen=True)
class Load:
    load_id: str
    active_power_w: float


@dataclass
class DistributionAssignments:
    _loads: dict[str, Load] = field(default_factory=dict)
    _load_to_circuit: dict[str, str] = field(default_factory=dict)

    def assign(self, load: Load, circuit_id: str) -> None:
        if not load.load_id or not circuit_id:
            raise AssignmentBlocked("load_id and circuit_id are required")
        if load.active_power_w < 0:
            raise AssignmentBlocked("active_power_w cannot be negative")
        existing = self._load_to_circuit.get(load.load_id)
        if existing is not None:
            if existing == circuit_id:
                return
            raise AssignmentBlocked(
                f"load {load.load_id} is already assigned to circuit {existing}; duplicate assignment blocked"
            )
        self._loads[load.load_id] = load
        self._load_to_circuit[load.load_id] = circuit_id

    def circuit_total_w(self, circuit_id: str) -> float:
        return sum(
            self._loads[load_id].active_power_w
            for load_id, assigned in self._load_to_circuit.items()
            if assigned == circuit_id
        )

    def panel_total_w(self, circuit_ids: set[str]) -> float:
        unique_loads = {
            load_id
            for load_id, assigned in self._load_to_circuit.items()
            if assigned in circuit_ids
        }
        return sum(self._loads[load_id].active_power_w for load_id in unique_loads)
