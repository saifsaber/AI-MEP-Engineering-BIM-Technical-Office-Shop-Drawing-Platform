"""Quantity(value, unit, basis): units, bases and dimension safety (plan p.24, p.58)."""
import math

import pytest
from pydantic import ValidationError

from mep_contracts.quantities import Dimension, Quantity, UnitError


def q(value, unit, basis=None):
    return Quantity(value=value, unit=unit, basis=basis)


def test_length_conversions_mm_m_ft_preserve_value_and_basis():
    route = q(50, "m", "route")
    assert route.to("km").value == pytest.approx(0.05)
    assert route.to("mm").value == pytest.approx(50_000)
    assert q(1, "ft", "measured").to("m").value == pytest.approx(0.3048)
    assert route.to("km").basis == "route"


def test_round_trip_conversion_is_stable():
    original = q(123.456, "mm", "modeled")
    back = original.to("ft").to("in").to("mm")
    assert back.value == pytest.approx(original.value, rel=1e-12)


@pytest.mark.parametrize("unit", ["meter", "M", "kw", "", "ohms"])
def test_unknown_units_are_rejected(unit):
    with pytest.raises((ValidationError, UnitError)):
        q(1, unit, "route")


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_non_finite_values_are_rejected(value):
    with pytest.raises((ValidationError, UnitError)):
        q(value, "W", "connected")


def test_length_voltage_and_power_need_a_basis():
    for unit in ("m", "V", "W", "VA", "var"):
        with pytest.raises((ValidationError, UnitError)):
            q(1, unit)


def test_basis_must_belong_to_the_dimension():
    with pytest.raises((ValidationError, UnitError)):
        q(400, "V", "route")
    with pytest.raises((ValidationError, UnitError)):
        q(10, "A", "line_to_line")  # current takes no basis


def test_watts_volt_amperes_and_vars_never_convert_into_each_other():
    p = q(10, "kW", "connected")
    for target in ("VA", "kVA", "var"):
        with pytest.raises(UnitError):
            p.to(target)
    assert p.dimension is Dimension.ACTIVE_POWER
    assert q(10, "kVA", "connected").dimension is Dimension.APPARENT_POWER


def test_route_length_and_conductor_loop_length_cannot_be_added():
    with pytest.raises(UnitError):
        q(50, "m", "route") + q(100, "m", "conductor_loop")
    total = q(50, "m", "route") + q(500, "mm", "route")
    assert total.value == pytest.approx(50.5) and total.unit == "m"


def test_line_to_line_and_line_to_neutral_voltage_are_different_kinds():
    with pytest.raises(UnitError):
        q(400, "V", "line_to_line").is_close(q(230, "V", "line_to_neutral"))


def test_input_mistake_50_km_instead_of_50_m_is_visible_after_conversion():
    # p.58: entering 50 as km instead of m must not silently pass; the SI value exposes it
    assert q(50, "km", "route").to_si().value == pytest.approx(50_000)
    assert q(50, "m", "route").to_si().value == pytest.approx(50)


def test_cross_sections_stay_in_mm2():
    assert q(4, "mm2").to_si().unit == "mm2"
    assert q(4, "mm2").dimension is Dimension.CROSS_SECTION
    with pytest.raises(UnitError):
        q(4, "mm2").to("m2")  # area of a room is not a conductor cross-section


def test_quantities_are_immutable():
    v = q(230, "V", "line_to_neutral")
    with pytest.raises(ValidationError):
        v.value = 240  # type: ignore[misc]


@pytest.mark.parametrize("value", ["10", True, False, None, [10]])
def test_value_must_be_a_real_number_not_text_or_boolean(value):
    with pytest.raises(ValidationError):
        q(value, "W", "rated")
    assert Quantity.model_validate_json('{"value": 10, "unit": "W", "basis": "rated"}').value == 10.0


@pytest.mark.parametrize("value, unit, basis", [
    (-1, "m", "route"), (-1, "m", "conductor_loop"), (-0.5, "m", "design_allowance"),
    (-100, "W", "rated"), (-100, "W", "connected"), (-1, "VA", "measured"), (-1, "mm2", None), (-3, "m2", None),
    (-1, "lx", None), (-1, "lm", None), (-1, "K", None), (-50, "Hz", None)])
def test_physically_non_negative_magnitudes_are_rejected_when_negative(value, unit, basis):
    with pytest.raises(ValidationError):
        q(value, unit, basis)


def test_signs_stay_allowed_where_the_basis_defines_one():
    assert q(-2.5, "m", "modeled").value == -2.5  # e.g. a basement elevation
    assert q(-300, "var", "measured").value == -300  # reactive power sign convention
    assert q(-5, "W", "measured").value == -5  # measured export
    assert q(0, "m", "route").value == 0


def test_milliohm_symbol_is_unambiguous():
    assert q(15, "mOhm").to("ohm").value == pytest.approx(0.015)
    with pytest.raises(ValidationError):
        q(15, "mohm")
