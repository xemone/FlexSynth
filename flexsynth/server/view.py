"""What the viewport shows, computed in Python.

The viewport never converts units or composes transforms itself: every snapshot carries the
world pose of each frame and every number already formatted in the display units. This keeps
one source of truth (the engine) and lets the property tests cover what the user sees.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from flexsynth.fact.mechanism import (
    BodyAnalysis,
    Evaluation,
    analyse_body,
    body_of,
    evaluate,
    unit_twist,
)
from flexsynth.geometry import transforms as tf
from flexsynth.model import Project, Role
from flexsynth.model.elements import ElementBase, element_catalog
from flexsynth.model.frames import Pose
from flexsynth.model.specs import SpecBase, catalog, is_rotation
from flexsynth.screw.algebra import ScrewAxis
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
        "body_id": body_of(p, f).id,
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
    ev = _safe_evaluate(p, s)
    world = p.world_pose(_body_id(p, s.frame_id))
    result: dict[str, Any] = {"message": ev.message}
    if ev.value is not None:
        kind = quantity_kind(s, "dof_stiffness") if getattr(s, "kind", "") == "stiffness" else None
        result["value"] = format_value(ev.value, kind, p.units, 4) if kind else f"{ev.value:.4g}"
    if ev.extra or ev.missing:
        result["extra"] = [axis_view(p, ax, world) for ax in ev.extra]
        result["missing"] = [axis_view(p, ax, world) for ax in ev.missing]
    return {
        "id": s.id,
        "frame_id": s.frame_id,
        "kind": getattr(s, "kind", ""),
        "title": s.title,
        "summary": s.summary(p.units),
        "status": ev.status,
        "result": result,
        "fields": fields,
        "units": {
            name: p.units.unit_for(q)
            for name in fields
            if (q := quantity_kind(s, _ui_kind(s, name)))
        },
    }


def _safe_evaluate(p: Project, s: SpecBase) -> Evaluation:
    """Evaluate a spec; a failure shows on the spec card instead of breaking the snapshot."""
    try:
        return evaluate(p, s)
    except (ValueError, np.linalg.LinAlgError) as e:
        return Evaluation("unevaluated", f"Could not check this spec: {e}")


def _body_id(p: Project, frame_id: str) -> str:
    return body_of(p, frame_id).id


def _direction_text(d: tuple[float, float, float]) -> str:
    for i, name in enumerate("xyz"):
        if abs(abs(d[i]) - 1.0) < 1e-6:
            return ("−" if d[i] < 0 else "") + name
    return "(" + ", ".join(f"{c:.3g}" for c in d) + ")"


def _point_text(pt: tuple[float, float, float], p: Project) -> str:
    unit = p.units.unit_for(Kind.LENGTH)
    return "(" + ", ".join(_number(c, Kind.LENGTH, p) for c in pt) + f") {unit}"


def axis_text(p: Project, ax: ScrewAxis) -> str:
    """A motion in words, in the body's own coordinates."""
    d = _direction_text(ax.direction)
    if ax.kind == "translation":
        return f"slide along {d}"
    at = "the body origin" if max(map(abs, ax.point)) < 1e-12 else _point_text(ax.point, p)
    text = f"turn about {d} through {at}"
    if ax.kind == "screw":
        pitch = format_value(ax.pitch, Kind.LENGTH, p.units, 3)
        text += f", moving {pitch} along it per radian"
    return text


def axis_view(p: Project, ax: ScrewAxis, body_world: Pose) -> dict[str, Any]:
    """A motion for the viewport: world direction and point (to draw) plus words."""
    return {
        "kind": ax.kind,
        "direction": list(tf.rotate(body_world.rotation, ax.direction)),
        "point": list(tf.transform_point(body_world, ax.point)),
        "text": axis_text(p, ax),
    }


