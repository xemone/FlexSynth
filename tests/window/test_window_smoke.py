"""Opens the real native window and checks the viewport inside it connects to Python.

Needs a desktop session, so it only runs when FLEXSYNTH_WINDOW_TESTS=1 (set in CI; on Linux
CI runs it under a virtual display, Xvfb). On Windows the window uses Edge WebView2.
"""

import os
import subprocess
import sys

import pytest

pytestmark = [
    pytest.mark.window,
    pytest.mark.skipif(
        os.environ.get("FLEXSYNTH_WINDOW_TESTS") != "1",
        reason="needs a desktop session; set FLEXSYNTH_WINDOW_TESTS=1 to run",
    ),
]


def test_native_window_opens_and_viewport_connects() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "flexsynth", "--smoke-test", "60"],
        capture_output=True,
        text=True,
        timeout=180,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, f"window smoke test failed:\n{output}"
    assert "SMOKE TEST: viewport connected; 3D (WebGL2) available: True" in output
