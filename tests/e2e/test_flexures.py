"""M2 in a real browser: join frames with wires, read the freedoms, satisfy a Freedom spec,
type a wire's size, delete a flexure and undo."""

import math
from typing import Any

import pytest

from flexsynth import Project
from flexsynth.launcher import RunningServer
from flexsynth.server.session import Session
from flexsynth.units import mm

pytestmark = pytest.mark.e2e

Server = tuple[RunningServer, Session]
WIRES = [(20, 0), (-10, 17.32), (-10, -17.32)]


def _stage() -> Project:
    p = Project.new("e2e stage")
    g = p.add_frame("ground", role="Ground")
    s = p.add_frame("stage", role="Output", parent=g, xyz=(0, 0, 40 * mm))
    for i, (x, y) in enumerate(WIRES):
        p.add_frame(f"g{i}", parent=g, xyz=(x * mm, y * mm, 0))
        p.add_frame(f"s{i}", parent=s, xyz=(x * mm, y * mm, 0))
    return p


def _snapshots(page: Any) -> int:
    return int(page.evaluate("window.__flexsynth.snapshots"))


def _wait_snapshot(page: Any, before: int) -> None:
    page.wait_for_function(f"() => window.__flexsynth.snapshots > {before}", timeout=10_000)


def _label(page: Any, name: str) -> Any:
    return page.locator(".frame-label[data-frame]", has_text=name).filter(
        has=page.locator(f"text='{name}'")
    )


def test_join_frames_and_check_freedoms(open_page: Any, server: Server) -> None:
    running, session = server
    session.replace_project(_stage(), None)
    errors: list[str] = []
    page = open_page(running.url, errors)
    p = session.project

    # ---- join g_i → s_i with a wire: click one label, Shift+click the other, press "+ wire"
    for i in range(3):
        page.keyboard.press("Escape")
        page.evaluate(f"window.__flexsynth.select({p.frame(f'g{i}').id!r})")
        page.locator(f".frame-label[data-frame='{p.frame(f's{i}').id}']").click(modifiers=["Shift"])
        n = _snapshots(page)
        page.locator("[data-join=wire]").click()
        _wait_snapshot(page, n)
        page.wait_for_function("() => window.__flexsynth.element !== null")
        assert page.locator(".element-card").is_visible()
    assert len(session.project.elements) == 3
    assert page.evaluate("window.__flexsynth.history.undo_label") == "add wire"

    # ---- the stage card lists what the wires allow
    page.keyboard.press("Escape")
    stage = p.frame("stage").id
    page.evaluate(f"window.__flexsynth.select({stage!r})")
    info = page.locator(".frame-card .body-info")
    info.wait_for()
    text = info.inner_text()
    assert "3 constraints → 3 freedoms" in text
    assert "slide along x" in text and "turn about z" in text

    # ---- a Freedom spec asking for x only is violated; ticking y and rz makes it met
    n = _snapshots(page)
    page.locator(".frame-card select.add-spec").select_option("freedom")
    _wait_snapshot(page, n)
    spec = page.locator(".frame-card .spec-card").first
    assert "status-violated" in (spec.get_attribute("class") or "")
    spec.locator(".card-head").click()
    for field, axis in (("translations", "x"), ("translations", "y"), ("rotations", "z")):
        n = _snapshots(page)
        page.locator(f".spec-card [data-field={field}] input[value={axis}]").check()
        _wait_snapshot(page, n)
    page.wait_for_function(
        "() => window.__flexsynth.view.specs[0].status === 'met'", timeout=10_000
    )
    assert "status-met" in (
        page.locator(".frame-card .spec-card").first.get_attribute("class") or ""
    )

    # ---- select a wire by its label and type its diameter
    page.keyboard.press("Escape")
    wire_id = session.project.elements[0].id
    page.locator(f".element-label[data-element='{wire_id}']").click()
    box = page.locator(".element-card input[name=diameter]")
    box.click()
    n = _snapshots(page)
    box.fill("0.5")
    box.press("Enter")
    _wait_snapshot(page, n)
    assert math.isclose(session.project.elements[0].diameter or 0, 0.5 * mm)  # type: ignore[union-attr]

    # ---- Delete removes the selected flexure; Ctrl+Z brings it back
    page.evaluate("document.activeElement && document.activeElement.blur()")
    n = _snapshots(page)
    page.keyboard.press("Delete")
    _wait_snapshot(page, n)
    assert len(session.project.elements) == 2
    n = _snapshots(page)
    page.keyboard.press("Control+z")
    _wait_snapshot(page, n)
    assert len(session.project.elements) == 3
    assert errors == []
