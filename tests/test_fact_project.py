"""Flexures in a project: bodies, freedoms, spec evaluation, save/load.

Reference values are closed-form results derived here: EA/L for a wire along its axis, 3EI/L³
across it at a free tip, and 12EI/L³ per wire for a guided stage on parallel wires.
"""

from __future__ import annotations

import json
import math

import pytest
from hypothesis import given, settings
from strategies import poses

from flexsynth import Project, specs
from flexsynth.fact.mechanism import analyse_body, body_of, evaluate
from flexsynth.model import Pose
from flexsynth.units import GPa, mm

E, NU, D, L = 200 * GPa, 0.3, 0.5 * mm, 50 * mm
WIRE_AT = [(20 * mm, 0.0), (-10 * mm, 17.32 * mm), (-10 * mm, -17.32 * mm)]


def planar_stage(root: Pose | None = None, sized: bool = True) -> Project:
    """Three vertical wires holding a stage 50 mm above the ground: an x-y-θz stage."""
    p = Project.new("planar")
    g = p.add_frame("ground", role="Ground", pose=root)
    s = p.add_frame("stage", role="Output", parent=g, xyz=(0, 0, L))
    for i, (x, y) in enumerate(WIRE_AT):
        a = p.add_frame(f"g{i}", parent=g, xyz=(x, y, 0))
        b = p.add_frame(f"s{i}", parent=s, xyz=(x, y, 0))
        if sized:
            p.add_wire(a, b, diameter=D, youngs=E, poisson=NU)
        else:
            p.add_wire(a, b)
    return p


def test_bodies() -> None:
    p = planar_stage()
    assert body_of(p, "s1").name == "stage"
    assert body_of(p, "g2").name == "ground"
    assert analyse_body(p, "ground").ground


def test_planar_stage_freedom_spec() -> None:
    p = planar_stage(sized=False)
    a = analyse_body(p, "stage")
    assert a.report is not None and a.report.freedoms == 3 and a.report.redundant == 0
    (ok,) = p.require("stage", specs.Freedom(translations=["x", "y"], rotations=["z"]))
    assert evaluate(p, ok).status == "met"
    (too_few,) = p.require("stage", specs.Freedom(translations=["x"]))
    ev = evaluate(p, too_few)
    assert ev.status == "violated"
    assert len(ev.extra) == 2 and not ev.missing
    assert sorted(x.kind for x in ev.extra) == ["rotation", "translation"]
    (too_many,) = p.require("stage", specs.Freedom(translations=["x", "y", "z"], rotations=["z"]))
    ev = evaluate(p, too_many)
    assert ev.status == "violated" and len(ev.missing) == 1 and not ev.extra


@settings(max_examples=30, deadline=None)
@given(poses())
def test_freedom_result_does_not_depend_on_where_the_mechanism_is(root: Pose) -> None:
    p = planar_stage(root, sized=False)
    (spec,) = p.require("stage", specs.Freedom(translations=["x", "y"], rotations=["z"]))
    assert evaluate(p, spec).status == "met"


def test_blade_freedoms() -> None:
    """A blade in the stage's x-z plane (width along x) leaves translation along its normal y
    and rotations about x and z; rotations about axes through the moving end instead of the
    blade centre differ only by that free y translation."""
    p = Project.new()
    g = p.add_frame("ground", role="Ground")
    s = p.add_frame("stage", role="Output", parent=g, xyz=(0, 0, 40 * mm))
    a = p.add_frame("root", parent=g)
    p.add_blade(a, s, width_axis="x")
    (spec,) = p.require(s, specs.Freedom(translations=["y"], rotations=["x", "z"]))
    assert evaluate(p, spec).status == "met"


def test_single_wire_stiffness_matches_beam_formulas() -> None:
    p = Project.new()
    g = p.add_frame("ground", role="Ground")
    tip = p.add_frame("tip", role="Output", parent=g, xyz=(0, 0, L))
    p.add_wire(g, tip, diameter=D, youngs=E, poisson=NU)
    area = math.pi * D**2 / 4
    inertia = math.pi * D**4 / 64
    (axial,) = p.require(tip, specs.Stiffness(dof="z", target=E * area / L, tolerance=1e-6))
    (side,) = p.require(
        tip, specs.Stiffness(dof="x", target=3 * E * inertia / L**3, tolerance=1e-6)
    )
    for spec in (axial, side):
        ev = evaluate(p, spec)
        assert ev.status == "met", ev.message
    assert evaluate(p, axial).value == pytest.approx(E * area / L, rel=1e-9)


def test_parallel_wires_act_as_guided_beams() -> None:
    """Pushing the stage sideways: the wires' axial stiffness stops it tilting, so each wire
    bends as a fixed–guided beam, 12EI/L³ (the classical result for a beam whose ends stay
    parallel). With slender wires spread 20 mm apart the tilt is negligible."""
    p = planar_stage()
    k_guided = 3 * 12 * E * (math.pi * D**4 / 64) / L**3
    (spec,) = p.require("stage", specs.Stiffness(dof="x", target=k_guided, tolerance=0.01))
    ev = evaluate(p, spec)
    assert ev.status == "met", ev.message


def test_stiffness_ratio_and_missing_material() -> None:
    p = planar_stage()
    p.require("stage", specs.Freedom(translations=["x", "y"], rotations=["z"]))
    (ratio,) = p.require("stage", specs.StiffnessRatio(min_off_axis_ratio=100))
    ev = evaluate(p, ratio)
    assert ev.status == "met" and ev.value is not None and ev.value > 100
    bare = planar_stage(sized=False)
    bare.require("stage", specs.Freedom(translations=["x"]))
    (r2,) = bare.require("stage", specs.StiffnessRatio())
    ev = evaluate(bare, r2)
    assert ev.status == "unevaluated" and "diameter" in ev.message


def test_cases_not_analysed_yet() -> None:
    p = Project.new()
    g = p.add_frame("ground", role="Ground")
    s1 = p.add_frame("s1", role="Output", parent=g, xyz=(0, 0, 0.01))
    s2 = p.add_frame("s2", role="RigidBody", parent=g, xyz=(0, 0, 0.02))
    (f1,) = p.require(s1, specs.Freedom())
    assert evaluate(p, f1).status == "unevaluated"  # no flexures yet
    p.add_wire(s1, s2)
    assert "chains" in evaluate(p, f1).message
    (fg,) = p.require(g, specs.Freedom())
    assert "ground" in evaluate(p, fg).message
    (nf,) = p.require(s1, specs.NaturalFrequency())
    assert evaluate(p, nf).status == "unevaluated"


def test_elements_save_load_and_clean_up() -> None:
    p = planar_stage()
    p.add_blade("g0", "s0", width_axis="x", width="5", thickness="0.1")
    again = Project.from_json(p.to_json())
    assert again == p and len(again.elements) == 4
    assert again.elements[-1].width == pytest.approx(5 * mm)  # type: ignore[union-attr]
    p.remove_frame("s0")
    assert len(p.elements) == 2
    with pytest.raises(ValueError, match="different frames"):
        p.add_wire("g1", "g1")
    with pytest.raises(ValueError):
        p.add_wire("g1", "nowhere")
    with pytest.raises(ValueError, match="thickness"):
        p.add_blade("g1", "s1", width=1e-3, thickness=2e-3)


def test_schema_2_file_gains_elements() -> None:
    data = json.loads(Project.new("old").to_json())
    data["schema_version"] = 2
    del data["elements"]
    p = Project.from_json(json.dumps(data))
    assert p.elements == [] and p.schema_version == 3
