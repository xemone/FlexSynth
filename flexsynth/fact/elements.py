"""Ideal and beam models of the two basic flexures: the wire and the blade.

Both connect a fixed end ``a`` (on ground) to a moving end ``b`` (on the stage). Points are
in one common frame (normally the world), in metres.

Ideal constraints (first principles, no literature constants)
--------------------------------------------------------------
* A **wire** (slender rod) is stiff only along its own axis: pulling or pushing along the
  line a→b. It is one constraint line, so it removes **one** freedom and leaves **five**.
* A **blade** (thin sheet) is stiff for every load in its own plane: forces along its length
  and its width, and a moment about its normal. Those are all the lines that lie in the
  plane, and the lines in a plane span a 3-dimensional wrench space (two force directions
  in the plane plus the couple about the normal). It removes **three** freedoms and leaves
  **three**: translation along the normal and rotations about the two in-plane directions.

Beam stiffness (Euler–Bernoulli bending, Saint-Venant torsion)
--------------------------------------------------------------
For a straight prismatic cantilever of length L clamped at ``a``, in a frame at the tip with
x along the beam, the classical small-deflection results (double integration of
``EI w'' = M(x)``; torsion ``θ = T L/(GJ)``; axial ``δ = F L/(EA)``) are, with Iz for bending
in the x-y plane and Iy for bending in the x-z plane:

    δx = Fx L/(EA)                          θx = Mx L/(GJ)
    δy = Fy L³/(3EIz) + Mz L²/(2EIz)        θz = Fy L²/(2EIz) + Mz L/(EIz)
    δz = Fz L³/(3EIy) − My L²/(2EIy)        θy = −Fz L²/(2EIy) + My L/(EIy)

(the minus signs: a tip force along +z tilts the tip about −y). Shear deformation is
neglected, so the model needs a slender beam; :func:`beam_warnings` flags L/(section size)
below 10, a threshold that is **engineering judgement, not a published limit**.

Section properties: solid circle of diameter d: A = πd²/4, I = πd⁴/64, J = πd⁴/32 (polar
moment, exact for a circle). Rectangle w × t (t the thin side, along the blade normal):
A = wt, I about the width axis = wt³/12, I about the normal = tw³/12, and J = wt³/3, the
thin-strip limit of Saint-Venant torsion, exact only as t/w → 0 and too high otherwise
(docs/UNVERIFIED.md U17). Isotropic material: G = E / (2(1 + ν)).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from flexsynth.screw.algebra import Matrix, free_vector, line

Point = Sequence[float]

#: Slenderness below which beam theory is flagged (engineering judgement, not published).
MIN_SLENDERNESS = 10.0


def _vec(p: Point, what: str) -> NDArray[np.float64]:
    a = np.asarray(p, dtype=float)
    if a.shape != (3,) or not np.all(np.isfinite(a)):
        raise ValueError(f"{what} must be a point (x, y, z) in metres")
    return a


def _axis(a: Point, b: Point) -> tuple[NDArray[np.float64], float]:
    pa, pb = _vec(a, "end a"), _vec(b, "end b")
    d = pb - pa
    length = float(np.linalg.norm(d))
    if length <= 1e-12:
        raise ValueError("the two ends of a flexure must be at different places")
    return d / length, length


def blade_axes(
    a: Point, b: Point, width_hint: Point
) -> tuple[NDArray[np.float64], NDArray[np.float64], NDArray[np.float64]]:
    """Length, width and normal unit vectors of a blade from a→b.

    ``width_hint`` is any direction in the blade's plane that is not along a→b; only its part
    perpendicular to the length is used.
    """
    x, _ = _axis(a, b)
    w = _vec(width_hint, "the width direction")
    w = w - (w @ x) * x
    n = float(np.linalg.norm(w))
    if n <= 1e-9 * max(1.0, float(np.linalg.norm(_vec(width_hint, "width")))):
        raise ValueError("the blade's width direction must not be along its length")
    y = w / n
    return x, y, np.cross(x, y)


def wire_constraints(a: Point, b: Point) -> Matrix:
    """The one constraint wrench of an ideal wire: a force along the line a→b."""
    x, _ = _axis(a, b)
    return line(_vec(a, "end a"), x)[None, :]


def blade_constraints(a: Point, b: Point, width_hint: Point) -> Matrix:
    """The three constraint wrenches of an ideal blade (all loads in its plane).

    Basis: a force along the length and a force along the width, both through the blade's
    centre, and a couple about the normal.
    """
    x, y, z = blade_axes(a, b, width_hint)
    centre = (_vec(a, "end a") + _vec(b, "end b")) / 2
    return np.stack([line(centre, x), line(centre, y), free_vector(z)])


@dataclass(frozen=True)
class Section:
    """Cross-section properties (SI): area, the two bending inertias, torsion constant."""

    area: float
    i_width: float  # about the local y (width) axis: bending in the x-z plane
    i_normal: float  # about the local z (normal) axis: bending in the x-y plane
    torsion: float
    size: float  # the largest section dimension, for the slenderness check

    @classmethod
    def circle(cls, diameter: float) -> Section:
        d = _positive(diameter, "the diameter")
        i = np.pi * d**4 / 64
        return cls(np.pi * d**2 / 4, i, i, 2 * i, d)

    @classmethod
    def strip(cls, width: float, thickness: float) -> Section:
        w = _positive(width, "the width")
        t = _positive(thickness, "the thickness")
        if t > w:
            raise ValueError("a blade's thickness must not exceed its width")
        return cls(w * t, w * t**3 / 12, t * w**3 / 12, w * t**3 / 3, w)


def _positive(value: float, what: str) -> float:
    v = float(value)
    if not np.isfinite(v) or v <= 0:
        raise ValueError(f"{what} must be a positive number")
    return v


def shear_modulus(youngs: float, poisson: float) -> float:
    """G = E / (2(1 + ν)) for an isotropic material."""
    e = _positive(youngs, "Young's modulus")
    nu = float(poisson)
    if not -1.0 < nu < 0.5:
        raise ValueError("Poisson's ratio must be between -1 and 0.5")
    return e / (2 * (1 + nu))


def cantilever_compliance(length: float, sec: Section, youngs: float, poisson: float) -> Matrix:
    """Tip compliance C (t = C Δ w) of a clamped beam, in a tip frame with x along the beam.

    Twist order [θx, θy, θz, δx, δy, δz]; the columns take [Mx, My, Mz, Fx, Fy, Fz]. Entries
    from the formulas in the module docstring.
    """
    ln = _positive(length, "the length")
    e = _positive(youngs, "Young's modulus")
    g = shear_modulus(e, poisson)
    c = np.zeros((6, 6))
    c[0, 0] = ln / (g * sec.torsion)
    c[3, 3] = ln / (e * sec.area)
    # bending in x-y (deflection δy, rotation θz), inertia about the normal (local z)
    c[2, 2] = ln / (e * sec.i_normal)
    c[4, 4] = ln**3 / (3 * e * sec.i_normal)
    c[2, 4] = c[4, 2] = ln**2 / (2 * e * sec.i_normal)
    # bending in x-z (deflection δz, rotation θy), inertia about the width (local y)
    c[1, 1] = ln / (e * sec.i_width)
    c[5, 5] = ln**3 / (3 * e * sec.i_width)
    c[1, 5] = c[5, 1] = -(ln**2) / (2 * e * sec.i_width)
    return c


def beam_warnings(length: float, sec: Section) -> list[str]:
    slender = length / sec.size
    if slender < MIN_SLENDERNESS:
        return [
            f"Short and thick (length/size = {slender:.1f} < {MIN_SLENDERNESS:g}): beam theory "
            "ignores shear, so the stiffness shown is too high. (The limit 10 is engineering "
            "judgement, not a published value.)"
        ]
    return []
