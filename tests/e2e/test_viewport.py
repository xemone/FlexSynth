"""GUI smoke test: the real viewport in Chromium, talking to the real Python server.

Run with ``pytest tests/e2e`` after ``pip install -e ".[e2e]"`` and ``playwright install chromium``.
Set ``FLEXSYNTH_CHROMIUM`` to use an already-installed Chromium instead.
"""

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from flexsynth import Project
from flexsynth.launcher import RunningServer, start_server
from flexsynth.server.session import Session
from flexsynth.server.smoke import classify

sync_api = pytest.importorskip("playwright.sync_api")
pytestmark = pytest.mark.e2e


@pytest.fixture(scope="module")
def browser() -> Iterator[Any]:
    with sync_api.sync_playwright() as pw:
        exe = os.environ.get("FLEXSYNTH_CHROMIUM") or None
        b = pw.chromium.launch(executable_path=exe)
        yield b
        b.close()


@pytest.fixture
def server() -> Iterator[tuple[RunningServer, Session]]:
    project = Project.new("e2e")
    project.add_frame("ground", role="Ground")
    session = Session(project)
    running = start_server(session)
    yield running, session
    running.stop()


def _open(browser: Any, url: str, errors: list[str]) -> Any:
    page = browser.new_page(viewport={"width": 1280, "height": 760})
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(url)
    page.wait_for_function(
        "() => window.__flexsynth && window.__flexsynth.welcomed", timeout=20_000
    )
    return page


def test_viewport_connects_and_shows_project(
    browser: Any, server: tuple[RunningServer, Session], tmp_path: Path
) -> None:
    running, session = server
    errors: list[str] = []
    page = _open(browser, running.url, errors)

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
    browser: Any, server: tuple[RunningServer, Session]
) -> None:
    """Simulates a machine without 3D graphics: connects, shows the message, is NOT a pass."""
    running, session = server
    errors: list[str] = []
    sep = "&" if "?" in running.url else "?"
    page = _open(browser, running.url + sep + "force_no_webgl=1", errors)
    assert "WebGL2" in page.locator("body").inner_text()
    assert session.viewport_status_ready.wait(10)
    result = classify(True, session.viewport_status)
    assert result.outcome == "FALLBACK_NO_3D"
    assert result.exit_code == 3
