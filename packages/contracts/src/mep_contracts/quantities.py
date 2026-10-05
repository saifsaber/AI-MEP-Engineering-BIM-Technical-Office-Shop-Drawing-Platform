"""Physical quantities with explicit unit and basis (plan p.24; MASTER invariant 3).

Design choice (ADR-0007): a closed unit table instead of a general units library. Watts, volt-amperes and vars are
different dimensions here, so they never convert into each other silently. Length and voltage also carry a *basis*
(route vs conductor loop, line-to-line vs line-to-neutral), because the same number means different things.
Unknown units, non-finite values and a missing basis are rejected; missing is never zero. Numbers must be real numbers
(a string such as "10" or a boolean is rejected, review C-06). Magnitudes that are physically never negative (areas,
cross-sections, apparent power, route and conductor-loop lengths, rated or connected active power, ...) are rejected
when negative; that is a physical invariant, not an engineering limit (review C-13).
"""
from __future__ import annotations

import math
from enum import Enum

import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, Strict, WithJsonSchema, model_validator

from ._schema import Schema


class UnitError(ValueError):
    """Raised for unknown units, wrong dimensions or a missing/invalid basis."""


class Dimension(str, Enum):
    LENGTH = "length"
    AREA = "area"
    CROSS_SECTION = "cross_section"
    ACTIVE_POWER = "active_power"
    APPARENT_POWER = "apparent_power"
    REACTIVE_POWER = "reactive_power"
    VOLTAGE = "voltage"
    CURRENT = "current"
    IMPEDANCE = "impedance"
    IMPEDANCE_PER_LENGTH = "impedance_per_length"
    ILLUMINANCE = "illuminance"
    LUMINOUS_FLUX = "luminous_flux"
    COLOR_TEMPERATURE = "color_temperature"
    RATIO = "ratio"
    FREQUENCY = "frequency"
    TIME = "time"


# unit symbol -> (dimension, factor to the base unit of that dimension; SI except mm2 for cross-sections)
UNITS: dict[str, tuple[Dimension, float]] = {
    "m": (Dimension.LENGTH, 1.0),
    "mm": (Dimension.LENGTH, 1e-3),
    "cm": (Dimension.LENGTH, 1e-2),
    "km": (Dimension.LENGTH, 1e3),
    "ft": (Dimension.LENGTH, 0.3048),
    "in": (Dimension.LENGTH, 0.0254),
    "m2": (Dimension.AREA, 1.0),
    "ft2": (Dimension.AREA, 0.09290304),
    "mm2": (Dimension.CROSS_SECTION, 1.0),  # conductor cross-sections use mm2 as their base unit
    "W": (Dimension.ACTIVE_POWER, 1.0),
    "kW": (Dimension.ACTIVE_POWER, 1e3),
    "MW": (Dimension.ACTIVE_POWER, 1e6),
    "VA": (Dimension.APPARENT_POWER, 1.0),
    "kVA": (Dimension.APPARENT_POWER, 1e3),
    "MVA": (Dimension.APPARENT_POWER, 1e6),
    "var": (Dimension.REACTIVE_POWER, 1.0),
    "kvar": (Dimension.REACTIVE_POWER, 1e3),
    "V": (Dimension.VOLTAGE, 1.0),
    "kV": (Dimension.VOLTAGE, 1e3),
    "A": (Dimension.CURRENT, 1.0),
    "mA": (Dimension.CURRENT, 1e-3),
    "kA": (Dimension.CURRENT, 1e3),
    "ohm": (Dimension.IMPEDANCE, 1.0),
    "mOhm": (Dimension.IMPEDANCE, 1e-3),  # milliohm
    "ohm/m": (Dimension.IMPEDANCE_PER_LENGTH, 1.0),
    "ohm/km": (Dimension.IMPEDANCE_PER_LENGTH, 1e-3),
    "lx": (Dimension.ILLUMINANCE, 1.0),
    "lm": (Dimension.LUMINOUS_FLUX, 1.0),
    "K": (Dimension.COLOR_TEMPERATURE, 1.0),
    "ratio": (Dimension.RATIO, 1.0),
    "percent": (Dimension.RATIO, 1e-2),
    "Hz": (Dimension.FREQUENCY, 1.0),
    "s": (Dimension.TIME, 1.0),
    "ms": (Dimension.TIME, 1e-3),
    "h": (Dimension.TIME, 3600.0),
}

