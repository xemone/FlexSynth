"""The FlexSynth data model: everything a project contains, as validated pydantic objects.

All values are stored in SI units (metres, radians). See CLAUDE.md for the conventions.
"""

from flexsynth.model import specs
from flexsynth.model.commands import Command, CommandStack, command_adapter
from flexsynth.model.frames import Frame, Pose, Role
from flexsynth.model.project import SCHEMA_VERSION, Project, ProjectError

__all__ = [
    "SCHEMA_VERSION",
    "Command",
    "CommandStack",
    "Frame",
    "Pose",
    "Project",
    "ProjectError",
    "Role",
    "command_adapter",
    "specs",
]
