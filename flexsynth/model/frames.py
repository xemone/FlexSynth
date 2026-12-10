"""Coordinate frames: the building blocks of a FlexSynth scene.

Every frame stores its pose *relative to its parent frame*: a translation in metres and a
rotation as a unit quaternion ``(w, x, y, z)``. Frames are right-handed and Z is up.
Euler angles are only used for display and typing, never for storage.
"""

from __future__ import annotations

import math
import uuid
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

Vec3 = tuple[float, float, float]
Quat = tuple[float, float, float, float]


class Role(StrEnum):
    """What a frame means to the mechanism (brief §2)."""

    GROUND = "Ground"
    INPUT = "Input"
    OUTPUT = "Output"
    RIGID_BODY = "RigidBody"
    WAYPOINT = "Waypoint"
    KEEP_OUT = "KeepOut"
    DESIGN_DOMAIN = "DesignDomain"
    MOUNT = "Mount"
    NONE = "None"


def _finite(values: tuple[float, ...], what: str) -> None:
    if not all(math.isfinite(v) for v in values):
        raise ValueError(f"{what} must contain only finite numbers, got {values}")


class Pose(BaseModel):
    """A rigid transform relative to a parent frame.

    ``translation`` is in metres. ``rotation`` is a unit quaternion ``(w, x, y, z)``; it is
    normalised on creation, so ``(2, 0, 0, 0)`` becomes the identity.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    translation: Vec3 = (0.0, 0.0, 0.0)
    rotation: Quat = (1.0, 0.0, 0.0, 0.0)

    @field_validator("translation")
    @classmethod
    def _check_translation(cls, v: Vec3) -> Vec3:
        _finite(v, "translation")
        return v

    @field_validator("rotation")
    @classmethod
    def _normalise_rotation(cls, q: Quat) -> Quat:
        _finite(q, "rotation")
        n2 = sum(c * c for c in q)
        if n2 < 1e-24:
            raise ValueError("rotation quaternion must not be zero")
        if abs(n2 - 1.0) <= 1e-14:
            # Already unit length: leave it bit-for-bit unchanged, so save → load is exact.
            return q
        n = math.sqrt(n2)
        w, x, y, z = (c / n for c in q)
        return (w, x, y, z)

    @classmethod
    def identity(cls) -> Pose:
        return cls()


def new_id() -> str:
    """A short random id, unique within a project."""
    return uuid.uuid4().hex[:12]


class Frame(BaseModel):
    """A named coordinate frame in the scene graph. Change frames through ``Project`` methods
    (``move``, ``reparent``, ``update_frame``) so the scene graph stays consistent."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    id: Annotated[str, Field(min_length=1, max_length=64)] = Field(default_factory=new_id)
    name: Annotated[str, Field(min_length=1, max_length=200)]
    parent_id: str | None = None
    role: Role = Role.NONE
    pose: Pose = Field(default_factory=Pose.identity)
