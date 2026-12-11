"""The live editing session: the one project that the viewport shows, and how requests change it."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from flexsynth import __version__
from flexsynth.geometry import transforms as tf
from flexsynth.model import SCHEMA_VERSION, CommandStack, Pose, Project, ProjectError
from flexsynth.model import commands as C
from flexsynth.model.elements import element_type
from flexsynth.model.specs import spec_type
from flexsynth.server import protocol as P
from flexsynth.server import view
from flexsynth.units import Kind, format_value, parse, to_display


class Dialogs(Protocol):
    """Native file dialogs, provided by the desktop window. Absent in browser/headless mode."""

    def ask_open_path(self) -> str | None: ...
    def ask_save_path(self, suggested_name: str) -> str | None: ...


Send = Callable[[BaseModel], Any]


class Session:
    """Owns the current project. Every change is a command run through :attr:`stack`."""

    def __init__(self, project: Project | None = None, path: str | None = None) -> None:
        self.project = project or Project.new()
        self.path: str | None = path
        self.stack = CommandStack()
        self.dialogs: Dialogs | None = None
        #: Set when a viewport has connected and said hello (used by the window smoke test).
        self.viewport_ready = threading.Event()
        #: What the last viewport reported about 3D support (None until a viewport says hello).
        self.viewport_webgl2: bool | None = None
        #: The viewport's drawing report, and an event set when it arrives.
        self.viewport_status: P.ViewportStatus | None = None
        self.viewport_status_ready = threading.Event()
        self._clients: set[Send] = set()

    # ------------------------------------------------------------- clients
    def add_client(self, send: Send) -> None:
        self._clients.add(send)

    def remove_client(self, send: Send) -> None:
        self._clients.discard(send)

    @property
    def dirty(self) -> bool:
        """True if there are changes since the project was opened, created or saved."""
        return self.stack.dirty

    def history(self) -> P.History:
        st = self.stack
        return P.History(
            can_undo=st.can_undo,
            can_redo=st.can_redo,
            undo_label=st.undo_label,
            redo_label=st.redo_label,
        )

    def snapshot(self, req: int | None = None) -> P.Snapshot:
        return P.Snapshot(
            req=req,
            project=self.project.model_dump(mode="json"),
            path=self.path,
            dirty=self.dirty,
            view=view.project_view(self.project),
            history=self.history(),
        )

    def replace_project(self, project: Project, path: str | None) -> None:
        """Switch to another project (new or opened): the undo history starts again."""
        self.project, self.path = project, path
        self.stack.clear()

    def run(self, command: Any, group: str | None = None) -> None:
        """Run one command; on error the project is unchanged and the error propagates."""
        self.project = self.stack.execute(self.project, command, group)

    async def broadcast_snapshot(self, req: int | None = None) -> None:
        msg = self.snapshot(req)
        for send in list(self._clients):
            await send(msg)

    # ------------------------------------------------------------- requests
    async def handle(self, raw: Any, send: Send) -> None:
        """Validate one incoming message and answer it. Never raises: errors become replies."""
        try:
            msg = P.client_message.validate_python(raw)
        except ValidationError as e:
            req = raw.get("req") if isinstance(raw, dict) else None
            await send(
                P.Error(req=req if isinstance(req, int) else None, message=f"bad message: {e}")
            )
            return
        try:
            await self._dispatch(msg, send)
        except ProjectError as e:
            await send(P.Error(req=msg.req, message=str(e)))
        except OSError as e:
            await send(P.Error(req=msg.req, message=f"file error: {e}"))
        except ValueError as e:  # a rejected edit: say why, and resend the unchanged state
            await send(P.Error(req=msg.req, message=_friendly(e)))
            await send(self.snapshot(msg.req))

    async def _dispatch(self, msg: Any, send: Send) -> None:
        match msg:
            case P.Hello():
                await send(
                    P.Welcome(
                        req=msg.req,
                        app_version=__version__,
                        schema_version=SCHEMA_VERSION,
                        native_dialogs=self.dialogs is not None,
                        project=self.project.model_dump(mode="json"),
                        path=self.path,
                        view=view.project_view(self.project),
                        options=view.options(),
                        history=self.history(),
                        dirty=self.dirty,
                    )
                )
                self.viewport_webgl2 = msg.webgl2
                self.viewport_ready.set()
            case P.ViewportStatus():
                self.viewport_status = msg
                self.viewport_webgl2 = msg.webgl2
                self.viewport_status_ready.set()
            case P.Ping():
                await send(P.Pong(req=msg.req, id=msg.id))
            case P.ProjectGet():
                await send(self.snapshot(msg.req))
            case P.ProjectNew():
                self.replace_project(Project.new(msg.name), None)
                await self.broadcast_snapshot(msg.req)
            case P.CommandMsg():
                self.run(msg.command, msg.group)
                await self.broadcast_snapshot(msg.req)
            case P.FrameEdit():
                self.run(self._frame_edit(msg))
                await self.broadcast_snapshot(msg.req)
            case P.DimensionEdit():
                if msg.kind == "distance":
                    d = parse(msg.text, Kind.LENGTH, self.project.units)
                    self.run(C.SetDistance(a=msg.a, b=msg.b, value=d))
                else:
                    a = parse(msg.text, Kind.ANGLE, self.project.units)
                    self.run(C.SetAngle(a=msg.a, b=msg.b, value=a))
                await self.broadcast_snapshot(msg.req)
            case P.SpecAdd():
                spec = spec_type(msg.kind)(frame_id=msg.frame_id)
                self.run(C.AddSpec(spec=spec))  # type: ignore[arg-type]
                await self.broadcast_snapshot(msg.req)
            case P.SpecEdit():
                self.run(self._spec_edit(msg))
                await self.broadcast_snapshot(msg.req)
            case P.ElementAdd():
                cls = element_type(msg.kind)
                self.run(C.AddElement(element=cls(a_id=msg.a, b_id=msg.b)))  # type: ignore[arg-type]
                await self.broadcast_snapshot(msg.req)
            case P.ElementEdit():
                self.run(self._element_edit(msg))
                await self.broadcast_snapshot(msg.req)
            case P.Measure():
                proj = self.project
                await send(
                    P.Measurement(
                        req=msg.req,
                        a=msg.a,
                        b=msg.b,
                        distance=format_value(
                            proj.distance(msg.a, msg.b), Kind.LENGTH, proj.units, 4
                        ),
                        angle=format_value(proj.angle(msg.a, msg.b), Kind.ANGLE, proj.units, 4),
                    )
                )
            case P.Undo():
                if (p := self.stack.undo()) is not None:
                    self.project = p
                await self.broadcast_snapshot(msg.req)
            case P.Redo():
                if (p := self.stack.redo()) is not None:
                    self.project = p
                await self.broadcast_snapshot(msg.req)
            case P.ProjectSave():
                path = msg.path or (None if msg.save_as else self.path)
                if path is None:
                    path = await self._ask(lambda d: d.ask_save_path(self.project.name), msg, send)
                    if path is None:
                        return
                written = await asyncio.to_thread(self.project.save, path)
                self.path = str(written)
                self.stack.mark_saved()
                await send(P.Notice(req=msg.req, message=f"Saved {Path(written).name}"))
                await self.broadcast_snapshot(msg.req)
            case P.ProjectOpen():
                path = msg.path or await self._ask(lambda d: d.ask_open_path(), msg, send)
                if path is None:
                    return
                self.replace_project(await asyncio.to_thread(Project.load, path), str(path))
                await send(P.Notice(req=msg.req, message=f"Opened {Path(path).name}"))
                await self.broadcast_snapshot(msg.req)

    # ------------------------------------------------------------- typed edits → commands
    def _frame_edit(self, msg: P.FrameEdit) -> Any:
        p = self.project
        f = p.frame(msg.frame_id)
        text = msg.text.strip()
        if msg.field in ("x", "y", "z"):
            t = list(f.pose.translation)
            t["xyz".index(msg.field)] = parse(text, Kind.LENGTH, p.units)
            pose = Pose(translation=(t[0], t[1], t[2]), rotation=f.pose.rotation)
            return C.SetPose(frame_id=f.id, pose=pose)
        if msg.field in ("a", "b", "c"):
            angles = list(tf.to_euler(f.pose.rotation, p.euler_convention))
            angles["abc".index(msg.field)] = parse(text, Kind.ANGLE, p.units)
            q = tf.from_euler(angles, p.euler_convention)
            return C.SetPose(frame_id=f.id, pose=Pose(translation=f.pose.translation, rotation=q))
        if msg.field == "name":
            if not text:
                raise ValueError("a frame needs a name")
            return C.UpdateFrame(frame_id=f.id, name=text)
        if msg.field == "role":
            return C.UpdateFrame(frame_id=f.id, role=text)  # type: ignore[arg-type]
        return C.Reparent(frame_id=f.id, parent_id=text or None)

    def _spec_edit(self, msg: P.SpecEdit) -> Any:
        p = self.project
        s = p.spec(msg.spec_id)
        if msg.field not in type(s).model_fields or msg.field in ("id", "kind", "frame_id"):
            raise ValueError(f"a {s.title} spec has no editable field {msg.field!r}")
        kind = view.quantity_kind(s, view._ui_kind(s, msg.field))
        if kind is not None:
            if msg.text is None:
                raise ValueError("please type a value")
            return C.UpdateSpec(spec_id=s.id, changes={msg.field: parse(msg.text, kind, p.units)})
        changes: dict[str, Any] = {msg.field: msg.value}
        if msg.field == "dof":  # keep the shown numbers when switching length ↔ angle
            new = s.model_copy(update={"dof": msg.value})
            for name in type(s).model_fields:
                old_k = view.quantity_kind(s, view._ui_kind(s, name))
                new_k = view.quantity_kind(new, view._ui_kind(s, name))
                if old_k and new_k and old_k != new_k:
                    shown = to_display(getattr(s, name), old_k, p.units)
                    changes[name] = parse(repr(shown), new_k, p.units)
        if msg.field == "reference_frame_id" and msg.value == "":
            changes[msg.field] = None
        return C.UpdateSpec(spec_id=s.id, changes=changes)

    def _element_edit(self, msg: P.ElementEdit) -> Any:
        p = self.project
        e = p.element(msg.element_id)
        fields = type(e).model_fields
        if msg.field not in fields or msg.field in ("id", "kind"):
            raise ValueError(f"a {e.title.lower()} has no editable field {msg.field!r}")
        extra = fields[msg.field].json_schema_extra
        ui = extra.get("ui", {}) if isinstance(extra, dict) else {}
        try:
            kind: Kind | None = Kind(str(ui.get("kind", ""))) if isinstance(ui, dict) else None
        except ValueError:
            kind = None
        if kind is not None:
            text = (msg.text or "").strip()
            # An empty box clears an optional size or material value.
            value = None if text == "" else parse(text, kind, p.units)
            return C.UpdateElement(element_id=e.id, changes={msg.field: value})
        return C.UpdateElement(element_id=e.id, changes={msg.field: msg.value})

    async def _ask(self, fn: Callable[[Dialogs], str | None], msg: Any, send: Send) -> str | None:
        if self.dialogs is None:
            await send(P.Error(req=msg.req, message="no file dialog here: please give a path"))
            return None
        dialogs = self.dialogs
        path = await asyncio.to_thread(fn, dialogs)
        if path is None:
            await send(P.Notice(req=msg.req, message="Cancelled"))
        return path


def _friendly(e: ValueError) -> str:
    """One short sentence for the viewport, rather than a full validation report."""
    if isinstance(e, ValidationError):
        first = e.errors()[0]
        where = ".".join(str(x) for x in first.get("loc", ()) if not isinstance(x, int))
        msg = str(first.get("msg", e)).removeprefix("Value error, ")
        return f"{where}: {msg}" if where else msg
    return str(e)
