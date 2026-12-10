"""Editing over the WebSocket (M1): commands, typed values with units, undo/redo."""

import math
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from flexsynth import Project
from flexsynth.server.app import create_app
from flexsynth.server.session import Session
from flexsynth.units import deg, mm

TOKEN = "t"


@pytest.fixture
def session() -> Session:
    p = Project.new("edit")
    g = p.add_frame("ground", role="Ground", id="g")
    p.add_frame("stage", role="Output", parent=g, xyz=(0, 0, 20 * mm), id="s")
    return Session(p)


@pytest.fixture
def ws(session: Session) -> Iterator[Any]:
    with (
        TestClient(create_app(session, TOKEN)) as c,
        c.websocket_connect(f"/ws?token={TOKEN}") as w,
    ):
        w.send_json({"type": "hello", "req": 1})
        welcome = w.receive_json()
        assert welcome["options"]["spec_catalog"][0]["kind"] == "freedom"
        assert welcome["view"]["frames"]["s"]["fields"]["z"] == "20"
        assert welcome["history"]["can_undo"] is False
        yield w


def _send(ws: Any, msg: dict[str, Any]) -> dict[str, Any]:
    """Send and return the snapshot that answers it (after any error/notice)."""
    ws.send_json({"req": 7, **msg})
    while True:
        reply: dict[str, Any] = ws.receive_json()
        if reply["type"] == "project.snapshot":
            return reply


def _send_expect_error(ws: Any, msg: dict[str, Any]) -> str:
    ws.send_json({"req": 8, **msg})
    err = ws.receive_json()
    assert err["type"] == "error", err
    assert ws.receive_json()["type"] == "project.snapshot"  # unchanged state is resent
    return str(err["message"])


def test_typed_offset_with_units(ws: Any, session: Session) -> None:
    snap = _send(ws, {"type": "frame.edit", "frame_id": "s", "field": "x", "text": "1 in"})
    assert math.isclose(session.project.frame("s").pose.translation[0], 0.0254)
    assert snap["view"]["frames"]["s"]["fields"]["x"] == "25.4"
    assert snap["dirty"] is True
    assert snap["history"] == {
        "can_undo": True,
        "can_redo": False,
        "undo_label": "move 'stage'",
        "redo_label": None,
    }


def test_typed_angle_uses_the_euler_convention(ws: Any, session: Session) -> None:
    _send(ws, {"type": "frame.edit", "frame_id": "s", "field": "c", "text": "90"})
    assert math.isclose(session.project.euler("s")[2], 90 * deg)
    assert math.isclose(session.project.angle("g", "s"), 90 * deg)


def test_bad_values_are_refused_with_a_reason(ws: Any, session: Session) -> None:
    msg = _send_expect_error(
        ws, {"type": "frame.edit", "frame_id": "s", "field": "x", "text": "3 N"}
    )
    assert "is not a length" in msg
    msg = _send_expect_error(
        ws, {"type": "frame.edit", "frame_id": "g", "field": "parent", "text": "s"}
    )
    assert "cycle" in msg
    assert session.project.frame("g").parent_id is None
    assert not session.stack.can_undo


def test_dimension_label_edit(ws: Any, session: Session) -> None:
    snap = _send(
        ws, {"type": "dimension.edit", "a": "g", "b": "s", "kind": "distance", "text": "35"}
    )
    assert math.isclose(session.project.distance("g", "s"), 35 * mm)
    assert snap["view"]["frames"]["s"]["to_parent"]["distance"] == "35 mm"


def test_gizmo_drag_is_one_undo_step(ws: Any, session: Session) -> None:
    for i in range(10):
        pose = {"translation": [i * mm, 0, 0.02], "rotation": [1, 0, 0, 0]}
        cmd = {"kind": "set_pose", "frame_id": "s", "pose": pose, "world": True}
        _send(ws, {"type": "command", "command": cmd, "group": "drag-a"})
    assert math.isclose(session.project.frame("s").pose.translation[0], 9 * mm)
    snap = _send(ws, {"type": "undo"})
    assert snap["view"]["frames"]["s"]["fields"]["x"] == "0"
    assert snap["history"]["can_undo"] is False and snap["dirty"] is False
    snap = _send(ws, {"type": "redo"})
    assert snap["view"]["frames"]["s"]["fields"]["x"] == "9"


