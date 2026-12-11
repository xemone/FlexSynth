"""Screw theory: twists, wrenches, freedom and constraint spaces, 6×6 stiffness.

Pure maths on numpy arrays; never imports the server or GUI code.
"""

from flexsynth.screw.algebra import (
    DELTA,
    ScrewAxis,
    adjoint,
    adjoint_inverse,
    axis_of,
    free_vector,
    hat,
    line,
    reciprocal,
    rotation_matrix,
)
from flexsynth.screw.spaces import ConstraintReport, ScrewSystem, diagnose, length_scale_of
from flexsynth.screw.stiffness import (
    EigenScrew,
    compliance_to_parent,
    eigen_screws,
    parallel,
    series,
    stiffness_to_parent,
)

__all__ = [
    "DELTA",
    "ConstraintReport",
    "EigenScrew",
    "ScrewAxis",
    "ScrewSystem",
    "adjoint",
    "adjoint_inverse",
    "axis_of",
    "compliance_to_parent",
    "diagnose",
    "eigen_screws",
    "free_vector",
    "hat",
    "length_scale_of",
    "line",
    "parallel",
    "reciprocal",
    "rotation_matrix",
    "series",
    "stiffness_to_parent",
]
