"""Screw theory and FACT: every reference value is derived in the test from first principles."""

from __future__ import annotations

import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from strategies import poses

from flexsynth.fact.elements import (
    Section,
    blade_constraints,
    cantilever_compliance,
    shear_modulus,
    wire_constraints,
)
from flexsynth.geometry import transforms as tf
from flexsynth.model import Pose
from flexsynth.screw import (
    DELTA,
    ScrewSystem,
    adjoint,
    adjoint_inverse,
    axis_of,
    diagnose,
    eigen_screws,
    free_vector,
    line,
    reciprocal,
    rotation_matrix,
    stiffness_to_parent,
)

coord = st.floats(min_value=-0.2, max_value=0.2, allow_nan=False)
points = st.tuples(coord, coord, coord)
directions = st.tuples(coord, coord, coord).filter(lambda d: math.hypot(*d) > 1e-3)
sixvec = st.lists(st.floats(-5, 5, allow_nan=False), min_size=6, max_size=6).map(np.array)


# ---------------------------------------------------------------- algebra


@given(poses(), sixvec, sixvec)
def test_adjoint_keeps_the_reciprocal_product(p: Pose, t: np.ndarray, w: np.ndarray) -> None:
    a = adjoint(p)
    assert reciprocal(a @ t, a @ w) == pytest.approx(reciprocal(t, w), abs=1e-6)
    assert np.allclose(a.T @ DELTA @ a, DELTA, atol=1e-9)


@given(poses(), poses())
def test_adjoint_inverse_and_composition(p: Pose, q: Pose) -> None:
    assert np.allclose(adjoint_inverse(p) @ adjoint(p), np.eye(6), atol=1e-9)
    assert np.allclose(adjoint(tf.compose(p, q)), adjoint(p) @ adjoint(q), atol=1e-7)


@given(poses(), sixvec, points)
def test_adjoint_matches_point_velocities(p: Pose, t: np.ndarray, point: tuple) -> None:
    """Velocity of a body point computed in frame B, then rotated into A, must agree with the
    velocity computed from the transformed twist in A (v_P = v + ω × P)."""
    r = rotation_matrix(p.rotation)
    pb = np.array(point)
    vel_b = t[3:] + np.cross(t[:3], pb)
    ta = adjoint(p) @ t
    pa = r @ pb + np.array(p.translation)
    vel_a = ta[3:] + np.cross(ta[:3], pa)
    assert np.allclose(vel_a, r @ vel_b, atol=1e-7)


@given(points, directions, points, directions)
def test_reciprocal_product_of_two_lines(p1: tuple, d1: tuple, p2: tuple, d2: tuple) -> None:
    """Mutual moment of two lines: (p1 − p2)·(d1 × d2) for unit directions (derived in the
    docstring of algebra.reciprocal); zero exactly when the lines meet or are parallel."""
    u1 = np.array(d1) / np.linalg.norm(d1)
    u2 = np.array(d2) / np.linalg.norm(d2)
    expected = (np.array(p1) - np.array(p2)) @ np.cross(u1, u2)
    assert reciprocal(line(p1, d1), line(p2, d2)) == pytest.approx(expected, abs=1e-9)


@given(points, directions)
def test_rotation_about_a_line_leaves_its_points_still(p: tuple, d: tuple) -> None:
    t = line(p, d)
    for s in (-1.0, 0.0, 0.7):
        q = np.array(p) + s * np.array(d)
        assert np.allclose(t[3:] + np.cross(t[:3], q), 0.0, atol=1e-9)


# Pitches are 0 or clearly non-zero: right at the 1e-9 cut-off rounding decides the label.
pitches = st.one_of(st.just(0.0), st.floats(1e-6, 0.05), st.floats(-0.05, -1e-6))


@given(points, directions, pitches)
def test_axis_of_recovers_line_and_pitch(p: tuple, d: tuple, h: float) -> None:
    ax = axis_of(line(p, d, pitch=h) * 2.5)
    u = np.array(d) / np.linalg.norm(d)
    foot = np.array(p) - (np.array(p) @ u) * u
    assert np.allclose(ax.direction, u, atol=1e-9)
    assert np.allclose(ax.point, foot, atol=1e-9)
    assert ax.pitch == pytest.approx(h, abs=1e-9)
    assert ax.magnitude == pytest.approx(2.5)
    assert ax.kind == ("rotation" if h == 0 else "screw")


