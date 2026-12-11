"""Commands and undo/redo (M1)."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from strategies import projects

from flexsynth import Project
from flexsynth.model import CommandStack
from flexsynth.units import mm


def test_failed_command_changes_nothing() -> None:
    stack = CommandStack()
    p = stack.execute(Project.new(), {"kind": "add_frame", "name": "a", "id": "a"})
    before = p.model_dump()
    with pytest.raises(ValueError, match="cycle"):
        stack.execute(p, {"kind": "reparent", "frame_id": "a", "parent_id": "a"})
    assert p.model_dump() == before
    assert stack.undo_label == "add frame 'a'" and not stack.can_redo


def test_drag_steps_with_one_group_undo_together() -> None:
    stack = CommandStack()
    p = stack.execute(Project.new(), {"kind": "add_frame", "name": "a", "id": "a"})
    for i in range(1, 6):
        pose = {"translation": [i * mm, 0, 0]}
        p = stack.execute(p, {"kind": "set_pose", "frame_id": "a", "pose": pose}, group="drag-1")
    assert p.frame("a").pose.translation == (5 * mm, 0, 0)
    first = stack.undo()
    assert first is not None and first.frame("a").pose.translation == (0, 0, 0)
    second = stack.undo()
    assert second is not None and second.frames == []
    assert stack.undo() is None


def test_unsaved_mark_follows_undo_and_redo() -> None:
    stack = CommandStack()
    assert not stack.dirty
    p = stack.execute(Project.new(), {"kind": "set_settings", "name": "x"})
    assert stack.dirty
    stack.mark_saved()
    assert not stack.dirty
    stack.undo()
    assert stack.dirty
    stack.redo()
    assert not stack.dirty
    stack.execute(p, {"kind": "set_settings", "name": "y"})
    assert stack.dirty


def test_history_limit() -> None:
    stack = CommandStack(limit=3)
    p = Project.new()
    for i in range(5):
        p = stack.execute(p, {"kind": "set_settings", "name": f"n{i}"})
    undone = 0
    while stack.undo() is not None:
        undone += 1
    assert undone == 3


@settings(max_examples=40, deadline=None)
@given(projects(max_frames=6), st.data())
def test_undo_then_redo_restores_exactly(p: Project, data: st.DataObject) -> None:
    """Random command sequences: undoing all returns the start; redoing all returns the end."""
    stack = CommandStack()
    start = p.model_dump()
    states = [start]
    for _ in range(data.draw(st.integers(1, 8))):
        cmd = data.draw(_commands(p))
        try:
            p = stack.execute(p, cmd)
        except ValueError:
            continue
        states.append(p.model_dump())
    end = states[-1]
    while (q := stack.undo()) is not None:
        p = q
    assert p.model_dump() == start
    while (q := stack.redo()) is not None:
        p = q
    assert p.model_dump() == end


def _commands(p: Project) -> st.SearchStrategy[dict]:
    ids = [f.id for f in p.frames] or ["missing"]
    fid = st.sampled_from(ids)
    eid = st.sampled_from([e.id for e in p.elements] or ["missing"])
    t = st.tuples(*[st.floats(-1, 1, allow_nan=False)] * 3)
    return st.one_of(
        st.builds(lambda n: {"kind": "add_frame", "name": n}, st.text(min_size=1, max_size=5)),
        st.builds(lambda f: {"kind": "remove_frame", "frame_id": f}, fid),
        st.builds(
            lambda f, v: {"kind": "set_pose", "frame_id": f, "pose": {"translation": v}}, fid, t
        ),
        st.builds(
            lambda f, q: {"kind": "reparent", "frame_id": f, "parent_id": q},
            fid,
            st.sampled_from([None, *ids]),
        ),
        st.builds(
            lambda a, b, d: {"kind": "set_distance", "a": a, "b": b, "value": d},
            fid,
            fid,
            st.floats(0, 1),
        ),
        st.builds(lambda f: {"kind": "add_spec", "spec": {"kind": "freedom", "frame_id": f}}, fid),
        st.builds(
            lambda a, b: {"kind": "add_element", "element": {"kind": "wire", "a_id": a, "b_id": b}},
            fid,
            fid,
        ),
        st.builds(
            lambda e, d: {"kind": "update_element", "element_id": e, "changes": {"diameter": d}},
            eid,
            st.floats(-1e-3, 1e-2),
        ),
        st.builds(lambda e: {"kind": "remove_element", "element_id": e}, eid),
        st.builds(lambda n: {"kind": "set_settings", "name": n}, st.text(min_size=1, max_size=5)),
    )


def test_unknown_ids_give_a_value_error() -> None:
    with pytest.raises(ValueError, match="no frame called"):
        CommandStack().execute(Project.new(), {"kind": "remove_frame", "frame_id": "nope"})


def test_a_command_that_changes_nothing_adds_no_undo_step() -> None:
    stack = CommandStack()
    p = stack.execute(Project.new(), {"kind": "set_settings", "name": "x"})
    stack.execute(p, {"kind": "set_settings", "name": "x"})
    assert stack.undo() is not None and stack.undo() is None
