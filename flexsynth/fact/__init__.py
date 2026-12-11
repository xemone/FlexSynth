"""FACT (freedom and constraint topologies): flexure elements as constraints and springs.

Builds on :mod:`flexsynth.screw`. Never imports the server or GUI code.
"""

from flexsynth.fact.elements import (
    MIN_SLENDERNESS,
    Section,
    beam_warnings,
    blade_axes,
    blade_constraints,
    cantilever_compliance,
    shear_modulus,
    wire_constraints,
)

__all__ = [
    "MIN_SLENDERNESS",
    "Section",
    "beam_warnings",
    "blade_axes",
    "blade_constraints",
    "cantilever_compliance",
    "shear_modulus",
    "wire_constraints",
]
