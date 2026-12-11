"""Hypothesis generators for random poses, specs and projects, shared by the property tests."""

from typing import Any

from hypothesis import strategies as st

from flexsynth import Frame, Pose, Project, Role
from flexsynth.geometry.transforms import EULER_CONVENTIONS
from flexsynth.model.elements import Element, element_adapter
from flexsynth.model.specs import DOFS, Spec, spec_adapter

finite = st.floats(min_value=-10.0, max_value=10.0, allow_nan=False, allow_infinity=False)
unit_component = st.floats(min_value=-1.0, max_value=1.0, allow_nan=False)
names = st.text(st.characters(codec="utf-8", exclude_categories=["Cs"]), min_size=1, max_size=30)
positive = st.floats(min_value=1e-6, max_value=1e9, allow_nan=False, allow_infinity=False)
axes = st.lists(st.sampled_from(["x", "y", "z"]), max_size=3)


@st.composite
def rotations(draw: st.DrawFn) -> tuple[float, float, float, float]:
    q = draw(st.tuples(unit_component, unit_component, unit_component, unit_component))
    if sum(c * c for c in q) < 1e-6:
        q = (1.0, 0.0, 0.0, 0.0)
    return q


@st.composite
def poses(draw: st.DrawFn) -> Pose:
    return Pose(translation=draw(st.tuples(finite, finite, finite)), rotation=draw(rotations()))


@st.composite
def specs_for(draw: st.DrawFn, frame_ids: list[str]) -> Spec:
    common = {
        "frame_id": draw(st.sampled_from(frame_ids)),
        "reference_frame_id": draw(st.sampled_from([None, *frame_ids])),
        "note": draw(st.text(max_size=20)),
    }
    lo, hi = sorted(draw(st.tuples(finite, finite)))
    dof = draw(st.sampled_from(DOFS))
    choices: list[dict[str, Any]] = [
        {"kind": "freedom", "translations": draw(axes), "rotations": draw(axes)},
        {"kind": "range", "dof": dof, "lower": lo, "upper": hi},
        {
            "kind": "stiffness",
            "dof": dof,
            "target": draw(positive),
            "tolerance": draw(st.floats(0, 1)),
        },
        {"kind": "stiffness_ratio", "min_off_axis_ratio": draw(st.floats(1, 1e6))},
        {"kind": "natural_frequency", "min_first": draw(positive)},
        {"kind": "safety_factor", "min_yield": draw(positive)},
    ]
    return spec_adapter.validate_python({**draw(st.sampled_from(choices)), **common})


@st.composite
def projects(draw: st.DrawFn, max_frames: int = 12) -> Project:
    """Random valid projects: each frame's parent is an earlier frame or the world."""
    frames: list[Frame] = []
    for i in range(draw(st.integers(0, max_frames))):
        parent = draw(st.sampled_from([None, *[f.id for f in frames]]))
        frames.append(
            Frame(
                id=f"f{i}",
                name=draw(names),
                parent_id=parent,
                role=draw(st.sampled_from(list(Role))),
                pose=draw(poses()),
            )
        )
    ids = [f.id for f in frames]
    specs = [draw(specs_for(ids)) for _ in range(draw(st.integers(0, 6)))] if ids else []
    elements = []
    if len(ids) >= 2:
        for _ in range(draw(st.integers(0, 4))):
            a, b = draw(st.lists(st.sampled_from(ids), min_size=2, max_size=2, unique=True))
            elements.append(draw(elements_between(a, b)))
    return Project(
        name=draw(names),
        display_length_unit=draw(st.sampled_from(["mm", "m", "um", "in"])),
        display_angle_unit=draw(st.sampled_from(["deg", "rad"])),
        euler_convention=draw(st.sampled_from(sorted(EULER_CONVENTIONS))),
        frames=frames,
        specs=specs,
        elements=elements,
    )


maybe_size = st.one_of(st.none(), st.floats(1e-5, 1e-2))


@st.composite
def elements_between(draw: st.DrawFn, a: str, b: str) -> Element:
    """A random wire or blade from frame a to frame b, with or without sizes and material."""
    common = {
        "a_id": a,
        "b_id": b,
        "name": draw(st.one_of(st.just(""), names)),
        "youngs": draw(st.one_of(st.none(), st.floats(1e6, 1e12))),
        "poisson": draw(st.one_of(st.none(), st.floats(-0.9, 0.49))),
    }
    if draw(st.booleans()):
        return element_adapter.validate_python(
            {"kind": "wire", "diameter": draw(maybe_size), **common}
        )
    width = draw(maybe_size)
    thick = draw(st.one_of(st.none(), st.floats(1e-6, width))) if width else draw(maybe_size)
    return element_adapter.validate_python(
        {
            "kind": "blade",
            "width_axis": draw(st.sampled_from(["x", "y", "z"])),
            "width": width,
            "thickness": thick,
            **common,
        }
    )
