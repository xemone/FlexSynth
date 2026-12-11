# FlexSynth: notes for Claude

FlexSynth is a desktop app for designing, analysing and exporting compliant mechanisms in one 3D viewport. The owner is a **novice coder who works only in Python**. The owner's brief is `docs/PROMPT.md` (v4); its working rules apply. Read `docs/ARCHITECTURE.md` and `docs/PLAN.md` before changing anything substantial.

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
- **Spelling in the API:** US spelling (`analyze`, `analyze_body`). British-spelled names stay only as deprecated aliases, listed in `docs/USER_GUIDE.md`.
- **Displayed stiffness:** translations in N/mm, rotations in N·mm/rad. Every reported motion states its reference frame and point, and whether it is a pure slide, a pure turn, or a screw with its pitch.
- Planar beam convention (Wu 2023; Yılmaz 2013): s = arc length from the clamped end, θ(s) = tangent angle, positive counter-clockwise; Fx along the undeformed axis, Fy transverse, Mo at the free end.

## Citation rule (mandatory)

- Every engineering constant, empirical fit or closed-form formula in code carries a docstring citation: author, year, equation/table/figure number.
- If it can't be verified from `docs/references/` or a primary publication, mark it `# UNVERIFIED` in code **and** add it to `docs/UNVERIFIED.md`. Never invent coefficients.
- `docs/references/INDEX.md` lists what each source provides and the known errata (e.g. Wu Table 4.x Case 4 loads; Yılmaz "2.655" is 2.65).

## Reference PDFs: copyright, size and scans (PROMPT.md working rules 8 and 9)

- The repository is **public**. Commit a PDF only if it is openly redistributable (CC BY open access, public domain, US-Government work with unlimited distribution). Everything else goes in `.gitignore` and stays in the owner's local `docs/references/`.
- `docs/references/INDEX.md` records each PDF's licence, whether it is in git, and where to get it.
- Never commit a file over 50 MB. Git LFS only if the repository is private **and** the owner agrees.
- **Scanned sources** (notably R12, Hopkins 2007): machine-read text can be wrong. Check every value against the page image before using it, and cite page plus figure or equation number.
- Six non-redistributable PDFs are still in the history (commit 44a5113). Don't rewrite history without the owner's OK.

## No silent wrong answers (PROMPT.md working rule 10)

- If any part of a model is outside what the code can analyze (an unsupported element, chain or load case), the result says so in three places: the card, the API return value, and the spec status, which is **amber ("can't check fully")**, never green.
- Unsupported means "warned", never "ignored". Every such case has a test.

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
- **Platform rule:** a test that runs elsewhere but is skipped or deselected only on Windows is a gap: fix it, or list it as a known issue in the milestone summary.
- The owner works in a fresh `git clone` of the repository (an older local folder was not a clone, so `git pull` could not work there). Setup instructions must start from `git clone`.
- Give the owner commands that work in Windows PowerShell (e.g. `py -m flexsynth`, `.venv\Scripts\activate`).

## Working rules

- A milestone is signed off only when **all three** hold: (1) its acceptance tests pass in CI (`docs/PLAN.md`), including the Windows window test reporting `SMOKE RESULT: RENDERED` (a no-3D fallback is not a pass); (2) the owner's review items for it (`docs/PROMPT.md` §8, listed in the milestone summary) are done, or the owner has agreed to defer them; (3) the owner has followed `docs/USER_GUIDE.md` on their own Windows machine and confirmed it works. Don't start the next milestone before then.
- Small, reviewable commits. At the end of each milestone, write a short plain-language summary for a novice: what was built, how to run it, what to try.
- Before adding or pinning a dependency, check the current stable version, its licence and pip availability, and record them in `docs/DEPENDENCIES.md`.
- Never present a topology-optimization result as final until it has passed nonlinear FEA and fatigue verification.