SI_UNIT: dict[Dimension, str] = {
    Dimension.LENGTH: "m",
    Dimension.AREA: "m2",
    Dimension.CROSS_SECTION: "mm2",
    Dimension.ACTIVE_POWER: "W",
    Dimension.APPARENT_POWER: "VA",
    Dimension.REACTIVE_POWER: "var",
    Dimension.VOLTAGE: "V",
    Dimension.CURRENT: "A",
    Dimension.IMPEDANCE: "ohm",
    Dimension.IMPEDANCE_PER_LENGTH: "ohm/m",
    Dimension.ILLUMINANCE: "lx",
    Dimension.LUMINOUS_FLUX: "lm",
    Dimension.COLOR_TEMPERATURE: "K",
    Dimension.RATIO: "ratio",
    Dimension.FREQUENCY: "Hz",
    Dimension.TIME: "s",
}

# Dimensions whose numbers are ambiguous without a basis, with the allowed bases.
BASES: dict[Dimension, frozenset[str]] = {
    Dimension.LENGTH: frozenset({"route", "conductor_loop", "modeled", "measured", "design_allowance", "geometric"}),
    Dimension.VOLTAGE: frozenset({"line_to_line", "line_to_neutral"}),
    Dimension.ACTIVE_POWER: frozenset({"connected", "demand", "diversified", "rated", "measured"}),
    Dimension.APPARENT_POWER: frozenset({"connected", "demand", "diversified", "rated", "measured"}),
    Dimension.REACTIVE_POWER: frozenset({"connected", "demand", "diversified", "rated", "measured"}),
}


# Physically non-negative magnitudes: always, or only for some bases (a modeled elevation may be negative).
NON_NEGATIVE_DIMENSIONS: frozenset[Dimension] = frozenset({
    Dimension.AREA, Dimension.CROSS_SECTION, Dimension.APPARENT_POWER, Dimension.ILLUMINANCE,
    Dimension.LUMINOUS_FLUX, Dimension.COLOR_TEMPERATURE, Dimension.FREQUENCY})
NON_NEGATIVE_BASES: dict[Dimension, frozenset[str]] = {
    Dimension.LENGTH: frozenset({"route", "conductor_loop", "design_allowance"}),
    Dimension.ACTIVE_POWER: frozenset({"rated", "connected"}),
}

UnitSymbol = Literal[tuple(UNITS)]  # type: ignore[valid-type]
Basis = Literal[tuple(sorted(frozenset().union(*BASES.values())))]  # type: ignore[valid-type]


def units_of(*dims: Dimension) -> list[str]:
    return [u for u, (d, _) in UNITS.items() if d in dims]


def _quantity_schema(schema: Schema, _model: type) -> None:
    """Publish the per-unit basis rule and the non-negative magnitudes in the JSON Schema (review C-05)."""
    out = []
    for dim in Dimension:
        units = units_of(dim)
        if not units:
            continue
        allowed = BASES.get(dim)
        then = ({"required": ["basis"], "properties": {"basis": {"enum": sorted(allowed)}}} if allowed
                else {"properties": {"basis": {"type": "null"}}})
        out.append({"if": {"properties": {"unit": {"enum": units}}}, "then": then})
        if dim in NON_NEGATIVE_DIMENSIONS:
            out.append({"if": {"properties": {"unit": {"enum": units}}},
                        "then": {"properties": {"value": {"minimum": 0}}}})
        if dim in NON_NEGATIVE_BASES:
            out.append({"if": {"properties": {"unit": {"enum": units},
                                              "basis": {"enum": sorted(NON_NEGATIVE_BASES[dim])}},
                               "required": ["basis"]},
                        "then": {"properties": {"value": {"minimum": 0}}}})
    schema.setdefault("allOf", []).extend(out)


