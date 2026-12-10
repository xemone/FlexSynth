"""Command line: ``python -m flexsynth`` (or ``flexsynth``).

Examples (Windows PowerShell)::

    py -m flexsynth                       # open the app
    py -m flexsynth my_design.flexsynth   # open the app with a project
    py -m flexsynth --browser             # use your web browser instead of a window
    py -m flexsynth run my_script.py      # run a Python script with no window
"""

from __future__ import annotations

import argparse
import runpy
import sys
from pathlib import Path

from flexsynth import __version__
from flexsynth.model import Project, ProjectError


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flexsynth", description="FlexSynth compliant-mechanism designer"
    )
    parser.add_argument("--version", action="version", version=f"FlexSynth {__version__}")
    sub = parser.add_subparsers(dest="command")

    app = sub.add_parser("app", help="open the app (the default)")
    _add_app_args(app)

    run = sub.add_parser("run", help="run a Python script that uses the flexsynth API, no window")
    run.add_argument("script", type=Path)
    run.add_argument("script_args", nargs=argparse.REMAINDER)
    return parser


def _add_app_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("project", nargs="?", type=Path, help="a .flexsynth file to open")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--browser", action="store_true", help="use the web browser, not a window")
    mode.add_argument("--headless", action="store_true", help="start the server only, no window")
    p.add_argument("--port", type=int, default=0, help="server port (default: any free port)")
    p.add_argument(
        "--smoke-test",
        type=float,
        metavar="SECONDS",
        help="open the window, check the viewport connects within SECONDS, then exit (for CI)",
    )


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in {"app", "run", "-h", "--help", "--version"}:
        argv = ["app", *argv]  # `flexsynth file.flexsynth --browser` means `flexsynth app ...`
    args = _build_parser().parse_args(argv)

    if args.command == "run":
        script = args.script.resolve()
        if not script.is_file():
            print(f"no such script: {script}", file=sys.stderr)
            return 2
        sys.argv = [str(script), *args.script_args]
        runpy.run_path(str(script), run_name="__main__")
        return 0

    from flexsynth import launcher

    project, path = None, None
    if args.project is not None:
        try:
            project, path = Project.load(args.project), str(args.project.resolve())
        except ProjectError as e:
            print(f"Could not open {args.project}: {e}", file=sys.stderr)
            return 2
    mode: launcher.Mode = "browser" if args.browser else "headless" if args.headless else "window"
    return launcher.run(mode, project, path, port=args.port, smoke_test_seconds=args.smoke_test)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
