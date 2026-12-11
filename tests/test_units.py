"""Typed values with units (M1 acceptance: unit round trips)."""

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from flexsynth.units import DisplayUnits, Kind, UnitError, deg, format_value, mm, parse

display_units = st.builds(
    DisplayUnits, st.sampled_from(["mm", "m", "um", "in"]), st.sampled_from(["deg", "rad"])
)
si_values = st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False)


@given(si_values, st.sampled_from(list(Kind)), display_units)
def test_format_then_parse_round_trips(v: float, kind: Kind, units: DisplayUnits) -> None:
    """What the viewport shows can be typed back in and gives the same value (17 digits).
    Values below 1e-20 display units are shown as 0 on purpose (round-off), hence abs_tol,
    which scales with the size of one display unit (1 GPa is 1e9 Pa)."""
    shown = format_value(v, kind, units, digits=17)
    back = parse(shown, kind, units)
    one_unit = abs(parse("1", kind, units))
    assert math.isclose(back, v, rel_tol=1e-12, abs_tol=1e-13 * max(1.0, one_unit))


@given(si_values, st.sampled_from(list(Kind)), display_units)
def test_bare_number_uses_the_display_unit(v: float, kind: Kind, units: DisplayUnits) -> None:
    shown = format_value(v, kind, units, digits=17)
    bare = shown.split(" ")[0]
    assert math.isclose(parse(bare, kind, units), parse(shown, kind, units), rel_tol=1e-12)


@pytest.mark.parametrize(
    ("text", "kind", "expected"),
    [
        ("20", Kind.LENGTH, 20 * mm),
        ("1 in", Kind.LENGTH, 0.0254),
        ("2 cm + 3 mm", Kind.LENGTH, 0.023),
        ("7 µm", Kind.LENGTH, 7e-6),
        ("15", Kind.ANGLE, 15 * deg),
        ("0.3 rad", Kind.ANGLE, 0.3),
        ("3", Kind.STIFFNESS, 3000.0),  # N/mm
        ("500", Kind.ROT_STIFFNESS, 0.5),  # N·mm/rad
        ("200", Kind.STRESS, 200e6),  # MPa
        ("70", Kind.MODULUS, 70e9),  # GPa
        ("200000 MPa", Kind.MODULUS, 200e9),
        ("5", Kind.PERCENT, 0.05),
        ("5 %", Kind.PERCENT, 0.05),
        ("50", Kind.FREQUENCY, 50.0),
    ],
)
def test_examples(text: str, kind: Kind, expected: float) -> None:
    assert math.isclose(parse(text, kind), expected, rel_tol=1e-12)


def test_display_unit_changes_bare_numbers() -> None:
    assert math.isclose(parse("1", Kind.LENGTH, DisplayUnits("in", "deg")), 0.0254)
    assert math.isclose(parse("1", Kind.ANGLE, DisplayUnits("mm", "rad")), 1.0)
    assert format_value(0.0254, Kind.LENGTH, DisplayUnits("in", "deg")) == "1 in"


@pytest.mark.parametrize(
    ("text", "kind", "message"),
    [
        ("3 N", Kind.LENGTH, "is not a length"),
        ("5 mm", Kind.ANGLE, "is not an angle"),
        ("abc", Kind.LENGTH, "not a value"),
        ("", Kind.LENGTH, "please type a value"),
        ("__import__('os')", Kind.LENGTH, "not a value"),
        ("1" * 200, Kind.LENGTH, "too long"),
    ],
)
def test_bad_input_gives_a_clear_message(text: str, kind: Kind, message: str) -> None:
    with pytest.raises(UnitError, match=message):
        parse(text, kind)


def test_tiny_round_off_shows_as_zero() -> None:
    assert format_value(1e-19, Kind.LENGTH) == "0 mm"
