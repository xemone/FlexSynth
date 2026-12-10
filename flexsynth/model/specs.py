"""Behaviour specs: what the user asks of a frame (brief §4).

A spec is attached to one frame and is stated relative to a reference frame (by default the
frame itself). Values are SI. Each spec will later be *evaluated* against a candidate design
and return a normalised residual (met / near / violated); in M1 nothing can be evaluated yet,
so every spec shows as "not evaluated".

M1 provides the spec types needed to describe a flexure stage. More types (force-displacement
curves, paths, transmission, multistability, envelope, manufacturing) are added with the
milestones that can evaluate them.

In Python, write values with unit constants::

    from flexsynth import specs
    from flexsynth.units import mm
    p.require(stage, specs.Freedom(translations=["x", "y"]))
    p.require(stage, *specs.ranges(x=(-0.5 * mm, 0.5 * mm), y=(-0.5 * mm, 0.5 * mm)))
"""

from __future__ import annotations

from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator

from flexsynth.model.frames import new_id
from flexsynth.units import DisplayUnits, Kind, format_value

Axis = Literal["x", "y", "z"]
Dof = Literal["x", "y", "z", "rx", "ry", "rz"]
DOFS: tuple[Dof, ...] = ("x", "y", "z", "rx", "ry", "rz")
SpecStatus = Literal["unevaluated", "met", "near", "violated"]


def is_rotation(dof: str) -> bool:
    return dof.startswith("r")


def _ui(label: str, kind: str, **extra: Any) -> Any:
    """Field metadata for the viewport's auto-generated spec card."""
    return {"ui": {"label": label, "kind": kind, **extra}}


