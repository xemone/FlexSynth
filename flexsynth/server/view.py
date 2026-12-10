"""What the viewport shows, computed in Python.

The viewport never converts units or composes transforms itself: every snapshot carries the
world pose of each frame and every number already formatted in the display units. This keeps
one source of truth (the engine) and lets the property tests cover what the user sees.
"""

from __future__ import annotations

from typing import Any

from flexsynth.geometry import transforms as tf
from flexsynth.model import Project, Role
from flexsynth.model.specs import SpecBase, catalog, is_rotation
from flexsynth.units import Kind, format_value, to_display

EDIT_DIGITS = 6  # significant digits shown in editable fields


def _number(value_si: float, kind: Kind, p: Project) -> str:
    """A number in display units, without the unit (the field shows the unit separately)."""
    v = to_display(value_si, kind, p.units)
    if abs(v) < 1e-12:
        v = 0.0
    return f"{v:.{EDIT_DIGITS}g}"


def frame_view(p: Project, frame_id: str) -> dict[str, Any]:
    f = p.frame(frame_id)
    world = p.world_pose(f)
    a, b, c = tf.to_euler(f.pose.rotation, p.euler_convention)
    t = f.pose.translation
    out: dict[str, Any] = {
        "id": f.id,
        "world": {"translation": list(world.translation), "rotation": list(world.rotation)},
        "fields": {
            "x": _number(t[0], Kind.LENGTH, p),
            "y": _number(t[1], Kind.LENGTH, p),
            "z": _number(t[2], Kind.LENGTH, p),
            "a": _number(a, Kind.ANGLE, p),
            "b": _number(b, Kind.ANGLE, p),
            "c": _number(c, Kind.ANGLE, p),
        },
    }
    if f.parent_id is not None:
        out["to_parent"] = {
            "distance": format_value(p.distance(f.parent_id, f), Kind.LENGTH, p.units, 4),
            "angle": format_value(p.angle(f.parent_id, f), Kind.ANGLE, p.units, 4),
        }
    return out


def spec_view(p: Project, s: SpecBase) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for name, info in type(s).model_fields.items():
        extra = info.json_schema_extra
        if not (isinstance(extra, dict) and "ui" in extra):
            continue
        ui = extra["ui"]
        kind = ui["kind"] if isinstance(ui, dict) else ""
        value = getattr(s, name)
        quantity = quantity_kind(s, str(kind))
        fields[name] = _number(value, quantity, p) if quantity else value
    return {
        "id": s.id,
        "frame_id": s.frame_id,
        "kind": getattr(s, "kind", ""),
        "title": s.title,
        "summary": s.summary(p.units),
        "status": "unevaluated",
        "fields": fields,
        "units": {
            name: p.units.unit_for(q)
            for name in fields
            if (q := quantity_kind(s, _ui_kind(s, name)))
        },
    }


def _ui_kind(s: SpecBase, name: str) -> str:
    extra = type(s).model_fields[name].json_schema_extra
    ui = extra.get("ui", {}) if isinstance(extra, dict) else {}
    return str(ui.get("kind", "")) if isinstance(ui, dict) else ""


def quantity_kind(s: SpecBase, ui_kind: str) -> Kind | None:
    """The unit kind of a spec field, or None if it isn't a number with units."""
    dof = str(getattr(s, "dof", "x"))
    if ui_kind == "dof_value":
        return Kind.ANGLE if is_rotation(dof) else Kind.LENGTH
    if ui_kind == "dof_stiffness":
        return Kind.ROT_STIFFNESS if is_rotation(dof) else Kind.STIFFNESS
    try:
        return Kind(ui_kind)
    except ValueError:
        return None


def project_view(p: Project) -> dict[str, Any]:
    return {
        "units": {k.value: p.units.unit_for(k) for k in (Kind.LENGTH, Kind.ANGLE)},
        "frames": {f.id: frame_view(p, f.id) for f in p.frames},
        "specs": [spec_view(p, s) for s in p.specs],
    }


def options() -> dict[str, Any]:
    """Fixed choices the viewport offers (sent once, in the welcome message)."""
    return {
        "roles": [r.value for r in Role],
        "euler_conventions": tf.EULER_CONVENTIONS,
        "length_units": ["mm", "m", "um", "in"],
        "angle_units": ["deg", "rad"],
        "spec_catalog": catalog(),
    }
