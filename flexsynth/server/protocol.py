"""Messages exchanged between the Python engine and the 3D viewport over the WebSocket.

Every message is a JSON object with a ``"type"`` field. Requests may carry ``"req"`` (any
number the client chooses); the reply echoes it so the client can match answers to questions.
The viewport only *asks*; Python owns the project and answers with snapshots.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter


class _Msg(BaseModel):
    model_config = ConfigDict(extra="forbid")
    req: int | None = None


# ----------------------------------------------------------------- client → server
class Hello(_Msg):
    type: Literal["hello"]
    client: str = "viewport"
    client_version: str = ""
    #: Whether the viewport can draw 3D (WebGL2). None if the client didn't say.
    webgl2: bool | None = None


class ViewportStatus(_Msg):
    """What the viewport found when it tried to draw (sent once, after the first frames).

    The viewport only reports facts; Python decides what they mean (see ``server/smoke.py``).
    """

    type: Literal["viewport.status"]
    webgl2: bool
    drawn_pixels: int = Field(ge=0)  # pixels that differ from the background after rendering
    total_pixels: int = Field(ge=0)
    gl_renderer: str = ""  # e.g. "ANGLE (..., SwiftShader ...)" or a real GPU name
    gl_vendor: str = ""


class Ping(_Msg):
    type: Literal["ping"]
    id: int


class ProjectGet(_Msg):
    type: Literal["project.get"]


class ProjectNew(_Msg):
    type: Literal["project.new"]
    name: str = Field(default="untitled", min_length=1, max_length=200)


class ProjectSave(_Msg):
    """Save. ``path`` omitted: reuse the current path, or ask with a native dialog."""

    type: Literal["project.save"]
    path: str | None = None
    save_as: bool = False


class ProjectOpen(_Msg):
    """Open. ``path`` omitted: ask with a native dialog."""

    type: Literal["project.open"]
    path: str | None = None


ClientMessage = Annotated[
    Hello | ViewportStatus | Ping | ProjectGet | ProjectNew | ProjectSave | ProjectOpen,
    Field(discriminator="type"),
]
client_message: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)


# ----------------------------------------------------------------- server → client
class Welcome(_Msg):
    type: Literal["welcome"] = "welcome"
    app_version: str
    schema_version: int
    native_dialogs: bool
    project: dict[str, Any]
    path: str | None


class Pong(_Msg):
    type: Literal["pong"] = "pong"
    id: int


class Snapshot(_Msg):
    type: Literal["project.snapshot"] = "project.snapshot"
    project: dict[str, Any]
    path: str | None
    dirty: bool


class Notice(_Msg):
    type: Literal["notice"] = "notice"
    message: str


class Error(_Msg):
    type: Literal["error"] = "error"
    message: str
