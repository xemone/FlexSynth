# FlexSynth: notes for Claude

FlexSynth is a desktop app for designing, analysing and exporting compliant mechanisms in one 3D viewport. The owner is a **novice coder who works only in Python**. Read `docs/ARCHITECTURE.md` and `docs/PLAN.md` before changing anything substantial.

## Ground rules

- **All engineering logic lives in the Python package `flexsynth/`.** The TypeScript front end (`frontend/`) only renders and sends intents. Never put mechanics in TypeScript.
- Engineering modules (`screw`, `fact`, `prbm`, `beams`, `flexures`, `energy`, `fea`, `optimize`, `verify`, `fabricate`, `control`) must not import `flexsynth.server` or any GUI code.
- Every user-visible feature must also be reachable from the Python API (`flexsynth.api`) and, where sensible, the CLI.
- Plugins are Python only (`~/.flexsynth/plugins/` or the `flexsynth.plugins` entry point).

## Units, frames and sign conventions

- **SI internally:** m, N, Pa, kg, s, rad. Convert only at the API/UI boundary with `flexsynth.units` (pint). UI defaults: mm, N, MPa, degrees.
- Right-handed frames, **Z up**. Poses are relative to the parent frame: translation + unit quaternion stored as (w, x, y, z). Euler angles exist only for display, with the convention stated.
- **Twist** = [ω; v], **wrench** = [f; τ], both 6-vectors in a stated frame. Reciprocal product = ω·τ + v·f. 6×6 stiffness and compliance matrices use the same ordering. Adjoint transforms move twists and wrenches between frames.
- Planar beam convention (Wu 2023; Yılmaz 2013): s = arc length from the clamped end, θ(s) = tangent angle, positive counter-clockwise; Fx along the undeformed axis, Fy transverse, Mo at the free end.

## Citation rule (mandatory)

- Every engineering constant, empirical fit or closed-form formula in code carries a docstring citation: author, year, equation/table/figure number.
- If it can't be verified from `docs/references/` or a primary publication, mark it `# UNVERIFIED` in code **and** add it to `docs/UNVERIFIED.md`. Never invent coefficients.
- `docs/references/INDEX.md` lists what each source provides and the known errata (e.g. Wu Table 4.x Case 4 loads; Yılmaz "2.655" is 2.65).

## Commands

- Install for development: `pip install -e ".[dev]"`
- Run the app: `python -m flexsynth` (`--browser` to use the system browser, `--headless` for no window)
- Tests: `pytest` (all), `pytest tests/benchmarks` (analytical benchmarks), `pytest -m "not slow"` (quick)
- Lint and types: `ruff check . && ruff format --check . && mypy flexsynth`
- Front end (developers only): `make frontend` builds `frontend/` into `flexsynth/web/dist/`
- GUI tests: `pytest tests/e2e` (Playwright, Chromium)

## Working rules

- A milestone is done only when its acceptance tests pass in CI (`docs/PLAN.md`).
- Small, reviewable commits. At the end of each milestone, write a short plain-language summary for a novice: what was built, how to run it, what to try.
- Before adding or pinning a dependency, check the current stable version, its licence and pip availability, and record them in `docs/DEPENDENCIES.md`.
- Never present a topology-optimization result as final until it has passed nonlinear FEA and fatigue verification.