def test_axis_of_a_translation() -> None:
    ax = axis_of(free_vector((0, 3, 4)) * 2)
    assert ax.kind == "translation"
    assert np.allclose(ax.direction, (0, 0.6, 0.8))
    with pytest.raises(ValueError):
        axis_of(np.zeros(6))


# ---------------------------------------------------------------- freedom and constraint


@settings(max_examples=150)
@given(st.lists(st.tuples(points, directions), min_size=0, max_size=8))
def test_freedom_plus_constraint_is_six(lines: list) -> None:
    ws = np.array([line(p, d) for p, d in lines]).reshape(-1, 6)
    cons = ScrewSystem.span(ws)
    free = cons.reciprocal()
    assert cons.dim + free.dim == 6
    for t in free.basis:
        for w in ws:
            assert abs(reciprocal(t, w)) <= 1e-8 * (1 + np.abs(w).max())
    assert free.reciprocal().same_as(cons)


@settings(max_examples=150)
@given(st.lists(st.tuples(points, directions), min_size=0, max_size=7))
def test_readable_basis_describes_the_same_space(lines: list) -> None:
    """Whatever basis readable() picks, it must span exactly the freedom space."""
    from flexsynth.fact.mechanism import unit_twist

    ws = np.array([line(p, d) for p, d in lines]).reshape(-1, 6)
    free = ScrewSystem.span(ws).reciprocal()
    axes = free.readable()
    assert len(axes) == free.dim
    if axes:
        again = ScrewSystem.span([unit_twist(a) for a in axes], free.length_scale)
        assert again.same_as(free)


@given(st.lists(st.tuples(points, directions), min_size=1, max_size=6))
def test_length_scale_does_not_change_the_answer(lines: list) -> None:
    ws = np.array([line(p, d) for p, d in lines])
    a = ScrewSystem.span(ws).reciprocal()
    b = ScrewSystem.span(ws, length_scale=0.001).reciprocal()
    assert a.dim == b.dim and a.rescaled(0.001).same_as(b)


def test_wire_leaves_five_freedoms() -> None:
    free = ScrewSystem.span(wire_constraints((0, 0, 0), (0, 0, 0.03))).reciprocal()
    assert free.dim == 5
    # The only motion it stops is along its own axis.
    assert not free.contains(free_vector((0, 0, 1)))
    assert free.contains(free_vector((1, 0, 0))) and free.contains(line((0, 0, 0.01), (0, 0, 1)))


def test_blade_leaves_three_freedoms() -> None:
    a, b, width = (0, 0, 0), (0, 0, 0.04), (1, 0, 0)  # blade in the x-z plane, normal along y
    free = ScrewSystem.span(blade_constraints(a, b, width)).reciprocal()
    assert free.dim == 3
    centre = (0, 0, 0.02)
    expected = ScrewSystem.span(
        [free_vector((0, 1, 0)), line(centre, (1, 0, 0)), line(centre, (0, 0, 1))]
    )
    assert free.same_as(expected)
    kinds = sorted(ax.kind for ax in free.readable())
    assert kinds == ["rotation", "rotation", "translation"]


def test_three_parallel_wires_give_planar_stage() -> None:
    """Three vertical wires not in one plane: the stage translates in x, y and turns about z."""
    tops = [(0.02, 0, 0.05), (-0.01, 0.017, 0.05), (-0.01, -0.017, 0.05)]
    ws = np.vstack([wire_constraints((x, y, 0), (x, y, z)) for x, y, z in tops])
    free = ScrewSystem.span(ws).reciprocal()
    expected = ScrewSystem.span(
        [free_vector((1, 0, 0)), free_vector((0, 1, 0)), line((0, 0, 0), (0, 0, 1))]
    )
    assert free.same_as(expected)
    trans = [ax for ax in free.readable() if ax.kind == "translation"]
    assert len(trans) == 2


