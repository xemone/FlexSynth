"""M1 acceptance in a real browser: place a frame, move it with the gizmo, type values
(in the card and on a dimension label), use the command palette, and undo."""

import math
from typing import Any

import pytest

from flexsynth.launcher import RunningServer
from flexsynth.server.session import Session
from flexsynth.units import mm

pytestmark = pytest.mark.e2e

Server = tuple[RunningServer, Session]


def _wait_snapshot(page: Any, before: int) -> None:
    page.wait_for_function(f"() => window.__flexsynth.snapshots > {before}", timeout=10_000)


def _snapshots(page: Any) -> int:
    return int(page.evaluate("window.__flexsynth.snapshots"))


def _blur(page: Any) -> None:
    page.evaluate("document.activeElement && document.activeElement.blur()")


def test_place_move_type_undo(open_page: Any, server: Server) -> None:
    running, session = server
    errors: list[str] = []
    page = open_page(running.url, errors)
    ground = session.project.frame("ground").id

    # ---- place: select ground, press P, click on the grid at (20, 10, 0) mm
    page.evaluate(f"window.__flexsynth.select({ground!r})")
    page.keyboard.press("p")
    xy = page.evaluate("window.__flexsynth.screenOf([0.02, 0.01, 0])")
    n = _snapshots(page)
    page.mouse.click(xy["x"], xy["y"])
    _wait_snapshot(page, n)
    assert len(session.project.frames) == 2
    placed = session.project.frames[1]
    assert placed.parent_id == ground
    # snapped to the 1 mm grid, within one step of where we clicked
    x, y, z = session.project.world_pose(placed).translation
    assert abs(x - 20 * mm) <= 1.01 * mm and abs(y - 10 * mm) <= 1.01 * mm and z == 0
    assert round(x / mm, 9).is_integer() and round(y / mm, 9).is_integer()
    page.wait_for_function(f"() => window.__flexsynth.selected === {placed.id!r}")
    x_before_drag = x

    # ---- move: drag the gizmo's X arrow to the right
    handle = page.evaluate("window.__flexsynth.gizmoHandle('X')")
    assert handle is not None
    n = _snapshots(page)
    page.mouse.move(handle["x"], handle["y"])
    page.mouse.down()
    for i in range(1, 11):
        page.mouse.move(handle["x"] + 12 * i, handle["y"], steps=2)
    page.mouse.up()
    _wait_snapshot(page, n)
    page.wait_for_timeout(300)
    x_after = session.project.world_pose(placed.id).translation[0]
    assert abs(x_after - x_before_drag) >= 2 * mm, "the gizmo drag should move the frame"
    assert session.stack.undo_label == "move 'frame 1'"

    # ---- type a value into the frame card: y = 15 (mm)
    y_input = page.locator(".frame-card > .card-grid input[name=y]")
    n = _snapshots(page)
    y_input.fill("15")
    y_input.press("Enter")
    _wait_snapshot(page, n)
    assert math.isclose(session.project.frame(placed.id).pose.translation[1], 15 * mm)
    # with a unit
    n = _snapshots(page)
    y_input.fill("1 in")
    y_input.press("Enter")
    _wait_snapshot(page, n)
    assert math.isclose(session.project.frame(placed.id).pose.translation[1], 25.4 * mm)
    page.wait_for_function(
        "() => document.querySelector('.frame-card input[name=y]').value === '25.4'"
    )

    # ---- type a value on the dimension label: distance to the parent = 40 mm
    dim = page.locator(f".dim[data-frame='{placed.id}'] .dist")
    dim.click()
    n = _snapshots(page)
    page.keyboard.type("40")
    page.keyboard.press("Enter")
    _wait_snapshot(page, n)
    assert math.isclose(session.project.distance(ground, placed.id), 40 * mm, rel_tol=1e-9)

    # ---- a bad value is refused with a message and nothing changes
    before = session.project.model_dump()
    y_input.fill("3 N")
    y_input.press("Enter")
    page.locator(".toast.error").first.wait_for(timeout=5000)
    assert "is not a length" in page.locator(".toast.error").first.inner_text()
    assert session.project.model_dump() == before

    labels = [e.label for e in session.stack._undo]
    moves = ["move 'frame 1'"] * 3  # the drag (one step) and the two typed values
    assert labels == ["add frame 'frame 1'", *moves, "set distance to 'frame 1'"]
    # ---- undo with Ctrl+Z: distance, then the two typed values, then the drag, then the place
    _blur(page)
    for _ in range(3):
        n = _snapshots(page)
        page.keyboard.press("Control+z")
        _wait_snapshot(page, n)
    assert math.isclose(session.project.world_pose(placed.id).translation[0], x_after)
    n = _snapshots(page)
    page.keyboard.press("Control+z")  # the whole drag is one step
    _wait_snapshot(page, n)
    assert math.isclose(session.project.world_pose(placed.id).translation[0], x_before_drag)
    n = _snapshots(page)
    page.locator("#btn-undo").click()
    _wait_snapshot(page, n)
    assert len(session.project.frames) == 1
    # and redo brings the frame back
    n = _snapshots(page)
    page.keyboard.press("Control+Shift+z")
    _wait_snapshot(page, n)
    assert len(session.project.frames) == 2

    assert errors == [], f"browser console errors: {errors}"