class Quantity(BaseModel):
    """`Quantity(value, unit, basis)`. Immutable; compare and convert only within one dimension and basis."""

    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=_quantity_schema)

    value: float = Field(strict=True)
    unit: UnitSymbol
    basis: Basis | None = None

    @model_validator(mode="after")
    def _validate(self) -> "Quantity":
        if not math.isfinite(self.value):
            raise UnitError("value must be finite (missing is not zero; omit the quantity instead)")
        dim = UNITS[self.unit][0]
        allowed = BASES.get(dim)
        if allowed is not None:
            if self.basis is None:
                raise UnitError(f"{dim.value} needs a basis, one of {sorted(allowed)}")
            if self.basis not in allowed:
                raise UnitError(f"basis '{self.basis}' not allowed for {dim.value}; use one of {sorted(allowed)}")
        elif self.basis is not None:
            raise UnitError(f"{dim.value} takes no basis")
        if self.value < 0 and (dim in NON_NEGATIVE_DIMENSIONS or self.basis in NON_NEGATIVE_BASES.get(dim, ())):
            raise UnitError(f"{dim.value} ({self.basis or 'any basis'}) cannot be negative")
        return self

    @property
    def dimension(self) -> Dimension:
        return UNITS[self.unit][0]

    def to(self, unit: str) -> "Quantity":
        """Convert to another unit of the same dimension, keeping the basis."""
        if unit not in UNITS:
            raise UnitError(f"unknown unit '{unit}'")
        dim, factor = UNITS[unit]
        if dim is not self.dimension:
            raise UnitError(f"cannot convert {self.dimension.value} ({self.unit}) to {dim.value} ({unit})")
        si_value = self.value * UNITS[self.unit][1]
        return Quantity(value=si_value / factor, unit=unit, basis=self.basis)

    def to_si(self) -> "Quantity":
        return self.to(SI_UNIT[self.dimension])

    def si_value(self) -> float:
        return self.value * UNITS[self.unit][1]

    def _same_kind(self, other: "Quantity") -> None:
        if self.dimension is not other.dimension:
            raise UnitError(f"dimension mismatch: {self.dimension.value} vs {other.dimension.value}")
        if self.basis != other.basis:
            raise UnitError(f"basis mismatch: {self.basis} vs {other.basis}")

    def __add__(self, other: "Quantity") -> "Quantity":
        self._same_kind(other)
        return Quantity(value=self.value + other.to(self.unit).value, unit=self.unit, basis=self.basis)

    def is_close(self, other: "Quantity", rel: float = 1e-9, abs_tol: float = 0.0) -> bool:
        self._same_kind(other)
        return math.isclose(self.si_value(), other.si_value(), rel_tol=rel, abs_tol=abs_tol)


def require_dimension(q: Quantity | None, dim: Dimension | tuple[Dimension, ...], field: str) -> None:
    """Validator helper: a field that holds a quantity of one specific dimension (or one of several)."""
    dims = dim if isinstance(dim, tuple) else (dim,)
    if q is not None and q.dimension not in dims:
        want = " or ".join(d.value for d in dims)
        raise UnitError(f"{field} must be {want}, got {q.dimension.value} ({q.unit})")


def dimension_field(*dims: Dimension, required: bool = False):
    """A Quantity field restricted to some dimensions; the restriction is published in the JSON Schema too.
    Pair it with `require_dimension` in a validator for Python callers."""
    extra = {"properties": {"unit": {"enum": units_of(*dims)}}}
    if required:
        return Field(json_schema_extra=extra)
    return Field(default=None, json_schema_extra=extra)


NUMERIC_TEXT = r"^\s*[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?\s*$"


def _not_numeric(v: str) -> str:
    if re.match(NUMERIC_TEXT, v):
        raise ValueError(f"'{v}' looks like a number: send a Quantity with unit and basis")
    return v


# Free text where a quantity could be smuggled in as a string ("40"): a number written as text is rejected (C-06).
NonNumericText = Annotated[str, Strict(), AfterValidator(_not_numeric),
                           WithJsonSchema({"type": "string", "not": {"pattern": NUMERIC_TEXT}})]
