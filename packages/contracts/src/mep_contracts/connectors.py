"""Ports / connectors (plan pp.25, 38, 109). Electrical connectors carry voltage (with basis) and phases."""
from __future__ import annotations

from enum import Enum

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ._schema import present, rule, rules, when
from .quantities import Dimension, Quantity, dimension_field, require_dimension

# Number of phases of an electrical connection (1, 2 or 3). Strict: a boolean is not a phase count.
Phases = Annotated[int, Field(ge=1, le=3, strict=True)]


class ConnectorDomain(str, Enum):
    ELECTRICAL = "ELECTRICAL"
    DATA = "DATA"
    FIRE_ALARM = "FIRE_ALARM"
    HVAC = "HVAC"
    PIPING = "PIPING"


class FlowDirection(str, Enum):
    IN = "IN"
    OUT = "OUT"
    BIDIRECTIONAL = "BIDIRECTIONAL"


class Connector(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid",
                              json_schema_extra=rules(rule(when("domain", "ELECTRICAL"), present("voltage", "phases"))))

    connector_id: str = Field(min_length=1)
    object_id: str = Field(min_length=1)
    domain: ConnectorDomain
    system_type: str = Field(min_length=1)
    direction: FlowDirection
    voltage: Quantity | None = dimension_field(Dimension.VOLTAGE)
    phases: Phases | None = None
    load: Quantity | None = dimension_field(Dimension.ACTIVE_POWER, Dimension.APPARENT_POWER)
    connected_to: str | None = None

    @model_validator(mode="after")
    def _electrical(self) -> "Connector":
        require_dimension(self.voltage, Dimension.VOLTAGE, "voltage")
        require_dimension(self.load, (Dimension.ACTIVE_POWER, Dimension.APPARENT_POWER), "load")
        if self.domain is ConnectorDomain.ELECTRICAL and (self.voltage is None or self.phases is None):
            raise ValueError("electrical connectors need voltage (with basis) and phases")
        return self

    def electrically_compatible(self, voltage: Quantity, phases: int) -> bool:
        """Same nominal voltage (same basis) and phases. See `same_nominal_supply`."""
        if self.voltage is None or self.phases is None:
            return False
        return same_nominal_supply(self.voltage, self.phases, voltage, phases)


def same_nominal_supply(voltage_a: Quantity, phases_a: int, voltage_b: Quantity, phases_b: int) -> bool:
    """Exact nominal match: same basis, same phases, same voltage up to floating-point noise (1e-9 relative).
    No engineering tolerance is invented here; a tolerance can only come from a pinned rule pack."""
    if voltage_a.basis != voltage_b.basis or phases_a != phases_b:
        return False
    return voltage_a.is_close(voltage_b, rel=1e-9)
