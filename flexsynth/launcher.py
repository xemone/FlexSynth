"""Start FlexSynth: the local server plus a native window (or a browser tab, or nothing).

Used by ``python -m flexsynth``. The server runs in a background thread; the window must run
on the main thread (a requirement of the desktop toolkits).
"""

from __future__ import annotations

import secrets
import sys
import threading
import time
import webbrowser
from dataclasses import dataclass
from typing import Any, Literal

import uvicorn

from flexsynth import __version__
from flexsynth.model import Project
from flexsynth.server.app import create_app
from flexsynth.server.session import Session

Mode = Literal["window", "browser", "headless"]


@dataclass
class RunningServer:
    server: uvicorn.Server
    thread: threading.Thread
    port: int
    token: str

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/?token={self.token}"

    def stop(self) -> None:
        self.server.should_exit = True
        self.thread.join(timeout=10)


def start_server(session: Session, port: int = 0, timeout: float = 20.0) -> RunningServer:
    """Start the server on 127.0.0.1 in a background thread. ``port=0`` picks a free port."""
    token = secrets.token_urlsafe(24)
    config = uvicorn.Config(
        create_app(session, token),
        host="127.0.0.1",
        port=port,
        log_level="warning",
        ws="websockets-sansio",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="flexsynth-server", daemon=True)
    thread.start()
    deadline = time.monotonic() + timeout
    while not server.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            raise RuntimeError("the FlexSynth server did not start (is the port in use?)")
        time.sleep(0.02)
    actual_port = server.servers[0].sockets[0].getsockname()[1]
    return RunningServer(server, thread, actual_port, token)


class WindowDialogs:
    """Native open/save dialogs through pywebview."""

    def __init__(self, window: Any) -> None:
        self._window = window

    def _ask(self, kind: object, **kw: object) -> str | None:
        result = self._window.create_file_dialog(
            kind, file_types=("FlexSynth project (*.flexsynth)",), **kw
        )
        if not result:
            return None
        return str(result if isinstance(result, str) else result[0])

    def ask_open_path(self) -> str | None:
        import webview

        return self._ask(webview.FileDialog.OPEN)

    def ask_save_path(self, suggested_name: str) -> str | None:
        import webview

        return self._ask(webview.FileDialog.SAVE, save_filename=f"{suggested_name}.flexsynth")


def run(
    mode: Mode = "window",
    project: Project | None = None,
    path: str | None = None,
    port: int = 0,
    smoke_test_seconds: float | None = None,
) -> int:
    """Run the app until the window closes (or Ctrl+C). Returns a process exit code.

    ``smoke_test_seconds``: open the window, wait until the viewport has connected, then close
    and return 0; return 1 if it doesn't connect in time. Used by CI.
    """
    session = Session(project, path)
    running = start_server(session, port=port)
    try:
        if mode == "headless":
            print(f"FlexSynth {__version__} running (headless) at {running.url}", flush=True)
            print("Press Ctrl+C to stop.", flush=True)
            _wait_forever()
            return 0
        if mode == "browser":
            print(f"FlexSynth {__version__}: opening {running.url}", flush=True)
            webbrowser.open(running.url)
            _wait_forever()
            return 0
        return _run_window(session, running, smoke_test_seconds)
    except KeyboardInterrupt:
        return 0
    finally:
        running.stop()


def _wait_forever() -> None:
    while True:
        time.sleep(3600)


def _run_window(session: Session, running: RunningServer, smoke_test_seconds: float | None) -> int:
    try:
        import webview
    except ImportError as e:  # pragma: no cover - depends on the install
        print(f"Could not load the window toolkit ({e}). Try: python -m flexsynth --browser")
        return 2

    window = webview.create_window(
        f"FlexSynth {__version__}", running.url, width=1400, height=900, min_size=(800, 500)
    )
    session.dialogs = WindowDialogs(window)
    outcome = {"code": 0}

    def smoke_watchdog() -> None:
        assert smoke_test_seconds is not None
        connected = session.viewport_ready.wait(smoke_test_seconds)
        webgl2 = session.viewport_webgl2
        outcome["code"] = 0 if connected and webgl2 else 1
        if not connected:
            print("SMOKE TEST: viewport did not connect", flush=True)
        else:
            print(f"SMOKE TEST: viewport connected; 3D (WebGL2) available: {webgl2}", flush=True)
        window.destroy()  # type: ignore[union-attr]

    try:
        if smoke_test_seconds is not None:
            webview.start(smoke_watchdog)
        else:
            webview.start()
    except Exception as e:  # the toolkit is missing (common on Linux)
        print(
            f"Could not open the FlexSynth window: {e}\n"
            "On Linux install the window extra:  pip install 'flexsynth[linux-window]'\n"
            "Or use your web browser instead:     python -m flexsynth --browser",
            file=sys.stderr,
        )
        return 2
    return outcome["code"]
