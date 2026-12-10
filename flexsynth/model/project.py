"""The Project: the whole design, and how it is saved to and loaded from ``.flexsynth`` files.

A ``.flexsynth`` file is plain JSON (readable in any text editor)::

    {"format": "flexsynth", "schema_version": 1, "name": "...", "frames": [...]}

When the file layout changes, ``SCHEMA_VERSION`` goes up and a function is added to
``_MIGRATIONS`` that upgrades the previous layout, so old files keep opening.
"""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from flexsynth.model.frames import Frame, Pose, Role

SCHEMA_VERSION = 1
FILE_FORMAT = "flexsynth"
FILE_SUFFIX = ".flexsynth"

# _MIGRATIONS[n] upgrades a file dict from schema n to schema n + 1.
_MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}


class ProjectError(Exception):
    """A project could not be loaded or is inconsistent. The message says why, in plain words."""


class Project(BaseModel):
    """A FlexSynth design. Holds frames now; specs, elements, analyses and variants come later."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    format: Literal["flexsynth"] = "flexsynth"
    schema_version: int = SCHEMA_VERSION
    name: str = Field(default="untitled", min_length=1, max_length=200)
    display_length_unit: Literal["mm", "m", "um", "in"] = "mm"
    frames: list[Frame] = Field(default_factory=list)

    # ------------------------------------------------------------------ validation
    @model_validator(mode="after")
    def _check_scene_graph(self) -> Project:
        ids = [f.id for f in self.frames]
        if len(ids) != len(set(ids)):
            dupes = sorted({i for i in ids if ids.count(i) > 1})
            raise ValueError(f"frame ids must be unique; repeated: {dupes}")
        by_id = {f.id: f for f in self.frames}
        for f in self.frames:
            if f.parent_id is not None and f.parent_id not in by_id:
                raise ValueError(f"frame {f.name!r} has an unknown parent id {f.parent_id!r}")
        for f in self.frames:  # no cycles: walking up the parents must end at a root
            seen = {f.id}
            p = f.parent_id
            while p is not None:
                if p in seen:
                    raise ValueError(f"frame {f.name!r} is part of a parent cycle")
                seen.add(p)
                p = by_id[p].parent_id
        return self

    # ------------------------------------------------------------------ friendly API
    @classmethod
    def new(cls, name: str = "untitled", units: Literal["mm", "m", "um", "in"] = "mm") -> Project:
        """Start an empty project. ``units`` is only how lengths are *shown*; storage is SI."""
        return cls(name=name, display_length_unit=units)

    def add_frame(
        self,
        name: str,
        role: Role | str = Role.NONE,
        parent: Frame | str | None = None,
        pose: Pose | None = None,
    ) -> Frame:
        """Add a frame and return it. ``parent`` may be a Frame, a frame id, or None (world)."""
        parent_id = parent.id if isinstance(parent, Frame) else parent
        frame = Frame(name=name, role=Role(role), parent_id=parent_id, pose=pose or Pose())
        self._set_frames([*self.frames, frame])
        return frame

    def _set_frames(self, frames: list[Frame]) -> None:
        """Replace the frame list, re-checking the scene graph. If the check fails, the project
        is left exactly as it was (pydantic would otherwise keep the rejected value)."""
        old = self.frames
        try:
            self.frames = frames
        except ValueError:
            self.__dict__["frames"] = old
            raise

    def frame(self, name_or_id: str) -> Frame:
        """Find a frame by id, or by name if no id matches."""
        for f in self.frames:
            if f.id == name_or_id:
                return f
        matches = [f for f in self.frames if f.name == name_or_id]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            raise KeyError(f"no frame called {name_or_id!r}")
        raise KeyError(f"{len(matches)} frames are called {name_or_id!r}; use the id instead")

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