def element_view(p: Project, e: ElementBase) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    units: dict[str, str] = {}
    for name, info in type(e).model_fields.items():
        extra = info.json_schema_extra
        ui = extra.get("ui") if isinstance(extra, dict) else None
        if not isinstance(ui, dict):
            continue
        value = getattr(e, name)
        try:
            kind: Kind | None = Kind(str(ui["kind"]))
        except ValueError:
            kind = None
        if kind is not None:
            fields[name] = "" if value is None else _number(value, kind, p)
            if p.units.unit_for(kind):
                units[name] = p.units.unit_for(kind)
        else:
            fields[name] = value
    a = p.world_pose(e.a_id)
    b = p.world_pose(e.b_id)
    out: dict[str, Any] = {
        "id": e.id,
        "kind": getattr(e, "kind", ""),
        "title": e.title,
        "label": e.label(),
        "a_id": e.a_id,
        "b_id": e.b_id,
        "ends": [list(a.translation), list(b.translation)],
        "length": format_value(p.distance(e.a_id, e.b_id), Kind.LENGTH, p.units, 4),
        "fields": fields,
        "units": units,
        # Sizes in metres, for drawing only (None = not given yet).
        "size": {k: getattr(e, k, None) for k in ("diameter", "width", "thickness")},
    }
    axis = getattr(e, "width_axis", None)
    if axis is not None:
        out["width_dir"] = list(tf.rotate(a.rotation, np.eye(3)["xyz".index(axis)].tolist()))
    return out


def body_view(p: Project, a: BodyAnalysis) -> dict[str, Any]:
    """What the flexures on one moving body allow, for the frame card and the 3D glyphs."""
    world = p.world_pose(a.body)
    out: dict[str, Any] = {
        "body_id": a.body.id,
        "name": a.body.name,
        "elements": [m.element.id for m in a.elements],
        "analysed": a.analysed,
        "warnings": [w for m in a.elements for w in m.warnings],
    }
    if a.serial:
        out["message"] = "Joined to another moving body: chains are not analysed yet."
        return out
    if a.report is None or a.freedom is None:
        return out
    r = a.report
    out["report"] = {
        "constraints": r.constraints,
        "independent": r.independent,
        "redundant": r.redundant,
        "freedoms": r.freedoms,
    }
    motions = []
    for ax in a.freedom.readable():
        mv = axis_view(p, ax, world)
        if a.stiffness is not None:
            t = unit_twist(ax)
            k = float(t @ a.stiffness @ t)
            kind = Kind.STIFFNESS if ax.kind == "translation" else Kind.ROT_STIFFNESS
            if math.isfinite(k):
                mv["stiffness"] = format_value(k, kind, p.units, 3)
        motions.append(mv)
    out["freedoms"] = motions
    if a.stiffness is None:
        lacking = [m.element.label() for m in a.elements if m.stiffness is None]
        out["stiffness_note"] = (
            "Add sizes and material to " + ", ".join(lacking) + " to see stiffness."
        )
    return out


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
        "elements": [element_view(p, e) for e in p.elements],
        "bodies": _bodies(p),
    }


def _bodies(p: Project) -> dict[str, Any]:
    """One entry per moving body that has flexures, keyed by the body frame's id."""
    out: dict[str, Any] = {}
    for e in p.elements:
        for end in (e.a_id, e.b_id):
            body = _body_id(p, end)
            if body in out or p.frame(body).role == Role.GROUND:
                continue
            try:
                out[body] = body_view(p, analyse_body(p, body))
            except (ValueError, np.linalg.LinAlgError) as err:
                out[body] = {
                    "body_id": body,
                    "analysed": False,
                    "message": f"Could not analyse: {err}",
                }
    return out


def options() -> dict[str, Any]:
    """Fixed choices the viewport offers (sent once, in the welcome message)."""
    return {
        "roles": [r.value for r in Role],
        "euler_conventions": tf.EULER_CONVENTIONS,
        "length_units": ["mm", "m", "um", "in"],
        "angle_units": ["deg", "rad"],
        "spec_catalog": catalog(),
        "element_catalog": element_catalog(),
    }