def test_redundant_coplanar_parallel_wires() -> None:
    """Parallel lines in one plane span only two wrenches (one force direction plus the
    moment about the plane normal), so the third wire is redundant."""
    ws = np.vstack([wire_constraints((x, 0, 0), (x, 0, 0.05)) for x in (-0.02, 0.0, 0.02)])
    rep = diagnose(ws, 0.05)
    assert (rep.constraints, rep.independent, rep.redundant, rep.freedoms) == (3, 2, 1, 4)


def test_six_wires_fix_the_stage() -> None:
    """3 wires along z at non-collinear (x_i, y_i), 2 along x at different heights y_j, 1 along y.

    Hand derivation: a z-line through (x, y, 0) gives t ∘ w = ω_x y − ω_y x + v_z, zero at three
    non-collinear points only if ω_x = ω_y = v_z = 0. An x-line through (0, y, 0) has moment
    (0, 0, −y), so t ∘ w = v_x − ω_z y, zero for two values of y only if v_x = ω_z = 0. The
    y-line through the origin then forces v_y = 0: nothing is left free.
    """
    c = 0.02
    ws = [
        line((c, 0, 0), (0, 0, 1)),
        line((-c, c, 0), (0, 0, 1)),
        line((-c, -c, 0), (0, 0, 1)),
        line((0, c, 0), (1, 0, 0)),
        line((0, -c, 0), (1, 0, 0)),
        line((0, 0, 0), (0, 1, 0)),
    ]
    rep = diagnose(ws, c)
    assert (rep.freedoms, rep.redundant) == (0, 0)
    assert ScrewSystem.span(ws).reciprocal().dim == 0
    # Put the third z-wire on the straight line through the other two, (c, 0) and (−c, c),
    # whose midpoint is (0, c/2): the three z-lines then lose one constraint.
    collinear = [*ws[:2], line((0, c / 2, 0), (0, 0, 1)), *ws[3:]]
    assert diagnose(collinear, c).freedoms == 1


def test_two_crossing_wires_leave_four() -> None:
    ws = np.vstack(
        [
            wire_constraints((-0.01, 0, 0), (0, 0, 0.01)),
            wire_constraints((0.01, 0, 0), (0, 0, 0.01)),
        ]
    )
    free = ScrewSystem.span(ws).reciprocal()
    assert free.dim == 4
    # Rotations about any axis through the crossing point are free.
    for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        assert free.contains(line((0, 0, 0.01), d))


def test_spaces_outside() -> None:
    planar = ScrewSystem.span(
        [free_vector((1, 0, 0)), free_vector((0, 1, 0)), line((0, 0, 0), (0, 0, 1))]
    )
    xy = ScrewSystem.span([free_vector((1, 0, 0)), free_vector((0, 1, 0))])
    extra = planar.outside(xy)
    assert extra.dim == 1
    assert extra.contains(line((0, 0, 0), (0, 0, 1))) or extra.readable()[0].kind == "rotation"
    assert xy.outside(planar).dim == 0


# ---------------------------------------------------------------- stiffness


@given(poses(), sixvec)
def test_stiffness_transform_keeps_energy(p: Pose, t: np.ndarray) -> None:
    rng = np.random.default_rng(1)
    m = rng.normal(size=(6, 6))
    k = m @ m.T + np.eye(6)
    k_parent = stiffness_to_parent(k, p)
    t_parent = adjoint(p) @ t
    assert t_parent @ k_parent @ t_parent == pytest.approx(t @ k @ t, rel=1e-6, abs=1e-9)
    assert np.allclose(k_parent, k_parent.T, atol=1e-6 * np.abs(k_parent).max())


def test_eigen_screws_of_two_isotropic_springs() -> None:
    """K = diag(k_r I, k_t I): solving Δ K t = μ t by hand gives k_t v = μ ω and k_r ω = μ v,
    so μ = ±√(k_r k_t) and pitch h = ω·v/|ω|² = μ/k_t = ±√(k_r/k_t), axes through the origin."""
    kr, kt = 2.0, 5.0e4
    k = np.diag([kr, kr, kr, kt, kt, kt])
    es = eigen_screws(k, length_scale=0.01)
    assert len(es) == 6
    for e in es:
        assert e.stiffness == pytest.approx(math.sqrt(kr * kt))
        assert abs(e.axis.pitch) == pytest.approx(math.sqrt(kr / kt))
        assert np.allclose(e.axis.point, 0, atol=1e-12)
    assert sorted(np.sign(e.axis.pitch) for e in es) == [-1, -1, -1, 1, 1, 1]


