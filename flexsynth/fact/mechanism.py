"""Analyse a project's bodies: which motions their flexures allow, and how stiff they are.

Bodies
------
A *body* is a rigid part. Each frame belongs to the body of its nearest ancestor (or itself)
whose role is Ground, Output, Input or RigidBody; frames above any such role belong to the body
of their top-level frame. Every frame under a Ground frame is on the ground body.

M2 analyses one body held to ground by flexures acting in parallel (Hopkins' "parallel
flexure systems"). Flexures that join two moving bodies (serial chains) are listed but not
analysed yet.

Everything is worked out in the body's own frame, so freedoms are reported relative to it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.spatial.transform import Rotation

from flexsynth.fact.elements import (
    Section,
    beam_warnings,
    blade_axes,
    blade_constraints,
    cantilever_compliance,
    wire_constraints,
)
from flexsynth.geometry import transforms as tf
from flexsynth.model.elements import Blade, Element, Wire
from flexsynth.model.frames import Frame, Pose, Role
from flexsynth.model.project import Project
from flexsynth.model.specs import Freedom, SpecBase, SpecStatus, Stiffness, StiffnessRatio
from flexsynth.screw.algebra import Matrix, ScrewAxis, adjoint, free_vector, line
from flexsynth.screw.spaces import ConstraintReport, ScrewSystem, diagnose
from flexsynth.screw.stiffness import parallel, stiffness_to_parent

BODY_ROLES = frozenset({Role.GROUND, Role.OUTPUT, Role.INPUT, Role.RIGID_BODY})
_AXES = {"x": 0, "y": 1, "z": 2}


def body_of(project: Project, ref: Frame | str) -> Frame:
    """The frame that stands for the rigid body ``ref`` is on."""
    f = project.frame(ref)
    top = f
    cur: Frame | None = f
    while cur is not None:
        if cur.role in BODY_ROLES:
            return cur
        top = cur
        cur = project.frame(cur.parent_id) if cur.parent_id is not None else None
    return top


def is_ground(project: Project, ref: Frame | str) -> bool:
    return body_of(project, ref).role == Role.GROUND


def _pose_from_axes(origin: np.ndarray, x: np.ndarray, y: np.ndarray) -> Pose:
    m = np.column_stack([x, y, np.cross(x, y)])
    q = Rotation.from_matrix(m).as_quat(scalar_first=True)
    return Pose(translation=tuple(map(float, origin)), rotation=tuple(map(float, q)))  # type: ignore[arg-type]


def _any_perpendicular(x: np.ndarray) -> np.ndarray:
    trial = np.array([0.0, 0.0, 1.0]) if abs(x[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    y = trial - (trial @ x) * x
    return y / np.linalg.norm(y)


@dataclass
class ElementModel:
    """One flexure seen from the body it holds: its constraints and, if sized, its stiffness."""

    element: Element
    fixed: np.ndarray  # the end on ground, in body coordinates (m)
    moving: np.ndarray  # the end on the body
    width_dir: np.ndarray | None  # blades: unit width direction in body coordinates
    constraints: Matrix  # k×6 wrenches in body coordinates
    stiffness: Matrix | None  # 6×6 in body coordinates, None if sizes or material are missing
    missing: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _model_element(project: Project, e: Element, body: Frame, flip: bool) -> ElementModel:
    to_body = tf.inverse(project.world_pose(body))
    a_world = project.world_pose(e.a_id)
    pa = np.array(tf.transform_point(to_body, project.world_pose(e.a_id).translation))
    pb = np.array(tf.transform_point(to_body, project.world_pose(e.b_id).translation))
    fixed, moving = (pb, pa) if flip else (pa, pb)
    width_dir = None
    if isinstance(e, Blade):
        hint_world = tf.rotate(a_world.rotation, np.eye(3)[_AXES[e.width_axis]].tolist())
        hint = np.array(tf.rotate(to_body.rotation, hint_world))
        _, width_dir, _ = blade_axes(fixed, moving, hint)
        cons = blade_constraints(fixed, moving, hint)
    else:
        cons = wire_constraints(fixed, moving)
    model = ElementModel(e, fixed, moving, width_dir, cons, None)
    _add_stiffness(model)
    return model


def _add_stiffness(m: ElementModel) -> None:
    e = m.element
    need = {"E": e.youngs, "ν": e.poisson}
    if isinstance(e, Wire):
        need = {"diameter": e.diameter, **need}
    else:
        need = {"width": e.width, "thickness": e.thickness, **need}
    m.missing = [k for k, v in need.items() if v is None]
    if m.missing:
        return
    assert e.youngs is not None and e.poisson is not None
    if isinstance(e, Wire):
        assert e.diameter is not None
        sec = Section.circle(e.diameter)
    else:
        assert e.width is not None and e.thickness is not None
        sec = Section.strip(e.width, e.thickness)
    d = m.moving - m.fixed
    length = float(np.linalg.norm(d))
    x = d / length
    y = m.width_dir if m.width_dir is not None else _any_perpendicular(x)
    k_tip = np.linalg.inv(cantilever_compliance(length, sec, e.youngs, e.poisson))
    m.stiffness = stiffness_to_parent(k_tip, _pose_from_axes(m.moving, x, y))
    m.warnings = beam_warnings(length, sec)


@dataclass
class BodyAnalysis:
    """What the flexures on one body allow. Coordinates are the body frame's, in metres."""

    body: Frame
    ground: bool
    elements: list[ElementModel]
    serial: list[Element]  # joins two moving bodies: not analysed in M2
    length_scale: float
    report: ConstraintReport | None
    freedom: ScrewSystem | None
    stiffness: Matrix | None

    @property
    def analysed(self) -> bool:
        return self.freedom is not None

    def stiffness_in(
        self, project: Project, frame: Frame | str, axes: Frame | str | None
    ) -> Matrix:
        """The body's stiffness seen at ``frame``'s origin with ``axes``' orientation."""
        if self.stiffness is None:
            raise ValueError("this body's stiffness is not known")
        pose = _spec_pose(project, self.body, frame, axes)
        a = adjoint(pose)  # takes twists from the spec frame into the body frame
        return a.T @ self.stiffness @ a


