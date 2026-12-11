"""Units at the boundary between people and the engine.

Inside FlexSynth every number is SI: metres, radians, newtons, pascals, seconds. People type
and read other units (millimetres, degrees, N/mm, ...). This module converts at that boundary
and nowhere else.

In Python scripts, multiply by a unit constant to get SI::

    from flexsynth.units import mm, deg
    offset = 20 * mm          # 0.02 (metres)
    angle = 15 * deg          # 0.2618 (radians)

In the viewport, any typed value goes through :func:`parse`: ``"20"`` means 20 of the
current display unit (mm by default), and ``"1 in"``, ``"2 cm + 3 mm"`` or ``"0.3 rad"`` work
too. Expressions are read by pint's own parser, never by Python's ``eval``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from typing import Literal

import pint

# --------------------------------------------------------------------- unit constants (SI)
m = 1.0
cm = 1e-2
mm = 1e-3
um = 1e-6
inch = 0.0254
rad = 1.0
deg = math.pi / 180.0
N = 1.0
kN = 1e3
Pa = 1.0
MPa = 1e6
GPa = 1e9
Hz = 1.0
kHz = 1e3

LengthUnit = Literal["mm", "m", "um", "in"]
AngleUnit = Literal["deg", "rad"]


class Kind(StrEnum):
    """The physical kind of a value, which decides its SI unit and its display unit."""

    LENGTH = "length"
    ANGLE = "angle"
    FORCE = "force"
    MOMENT = "moment"
    STIFFNESS = "stiffness"  # translational, N/m
    ROT_STIFFNESS = "rot_stiffness"  # rotational, N·m/rad
    FREQUENCY = "frequency"
    STRESS = "stress"
    MODULUS = "modulus"  # an elastic modulus, Pa, shown in GPa
    RATIO = "ratio"  # a plain number
    PERCENT = "percent"  # stored as a fraction (0.05), shown as 5 %


@dataclass(frozen=True)
class DisplayUnits:
    """How values are shown and how bare typed numbers are read."""

    length: LengthUnit = "mm"
    angle: AngleUnit = "deg"

    def unit_for(self, kind: Kind) -> str:
        """The pint unit string used for display of ``kind``."""
        length = {"mm": "mm", "m": "m", "um": "µm", "in": "in"}[self.length]
        angle = "deg" if self.angle == "deg" else "rad"
        return {
            Kind.LENGTH: length,
            Kind.ANGLE: angle,
            Kind.FORCE: "N",
            Kind.MOMENT: f"N·{length}",
            Kind.STIFFNESS: f"N/{length}",
            Kind.ROT_STIFFNESS: f"N·{length}/rad",
            Kind.FREQUENCY: "Hz",
            Kind.STRESS: "MPa",
            Kind.MODULUS: "GPa",
            Kind.RATIO: "",
            Kind.PERCENT: "%",
        }[kind]


_SI_UNIT = {
    Kind.LENGTH: "m",
    Kind.ANGLE: "rad",
    Kind.FORCE: "N",
    Kind.MOMENT: "N*m",
    Kind.STIFFNESS: "N/m",
    Kind.ROT_STIFFNESS: "N*m/rad",
    Kind.FREQUENCY: "Hz",
    Kind.STRESS: "Pa",
    Kind.MODULUS: "Pa",
    Kind.RATIO: "",
    Kind.PERCENT: "",
}

_EXAMPLE = {
    Kind.LENGTH: "12.5 or 12.5 mm or 0.5 in",
    Kind.ANGLE: "15 or 15 deg or 0.26 rad",
    Kind.FORCE: "2 or 2 N",
    Kind.MOMENT: "40 or 40 N*mm",
    Kind.STIFFNESS: "3 or 3 N/mm",
    Kind.ROT_STIFFNESS: "500 or 500 N*mm/rad",
    Kind.FREQUENCY: "50 or 50 Hz",
    Kind.STRESS: "200 or 200 MPa",
    Kind.MODULUS: "70 or 70 GPa",
    Kind.RATIO: "100",
    Kind.PERCENT: "5 or 5 %",
}

MAX_TEXT = 120


class UnitError(ValueError):
    """A typed value could not be read. The message says why and gives an example."""


@cache
def registry() -> pint.UnitRegistry:
    ureg = pint.UnitRegistry()
    ureg.formatter.default_format = "~"
    return ureg


def _pint_unit(display: str) -> str:
    return display.replace("·", "*").replace("µ", "u").replace("%", "percent")


def parse(text: str, kind: Kind, units: DisplayUnits | None = None) -> float:
    """Read a typed value and return it in SI.

    A bare number is in the display unit for ``kind``; otherwise the typed unit must match
    the kind (a length can't be typed as ``"3 N"``).
    """
    units = units or DisplayUnits()
    t = text.strip().replace("·", "*").replace("µ", "u").replace("%", " percent")
    if not t:
        raise UnitError(f"please type a value, e.g. {_EXAMPLE[kind]}")
    if len(t) > MAX_TEXT:
        raise UnitError("that value is too long")
    ureg = registry()
    try:
        q = ureg.Quantity(t)
    except Exception as e:  # pint raises several error types for bad text
        raise UnitError(f"{text!r} is not a value FlexSynth can read; try {_EXAMPLE[kind]}") from e
    if not isinstance(q, ureg.Quantity):  # pragma: no cover - pint always returns a Quantity
        raise UnitError(f"{text!r} is not a value")
    if q.units == ureg.dimensionless:  # nothing typed after the number
        display = units.unit_for(kind)
        q = q * ureg(_pint_unit(display)) if display else q
    si = _SI_UNIT[kind]
    try:
        value = float(q.to(si).magnitude) if si else float(q.to("dimensionless").magnitude)
    except pint.DimensionalityError as e:
        what = kind.value.replace("_", " ")
        article = "an" if what[0] in "aeiou" else "a"
        raise UnitError(f"{text!r} is not {article} {what}; try {_EXAMPLE[kind]}") from e
    if not math.isfinite(value):
        raise UnitError(f"{text!r} is not a finite number")
    return value


def to_display(value_si: float, kind: Kind, units: DisplayUnits | None = None) -> float:
    """Convert an SI value to the number shown in the display unit."""
    units = units or DisplayUnits()
    display = units.unit_for(kind)
    if not display:
        return value_si
    ureg = registry()
    si = _SI_UNIT[kind] or "dimensionless"
    return float(ureg.Quantity(value_si, si).to(_pint_unit(display)).magnitude)


def format_value(
    value_si: float, kind: Kind, units: DisplayUnits | None = None, digits: int = 6
) -> str:
    """Show an SI value in display units, e.g. ``0.0125`` → ``"12.5 mm"``.

    ``digits`` is the number of significant digits; tiny round-off (``1e-15 mm``) shows as 0.
    """
    units = units or DisplayUnits()
    v = to_display(value_si, kind, units)
    if abs(v) < 10.0 ** (-digits - 3):
        v = 0.0
    number = f"{v:.{digits}g}"
    unit = units.unit_for(kind)
    if not unit:
        return number
    return f"{number} {unit}" if unit != "%" else f"{number} %"
