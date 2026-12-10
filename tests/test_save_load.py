"""Saving and loading .flexsynth files, including a property test over random projects."""

import json
from pathlib import Path

import pytest
from hypothesis import given, settings
from strategies import projects

from flexsynth import Pose, Project
from flexsynth.model import SCHEMA_VERSION, ProjectError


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


def test_schema_1_files_still_open(tmp_path: Path) -> None:
    """A file saved by M0 (schema 1, no specs) opens and is upgraded to the current schema."""
    v1 = {
        "format": "flexsynth",
        "schema_version": 1,
        "name": "old",
        "display_length_unit": "mm",
        "frames": [{"id": "g", "name": "ground", "parent_id": None, "role": "Ground"}],
    }
    path = tmp_path / "old.flexsynth"
    path.write_text(json.dumps(v1), encoding="utf-8")
    p = Project.load(path)
    assert p.schema_version == SCHEMA_VERSION == 2
    assert p.specs == [] and p.euler_convention == "XYZ" and p.display_angle_unit == "deg"
    assert p.frame("ground").id == "g"
