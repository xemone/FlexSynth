"""Twists, wrenches and screws: the algebra behind FACT.

Conventions (CLAUDE.md)
-----------------------
* A **twist** is ``t = [ω; v]``: angular velocity ω (rad/s, or rad for a small motion) and the
  velocity v of the point that sits at the frame origin (m/s, or m).
* A **wrench** is ``w = [f; τ]``: force f (N) and the moment τ about the frame origin (N·m).
* **Reciprocal product** ``t ∘ w = ω·τ + v·f``: the power the wrench does on the twist. A
  constraint wrench permits a twist exactly when this is zero.

All results below are derived here from rigid-body kinematics, so each comes with its
derivation instead of a literature constant. The terms (twist, wrench, screw, pitch,
reciprocity) are R. S. Ball's (*A Treatise on the Theory of Screws*, 1900).

Lines and screws
----------------
A rotation with unit rate about an axis with direction d (unit) through point p moves the
origin at ``v = ω × (0 − p) = p × d``. Adding a translation h·d along the axis gives a screw
of pitch h:

    t = [d; p × d + h d]

A unit force along a line through p in direction d has moment ``τ = p × f = p × d`` about the
origin; adding a couple h·d along the line gives the same form, so twists and wrenches share
one 6-vector form and the same helpers. Pure translations and pure couples are ``[0; d]``
(pitch "infinite").

Changing frames
---------------
If frame B has pose (R, p) in frame A, a twist known in B is, in A,
``ω_A = R ω_B`` and ``v_A = R v_B + p × (R ω_B)``; a wrench is ``f_A = R f_B`` and
``τ_A = R τ_B + p × (R f_B)``. Because twist and wrench both put the "direction" part first,
both use the same 6×6 **adjoint** ``Ad = [[R, 0], [p̂ R, R]]`` (p̂ = the cross-product matrix).
The reciprocal product does not depend on the frame: with ``Δ = [[0, I], [I, 0]]``,
``Adᵀ Δ Ad = Δ`` (the two cross terms ``Rω·(p × Rf) + (p × Rω)·Rf`` cancel).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from flexsynth.model.frames import Pose

Vector6 = NDArray[np.float64]
Matrix = NDArray[np.float64]
#: Anything numpy can read as a vector: a tuple, a list or an array.
VecLike = Sequence[float] | NDArray[np.float64]

#: The reciprocal-product matrix: t ∘ w = tᵀ Δ w.
DELTA: Matrix = np.block([[np.zeros((3, 3)), np.eye(3)], [np.eye(3), np.zeros((3, 3))]])

#: Below this |ω| (relative to |v| over the characteristic length) a twist counts as a pure
#: translation. Numerical tolerance, not a physical constant.
_ZERO = 1e-12


def _unit(d: VecLike) -> NDArray[np.float64]:
    a = np.asarray(d, dtype=float)
    n = float(np.linalg.norm(a))
    if a.shape != (3,) or not np.isfinite(n) or n == 0.0:
        raise ValueError(f"a direction must be a non-zero 3-vector, got {list(d)}")
    return a / n


def hat(p: VecLike) -> Matrix:
    """Cross-product matrix: ``hat(p) @ x == np.cross(p, x)``."""
    x, y, z = (float(c) for c in p)
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])


def line(point: VecLike, direction: VecLike, pitch: float = 0.0) -> Vector6:
    """Unit screw on the line through ``point`` along ``direction``: ``[d; p × d + h d]``.

    As a twist: a rotation about the line (plus h per radian along it). As a wrench: a force
    along the line (plus a couple h·f). See the module docstring for the derivation.
    """
    d = _unit(direction)
    p = np.asarray(point, dtype=float)
    return np.concatenate([d, np.cross(p, d) + pitch * d])


def free_vector(direction: VecLike) -> Vector6:
    """Pure translation (as a twist) or pure couple (as a wrench): ``[0; d]``."""
    return np.concatenate([np.zeros(3), _unit(direction)])


def reciprocal(t: VecLike, w: VecLike) -> float:
    """Reciprocal product ``ω·τ + v·f`` (the power the wrench does on the twist)."""
    a = np.asarray(t, dtype=float)
    b = np.asarray(w, dtype=float)
    return float(a[:3] @ b[3:] + a[3:] @ b[:3])


def rotation_matrix(q: Sequence[float]) -> Matrix:
    """Rotation matrix of a unit quaternion stored (w, x, y, z)."""
    w, x, y, z = (float(c) for c in q)
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
        ]
    )


def adjoint(pose: Pose) -> Matrix:
    """6×6 matrix taking twists *and* wrenches from a frame into its parent.

    ``pose`` is the frame's pose in the parent (as stored on a Frame, or from
    ``Project.relative_pose``). ``Ad = [[R, 0], [p̂R, R]]``; derivation in the module docstring.
    """
    r = rotation_matrix(pose.rotation)
    out = np.zeros((6, 6))
    out[:3, :3] = r
    out[3:, 3:] = r
    out[3:, :3] = hat(pose.translation) @ r
    return out


def adjoint_inverse(pose: Pose) -> Matrix:
    """Inverse of :func:`adjoint`, ``[[Rᵀ, 0], [-Rᵀp̂, Rᵀ]]``, computed without a matrix solve."""
    r = rotation_matrix(pose.rotation)
    out = np.zeros((6, 6))
    out[:3, :3] = r.T
    out[3:, 3:] = r.T
    out[3:, :3] = -r.T @ hat(pose.translation)
    return out


@dataclass(frozen=True)
class ScrewAxis:
    """A twist or wrench read as a screw: what it means in words and in the 3D view.

    * ``kind`` is ``"rotation"`` (pitch 0), ``"screw"`` (finite non-zero pitch) or
      ``"translation"`` (ω = 0; for a wrench this reads as a pure couple).
    * ``direction`` is the unit axis; ``point`` the point on the axis nearest the origin
      (the origin itself for a translation); ``pitch`` in m/rad (0 for a translation, where
      it is really infinite); ``magnitude`` is |ω|, or |v| for a translation.
    """

    kind: str
    direction: tuple[float, float, float]
    point: tuple[float, float, float]
    pitch: float
    magnitude: float


def axis_of(s: VecLike, length_scale: float = 1.0) -> ScrewAxis:
    """Axis, pitch and size of a twist (or wrench).

    For ω ≠ 0: write ``v = p × ω + h ω`` (module docstring). Then ``h = ω·v / |ω|²`` and the
    point nearest the origin is ``q = ω × v / |ω|²``, because
    ``ω × (p × ω) = p|ω|² − ω(ω·p)`` removes the part of p along the axis.
    ``length_scale`` (m) decides when ω is small enough to call the motion a translation.
    """
    a = np.asarray(s, dtype=float)
    om, v = a[:3], a[3:]
    n_om = float(np.linalg.norm(om))
    n_v = float(np.linalg.norm(v))
    if n_om * max(length_scale, 1e-300) <= _ZERO * max(n_v, 1e-300) or n_om == 0.0:
        if n_v == 0.0:
            raise ValueError("the zero twist has no axis")
        d = v / n_v
        return ScrewAxis("translation", _t3(d), (0.0, 0.0, 0.0), 0.0, n_v)
    d = om / n_om
    h = float(om @ v) / n_om**2
    q = np.cross(om, v) / n_om**2
    pitch_is_zero = abs(h) <= 1e-9 * max(length_scale, 1e-12)
    kind = "rotation" if pitch_is_zero else "screw"
    return ScrewAxis(kind, _t3(d), _t3(q), 0.0 if pitch_is_zero else h, n_om)


def _t3(a: NDArray[np.float64]) -> tuple[float, float, float]:
    return (float(a[0]), float(a[1]), float(a[2]))
