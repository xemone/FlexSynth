"""Rigid transforms: quaternions, poses, Euler angles.

Conventions (CLAUDE.md): right-handed, Z up, quaternions stored ``(w, x, y, z)``, translations
in metres, angles in radians. A pose maps points from its own frame into its parent frame:
``p_parent = R(q) · p_local + t``.

Euler angles are for display and typing only. Upper-case conventions are *intrinsic* (each
rotation about the already-rotated axes), lower-case are *extrinsic* (about the fixed parent
axes); this follows SciPy's ``Rotation.from_euler``, which does the conversion.
"""

from __future__ import annotations

import math
import warnings
from collections.abc import Sequence

import numpy as np
from scipy.spatial.transform import Rotation

from flexsynth.model.frames import Pose, Quat, Vec3

#: Euler conventions offered in the UI, with a plain-language description.
EULER_CONVENTIONS: dict[str, str] = {
    "XYZ": "intrinsic X, then Y, then Z (rotated axes)",
    "ZYX": "intrinsic Z, then Y, then X (yaw, pitch, roll)",
    "ZYZ": "intrinsic Z, then Y, then Z (proper Euler angles)",
    "xyz": "extrinsic x, then y, then z (fixed parent axes)",
}


def _check_convention(convention: str) -> None:
    if convention not in EULER_CONVENTIONS:
        raise ValueError(
            f"unknown Euler convention {convention!r}; choose one of {sorted(EULER_CONVENTIONS)}"
        )


# ------------------------------------------------------------------ quaternions
def quat_mul(a: Quat, b: Quat) -> Quat:
    """Hamilton product ``a ⊗ b`` (apply ``b`` first, then ``a``)."""
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    )


def quat_conj(q: Quat) -> Quat:
    w, x, y, z = q
    return (w, -x, -y, -z)


def quat_normalize(q: Sequence[float]) -> Quat:
    w, x, y, z = (float(c) for c in q)
    n = math.sqrt(w * w + x * x + y * y + z * z)
    if n < 1e-12:
        raise ValueError("cannot normalise a zero quaternion")
    return (w / n, x / n, y / n, z / n)


def rotate(q: Quat, v: Sequence[float]) -> Vec3:
    """Rotate vector ``v`` by unit quaternion ``q``."""
    w, x, y, z = q
    vx, vy, vz = (float(c) for c in v)
    # t = 2 (q_vec cross v); v' = v + w t + (q_vec cross t)
    tx = 2.0 * (y * vz - z * vy)
    ty = 2.0 * (z * vx - x * vz)
    tz = 2.0 * (x * vy - y * vx)
    return (
        vx + w * tx + (y * tz - z * ty),
        vy + w * ty + (z * tx - x * tz),
        vz + w * tz + (x * ty - y * tx),
    )


def same_rotation(a: Quat, b: Quat, tol: float = 1e-9) -> bool:
    """True if ``a`` and ``b`` are the same rotation (``q`` and ``-q`` are)."""
    dot = abs(sum(x * y for x, y in zip(a, b, strict=True)))
    return dot >= 1.0 - tol


def axis_angle(q: Quat) -> tuple[Vec3, float]:
    """Unit axis and angle in ``[0, π]``. For (almost) no rotation the axis is +Z."""
    w, x, y, z = q
    if w < 0:
        w, x, y, z = -w, -x, -y, -z
    s = math.sqrt(x * x + y * y + z * z)
    angle = 2.0 * math.atan2(s, w)
    if s < 1e-12:
        return (0.0, 0.0, 1.0), 0.0
    return (x / s, y / s, z / s), angle


def from_axis_angle(axis: Sequence[float], angle: float) -> Quat:
    ax, ay, az = (float(c) for c in axis)
    n = math.sqrt(ax * ax + ay * ay + az * az)
    if n < 1e-12:
        raise ValueError("rotation axis must not be zero")
    s = math.sin(angle / 2.0) / n
    return (math.cos(angle / 2.0), ax * s, ay * s, az * s)


# ------------------------------------------------------------------ poses
def compose(a: Pose, b: Pose) -> Pose:
    """``a ∘ b``: the pose of ``b`` (given in frame ``a``) expressed in ``a``'s parent."""
    ta = a.translation
    rb = rotate(a.rotation, b.translation)
    t = (ta[0] + rb[0], ta[1] + rb[1], ta[2] + rb[2])
    return Pose(translation=t, rotation=quat_normalize(quat_mul(a.rotation, b.rotation)))


def inverse(p: Pose) -> Pose:
    qi = quat_conj(p.rotation)
    t = rotate(qi, p.translation)
    return Pose(translation=(-t[0], -t[1], -t[2]), rotation=qi)


def relative(a_world: Pose, b_world: Pose) -> Pose:
    """Pose of ``b`` seen from ``a`` (both given in the same world)."""
    return compose(inverse(a_world), b_world)


def transform_point(p: Pose, v: Sequence[float]) -> Vec3:
    r = rotate(p.rotation, v)
    t = p.translation
    return (r[0] + t[0], r[1] + t[1], r[2] + t[2])


def distance(a: Pose, b: Pose) -> float:
    return math.dist(a.translation, b.translation)


def rotation_angle_between(a: Pose, b: Pose) -> float:
    """Smallest rotation angle in ``[0, π]`` that turns ``a``'s axes into ``b``'s."""
    return axis_angle(quat_mul(quat_conj(a.rotation), b.rotation))[1]


# ------------------------------------------------------------------ Euler angles
def to_euler(q: Quat, convention: str = "XYZ") -> Vec3:
    """Euler angles (radians) of a unit quaternion in the given convention."""
    _check_convention(convention)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # gimbal lock warning: SciPy still returns a valid set
        a = Rotation.from_quat(np.asarray(q, dtype=float), scalar_first=True).as_euler(convention)
    return (float(a[0]), float(a[1]), float(a[2]))


def from_euler(angles: Sequence[float], convention: str = "XYZ") -> Quat:
    """Unit quaternion ``(w, x, y, z)`` from Euler angles (radians)."""
    _check_convention(convention)
    q = Rotation.from_euler(convention, np.asarray(angles, dtype=float)).as_quat(scalar_first=True)
    return quat_normalize(q)
