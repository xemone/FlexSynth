"""Classify a window smoke test into exactly one of three outcomes.

The owner's requirement (2026-12-10): the test must tell apart

* ``RENDERED``: the 3D view drew the scene. Software rendering (no GPU) is fine, and is
  reported, so CI on GPU-less runners still counts as a real pass of the 3D view.
* ``FALLBACK_NO_3D``: the viewport connected but has no WebGL2, so it showed the
  "FlexSynth needs WebGL2" message instead of the 3D view. **Not a pass.**
* ``FAILED``: anything else, e.g. the viewport never connected, never reported, or
  claimed WebGL2 but drew nothing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from flexsynth.server.protocol import ViewportStatus

Outcome = Literal["RENDERED", "FALLBACK_NO_3D", "FAILED"]

#: Exit codes of ``python -m flexsynth --smoke-test``.
EXIT_CODES: dict[Outcome, int] = {"RENDERED": 0, "FAILED": 1, "FALLBACK_NO_3D": 3}

#: The empty scene's grid and axes cover thousands of pixels at any window size; a frame
#: with fewer than this many non-background pixels means nothing was really drawn.
MIN_DRAWN_PIXELS = 500

_SOFTWARE_RENDERERS = ("swiftshader", "llvmpipe", "softpipe", "warp", "basic render", "software")


def is_software_renderer(gl_renderer: str) -> bool:
    """True if the renderer string names a CPU (software) rasteriser rather than a GPU."""
    r = gl_renderer.lower()
    return any(s in r for s in _SOFTWARE_RENDERERS)


@dataclass(frozen=True)
class SmokeResult:
    outcome: Outcome
    detail: str
    gl_renderer: str = ""
    software_rendering: bool | None = None
    drawn_pixels: int = 0
    total_pixels: int = 0

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.outcome]

    def line(self) -> str:
        """One machine- and human-readable summary line (CI greps for it)."""
        return (
            f"SMOKE RESULT: {self.outcome} | {self.detail} | renderer={self.gl_renderer or '-'}"
            f" | software={self.software_rendering} | drawn_pixels={self.drawn_pixels}"
            f"/{self.total_pixels}"
        )


def classify(connected: bool, status: ViewportStatus | None) -> SmokeResult:
    if not connected:
        return SmokeResult("FAILED", "the viewport never connected to Python")
    if status is None:
        return SmokeResult("FAILED", "the viewport connected but never reported its drawing status")

    def result(outcome: Outcome, detail: str, software: bool | None = None) -> SmokeResult:
        return SmokeResult(
            outcome,
            detail,
            gl_renderer=status.gl_renderer,
            software_rendering=software,
            drawn_pixels=status.drawn_pixels,
            total_pixels=status.total_pixels,
        )

    if not status.webgl2:
        return result("FALLBACK_NO_3D", "no WebGL2: the 'needs WebGL2' message was shown")
    software = is_software_renderer(status.gl_renderer)
    if status.drawn_pixels < MIN_DRAWN_PIXELS:
        detail = f"WebGL2 present but only {status.drawn_pixels} pixels were drawn"
        return result("FAILED", detail, software)
    how = "software rendering (no GPU)" if software else "GPU rendering"
    return result("RENDERED", f"3D view drawn with {how}", software)
