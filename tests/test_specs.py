"""Behaviour specs: validation, attaching to frames, and the viewport catalogue."""

import pytest
from pydantic import ValidationError

from flexsynth import Project, specs
from flexsynth.units import DisplayUnits, mm


def _stage() -> tuple[Project, str]:
    p = Project.new()
    g = p.add_frame("ground", role="Ground")
    s = p.add_frame("stage", role="Output", parent=g, xyz=(0, 0, 20 * mm))
    return p, s.id


def test_require_attaches_copies_to_the_frame() -> None:
    p, stage = _stage()
    f = specs.Freedom(translations=["y", "x", "x"])
    (added,) = p.require(stage, f)
    assert added.frame_id == stage and f.frame_id == ""  # the original is untouched
    assert added.translations == ["x", "y"]  # sorted, no repeats
    assert p.specs_of("stage") == [added]
    # attaching the same object again makes a second spec with its own id
    (again,) = p.require(stage, f)
    assert again.id != added.id


def test_ranges_helper_and_summaries() -> None:
    p, stage = _stage()
    p.require(stage, *specs.ranges(x=(-0.5 * mm, 0.5 * mm), rz=(0, 0.1)))
    u = DisplayUnits()
    assert [s.summary(u) for s in p.specs] == ["x: -0.5 mm … 0.5 mm", "rz: 0 deg … 5.73 deg"]
    with pytest.raises(ValueError, match="unknown direction"):
        specs.ranges(w=(0, 1))


def test_invalid_specs_are_rejected() -> None:
    with pytest.raises(ValidationError, match="must not be larger"):
        specs.Range(dof="x", lower=1, upper=0)
    with pytest.raises(ValidationError):
        specs.Stiffness(target=-1)
    with pytest.raises(ValidationError):
        specs.StiffnessRatio(min_off_axis_ratio=0.5)
    p, stage = _stage()
    with pytest.raises(ValueError, match="unknown frame"):
        p.require(stage, specs.SafetyFactor(reference_frame_id="nope"))
    assert p.specs == []


def test_update_spec_is_checked_as_a_whole() -> None:
    p, stage = _stage()
    (r,) = p.require(stage, specs.Range(dof="x", lower=0, upper=1e-3))
    with pytest.raises(ValidationError):
        p.update_spec(r.id, lower=2e-3)
    assert r.lower == 0 and p.spec(r.id) == r
    updated = p.update_spec(r.id, upper=2e-3)
    assert isinstance(updated, specs.Range) and updated.upper == 2e-3


def test_catalog_describes_every_spec_type() -> None:
    cat = specs.catalog()
    assert [c["kind"] for c in cat] == [
        "freedom",
        "range",
        "stiffness",
        "stiffness_ratio",
        "natural_frequency",
        "safety_factor",
    ]
    for entry in cat:
        names = {f["name"] for f in entry["fields"]}
        assert {"reference_frame_id", "note"} <= names
        assert all(f["label"] and f["kind"] for f in entry["fields"])