def test_place_frame_in_world_coordinates(ws: Any, session: Session) -> None:
    pose = {"translation": [0.01, 0.02, 0.0]}
    cmd = {
        "kind": "add_frame",
        "name": "p1",
        "id": "p1",
        "parent_id": "s",
        "pose": pose,
        "world": True,
    }
    snap = _send(ws, {"type": "command", "command": cmd})
    assert snap["view"]["frames"]["p1"]["world"]["translation"] == pytest.approx([0.01, 0.02, 0])
    # stored relative to the parent ("stage" is 20 mm up)
    assert session.project.frame("p1").pose.translation == pytest.approx((0.01, 0.02, -0.02))


def test_spec_add_and_edit_with_units(ws: Any, session: Session) -> None:
    snap = _send(ws, {"type": "spec.add", "frame_id": "s", "kind": "range"})
    (spec,) = snap["view"]["specs"]
    assert spec["fields"]["lower"] == "-1" and spec["units"]["lower"] == "mm"
    assert spec["status"] == "unevaluated"
    sid = spec["id"]
    _send(ws, {"type": "spec.edit", "spec_id": sid, "field": "upper", "text": "0.5"})
    assert math.isclose(session.project.spec(sid).upper, 0.5 * mm)  # type: ignore[union-attr]
    # switching to a rotation keeps the numbers shown, now in degrees
    snap = _send(ws, {"type": "spec.edit", "spec_id": sid, "field": "dof", "value": "rz"})
    (spec,) = snap["view"]["specs"]
    assert (spec["fields"]["lower"], spec["fields"]["upper"]) == ("-1", "0.5")
    assert spec["units"]["upper"] == "deg"
    msg = _send_expect_error(
        ws, {"type": "spec.edit", "spec_id": sid, "field": "lower", "text": "9"}
    )
    assert "must not be larger" in msg


def test_rename_role_and_settings(ws: Any, session: Session) -> None:
    _send(ws, {"type": "frame.edit", "frame_id": "s", "field": "name", "text": "table"})
    _send(ws, {"type": "frame.edit", "frame_id": "s", "field": "role", "text": "Input"})
    cmd = {"kind": "set_settings", "display_length_unit": "in"}
    snap = _send(ws, {"type": "command", "command": cmd})
    assert session.project.frame("s").name == "table"
    assert session.project.frame("s").role == "Input"
    assert snap["view"]["units"]["length"] == "in"
    assert snap["view"]["frames"]["s"]["fields"]["z"] == "0.787402"


def test_saving_clears_the_unsaved_mark_and_open_resets_history(
    ws: Any, session: Session, tmp_path: Any
) -> None:
    _send(ws, {"type": "frame.edit", "frame_id": "s", "field": "x", "text": "5"})
    target = str(tmp_path / "e.flexsynth")
    assert _send(ws, {"type": "project.save", "path": target})["dirty"] is False
    _send(ws, {"type": "frame.edit", "frame_id": "s", "field": "x", "text": "6"})
    snap = _send(ws, {"type": "project.open", "path": target})
    assert snap["dirty"] is False and snap["history"]["can_undo"] is False
    assert snap["view"]["frames"]["s"]["fields"]["x"] == "5"


def test_measure_between_two_frames(ws: Any) -> None:
    ws.send_json({"type": "measure", "a": "g", "b": "s", "req": 3})
    m = ws.receive_json()
    assert m == {
        "type": "measurement",
        "req": 3,
        "a": "g",
        "b": "s",
        "distance": "20 mm",
        "angle": "0 deg",
    }
