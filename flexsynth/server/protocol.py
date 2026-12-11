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


class CommandMsg(_Msg):
    """Run one command (see ``flexsynth.model.commands``). Values are SI.

    ``group``: consecutive commands with the same group merge into one undo step (one drag).
    """

    type: Literal["command"]
    command: dict[str, Any]
    group: str | None = Field(default=None, max_length=64)


FrameField = Literal["x", "y", "z", "a", "b", "c", "name", "role", "parent"]


class FrameEdit(_Msg):
    """A value typed into a frame card: offset x/y/z, Euler angles a/b/c (project convention),
    name, role or parent (a frame id, or "" for the world)."""

    type: Literal["frame.edit"]
    frame_id: str
    field: FrameField
    text: str = Field(max_length=200)


class DimensionEdit(_Msg):
    """A value typed into a dimension label: moves or turns frame ``b`` relative to ``a``."""

    type: Literal["dimension.edit"]
    a: str
    b: str
    kind: Literal["distance", "angle"]
    text: str = Field(max_length=200)


class SpecAdd(_Msg):
    type: Literal["spec.add"]
    frame_id: str
    kind: str


class SpecEdit(_Msg):
    """Change one field of a spec. Numbers with units come as ``text``; choices as ``value``."""

    type: Literal["spec.edit"]
    spec_id: str
    field: str
    text: str | None = Field(default=None, max_length=200)
    value: Any = None


class ElementAdd(_Msg):
    """Join two frames with a flexure: ``a`` stays put (ground side), ``b`` moves."""

    type: Literal["element.add"]
    kind: Literal["wire", "blade"]
    a: str
    b: str


class ElementEdit(_Msg):
    """Change one field of an element. Numbers with units come as ``text``; choices as ``value``."""

    type: Literal["element.edit"]
    element_id: str
    field: str
    text: str | None = Field(default=None, max_length=200)
    value: Any = None


class Measure(_Msg):
    """Ask for the distance and angle between two frames (answered with ``Measurement``)."""

    type: Literal["measure"]
    a: str
    b: str


class Undo(_Msg):
    type: Literal["undo"]


class Redo(_Msg):
    type: Literal["redo"]


ClientMessage = Annotated[
    Hello
    | ViewportStatus
    | Ping
    | ProjectGet
    | ProjectNew
    | ProjectSave
    | ProjectOpen
    | CommandMsg
    | FrameEdit
    | DimensionEdit
    | SpecAdd
    | SpecEdit
    | ElementAdd
    | ElementEdit
    | Measure
    | Undo
    | Redo,
    Field(discriminator="type"),
]
client_message: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)


# ----------------------------------------------------------------- server → client
class History(BaseModel):
    can_undo: bool = False
    can_redo: bool = False
    undo_label: str | None = None
    redo_label: str | None = None


class Welcome(_Msg):
    type: Literal["welcome"] = "welcome"
    app_version: str
    schema_version: int
    native_dialogs: bool
    project: dict[str, Any]
    path: str | None
    view: dict[str, Any] = Field(default_factory=dict)
    options: dict[str, Any] = Field(default_factory=dict)
    history: History = Field(default_factory=History)
    dirty: bool = False


class Pong(_Msg):
    type: Literal["pong"] = "pong"
    id: int


class Snapshot(_Msg):
    """The whole project plus what the viewport should show (computed in Python)."""

    type: Literal["project.snapshot"] = "project.snapshot"
    project: dict[str, Any]
    path: str | None
    dirty: bool
    view: dict[str, Any] = Field(default_factory=dict)
    history: History = Field(default_factory=History)


class Measurement(_Msg):
    type: Literal["measurement"] = "measurement"
    a: str
    b: str
    distance: str  # formatted in display units
    angle: str


class Notice(_Msg):
    type: Literal["notice"] = "notice"
    message: str


class Error(_Msg):
    type: Literal["error"] = "error"
    message: str
