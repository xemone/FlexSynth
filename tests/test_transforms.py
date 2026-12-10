"""Property tests for rigid transforms and the scene graph (M1 acceptance)."""

import math

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st
from strategies import poses, projects, rotations

from flexsynth import Pose, Project
from flexsynth.geometry import transforms as tf

TOL = 1e-9
angle = st.floats(min_value=-math.pi, max_value=math.pi, allow_nan=False)
vec = st.tuples(*[st.floats(-10, 10, allow_nan=False)] * 3)


def assert_pose_close(a: Pose, b: Pose, tol: float = TOL) -> None:
    assert math.dist(a.translation, b.translation) <= tol * (1 + max(map(abs, a.translation)))
    assert tf.same_rotation(a.rotation, b.rotation, tol), (a.rotation, b.rotation)


@given(poses())
def test_pose_times_its_inverse_is_identity(p: Pose) -> None:
    assert_pose_close(tf.compose(p, tf.inverse(p)), Pose())
    assert_pose_close(tf.compose(tf.inverse(p), p), Pose())


@given(poses(), poses(), poses())
def test_composition_is_associative(a: Pose, b: Pose, c: Pose) -> None:
    assert_pose_close(tf.compose(tf.compose(a, b), c), tf.compose(a, tf.compose(b, c)), 1e-8)


@given(poses(), poses(), vec)
def test_composition_matches_applying_one_after_the_other(a: Pose, b: Pose, v: tuple) -> None:
    once = tf.transform_point(tf.compose(a, b), v)
    twice = tf.transform_point(a, tf.transform_point(b, v))
    assert math.dist(once, twice) <= 1e-8


@given(rotations(), vec)
def test_rotation_keeps_lengths(q: tuple, v: tuple) -> None:
    q = tf.quat_normalize(q)
    assert math.isclose(math.hypot(*tf.rotate(q, v)), math.hypot(*v), rel_tol=1e-9, abs_tol=1e-9)


@given(st.sampled_from(sorted(tf.EULER_CONVENTIONS)), angle, angle, angle)
def test_euler_round_trip_gives_the_same_rotation(conv: str, a: float, b: float, c: float) -> None:
    q = tf.from_euler((a, b, c), conv)
    q2 = tf.from_euler(tf.to_euler(q, conv), conv)
    assert tf.same_rotation(q, q2, 1e-9)


@given(st.sampled_from(["XYZ", "ZYX", "xyz"]), angle, angle, angle)
def test_euler_angles_come_back_unchanged_away_from_gimbal_lock(
    conv: str, a: float, b: float, c: float
) -> None:
    assume(abs(b) < math.pi / 2 - 1e-3)  # Tait-Bryan middle angle range, away from lock
    got = tf.to_euler(tf.from_euler((a, b, c), conv), conv)
    for x, y in zip(got, (a, b, c), strict=True):
        assert math.isclose(math.remainder(x - y, 2 * math.pi), 0, abs_tol=1e-7)


def test_known_euler_values() -> None:
    # 90° about z: x axis goes to y axis.
    q = tf.from_euler((0, 0, math.pi / 2), "XYZ")
    assert math.dist(tf.rotate(q, (1, 0, 0)), (0, 1, 0)) < 1e-12
    # Intrinsic XYZ(a, b, 0) differs from extrinsic xyz(a, b, 0) unless one angle is zero.
    i = tf.from_euler((0.3, 0.4, 0), "XYZ")
    e = tf.from_euler((0.3, 0.4, 0), "xyz")
    assert not tf.same_rotation(i, e, 1e-6)
    with pytest.raises(ValueError, match="unknown Euler convention"):
        tf.to_euler((1, 0, 0, 0), "QQQ")


@given(rotations())
def test_axis_angle_round_trip(q: tuple) -> None:
    q = tf.quat_normalize(q)
    axis, a = tf.axis_angle(q)
    assert 0 <= a <= math.pi + 1e-12
    assert tf.same_rotation(tf.from_axis_angle(axis, a), q, 1e-9)


# --------------------------------------------------------------------- scene graph
@settings(max_examples=80, deadline=None)
@given(projects(max_frames=8), st.data())
def test_world_pose_follows_the_parent_chain(p: Project, data: st.DataObject) -> None:
    assume(p.frames)
    f = data.draw(st.sampled_from(p.frames))
    expected = f.pose
    pid = f.parent_id
    while pid is not None:
        expected = tf.compose(p.frame(pid).pose, expected)
        pid = p.frame(pid).parent_id
    assert_pose_close(p.world_pose(f), expected, 1e-8)
    # relative pose seen from the parent is the stored local pose
    assert_pose_close(p.relative_pose(f, f.parent_id), f.pose, 1e-8)


@settings(max_examples=80, deadline=None)
@given(projects(max_frames=8), st.data())
def test_reparent_keeps_world_pose(p: Project, data: st.DataObject) -> None:
    assume(len(p.frames) >= 2)
    f = data.draw(st.sampled_from(p.frames))
    # a new parent that is not f itself or one of its descendants
    descendants = {f.id}
    changed = True
    while changed:
        changed = False
        for g in p.frames:
            if g.parent_id in descendants and g.id not in descendants:
                descendants.add(g.id)
                changed = True
    options = [None, *[g.id for g in p.frames if g.id not in descendants]]
    new_parent = data.draw(st.sampled_from(options))
    before = {g.id: p.world_pose(g) for g in p.frames}
    p.reparent(f, new_parent)
    assert p.frame(f.id).parent_id == new_parent
    for g in p.frames:  # nothing moved in the world, f included
        assert_pose_close(p.world_pose(g), before[g.id], 1e-7)


@settings(max_examples=60, deadline=None)
@given(projects(max_frames=8), st.data())
def test_remove_frame_keeps_children_in_place(p: Project, data: st.DataObject) -> None:
    assume(p.frames)
    f = data.draw(st.sampled_from(p.frames))
    before = {g.id: p.world_pose(g) for g in p.frames if g.id != f.id}
    p.remove_frame(f)
    assert all(g.id != f.id for g in p.frames)
    assert all(s.frame_id != f.id and s.reference_frame_id != f.id for s in p.specs)
    for g in p.frames:
        assert_pose_close(p.world_pose(g), before[g.id], 1e-7)


@settings(max_examples=60, deadline=None)
@given(projects(max_frames=6), st.data(), st.floats(0, 5))
def test_set_distance_gives_that_distance(p: Project, data: st.DataObject, d: float) -> None:
    assume(len(p.frames) >= 2)
    a, b = data.draw(st.permutations(p.frames))[:2]
    assume(b.id not in _ancestors(p, a.id))  # moving b must not move a
    p.set_distance(a, b, d)
    assert math.isclose(p.distance(a, b), d, rel_tol=1e-7, abs_tol=1e-7)


@settings(max_examples=60, deadline=None)
@given(projects(max_frames=6), st.data(), st.floats(0, math.pi))
def test_set_angle_gives_that_angle(p: Project, data: st.DataObject, ang: float) -> None:
    assume(len(p.frames) >= 2)
    a, b = data.draw(st.permutations(p.frames))[:2]
    assume(b.id not in _ancestors(p, a.id))
    before = p.world_pose(b).translation
    p.set_angle(a, b, ang)
    assert math.isclose(p.angle(a, b), ang, abs_tol=1e-6)
    assert math.dist(p.world_pose(b).translation, before) < 1e-7  # turned about its origin


def _ancestors(p: Project, fid: str) -> set[str]:
    out = set()
    pid = p.frame(fid).parent_id
    while pid is not None:
        out.add(pid)
        pid = p.frame(pid).parent_id
    return out
