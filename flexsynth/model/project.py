"""The Project: the whole design, and how it is saved to and loaded from ``.flexsynth`` files.

A ``.flexsynth`` file is plain JSON (readable in any text editor)::

    {"format": "flexsynth", "schema_version": 3, "name": "...", "frames": [...], "specs": [...],
     "elements": [...]}

When the file layout changes, ``SCHEMA_VERSION`` goes up and a function is added to
``_MIGRATIONS`` that upgrades the previous layout, so old files keep opening.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from flexsynth.geometry import transforms as tf
from flexsynth.model.elements import Blade, Element, ElementBase, Wire, element_adapter
from flexsynth.model.frames import Frame, Pose, Role, new_id
from flexsynth.model.specs import Spec, SpecBase, spec_adapter
from flexsynth.units import AngleUnit, DisplayUnits, Kind, LengthUnit, parse

SCHEMA_VERSION = 3
FILE_FORMAT = "flexsynth"
FILE_SUFFIX = ".flexsynth"


def _v1_to_v2(data: dict[str, Any]) -> dict[str, Any]:
    """Schema 2 (M1) added behaviour specs and angle/Euler display settings."""
    data.setdefault("specs", [])
    data.setdefault("display_angle_unit", "deg")
    data.setdefault("euler_convention", "XYZ")
    return data


def _v2_to_v3(data: dict[str, Any]) -> dict[str, Any]:
    """Schema 3 (M2) added flexure elements."""
    data.setdefault("elements", [])
    return data


# _MIGRATIONS[n] upgrades a file dict from schema n to schema n + 1.
_MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {1: _v1_to_v2, 2: _v2_to_v3}

FrameRef = Frame | str
S = TypeVar("S", bound=SpecBase)
Number = float | int | str  # a number in SI, or text with a unit such as "20 mm"


def _check_graph(
    frames: list[Frame], specs: Sequence[SpecBase], elements: Sequence[ElementBase] = ()
) -> None:
    ids = [f.id for f in frames]
    if len(ids) != len(set(ids)):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        raise ValueError(f"frame ids must be unique; repeated: {dupes}")
    by_id = {f.id: f for f in frames}
    for f in frames:
        if f.parent_id is not None and f.parent_id not in by_id:
            raise ValueError(f"frame {f.name!r} has an unknown parent id {f.parent_id!r}")
    for f in frames:  # no cycles: walking up the parents must end at a root
        seen = {f.id}
        p = f.parent_id
        while p is not None:
            if p in seen:
                raise ValueError(f"frame {f.name!r} is part of a parent cycle")
            seen.add(p)
            p = by_id[p].parent_id
    spec_ids = [s.id for s in specs]
    if len(spec_ids) != len(set(spec_ids)):
        raise ValueError("spec ids must be unique")
    for s in specs:
        if s.frame_id not in by_id:
            raise ValueError(f"a {s.title} spec is attached to an unknown frame {s.frame_id!r}")
        if s.reference_frame_id is not None and s.reference_frame_id not in by_id:
            raise ValueError(
                f"a {s.title} spec refers to an unknown frame {s.reference_frame_id!r}"
            )
    element_ids = [e.id for e in elements]
    if len(element_ids) != len(set(element_ids)):
        raise ValueError("element ids must be unique")
    for e in elements:
        for end in (e.a_id, e.b_id):
            if end not in by_id:
                raise ValueError(f"a {e.title.lower()} ends at an unknown frame {end!r}")


class ProjectError(Exception):
    """A project could not be loaded or is inconsistent. The message says why, in plain words."""


class Project(BaseModel):
    """A FlexSynth design: frames, the specs attached to them and the flexure elements that
    join them (analyses and variants come in later milestones).

    Numbers given to these methods are SI (metres, radians), or text with a unit::

        from flexsynth.units import mm, deg
        p.add_frame("stage", role="Output", parent=ground, xyz=(0, 0, 20 * mm))
        p.add_frame("tip", parent="stage", xyz=("10 mm", 0, 0), euler=("15 deg", 0, 0))
    """

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    format: Literal["flexsynth"] = "flexsynth"
    schema_version: int = SCHEMA_VERSION
    name: str = Field(default="untitled", min_length=1, max_length=200)
    display_length_unit: LengthUnit = "mm"
    display_angle_unit: AngleUnit = "deg"
    euler_convention: str = "XYZ"
    frames: list[Frame] = Field(default_factory=list)
    specs: list[Spec] = Field(default_factory=list)
    elements: list[Element] = Field(default_factory=list)

    # ------------------------------------------------------------------ validation
    @field_validator("euler_convention")
    @classmethod
    def _known_convention(cls, v: str) -> str:
        if v not in tf.EULER_CONVENTIONS:
            raise ValueError(
                f"unknown Euler convention {v!r}; use one of {sorted(tf.EULER_CONVENTIONS)}"
            )
        return v

    @model_validator(mode="after")
    def _check_scene_graph(self) -> Project:
        _check_graph(self.frames, self.specs, self.elements)
        return self

    def _revalidate(self, undo: Callable[[], None]) -> None:
        """Re-check the whole project after an in-place change; on failure undo it."""
        try:
            _check_graph(self.frames, self.specs, self.elements)
        except ValueError:
            undo()
            raise

    @property
    def units(self) -> DisplayUnits:
        return DisplayUnits(self.display_length_unit, self.display_angle_unit)

    # ------------------------------------------------------------------ frames
    @classmethod
    def new(cls, name: str = "untitled", units: LengthUnit = "mm") -> Project:
        """Start an empty project. ``units`` is only how lengths are *shown*; storage is SI."""
        return cls(name=name, display_length_unit=units)

    def add_frame(
        self,
        name: str,
        role: Role | str = Role.NONE,
        parent: FrameRef | None = None,
        pose: Pose | None = None,
        *,
        xyz: Sequence[Number] | None = None,
        euler: Sequence[Number] | None = None,
        convention: str | None = None,
        world: bool = False,
        id: str | None = None,
    ) -> Frame:
        """Add a frame and return it.

        ``parent`` is a Frame, a frame id or name, or None (the world). Give the pose either as
        ``pose`` or as ``xyz`` (offset) and ``euler`` (angles in the project's Euler convention).
        With ``world=True`` they are world coordinates instead of relative to the parent.
        """
        try:
            parent_id = self.frame(parent).id if parent is not None else None
        except KeyError as e:
            raise ValueError(f"unknown parent {parent!r}: {e.args[0]}") from e
        local = self._pose_from(pose, xyz, euler, convention)
        if world:
            local = self.local_from_world(parent_id, local)
        extra = {"id": id} if id else {}
        frame = Frame(name=name, role=Role(role), parent_id=parent_id, pose=local, **extra)
        self.frames.append(frame)
        self._revalidate(lambda: self.frames.remove(frame))
        return frame

    def _pose_from(
        self,
        pose: Pose | None,
        xyz: Sequence[Number] | None,
        euler: Sequence[Number] | None,
        convention: str | None,
        base: Pose | None = None,
    ) -> Pose:
        if pose is not None:
            if xyz is not None or euler is not None:
                raise ValueError("give either pose, or xyz/euler, not both")
            return pose
        base = base or Pose()
        t = base.translation
        q = base.rotation
        if xyz is not None:
            if len(xyz) != 3:
                raise ValueError("xyz needs three values")
            x, y, z = (self._value(v, Kind.LENGTH) for v in xyz)
            t = (x, y, z)
        if euler is not None:
            if len(euler) != 3:
                raise ValueError("euler needs three angles")
            angles = [self._value(v, Kind.ANGLE) for v in euler]
            q = tf.from_euler(angles, convention or self.euler_convention)
        return Pose(translation=t, rotation=q)

    def _value(self, v: Number, kind: Kind) -> float:
        """SI number, or text with units (a bare number in text uses the display unit)."""
        if isinstance(v, str):
            return parse(v, kind, self.units)
        f = float(v)
        if not math.isfinite(f):
            raise ValueError(f"{v!r} is not a finite number")
        return f

    def frame(self, ref: FrameRef) -> Frame:
        """Find a frame by Frame object, id, or name (if no id matches)."""
        if isinstance(ref, Frame):
            ref = ref.id
        for f in self.frames:
            if f.id == ref:
                return f
        matches = [f for f in self.frames if f.name == ref]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            raise KeyError(f"no frame called {ref!r}")
        raise KeyError(f"{len(matches)} frames are called {ref!r}; use the id instead")

    def children(self, ref: FrameRef | None) -> list[Frame]:
        pid = self.frame(ref).id if ref is not None else None
        return [f for f in self.frames if f.parent_id == pid]

    def update_frame(
        self, ref: FrameRef, *, name: str | None = None, role: Role | str | None = None
    ) -> Frame:
        f = self.frame(ref)
        if name is not None:
            f.name = name
        if role is not None:
            f.role = Role(role)
        return f

    # ------------------------------------------------------------------ poses
    def world_pose(self, ref: FrameRef | None) -> Pose:
        """The frame's pose in world coordinates (computed from the chain of parents)."""
        if ref is None:
            return Pose()
        f = self.frame(ref)
        pose = f.pose
        pid = f.parent_id
        while pid is not None:
            parent = self.frame(pid)
            pose = tf.compose(parent.pose, pose)
            pid = parent.parent_id
        return pose

    def relative_pose(self, ref: FrameRef, seen_from: FrameRef | None) -> Pose:
        """Pose of ``ref`` expressed in frame ``seen_from`` (None = the world)."""
        return tf.relative(self.world_pose(seen_from), self.world_pose(ref))

    def local_from_world(self, parent: FrameRef | None, world: Pose) -> Pose:
        return tf.relative(self.world_pose(parent), world)

    def set_pose(self, ref: FrameRef, pose: Pose, *, world: bool = False) -> Frame:
        """Set a frame's pose, relative to its parent (default) or in world coordinates."""
        f = self.frame(ref)
        f.pose = self.local_from_world(f.parent_id, pose) if world else pose
        return f

    def move(
        self,
        ref: FrameRef,
        *,
        xyz: Sequence[Number] | None = None,
        euler: Sequence[Number] | None = None,
        convention: str | None = None,
        world: bool = False,
    ) -> Frame:
        """Change the offset and/or angles of a frame. Values not given stay as they are."""
        f = self.frame(ref)
        base = self.world_pose(f) if world else f.pose
        return self.set_pose(f, self._pose_from(None, xyz, euler, convention, base), world=world)

    def euler(self, ref: FrameRef, convention: str | None = None) -> tuple[float, float, float]:
        """The frame's angles relative to its parent, in radians."""
        return tf.to_euler(self.frame(ref).pose.rotation, convention or self.euler_convention)

    def reparent(self, ref: FrameRef, parent: FrameRef | None, *, keep_world: bool = True) -> Frame:
        """Attach a frame to another parent. By default it stays where it is in the world."""
        f = self.frame(ref)
        new_parent = self.frame(parent).id if parent is not None else None
        old_parent, old_pose = f.parent_id, f.pose
        world = self.world_pose(f)
        f.parent_id = new_parent

        def undo() -> None:
            f.parent_id, f.pose = old_parent, old_pose

        self._revalidate(undo)
        if keep_world:
            f.pose = self.local_from_world(new_parent, world)
        return f

    def remove_frame(self, ref: FrameRef) -> None:
        """Delete a frame. Its children move to its parent and keep their place in the world;
        specs attached to it and elements that end at it are deleted, and specs that used it as
        reference fall back to their own frame."""
        f = self.frame(ref)
        for child in self.children(f):
            self.reparent(child, f.parent_id, keep_world=True)
        self.specs = [s for s in self.specs if s.frame_id != f.id]
        self.elements = [e for e in self.elements if f.id not in (e.a_id, e.b_id)]
        for s in self.specs:
            if s.reference_frame_id == f.id:
                s.reference_frame_id = None
        self.frames.remove(f)

    # ------------------------------------------------------------------ dimensions
    def distance(self, a: FrameRef, b: FrameRef) -> float:
        return tf.distance(self.world_pose(a), self.world_pose(b))

    def angle(self, a: FrameRef, b: FrameRef) -> float:
        """Rotation angle (0…π) between the axes of two frames."""
        return tf.rotation_angle_between(self.world_pose(a), self.world_pose(b))

    def set_distance(self, a: FrameRef, b: FrameRef, value: Number) -> Frame:
        """Move frame ``b`` along the line from ``a`` so they are ``value`` apart. If they are
        at the same point, ``b`` moves along ``a``'s x axis."""
        d = self._value(value, Kind.LENGTH)
        if d < 0:
            raise ValueError("a distance can't be negative")
        pa, pb = self.world_pose(a), self.world_pose(b)
        v = [pb.translation[i] - pa.translation[i] for i in range(3)]
        n = math.sqrt(sum(c * c for c in v))
        u = [c / n for c in v] if n > 1e-12 else list(tf.rotate(pa.rotation, (1.0, 0.0, 0.0)))
        t = (
            pa.translation[0] + d * u[0],
            pa.translation[1] + d * u[1],
            pa.translation[2] + d * u[2],
        )
        return self.set_pose(b, Pose(translation=t, rotation=pb.rotation), world=True)

    def set_angle(self, a: FrameRef, b: FrameRef, value: Number) -> Frame:
        """Turn frame ``b`` (about its own origin) so its axes are ``value`` from ``a``'s, about
        the same axis as now (``a``'s z axis if they are currently aligned)."""
        ang = self._value(value, Kind.ANGLE)
        pa, pb = self.world_pose(a), self.world_pose(b)
        rel = tf.quat_mul(tf.quat_conj(pa.rotation), pb.rotation)
        axis, _ = tf.axis_angle(rel)
        q = tf.quat_mul(pa.rotation, tf.from_axis_angle(axis, ang))
        return self.set_pose(b, Pose(translation=pb.translation, rotation=q), world=True)

    # ------------------------------------------------------------------ specs
    def require(self, ref: FrameRef, *specs: S) -> list[S]:
        """Attach specs to a frame and return the attached copies."""
        f = self.frame(ref)
        added: list[S] = []
        for s in specs:
            data = s.model_dump()
            data["frame_id"] = f.id
            if any(x.id == data["id"] for x in self.specs):
                data.pop("id")  # attaching the same spec object twice gets a fresh id
            added.append(type(s).model_validate(data))
        self.specs.extend(added)  # type: ignore[arg-type]  # S is one of the Spec types

        def undo() -> None:
            for a in added:
                self.specs.remove(a)  # type: ignore[arg-type]

        self._revalidate(undo)
        return added

    def spec(self, spec_id: str) -> Spec:
        for s in self.specs:
            if s.id == spec_id:
                return s
        raise KeyError(f"no spec with id {spec_id!r}")

    def specs_of(self, ref: FrameRef) -> list[Spec]:
        fid = self.frame(ref).id
        return [s for s in self.specs if s.frame_id == fid]

    def update_spec(self, spec_id: str, **changes: Any) -> Spec:
        """Change fields of a spec (values SI). The result is checked as a whole."""
        old = self.spec(spec_id)
        new = spec_adapter.validate_python({**old.model_dump(), **changes})
        i = self.specs.index(old)
        self.specs[i] = new
        self._revalidate(lambda: self.specs.__setitem__(i, old))
        return new

    def remove_spec(self, spec_id: str) -> None:
        self.specs.remove(self.spec(spec_id))

    # ------------------------------------------------------------------ elements
    def add_element(self, element: ElementBase) -> Element:
        """Add a :class:`Wire` or :class:`Blade` (its ends given as frame ids)."""
        added = element_adapter.validate_python(element.model_dump())
        if any(e.id == added.id for e in self.elements):
            added = element_adapter.validate_python({**added.model_dump(), "id": new_id()})
        self.elements.append(added)
        self._revalidate(lambda: self.elements.remove(added))
        return added

    def _ends(self, a: FrameRef, b: FrameRef) -> dict[str, str]:
        try:
            return {"a_id": self.frame(a).id, "b_id": self.frame(b).id}
        except KeyError as e:
            raise ValueError(e.args[0]) from e

    def add_wire(
        self,
        a: FrameRef,
        b: FrameRef,
        *,
        name: str = "",
        diameter: Number | None = None,
        youngs: Number | None = None,
        poisson: float | None = None,
    ) -> Wire:
        """A wire from frame ``a`` (fixed side) to frame ``b`` (moving side). Sizes and the
        material are optional; without them it is an ideal constraint."""
        wire = Wire.model_validate(
            {
                "name": name,
                "diameter": self._optional(diameter, Kind.LENGTH),
                "youngs": self._optional(youngs, Kind.MODULUS),
                "poisson": poisson,
                **self._ends(a, b),
            }
        )
        return self.add_element(wire)  # type: ignore[return-value]

    def add_blade(
        self,
        a: FrameRef,
        b: FrameRef,
        *,
        width_axis: str = "y",
        name: str = "",
        width: Number | None = None,
        thickness: Number | None = None,
        youngs: Number | None = None,
        poisson: float | None = None,
    ) -> Blade:
        """A blade from frame ``a`` to frame ``b``, its width along ``a``'s ``width_axis``."""
        blade = Blade.model_validate(
            {
                "name": name,
                "width_axis": width_axis,
                "width": self._optional(width, Kind.LENGTH),
                "thickness": self._optional(thickness, Kind.LENGTH),
                "youngs": self._optional(youngs, Kind.MODULUS),
                "poisson": poisson,
                **self._ends(a, b),
            }
        )
        return self.add_element(blade)  # type: ignore[return-value]

    def _optional(self, v: Number | None, kind: Kind) -> float | None:
        return None if v is None else self._value(v, kind)

    def element(self, element_id: str) -> Element:
        for e in self.elements:
            if e.id == element_id:
                return e
        raise KeyError(f"no element with id {element_id!r}")

    def elements_at(self, ref: FrameRef) -> list[Element]:
        fid = self.frame(ref).id
        return [e for e in self.elements if fid in (e.a_id, e.b_id)]

    def update_element(self, element_id: str, **changes: Any) -> Element:
        """Change fields of an element (values SI). The result is checked as a whole."""
        old = self.element(element_id)
        new = element_adapter.validate_python({**old.model_dump(), **changes})
        i = self.elements.index(old)
        self.elements[i] = new
        self._revalidate(lambda: self.elements.__setitem__(i, old))
        return new

    def remove_element(self, element_id: str) -> None:
        self.elements.remove(self.element(element_id))

    # ------------------------------------------------------------------ files
    def to_json(self) -> str:
        return self.model_dump_json(indent=2) + "\n"

    @classmethod
    def from_json(cls, text: str) -> Project:
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise ProjectError(f"this is not a valid FlexSynth file (not JSON: {e})") from e
        if not isinstance(data, dict) or data.get("format") != FILE_FORMAT:
            raise ProjectError(
                "this is not a FlexSynth project file (missing 'format': 'flexsynth')"
            )
        version = data.get("schema_version")
        if not isinstance(version, int) or version < 1:
            raise ProjectError(f"unreadable schema_version {version!r}")
        if version > SCHEMA_VERSION:
            raise ProjectError(
                f"this file was saved by a newer FlexSynth (schema {version}); "
                f"this version reads up to schema {SCHEMA_VERSION}. Please update FlexSynth."
            )
        while version < SCHEMA_VERSION:
            data = _MIGRATIONS[version](data)
            version += 1
            data["schema_version"] = version
        try:
            return cls.model_validate(data)
        except ValidationError as e:
            raise ProjectError(f"the project file is damaged or inconsistent:\n{e}") from e

    def save(self, path: str | os.PathLike[str]) -> Path:
        """Save to ``path`` (adds ``.flexsynth`` if missing). Writes atomically, so a crash
        mid-save never leaves a half-written file. Returns the path written."""
        p = Path(path)
        if p.suffix != FILE_SUFFIX:
            p = p.with_name(p.name + FILE_SUFFIX)
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".flexsynth-", dir=p.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(self.to_json())
            os.replace(tmp, p)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        return p

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> Project:
        p = Path(path)
        try:
            text = p.read_text(encoding="utf-8")
        except FileNotFoundError as e:
            raise ProjectError(f"no such file: {p}") from e
        return cls.from_json(text)
