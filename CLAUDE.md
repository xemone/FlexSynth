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
- **Twist** = [ω; v], **wrench** = [f; τ], both 6-vectors in a stated frame. Reciprocal product = ω·τ + v·f. One adjoint `[[R, 0], [p̂R, R]]` moves both twists and wrenches between frames (`flexsynth.screw.adjoint`).
- **6×6 stiffness K:** rows and columns in twist order [ω; v]; it gives the wrench reordered as [τ; f], so K is symmetric and the energy is ½ tᵀKt (w = ΔKt). Compliance C = K⁻¹. Frame change: K_parent = Ad⁻ᵀ K Ad⁻¹ (`flexsynth.screw.stiffness`).
- **Bodies** (M2): a frame belongs to the rigid body of its nearest ancestor-or-self with role Ground, Output, Input or RigidBody. Flexure elements run from end `a` to end `b`; the analysis works out which end is on ground.
- Planar beam convention (Wu 2023; Yılmaz 2013): s = arc length from the clamped end, θ(s) = tangent angle, positive counter-clockwise; Fx along the undeformed axis, Fy transverse, Mo at the free end.

## Citation rule (mandatory)

- Every engineering constant, empirical fit or closed-form formula in code carries a docstring citation: author, year, equation/table/figure number.
- If it can't be verified from `docs/references/` or a primary publication, mark it `# UNVERIFIED` in code **and** add it to `docs/UNVERIFIED.md`. Never invent coefficients.
- `docs/references/INDEX.md` lists what each source provides and the known errata (e.g. Wu Table 4.x Case 4 loads; Yılmaz "2.655" is 2.65).

## Sources behind a paywall (standing rule from the owner)

- **Skip any reference that is behind a paywall.** Don't look for unofficial copies, mirrors or shadow libraries, and don't ask the owner to find one.
- Material the publisher offers free (an official sample chapter, open access, an author's institutional repository) is fine.
- When a source is skipped, add it to `docs/UNVERIFIED.md`: what is missing, and **which features and tests depend on it**. Then carry on: build the feature from first principles where possible, mark the affected values `# UNVERIFIED`, and keep any benchmark that needs the source skipped (with the reason) rather than deleted.
- Test reference values must come from closed-form results derived in the test itself, or from a source in `docs/references/`, never from an unchecked or paywalled handbook.

## Assumptions awaiting the owner's review

- Rules that Claude inferred (not stated by a source) live in `docs/assumptions/`, each file marked **ASSUMPTION – NOT REVIEWED** until the owner approves it.
- No test may depend on an unreviewed assumption. Such tests are written but marked `pytest.mark.skip(reason="awaiting owner review of docs/assumptions/...")`.

## Commands

- Install for development: `pip install -e ".[dev]"`
- Run the app: `python -m flexsynth` (`--browser` to use the system browser, `--headless` for no window)
- Tests: `pytest` (all), `pytest tests/benchmarks` (analytical benchmarks), `pytest -m "not slow"` (quick)
- Lint and types: `ruff check . && ruff format --check . && mypy flexsynth`
- Front end (developers only): `make frontend` builds `frontend/` into `flexsynth/web/dist/`
- GUI tests: `pytest tests/e2e` (Playwright, Chromium)

## Platforms

- **The owner uses Windows.** The native window (pywebview, which uses Microsoft Edge WebView2 there) must be tested on Windows first; CI runs the window smoke test on `windows-latest`. Linux and macOS are also supported.
- Give the owner commands that work in Windows PowerShell (e.g. `py -m flexsynth`, `.venv\Scripts\activate`).

## Working rules

- A milestone is signed off only when **both** (1) its acceptance tests pass in CI (`docs/PLAN.md`), including the Windows window test reporting `SMOKE RESULT: RENDERED` (a no-3D fallback is not a pass), **and** (2) the owner has followed `docs/USER_GUIDE.md` on their own Windows machine and confirmed it works. Don't start the next milestone before then.
- Small, reviewable commits. At the end of each milestone, write a short plain-language summary for a novice: what was built, how to run it, what to try.
- Before adding or pinning a dependency, check the current stable version, its licence and pip availability, and record them in `docs/DEPENDENCIES.md`.
- Never present a topology-optimization result as final until it has passed nonlinear FEA and fatigue verification.
