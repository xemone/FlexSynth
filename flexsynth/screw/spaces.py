"""Screw systems: freedom spaces (twists) and constraint spaces (wrenches).

A set of ideal constraints, each a wrench the constraint can carry, leaves the body free to
move with exactly the twists that do no work against any of them (reciprocal product zero,
:mod:`flexsynth.screw.algebra`). If the constraint wrenches span a space of dimension r, the
twists reciprocal to all of them form a space of dimension 6 − r: the reciprocal product is a
non-degenerate bilinear form on 6-vectors (its matrix Δ is invertible), so the condition
``W Δ t = 0`` is r independent linear equations on t. **Freedom + constraint = 6**: that
identity is what Hopkins' FACT builds on (Hopkins 2007, MIT S.M. thesis; the pairs catalogue
itself is not used here, see docs/UNVERIFIED.md U5).

Mixed units
-----------
Twist and wrench components mix radians with metres. Ranks and projections are therefore
computed after dividing the metre parts (v and τ) by a **length scale** L, the size of the
mechanism. This changes no answer about which twists are permitted (the reciprocal product
only gains the factor L) but keeps the numerical tolerance meaningful for a 1 mm flexure and
a 1 m frame alike.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

import numpy as np

from flexsynth.screw.algebra import DELTA, Matrix, ScrewAxis, axis_of

#: Singular values below this fraction of the largest count as zero (numerical tolerance).
RANK_TOLERANCE = 1e-9

#: Smallest length scale taken from geometry (m); smaller values are rounding noise.
_MIN_SCALE = 1e-9


def _scaling(length_scale: float) -> Matrix:
    if not np.isfinite(length_scale) or length_scale <= 0:
        raise ValueError("the length scale must be a positive number of metres")
    return np.diag([1.0, 1.0, 1.0, 1.0 / length_scale, 1.0 / length_scale, 1.0 / length_scale])


def _as_rows(vectors: Iterable[Sequence[float]] | Matrix) -> Matrix:
    a = np.asarray(list(vectors) if not isinstance(vectors, np.ndarray) else vectors, float)
    if a.size == 0:
        return np.zeros((0, 6))
    a = np.atleast_2d(a)
    if a.shape[1] != 6 or not np.all(np.isfinite(a)):
        raise ValueError("screws must be finite 6-vectors")
    return a


def _orthonormal_rows(a_scaled: Matrix) -> tuple[Matrix, np.ndarray]:
    """Orthonormal basis (rows) of the row space, and all singular values."""
    if a_scaled.shape[0] == 0:
        return np.zeros((0, 6)), np.zeros(0)
    _, s, vt = np.linalg.svd(a_scaled)
    cut = RANK_TOLERANCE * (s[0] if s.size and s[0] > 0 else 1.0)
    r = int(np.sum(s > cut))
    return vt[:r], s


def length_scale_of(screws: Iterable[Sequence[float]] | Matrix) -> float:
    """A sensible length scale for a set of lines: their largest distance from the origin.

    For a line ``[d; p × d]`` with |d| = 1 that distance is |p × d|. Falls back to 1 m when all
    lines pass through the origin (any positive value then gives the same answer). Distances
    under 1 nm count as zero: they are rounding noise from points on a line through the origin,
    and dividing by them would make the scaled problem ill-conditioned.
    """
    a = _as_rows(screws)
    if a.shape[0] == 0:
        return 1.0
    top = np.linalg.norm(a[:, :3], axis=1)
    moment = np.linalg.norm(a[:, 3:], axis=1)
    ratios = moment[top > 0] / top[top > 0]
    big = float(ratios.max()) if ratios.size else 0.0
    return big if big > _MIN_SCALE else 1.0


@dataclass(frozen=True)
class ScrewSystem:
    """A linear space of twists or of wrenches, kept as an orthonormal (scaled) basis.

    ``basis`` rows are in physical units (v and τ in metres); ``length_scale`` is the L used
    for ranks and comparisons. Build one with :meth:`span`.
    """

    basis: Matrix
    length_scale: float = 1.0
    singular_values: np.ndarray = field(default_factory=lambda: np.zeros(0), compare=False)

    @classmethod
    def span(
        cls, screws: Iterable[Sequence[float]] | Matrix, length_scale: float | None = None
    ) -> ScrewSystem:
        a = _as_rows(screws)
        scale = length_scale if length_scale is not None else length_scale_of(a)
        s = _scaling(scale)
        rows, sv = _orthonormal_rows(a @ s)
        return cls(rows @ np.linalg.inv(s), scale, sv)

    @classmethod
    def everything(cls, length_scale: float = 1.0) -> ScrewSystem:
        return cls.span(np.eye(6), length_scale)

    @property
    def dim(self) -> int:
        return int(self.basis.shape[0])

    def _scaled(self) -> Matrix:
        return self.basis @ _scaling(self.length_scale)

    def rescaled(self, length_scale: float) -> ScrewSystem:
        return ScrewSystem.span(self.basis, length_scale)

    def reciprocal(self) -> ScrewSystem:
        """Every screw reciprocal to all of this space (dimension 6 − dim)."""
        s = _scaling(self.length_scale)
        if self.dim == 0:
            return ScrewSystem.everything(self.length_scale)
        a = self._scaled() @ DELTA  # ← reciprocal product in scaled units, up to the factor L
        _, sv, vt = np.linalg.svd(a)
        r = int(np.sum(sv > RANK_TOLERANCE * sv[0]))
        null = vt[r:]
        return ScrewSystem(null @ np.linalg.inv(s), self.length_scale, sv)

    def contains(self, screw: Sequence[float]) -> bool:
        """Whether the screw lies in this space (to the rank tolerance)."""
        x = np.asarray(screw, float) @ _scaling(self.length_scale)
        n = float(np.linalg.norm(x))
        if n == 0.0:
            return True
        q = self._scaled()
        resid = x - (x @ q.T) @ q if self.dim else x
        return float(np.linalg.norm(resid)) <= 1e-7 * n

    def outside(self, other: ScrewSystem) -> ScrewSystem:
        """The part of this space that ``other`` lacks: what remains after projecting out ``other``.

        Its dimension is ``dim(self) − dim(self ∩ other)``. Used to say which freedoms are extra
        or missing compared with a spec.
        """
        s = _scaling(self.length_scale)
        mine = self._scaled()
        theirs = other.rescaled(self.length_scale)._scaled()
        resid = mine - (mine @ theirs.T) @ theirs if theirs.shape[0] else mine
        rows, sv = _orthonormal_rows(resid)
        # Rows of a residual are tiny when the spaces nearly agree; measure against the unit basis.
        keep = [i for i in range(rows.shape[0]) if sv[i] > 1e-6]
        return ScrewSystem(rows[keep] @ np.linalg.inv(s), self.length_scale, sv)

    def same_as(self, other: ScrewSystem) -> bool:
        return self.dim == other.dim and self.outside(other).dim == 0

    def readable(self) -> list[ScrewAxis]:
        """A basis that reads well: pure translations first, then rotations or screws.

        The translations are the twists in the space with ω = 0. The remaining basis twists get
        orthonormal ω parts, and any part of their v that a translation in the space could
        supply is removed, which puts each axis where it is easiest to read. Directions are
        the coordinate axes x, y, z wherever the space contains them (any basis describes the
        same space; this one is the easiest to read).
        """
        if self.dim == 0:
            return []
        q = self._scaled()
        om = q[:, :3]
        # Coefficient combinations whose ω part vanishes give the translations.
        _, s, vt = np.linalg.svd(om.T)
        r = int(np.sum(s > RANK_TOLERANCE * (s[0] if s.size and s[0] > 0 else 1.0)))
        trans = vt[r:] @ q
        rot = vt[:r] @ q
        if trans.shape[0]:
            v = _axis_aligned(trans[:, 3:])
            trans = np.hstack([np.zeros_like(v), v])
        if r:
            u, sw, _ = np.linalg.svd(rot[:, :3], full_matrices=False)
            rot = (u / sw).T @ rot  # the ω parts become orthonormal rows
            w = rot[:, :3]
            rot = (_axis_aligned(w) @ w.T) @ rot  # same space, ω along x, y, z where possible
        # Remove from each rotation's v whatever the translations can supply.
        if trans.shape[0] and r:
            tv, _ = _orthonormal_rows(trans[:, 3:])
            rot[:, 3:] -= (rot[:, 3:] @ tv.T) @ tv
        s_inv = np.linalg.inv(_scaling(self.length_scale))
        rows = [_clean(row @ s_inv) for row in (*trans, *rot)]
        return [axis_of(row, self.length_scale) for row in rows]


def _clean(row: np.ndarray) -> np.ndarray:
    """Zero the round-off (1e-16) left in components that should be exactly 0."""
    out = row.copy()
    for part in (slice(0, 3), slice(3, 6)):
        big = float(np.abs(out[part]).max())
        out[part][np.abs(out[part]) < 1e-12 * big] = 0.0
    return out


def _axis_aligned(w: Matrix) -> Matrix:
    """An orthonormal basis (rows) of the span of the orthonormal rows ``w`` (3-vectors), using
    the coordinate axes x, y, z first wherever the span contains them."""
    proj = w.T @ w
    # An axis counts as "in the span" only if it is within 1e-9 rad of it: the distance of e
    # from the span, |e - P e|, is that angle (measuring |P e| ≈ 1 instead would let axes
    # tens of µrad away through).
    chosen: list[np.ndarray] = [e for e in np.eye(3) if np.linalg.norm(e - proj @ e) < 1e-9]
    for row in w:
        if len(chosen) == w.shape[0]:
            break
        resid = row - sum(((row @ c) * c for c in chosen), np.zeros(3))
        n = float(np.linalg.norm(resid))
        if n > 1e-6:
            v = resid / n
            chosen.append(v if v[np.argmax(np.abs(v))] > 0 else -v)
    return np.array(chosen[: w.shape[0]])


@dataclass(frozen=True)
class ConstraintReport:
    """Rank diagnostics for a set of constraints on one body (plain numbers for the UI)."""

    constraints: int  # how many constraint wrenches were given
    independent: int  # rank of the constraint space
    redundant: int  # constraints - independent (over-constraint)
    freedoms: int  # 6 - independent
    weakest: float  # smallest non-zero singular value / largest: near 0 = nearly redundant


def diagnose(wrenches: Iterable[Sequence[float]] | Matrix, length_scale: float) -> ConstraintReport:
    a = _as_rows(wrenches)
    space = ScrewSystem.span(a, length_scale)
    sv = space.singular_values
    kept = sv[: space.dim]
    weakest = float(kept[-1] / kept[0]) if kept.size else 1.0
    return ConstraintReport(a.shape[0], space.dim, a.shape[0] - space.dim, 6 - space.dim, weakest)
