"""The live editing session: the one project that the viewport shows, and how requests change it."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

from flexsynth import __version__
from flexsynth.model import SCHEMA_VERSION, Project, ProjectError
from flexsynth.server import protocol as P


class Dialogs(Protocol):
    """Native file dialogs, provided by the desktop window. Absent in browser/headless mode."""

    def ask_open_path(self) -> str | None: ...
    def ask_save_path(self, suggested_name: str) -> str | None: ...


Send = Callable[[BaseModel], Any]


class Session:
    """Owns the current project. All changes go through :meth:`handle` (and, later, commands)."""

    def __init__(self, project: Project | None = None, path: str | None = None) -> None:
        self.project = project or Project.new()
        self.path: str | None = path
        self.dirty = False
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

    def snapshot(self, req: int | None = None) -> P.Snapshot:
        return P.Snapshot(
            req=req, project=self.project.model_dump(mode="json"), path=self.path, dirty=self.dirty
        )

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
                self.project, self.path, self.dirty = Project.new(msg.name), None, False
                await self.broadcast_snapshot(msg.req)
            case P.ProjectSave():
                path = msg.path or (None if msg.save_as else self.path)
                if path is None:
                    path = await self._ask(lambda d: d.ask_save_path(self.project.name), msg, send)
                    if path is None:
                        return
                written = await asyncio.to_thread(self.project.save, path)
                self.path, self.dirty = str(written), False
                await send(P.Notice(req=msg.req, message=f"Saved {Path(written).name}"))
                await self.broadcast_snapshot(msg.req)
            case P.ProjectOpen():
                path = msg.path or await self._ask(lambda d: d.ask_open_path(), msg, send)
                if path is None:
                    return
                self.project = await asyncio.to_thread(Project.load, path)
                self.path, self.dirty = str(path), False
                await send(P.Notice(req=msg.req, message=f"Opened {Path(path).name}"))
                await self.broadcast_snapshot(msg.req)

    async def _ask(self, fn: Callable[[Dialogs], str | None], msg: Any, send: Send) -> str | None:
        if self.dialogs is None:
            await send(P.Error(req=msg.req, message="no file dialog here: please give a path"))
            return None
        dialogs = self.dialogs
        path = await asyncio.to_thread(fn, dialogs)
        if path is None:
            await send(P.Notice(req=msg.req, message="Cancelled"))
        return path
