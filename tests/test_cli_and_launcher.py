"""The command line, the launcher, the shipped viewport files and the architecture rule."""

import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

from flexsynth import Project, __version__
from flexsynth.cli import main
from flexsynth.launcher import start_server
from flexsynth.server.app import DIST_DIR
from flexsynth.server.session import Session


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as e:
        main(["--version"])
    assert e.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_run_script(tmp_path: Path) -> None:
    out = tmp_path / "made_by_script.flexsynth"
    script = tmp_path / "script.py"
    script.write_text(
        "import sys\nfrom flexsynth import Project\n"
        "p = Project.new('scripted')\np.add_frame('ground', role='Ground')\np.save(sys.argv[1])\n",
        encoding="utf-8",
    )
    assert main(["run", str(script), str(out)]) == 0
    assert Project.load(out).name == "scripted"


def test_opening_a_bad_project_fails_cleanly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    bad = tmp_path / "bad.flexsynth"
    bad.write_text("{}", encoding="utf-8")
    assert main([str(bad), "--headless"]) == 2
    assert "Could not open" in capsys.readouterr().err


def test_server_starts_on_localhost_with_a_free_port() -> None:
    running = start_server(Session())
    try:
        assert running.port > 0 and "token=" in running.url
        with urllib.request.urlopen(f"http://127.0.0.1:{running.port}/healthz", timeout=5) as r:
            assert json.load(r)["version"] == __version__
    finally:
        running.stop()


def test_shipped_viewport_is_complete() -> None:
    """The prebuilt viewport must be in the package, and every file it loads must exist."""
    index = DIST_DIR / "index.html"
    assert index.is_file(), "run `make frontend` and commit flexsynth/web/dist"
    for ref in re.findall(r'(?:src|href)="\./([^"]+)"', index.read_text(encoding="utf-8")):
        assert (DIST_DIR / ref).is_file(), f"index.html refers to missing {ref}"


def test_engine_does_not_import_the_gui() -> None:
    """Architecture rule: the engineering/data layer must not pull in the server or the window."""
    code = (
        "import sys, flexsynth, flexsynth.model, flexsynth.screw, flexsynth.fact\n"
        "gui = ('fastapi', 'uvicorn', 'webview', 'flexsynth.server')\n"
        "bad = [m for m in gui if m in sys.modules]\n"
        "print(','.join(bad))\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "", f"GUI modules imported by the engine: {out.stdout.strip()}"