class SpecBase(BaseModel):
    """Common fields. ``frame_id`` is filled in when the spec is attached with ``require``."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    title: ClassVar[str] = "Spec"
    description: ClassVar[str] = ""

    id: str = Field(default_factory=new_id, min_length=1, max_length=64)
    frame_id: str = ""
    reference_frame_id: str | None = Field(
        default=None, json_schema_extra=_ui("Relative to", "frame")
    )
    note: str = Field(default="", max_length=500, json_schema_extra=_ui("Note", "text"))

    def summary(self, units: DisplayUnits) -> str:  # pragma: no cover - overridden
        return self.title


class Freedom(SpecBase):
    """The motions the frame should have; everything else is to be constrained."""

    title: ClassVar[str] = "Freedom"
    description: ClassVar[str] = "Directions the frame may move; all others are constrained."
    kind: Literal["freedom"] = "freedom"
    translations: list[Axis] = Field(
        default_factory=list, json_schema_extra=_ui("Translations", "axes")
    )
    rotations: list[Axis] = Field(default_factory=list, json_schema_extra=_ui("Rotations", "axes"))

    @field_validator("translations", "rotations")
    @classmethod
    def _unique_sorted(cls, v: list[Axis]) -> list[Axis]:
        return sorted(set(v))

    @property
    def dof_count(self) -> int:
        return len(self.translations) + len(self.rotations)

    def summary(self, units: DisplayUnits) -> str:
        parts = [f"T{a}" for a in self.translations] + [f"R{a}" for a in self.rotations]
        return f"{self.dof_count} DOF: {' '.join(parts) or 'none (fully constrained)'}"


class Range(SpecBase):
    """Required range of motion along or about one DOF."""

    title: ClassVar[str] = "Range of motion"
    description: ClassVar[str] = "Travel needed along or about one direction."
    kind: Literal["range"] = "range"
    dof: Dof = Field(default="x", json_schema_extra=_ui("Direction", "dof"))
    lower: float = Field(default=-1e-3, json_schema_extra=_ui("From", "dof_value"))
    upper: float = Field(default=1e-3, json_schema_extra=_ui("To", "dof_value"))

    @model_validator(mode="after")
    def _ordered(self) -> Range:
        if self.lower > self.upper:
            raise ValueError("'From' must not be larger than 'To'")
        return self

    def summary(self, units: DisplayUnits) -> str:
        k = Kind.ANGLE if is_rotation(self.dof) else Kind.LENGTH
        return (
            f"{self.dof}: {format_value(self.lower, k, units, 4)}"
            f" … {format_value(self.upper, k, units, 4)}"
        )


class Stiffness(SpecBase):
    """Target stiffness along or about one DOF, with a tolerance."""

    title: ClassVar[str] = "Stiffness"
    description: ClassVar[str] = "Target stiffness in one direction (N/m or N·m/rad)."
    kind: Literal["stiffness"] = "stiffness"
    dof: Dof = Field(default="x", json_schema_extra=_ui("Direction", "dof"))
    target: float = Field(default=1000.0, gt=0, json_schema_extra=_ui("Target", "dof_stiffness"))
    tolerance: float = Field(
        default=0.1, ge=0, le=1, json_schema_extra=_ui("Tolerance", Kind.PERCENT.value)
    )

    def summary(self, units: DisplayUnits) -> str:
        k = Kind.ROT_STIFFNESS if is_rotation(self.dof) else Kind.STIFFNESS
        tol = format_value(self.tolerance, Kind.PERCENT, units, 3)
        return f"k_{self.dof} = {format_value(self.target, k, units, 4)} ± {tol}"


class StiffnessRatio(SpecBase):
    """Off-axis stiffness must be at least this many times the on-axis (free) stiffness."""

    title: ClassVar[str] = "Stiffness ratio"
    description: ClassVar[str] = "Constrained directions must be this much stiffer than free ones."
    kind: Literal["stiffness_ratio"] = "stiffness_ratio"
    min_off_axis_ratio: float = Field(
        default=100.0, ge=1, json_schema_extra=_ui("At least", Kind.RATIO.value)
    )

    def summary(self, units: DisplayUnits) -> str:
        return f"off-axis / on-axis ≥ {format_value(self.min_off_axis_ratio, Kind.RATIO, units, 4)}"


class NaturalFrequency(SpecBase):
    """Lowest natural frequency must be at least this."""

    title: ClassVar[str] = "Natural frequency"
    description: ClassVar[str] = "Minimum first natural frequency."
    kind: Literal["natural_frequency"] = "natural_frequency"
    min_first: float = Field(
        default=50.0, gt=0, json_schema_extra=_ui("At least", Kind.FREQUENCY.value)
    )

    def summary(self, units: DisplayUnits) -> str:
        return f"f₁ ≥ {format_value(self.min_first, Kind.FREQUENCY, units, 4)}"


class SafetyFactor(SpecBase):
    """Minimum safety factor against yield over the whole range of motion."""

    title: ClassVar[str] = "Safety factor"
    description: ClassVar[str] = "Minimum safety factor on yield over the range of motion."
    kind: Literal["safety_factor"] = "safety_factor"
    min_yield: float = Field(default=2.0, gt=0, json_schema_extra=_ui("At least", Kind.RATIO.value))

    def summary(self, units: DisplayUnits) -> str:
        return f"SF (yield) ≥ {format_value(self.min_yield, Kind.RATIO, units, 3)}"


SPEC_TYPES: tuple[type[SpecBase], ...] = (
    Freedom,
    Range,
    Stiffness,
    StiffnessRatio,
    NaturalFrequency,
    SafetyFactor,
)

Spec = Annotated[
    Freedom | Range | Stiffness | StiffnessRatio | NaturalFrequency | SafetyFactor,
    Field(discriminator="kind"),
]
spec_adapter: TypeAdapter[Spec] = TypeAdapter(Spec)


def spec_type(kind: str) -> type[SpecBase]:
    for t in SPEC_TYPES:
        if t.model_fields["kind"].default == kind:
            return t
    raise KeyError(f"unknown spec kind {kind!r}")


def ranges(**dofs: tuple[float, float]) -> list[Range]:
    """Several :class:`Range` specs at once: ``ranges(x=(-1e-3, 1e-3), rz=(0, 0.1))``."""
    out = []
    for dof, (lo, hi) in dofs.items():
        if dof not in DOFS:
            raise ValueError(f"unknown direction {dof!r}; use one of {DOFS}")
        out.append(Range(dof=dof, lower=lo, upper=hi))
    return out


def catalog() -> list[dict[str, Any]]:
    """Describe every spec type for the viewport's auto-generated cards."""
    out = []
    for t in SPEC_TYPES:
        fields = []
        for name, info in t.model_fields.items():
            extra = info.json_schema_extra
            if isinstance(extra, dict) and "ui" in extra:
                fields.append({"name": name, **extra["ui"]})  # type: ignore[dict-item]
        out.append(
            {
                "kind": t.model_fields["kind"].default,
                "title": t.title,
                "description": t.description,
                "fields": fields,
            }
        )
    return out
