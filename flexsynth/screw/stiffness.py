"""6×6 stiffness and compliance in twist coordinates.

Convention (CLAUDE.md, made precise here)
-----------------------------------------
Rows and columns are ordered like a twist, ``[ω; v]``. The stiffness ``K`` gives the wrench
reordered to ``[τ; f]`` (moment first), which is the force that does work on each twist
component:

    Δ w = K t,   i.e.   w = [f; τ] = Δ K t,   and the stored energy is ½ tᵀ K t.

With this ordering K is **symmetric** (it is the Hessian of the energy). The compliance is
``C = K⁻¹``: ``t = C Δ w``.

Changing frames: twists move with the adjoint, ``t_A = Ad t_B`` (:func:`algebra.adjoint`).
The energy must not change, so ``K_A = Ad⁻ᵀ K_B Ad⁻¹`` and ``C_A = Ad C_B Adᵀ``.
Springs acting in parallel on one body add their stiffness; springs in series add their
compliance (both in a common frame).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

from flexsynth.model.frames import Pose
from flexsynth.screw.algebra import DELTA, Matrix, ScrewAxis, adjoint, adjoint_inverse, axis_of


def _check(k: Matrix) -> Matrix:
    a = np.asarray(k, float)
    if a.shape != (6, 6) or not np.all(np.isfinite(a)):
        raise ValueError("a stiffness or compliance matrix must be a finite 6×6 matrix")
    return a


def stiffness_to_parent(k: Matrix, pose: Pose) -> Matrix:
    """Stiffness known in a frame → the same stiffness in the frame's parent (``Ad⁻ᵀ K Ad⁻¹``)."""
    ai = adjoint_inverse(pose)
    return ai.T @ _check(k) @ ai


def compliance_to_parent(c: Matrix, pose: Pose) -> Matrix:
    """Compliance known in a frame → the parent frame (``Ad C Adᵀ``)."""
    a = adjoint(pose)
    return a @ _check(c) @ a.T


def parallel(stiffnesses: Iterable[Matrix]) -> Matrix:
    """Springs on one body, all expressed in the same frame: stiffnesses add."""
    total = np.zeros((6, 6))
    for k in stiffnesses:
        total += _check(k)
    return total


def series(compliances: Iterable[Matrix]) -> Matrix:
    """Springs one after another, all in the same frame: compliances add."""
    total = np.zeros((6, 6))
    for c in compliances:
        total += _check(c)
    return total


@dataclass(frozen=True)
class EigenScrew:
    """A screw on which a twist and the wrench it needs share the same axis.

    ``stiffness`` is |μ| in ``w = μ t`` (N/rad): turning by θ about the axis, with the screw's
    pitch h (m/rad) of travel along it, needs a force μθ along the same axis plus a couple μhθ
    about it. Example (derived in the tests): a body held by a torsion spring k_r (N·m/rad)
    and a translation spring k_t (N/m), both isotropic at the origin, has eigen-screws along
    every axis through the origin with pitch ±√(k_r/k_t) and |μ| = √(k_r k_t).
    """

    axis: ScrewAxis
    stiffness: float


def eigen_screws(k: Matrix, length_scale: float = 1.0) -> list[EigenScrew]:
    """Screws on which the wrench ``Δ K t`` is a multiple of the twist t itself.

    Derivation: we want ``Δ K t = μ t``, an eigenproblem of ΔK. With K symmetric positive
    definite, ``K^½ Δ K^½`` is symmetric and similar to ``ΔK`` (``K^½ (ΔK) K^-½``), so the six
    eigenvalues are real; because Δ has three +1 and three −1 eigenvalues (Sylvester's law of
    inertia) three μ are positive and three negative. The returned stiffness is |μ| scaled to a
    unit twist; the sign only says whether force and motion point the same way along the axis.

    The rigid direction(s) of a singular K are skipped (they have no finite eigen-screw).
    """
    a = _check(k)
    vals, vecs = np.linalg.eig(DELTA @ a)
    out: list[EigenScrew] = []
    for mu, t in zip(vals, vecs.T, strict=True):
        if abs(mu.imag) > 1e-9 * max(1.0, abs(mu.real)):
            continue
        vec = np.real(t)
        if not np.any(vec) or abs(mu.real) == 0.0:
            continue
        out.append(EigenScrew(axis_of(vec, length_scale), float(abs(mu.real))))
    out.sort(key=lambda e: e.stiffness)
    return out