def analyse_body(project: Project, ref: Frame | str) -> BodyAnalysis:
    body = body_of(project, ref)
    ground = body.role == Role.GROUND
    models: list[ElementModel] = []
    serial: list[Element] = []
    if not ground:
        for e in project.elements:
            on_a = body_of(project, e.a_id).id == body.id
            on_b = body_of(project, e.b_id).id == body.id
            if on_a == on_b:
                continue  # not on this body, or both ends on it (does nothing)
            other = e.a_id if on_b else e.b_id
            if not is_ground(project, other):
                serial.append(e)
                continue
            models.append(_model_element(project, e, body, flip=on_a))
    points = [p for m in models for p in (m.fixed, m.moving)]
    scale = max((float(np.linalg.norm(p)) for p in points), default=0.0)
    scale = scale if scale > 1e-9 else 1.0
    report = freedom = stiffness = None
    if models and not serial:
        cons = np.vstack([m.constraints for m in models])
        report = diagnose(cons, scale)
        freedom = ScrewSystem.span(cons, scale).reciprocal()
        if all(m.stiffness is not None for m in models):
            stiffness = parallel(m.stiffness for m in models if m.stiffness is not None)
    return BodyAnalysis(body, ground, models, serial, scale, report, freedom, stiffness)


def _spec_pose(project: Project, body: Frame, frame: Frame | str, axes: Frame | str | None) -> Pose:
    """Pose, in body coordinates, of a frame at ``frame``'s origin turned like ``axes``."""
    at = project.relative_pose(frame, body)
    turn = project.relative_pose(axes if axes is not None else frame, body)
    return Pose(translation=at.translation, rotation=turn.rotation)


def unit_twist(axis: ScrewAxis) -> np.ndarray:
    if axis.kind == "translation":
        return free_vector(axis.direction)
    return line(axis.point, axis.direction, axis.pitch)


# ---------------------------------------------------------------------- spec evaluation


@dataclass(frozen=True)
class Evaluation:
    """How a spec fares. ``details`` are plain sentences; ``extra`` and ``missing`` list
    motions (in body coordinates) for the viewport to draw."""

    status: SpecStatus
    message: str
    details: tuple[str, ...] = ()
    extra: tuple[ScrewAxis, ...] = ()
    missing: tuple[ScrewAxis, ...] = ()
    value: float | None = None  # the computed number, SI (a stiffness or a ratio)


def wanted_freedom(project: Project, spec: Freedom, body: Frame) -> ScrewSystem:
    """The freedom space a Freedom spec asks for, in body coordinates."""
    pose = _spec_pose(project, body, spec.frame_id, spec.reference_frame_id)
    r = np.array([tf.rotate(pose.rotation, np.eye(3)[i].tolist()) for i in range(3)])
    origin = np.array(pose.translation)
    twists = [free_vector(r[_AXES[a]]) for a in spec.translations]
    twists += [line(origin, r[_AXES[a]]) for a in spec.rotations]
    return ScrewSystem.span(np.array(twists).reshape(-1, 6))


