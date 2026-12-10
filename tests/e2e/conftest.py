"""Shared fixtures for the browser tests: one Chromium per module, a fresh server per test."""

import os
from collections.abc import Iterator
from typing import Any

import pytest

from flexsynth import Project
from flexsynth.launcher import RunningServer, start_server
from flexsynth.server.session import Session

sync_api = pytest.importorskip("playwright.sync_api")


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


@pytest.fixture
def open_page(browser: Any) -> Any:
    """``open_page(url, errors)`` opens the viewport and waits until Python has answered."""

    def _open(url: str, errors: list[str]) -> Any:
        return _open_page(browser, url, errors)

    return _open


def _open_page(browser: Any, url: str, errors: list[str]) -> Any:
    page = browser.new_page(viewport={"width": 1280, "height": 760})
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(url)
    page.wait_for_function(
        "() => window.__flexsynth && window.__flexsynth.welcomed", timeout=20_000
    )
    return page
