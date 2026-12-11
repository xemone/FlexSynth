"""Commands: every change to a project, as a small serialisable object, with undo and redo.

The viewport, scripts and (later) plugins all change a project by running a command through a
:class:`CommandStack`. A command is applied to a *copy* of the project; if it fails, the
project is untouched. The stack keeps the project before and after each command, so undo and
redo are exact. Consecutive commands sent with the same ``group`` (for example every step of
one gizmo drag) merge into a single undo step.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import count
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from flexsynth.model.elements import Element
from flexsynth.model.frames import Pose, Role, new_id
from flexsynth.model.project import Project
from flexsynth.model.specs import Spec, spec_adapter
from flexsynth.units import AngleUnit, LengthUnit


class _Cmd(BaseModel):
    model_config = ConfigDict(extra="forbid")

    def apply(self, p: Project) -> None:  # pragma: no cover - overridden
        raise NotImplementedError

    def label(self, p: Project) -> str:  # pragma: no cover - overridden
        return "change"


def _name(p: Project, frame_id: str) -> str:
    try:
        return repr(p.frame(frame_id).name)
    except KeyError:
        return "frame"


class AddFrame(_Cmd):
    kind: Literal["add_frame"] = "add_frame"
    id: str = Field(default_factory=new_id)
    name: str
    role: Role = Role.NONE
    parent_id: str | None = None
    pose: Pose = Field(default_factory=Pose)
    world: bool = False  # pose is in world coordinates

    def apply(self, p: Project) -> None:
        p.add_frame(self.name, self.role, self.parent_id, self.pose, world=self.world, id=self.id)

    def label(self, p: Project) -> str:
        return f"add frame {self.name!r}"


class RemoveFrame(_Cmd):
    kind: Literal["remove_frame"] = "remove_frame"
    frame_id: str

    def apply(self, p: Project) -> None:
        p.remove_frame(self.frame_id)

    def label(self, p: Project) -> str:
        return f"delete {_name(p, self.frame_id)}"


class UpdateFrame(_Cmd):
    kind: Literal["update_frame"] = "update_frame"
    frame_id: str
    name: str | None = None
    role: Role | None = None

    def apply(self, p: Project) -> None:
        p.update_frame(self.frame_id, name=self.name, role=self.role)

    def label(self, p: Project) -> str:
        if self.name is not None:
            return f"rename {_name(p, self.frame_id)}"
        return f"set role of {_name(p, self.frame_id)}"


class SetPose(_Cmd):
    kind: Literal["set_pose"] = "set_pose"
    frame_id: str
    pose: Pose
    world: bool = False

    def apply(self, p: Project) -> None:
        p.set_pose(self.frame_id, self.pose, world=self.world)

    def label(self, p: Project) -> str:
        return f"move {_name(p, self.frame_id)}"


class Reparent(_Cmd):
    kind: Literal["reparent"] = "reparent"
    frame_id: str
    parent_id: str | None
    keep_world: bool = True

    def apply(self, p: Project) -> None:
        p.reparent(self.frame_id, self.parent_id, keep_world=self.keep_world)

    def label(self, p: Project) -> str:
        return f"change parent of {_name(p, self.frame_id)}"


class SetDistance(_Cmd):
    kind: Literal["set_distance"] = "set_distance"
    a: str
    b: str
    value: float = Field(ge=0)

    def apply(self, p: Project) -> None:
        p.set_distance(self.a, self.b, self.value)

    def label(self, p: Project) -> str:
        return f"set distance to {_name(p, self.b)}"


class SetAngle(_Cmd):
    kind: Literal["set_angle"] = "set_angle"
    a: str
    b: str
    value: float

    def apply(self, p: Project) -> None:
        p.set_angle(self.a, self.b, self.value)

    def label(self, p: Project) -> str:
        return f"set angle of {_name(p, self.b)}"


class AddSpec(_Cmd):
    kind: Literal["add_spec"] = "add_spec"
    spec: Spec

    def apply(self, p: Project) -> None:
        if not self.spec.frame_id:
            raise ValueError("the spec needs a frame")
        p.specs.append(spec_adapter.validate_python(self.spec.model_dump()))

    def label(self, p: Project) -> str:
        return f"add {self.spec.title.lower()} spec"


class UpdateSpec(_Cmd):
    kind: Literal["update_spec"] = "update_spec"
    spec_id: str
    changes: dict[str, Any]

    def apply(self, p: Project) -> None:
        p.update_spec(self.spec_id, **self.changes)

    def label(self, p: Project) -> str:
        try:
            return f"edit {p.spec(self.spec_id).title.lower()} spec"
        except KeyError:
            return "edit spec"


class RemoveSpec(_Cmd):
    kind: Literal["remove_spec"] = "remove_spec"
    spec_id: str

    def apply(self, p: Project) -> None:
        p.remove_spec(self.spec_id)

    def label(self, p: Project) -> str:
        try:
            return f"delete {p.spec(self.spec_id).title.lower()} spec"
        except KeyError:
            return "delete spec"


class AddElement(_Cmd):
    kind: Literal["add_element"] = "add_element"
    element: Element

    def apply(self, p: Project) -> None:
        p.add_element(self.element)

    def label(self, p: Project) -> str:
        return f"add {self.element.title.lower()}"


class UpdateElement(_Cmd):
    kind: Literal["update_element"] = "update_element"
    element_id: str
    changes: dict[str, Any]

    def apply(self, p: Project) -> None:
        p.update_element(self.element_id, **self.changes)

    def label(self, p: Project) -> str:
        try:
            return f"edit {p.element(self.element_id).label()}"
        except KeyError:
            return "edit flexure"


class RemoveElement(_Cmd):
    kind: Literal["remove_element"] = "remove_element"
    element_id: str

    def apply(self, p: Project) -> None:
        p.remove_element(self.element_id)

    def label(self, p: Project) -> str:
        try:
            return f"delete {p.element(self.element_id).label()}"
        except KeyError:
            return "delete flexure"


class SetSettings(_Cmd):
    kind: Literal["set_settings"] = "set_settings"
    name: str | None = None
    display_length_unit: LengthUnit | None = None
    display_angle_unit: AngleUnit | None = None
    euler_convention: str | None = None

    def apply(self, p: Project) -> None:
        for field in ("name", "display_length_unit", "display_angle_unit", "euler_convention"):
            v = getattr(self, field)
            if v is not None:
                setattr(p, field, v)

    def label(self, p: Project) -> str:
        return "rename project" if self.name is not None else "change display settings"


Command = Annotated[
    AddFrame
    | RemoveFrame
    | UpdateFrame
    | SetPose
    | Reparent
    | SetDistance
    | SetAngle
    | AddSpec
    | UpdateSpec
    | RemoveSpec
    | AddElement
    | UpdateElement
    | RemoveElement
    | SetSettings,
    Field(discriminator="kind"),
]
command_adapter: TypeAdapter[Command] = TypeAdapter(Command)

_versions = count(1)


@dataclass
class _Entry:
    label: str
    before: Project
    after: Project
    group: str | None
    version: int  # identifies the state after this entry (for the "unsaved changes" mark)


class CommandStack:
    """Undo/redo history. Holds at most ``limit`` steps; the oldest are dropped first."""

    def __init__(self, limit: int = 200) -> None:
        self.limit = limit
        self._undo: list[_Entry] = []
        self._redo: list[_Entry] = []
        self._saved_version = 0

    # ------------------------------------------------------------------ running commands
    def execute(self, project: Project, command: Any, group: str | None = None) -> Project:
        """Apply ``command`` to a copy of ``project`` and return the new project. On error
        the exception propagates and nothing changes."""
        cmd = command if isinstance(command, _Cmd) else command_adapter.validate_python(command)
        work = project.model_copy(deep=True)
        try:
            cmd.apply(work)
        except KeyError as e:  # unknown frame or spec id
            raise ValueError(str(e.args[0]) if e.args else "not found") from e
        work = Project.model_validate(work.model_dump())  # full re-check of the result
        if work.model_dump() == project.model_dump():
            return work  # nothing changed: no undo step
        label = cmd.label(project)
        top = self._undo[-1] if self._undo else None
        if group is not None and top is not None and top.group == group and not self._redo:
            top.after, top.version = work, next(_versions)
        else:
            self._undo.append(_Entry(label, project, work, group, next(_versions)))
            del self._undo[: -self.limit]
        self._redo.clear()
        return work.model_copy(deep=True)

    def undo(self) -> Project | None:
        if not self._undo:
            return None
        e = self._undo.pop()
        self._redo.append(e)
        return e.before.model_copy(deep=True)

    def redo(self) -> Project | None:
        if not self._redo:
            return None
        e = self._redo.pop()
        self._undo.append(e)
        return e.after.model_copy(deep=True)

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()
        self._saved_version = 0

    # ------------------------------------------------------------------ state
    @property
    def version(self) -> int:
        return self._undo[-1].version if self._undo else 0

    def mark_saved(self) -> None:
        self._saved_version = self.version

    @property
    def dirty(self) -> bool:
        """True if the project differs from the last saved (or opened) state."""
        return self.version != self._saved_version

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    @property
    def undo_label(self) -> str | None:
        return self._undo[-1].label if self._undo else None

    @property
    def redo_label(self) -> str | None:
        return self._redo[-1].label if self._redo else None