def test_palette_and_spec_card(open_page: Any, server: Server) -> None:
    running, session = server
    errors: list[str] = []
    page = open_page(running.url, errors)
    ground = session.project.frame("ground").id
    page.evaluate(f"window.__flexsynth.select({ground!r})")

    # Command palette: Ctrl+K, filter, Enter
    page.keyboard.press("Control+k")
    page.locator("#palette input").fill("range of motion")
    n = _snapshots(page)
    page.keyboard.press("Enter")
    _wait_snapshot(page, n)
    (spec,) = session.project.specs
    assert spec.kind == "range" and spec.frame_id == ground

    # Open the spec card and type a value with units
    card = page.locator(f"[data-spec='{spec.id}']")
    card.locator(".card-head").click()
    upper = card.locator("input[data-field=upper]")
    n = _snapshots(page)
    upper.fill("0.25 mm")
    upper.press("Enter")
    _wait_snapshot(page, n)
    assert math.isclose(session.project.spec(spec.id).upper, 0.25 * mm)  # type: ignore[union-attr]
    assert "0.25 mm" in card.locator(".spec-summary").inner_text()

    # Gizmo mode from the palette
    page.keyboard.press("Control+k")
    page.locator("#palette input").fill("gizmo turn")
    page.keyboard.press("Enter")
    assert page.locator("[data-hud=mode]").inner_text().startswith("Turn")

    # Display units from the palette: lengths in inches
    page.keyboard.press("Control+k")
    page.locator("#palette input").fill("lengths in in")
    n = _snapshots(page)
    page.keyboard.press("Enter")
    _wait_snapshot(page, n)
    assert card.locator("[data-unit-for=upper]").inner_text() == "in"

    assert errors == [], f"browser console errors: {errors}"


def test_measure_two_frames(open_page: Any, server: Server) -> None:
    running, session = server
    p = session.project
    a = p.frame("ground").id
    b = p.add_frame("other", xyz=(0.03, 0.04, 0)).id
    errors: list[str] = []
    page = open_page(running.url, errors)
    page.evaluate(f"window.__flexsynth.select({a!r})")
    page.locator(f".frame-label[data-frame='{b}']").click(modifiers=["Shift"])
    page.wait_for_function("() => window.__flexsynth.secondary !== null")
    label = page.locator(".dim.measure .dist")
    label.wait_for(state="visible")
    page.wait_for_function(
        "() => document.querySelector('.dim.measure .dist').textContent === '50 mm'"
    )
    label.click()
    n = _snapshots(page)
    page.keyboard.type("100")
    page.keyboard.press("Enter")
    _wait_snapshot(page, n)
    assert math.isclose(session.project.distance(a, b), 0.1, rel_tol=1e-9)
    assert errors == [], f"browser console errors: {errors}"
