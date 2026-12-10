# Dependencies

Checked 2026-12-10 against the PyPI JSON API and the npm registry: latest stable version, release date, licence, and whether a Windows wheel (or a pure-Python wheel) exists. Re-check before raising a lower bound.

## Python version

- **Supported: Python 3.12–3.14. Recommended: 3.13.**
- Lower bound 3.12 because numpy 2.5, scipy 1.18 and pint 0.26 require ≥ 3.12.
- Upper bound < 3.15 because `cadquery-ocp` and `build123d` (the optional STEP/IGES extra) support < 3.15.
- python.org couldn't be reached from the build session, so the latest patch release wasn't checked there. Install the newest 3.13.x from python.org or the Microsoft Store on Windows.

## Runtime (installed by `pip install flexsynth`)

| Package | Version checked | Released | Licence | Windows wheel | Why |
|---|---|---|---|---|---|
| numpy | 2.5.5 | 2026-11-15 | BSD-3-Clause (+ bundled permissive) | yes | arrays, linear algebra |
| scipy | 1.18.1 | 2026-08-21 | BSD-3-Clause | yes | ODE/BVP solvers, sparse, optimize |
| pydantic | 2.14.4 | 2026-11-19 | MIT | yes | data model and message validation |
| fastapi | 0.166.0 | 2026-12-09 | MIT | yes (pure) | local HTTP + WebSocket server |
| uvicorn | 0.56.0 | 2026-12-07 | BSD-3-Clause | yes (pure) | ASGI server |
| websockets | 17.4 | 2026-10-30 | BSD-3-Clause | yes | WebSocket transport for uvicorn |
| pywebview | 6.2.1 | 2026-04-15 | BSD-3-Clause | yes (pure) | native window. On Windows it uses Edge WebView2 through `pythonnet` (installed automatically); on macOS WKWebView through pyobjc |
| pythonnet | 3.2.1 | 2026-10-08 | MIT | yes | (Windows only, pulled in by pywebview) |
| pint | 0.26.2 | 2026-10-19 | BSD-3-Clause | yes (pure) | units at the UI/API boundary |

## Optional extras

| Extra | Packages (version checked) | Licence | Notes |
|---|---|---|---|
| `linux-window` | pywebview[pyside6] → PySide6 6.12.1, QtPy 2.4.3 | PySide6: **LGPL-3.0** (or GPL); QtPy MIT | Linux only. Chosen over PyQt6 (GPL) and over GTK (needs system packages). |
| `mesh` (M4+) | trimesh 5.2.4 (MIT), meshio 5.3.5 (MIT, last release 2024-01-31), ezdxf 1.4.5 (MIT) | permissive | meshio is stable but slow-moving; keep an eye on it |
| `cad` (M4+) | build123d 0.14.0, cadquery-ocp 8.0.1.1.0 | Apache-2.0 (OCCT itself is LGPL-2.1 with exception) | large wheels; Python < 3.15 |
| `fea` (M6+) | scikit-fem 12.0.2 (BSD), pyamg 5.4.1 (MIT), gmsh 4.15.2 | gmsh is **GPL-2.0-or-later** | ⚠️ gmsh is GPL. It stays **optional**. **Owner decision (2026-12-10): call gmsh as a separate program, never import its Python module:** FlexSynth writes a geometry file, runs the `gmsh` executable, and reads the mesh file back. Final licence decision: see "Before any public release". |
| `opt` (M7+) | nlopt 2.11.0 (MIT; its MMA is Svanberg's), cma 4.6.0 (BSD-3-Clause) | permissive | |
| `control` (M10) | control 0.10.2 (BSD-3-Clause; PyPI name `control`, not `python-control`) | permissive | |
| external solver | CalculiX (separate program, GPL) | GPL | run as a separate process through a file-based adapter, never linked |

## Development only

| Package | Version checked | Licence |
|---|---|---|
| pytest | 9.2.0 | MIT |
| hypothesis | 6.170.39 | MPL-2.0 |
| pytest-asyncio | 1.5.0 | Apache-2.0 |
| httpx2 | 2.18.1 | BSD-3-Clause (needed by the FastAPI/Starlette 1.x TestClient; replaces httpx) |
| playwright | 1.65.3 | Apache-2.0 |
| ruff | 0.17.6 | MIT |
| mypy | 2.4.1 | MIT |

## Front end (developers only; the owner never needs Node)

| npm package | Version checked | Licence |
|---|---|---|
| three | 0.187.0 | MIT |
| @types/three | 0.187.0 | MIT |
| vite | 8.4.2 | MIT |
| typescript | 7.0.2 | Apache-2.0 |

Node.js 22 LTS was used to build. The built files are committed in `flexsynth/web/dist/`, so a normal install needs no Node.

## Before any public release (open decisions)

The owner will check these before sharing FlexSynth; this list is **not legal advice**.

1. **gmsh (GPL-2.0-or-later).** Currently optional and run as a separate program (above). Decide whether that is acceptable for the chosen FlexSynth licence, or drop it.
2. **CalculiX (GPL-2.0).** Used only as a separate program for cross-checks, same question as gmsh.
3. **PySide6 / Qt (LGPL-3.0)**, in the Linux window extra only. Check the LGPL conditions if FlexSynth is ever shipped as a bundled executable.
4. FlexSynth's own licence: not chosen yet.

## Version policy

- `pyproject.toml` sets a lower bound at the checked minor version and an upper bound below the next major version, e.g. `numpy>=2.5,<3`.
- `package-lock.json` pins the front-end toolchain exactly.
- Adding a dependency means adding a row here first: version, date, licence, Windows availability, and why.

## CI (GitHub Actions)

Versions are read from the CI log, not assumed (owner's instruction 2026-12-10). The "Versions" step prints the Python build; the "Set up job" step names the commit (SHA) each action resolved to.

All values below are from **CI run 48590488276** (commit cf02471, 2026-12-10), read from the job logs.

| Item | Version | Read from |
|---|---|---|
| actions/checkout | v5 → SHA fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09 | every job, "Set up job" |
| actions/setup-python | v6 → SHA ece7cb06caefa5fff74198d8649806c4678c61a1 | windows, linux, macos jobs, "Set up job" |
| actions/setup-node | v5 → SHA a0853c24544627f65ddf259abe73b1d18a591444 | frontend job, "Set up job" |
| Python, Windows | 3.13.17 (tags/v3.13.17:64e080d, Oct 21 2026) [MSC v.1944 64 bit (AMD64)] | windows job, "Versions" |
| Python, Linux | 3.12.16 and 3.14.10 (GCC 15.2.0) | linux jobs, "Versions" |
| Python, macOS | 3.13.17 (v3.13.17:64e080d3815, Oct 21 2026) [Clang 21.0.0] | macos job, "Versions" |
| pip | 26.3 (all jobs) | "Versions" |
| Node / npm | 22.23.5 / 10.9.9 | frontend job, "Versions" |

## System packages

- **Windows:** none. pywebview uses the Microsoft Edge WebView2 runtime, which ships with Windows 10 (updated) and Windows 11.
- **Linux (Ubuntu 24.04), for the native window:** `libegl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libxcb-randr0 libxcb-render-util0 libxcb-image0 libnss3 libxcomposite1 libxdamage1 libxrandr2 libxtst6 libxkbfile1 libdbus-1-3 libfontconfig1`. Verified 2026-12-10 by running the window smoke test under Xvfb.
