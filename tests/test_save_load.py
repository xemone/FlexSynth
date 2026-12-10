"""Saving and loading .flexsynth files, including a property test over random projects."""

import json
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from flexsynth import Frame, Pose, Project, Role
from flexsynth.model import SCHEMA_VERSION, ProjectError

finite = st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False)
unit_component = st.floats(min_value=-1.0, max_value=1.0, allow_nan=False)
names = st.text(st.characters(codec="utf-8", exclude_categories=["Cs"]), min_size=1, max_size=30)


@st.composite
def poses(draw: st.DrawFn) -> Pose:
    q = draw(st.tuples(unit_component, unit_component, unit_component, unit_component))
    if sum(c * c for c in q) < 1e-6:
        q = (1.0, 0.0, 0.0, 0.0)
    return Pose(translation=draw(st.tuples(finite, finite, finite)), rotation=q)


@st.composite
def projects(draw: st.DrawFn) -> Project:
    """Random valid projects: each frame's parent is an earlier frame or the world."""
    frames: list[Frame] = []
    for i in range(draw(st.integers(0, 12))):
        parent = draw(st.sampled_from([None, *[f.id for f in frames]]))
        frames.append(
            Frame(
                id=f"f{i}",
                name=draw(names),
                parent_id=parent,
                role=draw(st.sampled_from(list(Role))),
                pose=draw(poses()),
            )
        )
    return Project(
        name=draw(names),
        display_length_unit=draw(st.sampled_from(["mm", "m", "um", "in"])),
        frames=frames,
    )


@settings(max_examples=150, deadline=None)
@given(projects())
def test_json_round_trip_is_exact(project: Project) -> None:
    assert Project.from_json(project.to_json()) == project


def test_save_and_load_file(tmp_path: Path) -> None:
    p = Project.new("demo")
    g = p.add_frame("ground", role="Ground")
    p.add_frame("stage", role="Output", parent=g, pose=Pose(translation=(0.0, 0.0, 0.04)))
    written = p.save(tmp_path / "sub" / "demo")  # folder is created, suffix is added
    assert written.name == "demo.flexsynth"
    assert Project.load(written) == p
    assert not list(written.parent.glob(".flexsynth-*")), "temporary file left behind"


def test_file_is_readable_json(tmp_path: Path) -> None:
    data = json.loads(Project.new("x").save(tmp_path / "x").read_text(encoding="utf-8"))
    assert data["format"] == "flexsynth" and data["schema_version"] == SCHEMA_VERSION


def test_newer_files_are_refused_politely() -> None:
    data = json.loads(Project.new().to_json())
    data["schema_version"] = SCHEMA_VERSION + 1
    with pytest.raises(ProjectError, match="newer FlexSynth"):
        Project.from_json(json.dumps(data))


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("not json", "not JSON"),
        ('{"hello": 1}', "not a FlexSynth project"),
        (
            '{"format": "flexsynth", "schema_version": 1, '
            '"frames": [{"name": "a", "parent_id": "zz"}]}',
            "damaged",
        ),
    ],
)
def test_bad_files_give_clear_errors(text: str, message: str) -> None:
    with pytest.raises(ProjectError, match=message):
        Project.from_json(text)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ProjectError, match="no such file"):
        Project.load(tmp_path / "nothing.flexsynth")
