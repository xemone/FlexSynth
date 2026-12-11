"""Flexure elements: parts that join two frames and constrain how one can move relative to the
other.

An element runs from end ``a`` (the side that stays put, normally on the ground body) to end
``b`` (on the moving body). Each end is a frame, so moving a frame moves the element.

* :class:`Wire`: a slender rod from a to b. Ideal model: stiff only along a→b.
* :class:`Blade`: a thin sheet from a to b, its width along one axis of frame a. Ideal model:
  stiff for all loads in its plane.

The geometry fields (diameter, width, thickness) and the material (E, ν) are optional. Without
them the element still acts as an ideal constraint (the freedom analysis); with them FlexSynth
also works out its stiffness. There are deliberately no default materials: a value nobody
chose would look like engineering advice.

In Python::

    from flexsynth.units import mm, GPa
    p.add_wire("g1", "s1", diameter=0.5 * mm, youngs=200 * GPa, poisson=0.3)
"""

from __future__ import annotations

from typing import Annotated, Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from flexsynth.model.frames import new_id

Axis = Literal["x", "y", "z"]


def _ui(label: str, kind: str, **extra: Any) -> Any:
    return {"ui": {"label": label, "kind": kind, **extra}}


Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]


class ElementBase(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    title: ClassVar[str] = "Element"
    description: ClassVar[str] = ""

    id: str = Field(default_factory=new_id, min_length=1, max_length=64)
    name: str = Field(default="", max_length=200, json_schema_extra=_ui("Name", "text"))
    a_id: str = Field(min_length=1, json_schema_extra=_ui("Fixed end", "frame"))
    b_id: str = Field(min_length=1, json_schema_extra=_ui("Moving end", "frame"))
    youngs: Positive | None = Field(
        default=None, json_schema_extra=_ui("E", "modulus", note="Young's modulus")
    )
    poisson: float | None = Field(
        default=None,
        gt=-1.0,
        lt=0.5,
        json_schema_extra=_ui("Poisson ν", "ratio", note="Poisson's ratio"),
    )

    @model_validator(mode="after")
    def _ends_differ(self) -> ElementBase:
        if self.a_id == self.b_id:
            raise ValueError("an element needs two different frames for its ends")
        return self

    def label(self) -> str:
        return self.name or self.title.lower()


class Wire(ElementBase):
    """A slender rod: one constraint along its own line."""

    title: ClassVar[str] = "Wire"
    description: ClassVar[str] = "Slender rod: stiff along its line, so it removes 1 freedom."
    kind: Literal["wire"] = "wire"
    diameter: Positive | None = Field(default=None, json_schema_extra=_ui("Diameter", "length"))


class Blade(ElementBase):
    """A thin sheet: three constraints, all the loads in its own plane."""

    title: ClassVar[str] = "Blade"
    description: ClassVar[str] = "Thin sheet: stiff in its own plane, so it removes 3 freedoms."
    kind: Literal["blade"] = "blade"
    width_axis: Axis = Field(
        default="y", json_schema_extra=_ui("Width along", "axis", note="axis of the fixed end")
    )
    width: Positive | None = Field(default=None, json_schema_extra=_ui("Width", "length"))
    thickness: Positive | None = Field(default=None, json_schema_extra=_ui("Thickness", "length"))

    @model_validator(mode="after")
    def _thin(self) -> Blade:
        if self.width is not None and self.thickness is not None and self.thickness > self.width:
            raise ValueError("a blade's thickness must not exceed its width")
        return self


Element = Annotated[Wire | Blade, Field(discriminator="kind")]
element_adapter: TypeAdapter[Element] = TypeAdapter(Element)
ELEMENT_TYPES: tuple[type[ElementBase], ...] = (Wire, Blade)


def element_type(kind: str) -> type[ElementBase]:
    for t in ELEMENT_TYPES:
        if t.model_fields["kind"].default == kind:
            return t
    raise KeyError(f"unknown element kind {kind!r}")


def element_catalog() -> list[dict[str, Any]]:
    """Describe each element type for the viewport's auto-generated element cards."""
    out = []
    for t in ELEMENT_TYPES:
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
