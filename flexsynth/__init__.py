"""FlexSynth: design, synthesize, analyse and export compliant mechanisms.

Quick start (Python)::

    from flexsynth import Project

    p = Project.new("my_first_mechanism")
    p.save("my_first_mechanism.flexsynth")
    same = Project.load("my_first_mechanism.flexsynth")

Launch the app with ``python -m flexsynth`` (on Windows: ``py -m flexsynth``).
"""

__version__ = "0.2.0"

from flexsynth import units
from flexsynth.model import Blade, Frame, Pose, Project, Role, Wire, specs

__all__ = ["Blade", "Frame", "Pose", "Project", "Role", "Wire", "__version__", "specs", "units"]
