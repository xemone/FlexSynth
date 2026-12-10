"""The window smoke test must tell three outcomes apart (owner's requirement, 2026-12-10)."""

import pytest

from flexsynth.server.protocol import ViewportStatus
from flexsynth.server.smoke import MIN_DRAWN_PIXELS, classify, is_software_renderer


def _status(webgl2: bool, drawn: int, renderer: str = "ANGLE (NVIDIA GeForce)") -> ViewportStatus:
    return ViewportStatus(
        type="viewport.status",
        webgl2=webgl2,
        drawn_pixels=drawn,
        total_pixels=100_000,
        gl_renderer=renderer,
    )


def test_rendered_on_gpu() -> None:
    r = classify(True, _status(True, 20_000))
    assert (r.outcome, r.exit_code, r.software_rendering) == ("RENDERED", 0, False)
    assert r.line().startswith("SMOKE RESULT: RENDERED |")


def test_rendered_with_software_rendering_still_counts() -> None:
    r = classify(True, _status(True, 20_000, "ANGLE (Google, Vulkan (SwiftShader Device))"))
    assert (r.outcome, r.software_rendering) == ("RENDERED", True)
    assert "software=True" in r.line()


def test_fallback_without_webgl2_is_not_a_pass() -> None:
    r = classify(True, _status(False, 0, ""))
    assert (r.outcome, r.exit_code) == ("FALLBACK_NO_3D", 3)


@pytest.mark.parametrize(
    ("connected", "status"),
    [(False, None), (True, None), (True, _status(True, MIN_DRAWN_PIXELS - 1))],
    ids=["never-connected", "never-reported", "webgl2-but-blank"],
)
def test_real_failures(connected: bool, status: ViewportStatus | None) -> None:
    r = classify(connected, status)
    assert (r.outcome, r.exit_code) == ("FAILED", 1)


@pytest.mark.parametrize(
    ("renderer", "software"),
    [
        ("ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero)))", True),
        ("llvmpipe (LLVM 17.0.6, 256 bits)", True),
        ("ANGLE (Microsoft, Microsoft Basic Render Driver Direct3D11)", True),
        ("ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0)", False),
        ("Apple M2", False),
    ],
)
def test_software_renderer_detection(renderer: str, software: bool) -> None:
    assert is_software_renderer(renderer) is software
