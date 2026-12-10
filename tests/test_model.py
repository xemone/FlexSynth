"""The project data model: frames, poses and scene-graph rules."""

import math

import pytest
from pydantic import ValidationError

from flexsynth import Frame, Pose, Project, Role


def test_pose_quaternion_is_normalised() -> None:
    assert Pose(rotation=(2.0, 0.0, 0.0, 0.0)).rotation == (1.0, 0.0, 0.0, 0.0)
    q = Pose(rotation=(1.0, 1.0, 0.0, 0.0)).rotation
    assert math.isclose(sum(c * c for c in q), 1.0)


@pytest.mark.parametrize("bad", [(0.0, 0.0, 0.0, 0.0), (math.nan, 0.0, 0.0, 1.0)])
def test_pose_rejects_bad_quaternions(bad: tuple[float, float, float, float]) -> None:
    with pytest.raises(ValidationError):
        Pose(rotation=bad)


def test_pose_rejects_infinite_translation() -> None:
    with pytest.raises(ValidationError):
        Pose(translation=(math.inf, 0.0, 0.0))


def test_add_frames_and_find_them() -> None:
    p = Project.new("stage")
    ground = p.add_frame("ground", role="Ground")
    out = p.add_frame("out", role=Role.OUTPUT, parent=ground, pose=Pose(translation=(0, 0, 0.02)))
    assert out.parent_id == ground.id
    assert p.frame("out") is out
    assert p.frame(ground.id) is ground
    with pytest.raises(KeyError, match="no frame"):
        p.frame("missing")


def test_unknown_parent_is_rejected() -> None:
    p = Project.new()
    with pytest.raises(ValidationError, match="unknown parent"):
        p.add_frame("orphan", parent="nope")
    assert p.frames == []  # a failed change leaves the project untouched


def test_duplicate_ids_and_cycles_are_rejected() -> None:
    with pytest.raises(ValidationError, match="unique"):
        Project(frames=[Frame(id="a", name="a"), Frame(id="a", name="b")])
    with pytest.raises(ValidationError, match="cycle"):
        Project(
            frames=[Frame(id="a", name="a", parent_id="b"), Frame(id="b", name="b", parent_id="a")]
        )


def test_ambiguous_names_need_an_id() -> None:
    p = Project.new()
    p.add_frame("twin")
    p.add_frame("twin")
    with pytest.raises(KeyError, match="use the id"):
        p.frame("twin")