def _integrate_tip(length: float, ei: float, force: float, moment: float) -> tuple[float, float]:
    """Tip slope and deflection of a cantilever by direct numerical double integration of
    curvature M(x)/EI, with M(x) = force·(L − x) + moment (an independent check)."""
    x = np.linspace(0.0, length, 20001)
    curvature = (force * (length - x) + moment) / ei
    slope = np.concatenate([[0], np.cumsum((curvature[1:] + curvature[:-1]) / 2 * np.diff(x))])
    defl = np.concatenate([[0], np.cumsum((slope[1:] + slope[:-1]) / 2 * np.diff(x))])
    return float(slope[-1]), float(defl[-1])


@pytest.mark.parametrize("force,moment", [(1.0, 0.0), (0.0, 0.02), (0.7, -0.01)])
def test_cantilever_matches_numerical_integration(force: float, moment: float) -> None:
    length, e, nu = 0.04, 70e9, 0.33
    sec = Section.strip(width=0.01, thickness=0.0005)
    c = cantilever_compliance(length, sec, e, nu)
    # In-plane bending (x-y): Fy and Mz.
    slope, defl = _integrate_tip(length, e * sec.i_normal, force, moment)
    t = c @ np.array([0, 0, moment, 0, force, 0])  # columns: [Mx, My, Mz, Fx, Fy, Fz]
    assert t[2] == pytest.approx(slope, rel=1e-6)
    assert t[4] == pytest.approx(defl, rel=1e-6)
    # Out-of-plane bending (x-z): Fz deflects +z and tilts the tip about −y; My tilts about +y
    # and moves the tip to −z.
    slope, defl = _integrate_tip(length, e * sec.i_width, force, -moment)
    t = c @ np.array([0, moment, 0, 0, 0, force])
    assert -t[1] == pytest.approx(slope, rel=1e-6)
    assert t[5] == pytest.approx(defl, rel=1e-6)
    assert np.allclose(c, c.T)


def test_section_and_material_formulas() -> None:
    s = Section.circle(0.002)
    assert s.area == pytest.approx(math.pi * 1e-6)
    assert s.torsion == pytest.approx(2 * s.i_width)
    assert shear_modulus(200e9, 0.25) == pytest.approx(80e9)
    with pytest.raises(ValueError):
        Section.strip(0.001, 0.002)
    with pytest.raises(ValueError):
        shear_modulus(1e9, 0.5)


def test_thin_wire_stiffness_tends_to_its_ideal_constraint() -> None:
    """A wire's stiffness tends to k_axial · (Δw)(Δw)ᵀ, w its constraint line: the energy of a
    twist is then ½ k_axial (stretch)², and the stretch is the reciprocal product t ∘ w."""
    length, d, e = 0.05, 5e-5, 200e9
    sec = Section.circle(d)
    k_tip = np.linalg.inv(cantilever_compliance(length, sec, e, 0.3))
    # Tip frame at (0, 0, L), x axis along the wire (+z world): rotation taking x to z.
    q = tf.from_axis_angle((0, 1, 0), -math.pi / 2)
    k_world = stiffness_to_parent(k_tip, Pose(translation=(0, 0, length), rotation=q))
    w = wire_constraints((0, 0, 0), (0, 0, length))[0]
    k_axial = e * sec.area / length
    ideal = k_axial * np.outer(DELTA @ w, DELTA @ w)
    s = np.diag([1, 1, 1, 1 / length, 1 / length, 1 / length])
    si = np.linalg.inv(s)
    err = np.abs(si @ (k_world - ideal) @ si).max() / np.abs(si @ ideal @ si).max()
    assert err < 1e-5


@pytest.mark.skip(
    reason="needs Hopkins (2007) MIT S.M. thesis in docs/references/ (free on MIT DSpace; the "
    "download needs a browser). See docs/UNVERIFIED.md U5."
)
def test_hopkins_26_freedom_constraint_pairs() -> None:
    """Benchmark: every one of Hopkins' 26 freedom/constraint space pairs is reciprocal and its
    dimensions add to 6, using the pairs exactly as tabulated in the thesis."""
