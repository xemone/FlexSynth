"""Opens the real native window and checks the viewport inside it connects to Python.

Needs a desktop session, so it only runs when FLEXSYNTH_WINDOW_TESTS=1 (set in CI; on Linux
CI runs it under a virtual display, Xvfb). On Windows the window uses Edge WebView2.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.window,
    pytest.mark.skipif(
        os.environ.get("FLEXSYNTH_WINDOW_TESTS") != "1",
        reason="needs a desktop session; set FLEXSYNTH_WINDOW_TESTS=1 to run",
    ),
]


def test_native_window_renders_3d_view() -> None:
    """Passes only for RENDERED. The 'no 3D graphics' fallback is reported as its own failure."""
    # CI sets FLEXSYNTH_SMOKE_REPORT so it can show the result in the run summary.
    report = Path(
        os.environ.get("FLEXSYNTH_SMOKE_REPORT") or Path(tempfile.mkdtemp()) / "smoke.json"
    )
    env = {**os.environ, "FLEXSYNTH_SMOKE_REPORT": str(report)}
    result = subprocess.run(
        [sys.executable, "-m", "flexsynth", "--smoke-test", "60"],
        capture_output=True,
        text=True,
        timeout=180,
        env=env,
    )
    output = result.stdout + result.stderr
    print(output)  # shown in the CI log with pytest -s
    lines = [ln for ln in output.splitlines() if ln.startswith("SMOKE RESULT:")]
    assert lines, f"FAILED: no SMOKE RESULT line (crash before the viewport reported):\n{output}"
    line = lines[-1]
    if "SMOKE RESULT: FALLBACK_NO_3D" in line:
        pytest.fail(f"FALLBACK_NO_3D: the window opened but had no 3D graphics:\n{line}")
    assert "SMOKE RESULT: RENDERED" in line, f"FAILED:\n{line}\n{output}"
    assert result.returncode == 0, output
    data = json.loads(report.read_text())
    assert data["outcome"] == "RENDERED"
    assert data["drawn_pixels"] >= 500