def _not_yet(a: BodyAnalysis) -> Evaluation | None:
    if a.ground:
        return Evaluation("unevaluated", "This frame is on the ground body, which doesn't move.")
    if a.serial:
        return Evaluation(
            "unevaluated",
            "Flexures join this body to another moving body; chains of bodies are not "
            "analysed yet (M2 handles one body held to ground).",
        )
    if not a.elements:
        return Evaluation("unevaluated", "No flexures hold this body to ground yet.")
    return None


def evaluate(project: Project, spec: SpecBase) -> Evaluation:
    """Evaluate one spec against the project's flexures (M2: Freedom, Stiffness, StiffnessRatio)."""
    if not isinstance(spec, Freedom | Stiffness | StiffnessRatio):
        return Evaluation("unevaluated", f"{spec.title} specs are checked in a later milestone.")
    a = analyse_body(project, spec.frame_id)
    waiting = _not_yet(a)
    if waiting is not None:
        return waiting
    if isinstance(spec, Freedom):
        return _evaluate_freedom(project, spec, a)
    if isinstance(spec, Stiffness):
        return _evaluate_stiffness(project, spec, a)
    return _evaluate_ratio(project, spec, a)


def _evaluate_freedom(project: Project, spec: Freedom, a: BodyAnalysis) -> Evaluation:
    assert a.freedom is not None
    want = wanted_freedom(project, spec, a.body).rescaled(a.length_scale)
    extra = a.freedom.outside(want)
    missing = want.outside(a.freedom)
    if extra.dim == 0 and missing.dim == 0:
        return Evaluation("met", f"The flexures allow exactly these {want.dim} freedoms.")
    parts = []
    if extra.dim:
        parts.append(f"{extra.dim} more than asked")
    if missing.dim:
        parts.append(f"{missing.dim} asked for but blocked")
    return Evaluation(
        "violated",
        f"The flexures allow {a.freedom.dim} freedoms: " + "; ".join(parts) + ".",
        extra=tuple(extra.readable()),
        missing=tuple(missing.readable()),
    )


def _needs_stiffness(a: BodyAnalysis) -> Evaluation | None:
    if a.stiffness is not None:
        return None
    lacking = [
        f"{m.element.label()} ({', '.join(m.missing)})" for m in a.elements if m.stiffness is None
    ]
    return Evaluation(
        "unevaluated", "Needs sizes and material on every flexure: " + "; ".join(lacking) + "."
    )


def _directional(k_frame: Matrix, dof: str) -> float:
    """Stiffness felt when pushing along (or twisting about) one axis while every other motion
    is free: 1 / (the matching diagonal entry of the compliance). For a translation the load is
    a force at the frame origin; for a rotation, a couple."""
    c = np.linalg.inv(k_frame)
    i = _AXES[dof[-1]] + (0 if dof.startswith("r") else 3)
    return float(1.0 / c[i, i])


def _evaluate_stiffness(project: Project, spec: Stiffness, a: BodyAnalysis) -> Evaluation:
    lacking = _needs_stiffness(a)
    if lacking is not None:
        return lacking
    k = _directional(a.stiffness_in(project, spec.frame_id, spec.reference_frame_id), spec.dof)
    off = abs(k - spec.target) / spec.target
    status: SpecStatus = "met" if off <= spec.tolerance else "violated"
    return Evaluation(status, f"{off * 100:.3g} % from the target.", value=k)


def _evaluate_ratio(project: Project, spec: StiffnessRatio, a: BodyAnalysis) -> Evaluation:
    freedoms = [s for s in project.specs_of(spec.frame_id) if isinstance(s, Freedom)]
    if not freedoms:
        return Evaluation(
            "unevaluated", "Needs a Freedom spec on the same frame to know which axes are free."
        )
    lacking = _needs_stiffness(a)
    if lacking is not None:
        return lacking
    free = freedoms[0]
    k = a.stiffness_in(project, spec.frame_id, free.reference_frame_id)
    ratios = []
    for prefix, chosen in (("", free.translations), ("r", free.rotations)):
        stiff = [_directional(k, prefix + ax) for ax in "xyz" if ax not in chosen]
        soft = [_directional(k, prefix + ax) for ax in "xyz" if ax in chosen]
        if stiff and soft:
            ratios.append(min(stiff) / max(soft))
    if not ratios:
        return Evaluation(
            "unevaluated", "The Freedom spec frees all or none of the axes, so there is no ratio."
        )
    ratio = min(ratios)
    status: SpecStatus = "met" if ratio >= spec.min_off_axis_ratio else "violated"
    return Evaluation(status, f"Constrained/free stiffness ratio {ratio:.3g}.", value=ratio)
