"""Ports / connectors (plan pp.25, 38, 109). Electrical connectors carry voltage (with basis) and phases."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .quantities import Dimension, Quantity, require_dimension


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
    model_config = ConfigDict(frozen=True, extra="forbid")

    connector_id: str = Field(min_length=1)
    object_id: str = Field(min_length=1)
    domain: ConnectorDomain
    system_type: str = Field(min_length=1)
    direction: FlowDirection
    voltage: Quantity | None = None
    phases: int | None = None
    load: Quantity | None = None
    connected_to: str | None = None

    @model_validator(mode="after")
    def _electrical(self) -> "Connector":
        require_dimension(self.voltage, Dimension.VOLTAGE, "voltage")
        if self.load is not None and self.load.dimension not in (Dimension.ACTIVE_POWER, Dimension.APPARENT_POWER):
            raise ValueError("load must be active (W) or apparent (VA) power")
        if self.domain is ConnectorDomain.ELECTRICAL:
            if self.voltage is None or self.phases is None:
                raise ValueError("electrical connectors need voltage (with basis) and phases")
            if self.phases not in (1, 2, 3):
                raise ValueError("phases must be 1, 2 or 3")
        return self

    def electrically_compatible(self, voltage: Quantity, phases: int) -> bool:
        """Same nominal voltage (same basis; float noise only, no engineering tolerance invented here) and phases."""
        if self.voltage is None or self.phases is None:
            return False
        if self.voltage.basis != voltage.basis:
            return False
        return self.phases == phases and self.voltage.is_close(voltage, rel=1e-9)
