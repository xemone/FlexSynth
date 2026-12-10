"""GUI smoke test: the real viewport in Chromium, talking to the real Python server.

Run with ``pytest tests/e2e`` after ``pip install -e ".[e2e]"`` and ``playwright install chromium``.
Set ``FLEXSYNTH_CHROMIUM`` to use an already-installed Chromium instead.
"""

from pathlib import Path
from typing import Any

import pytest

from flexsynth import Project
from flexsynth.launcher import RunningServer
from flexsynth.server.session import Session
from flexsynth.server.smoke import classify

pytestmark = pytest.mark.e2e


def test_viewport_connects_and_shows_project(
    open_page: Any, server: tuple[RunningServer, Session], tmp_path: Path
) -> None:
    running, session = server
    errors: list[str] = []
    page = open_page(running.url, errors)

    assert page.locator("#status").inner_text() == "connected"
    assert "e2e" in page.locator("#project-name").inner_text()
    assert page.locator("#viewport canvas").count() == 1
    assert session.viewport_ready.is_set()
    assert session.viewport_webgl2 is True
    assert session.viewport_status_ready.wait(10)
    assert classify(True, session.viewport_status).outcome == "RENDERED"

    page.wait_for_function("() => window.__flexsynth.rttMs !== null", timeout=10_000)
    assert page.evaluate("window.__flexsynth.rttMs") < 1000

    # Save through the GUI protocol, start a new project, then open the saved one again.
    target = tmp_path / "e2e_saved.flexsynth"
    page.evaluate(f"window.__flexsynth.send({{type: 'project.save', path: {str(target)!r}}})")
    page.wait_for_function("() => window.__flexsynth.path !== null", timeout=10_000)
    assert Project.load(target).frames[0].name == "ground"

    page.evaluate("window.__flexsynth.send({type: 'project.new', name: 'fresh'})")
    page.wait_for_function("() => window.__flexsynth.project.name === 'fresh'", timeout=10_000)
    page.evaluate(f"window.__flexsynth.send({{type: 'project.open', path: {str(target)!r}}})")
    page.wait_for_function("() => window.__flexsynth.project.name === 'e2e'", timeout=10_000)
    assert page.evaluate("window.__flexsynth.project.frames.length") == 1

    page.screenshot(path=str(tmp_path / "viewport.png"))
    assert errors == [], f"browser console errors: {errors}"


def test_wrong_token_shows_offline(browser: Any, server: tuple[RunningServer, Session]) -> None:
    running, _ = server
    page = browser.new_page()
    page.goto(running.url.replace("token=", "token=wrong"))
    page.wait_for_timeout(1500)
    assert page.locator("#status").inner_text() == "offline"
    assert page.evaluate("window.__flexsynth.welcomed") is False


def test_no_webgl2_is_classified_as_fallback(
    open_page: Any, server: tuple[RunningServer, Session]
) -> None:
    """Simulates a machine without 3D graphics: connects, shows the message, is NOT a pass."""
    running, session = server
    errors: list[str] = []
    sep = "&" if "?" in running.url else "?"
    page = open_page(running.url + sep + "force_no_webgl=1", errors)
    assert "WebGL2" in page.locator("body").inner_text()
    assert session.viewport_status_ready.wait(10)
    result = classify(True, session.viewport_status)
    assert result.outcome == "FALLBACK_NO_3D"
    assert result.exit_code == 3
