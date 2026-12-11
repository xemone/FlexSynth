# FlexSynth architecture

**Status:** approved 2026-12-10. **Decision:** Option A (a Python engine plus a three.js viewport in a native window). Planning found no blocking problem. The risks and their mitigations are in §8.

## 1. The one rule

**Python owns all state and all mechanics.** The browser front end is a renderer and an input device. It receives scene snapshots and patches, draws them, and sends back *intents* ("move frame 7 to this pose", "run analysis X"). It never computes a stiffness, a stress or a pose that matters. As a result:

- everything in the GUI can be done from Python (scripts, the CLI, the in-app console), because the GUI goes through the same API;
- the owner never touches TypeScript; plugins are Python only;
- the front end can be tested with a fake backend, and the backend with no front end at all.

## 2. Process layout

```
python -m flexsynth
 └─ main process (asyncio)
     ├─ FastAPI app ── serves the prebuilt front end (flexsynth/web/dist, shipped in the wheel)
     │               └─ WebSocket /ws ── JSON messages + binary frames (meshes, fields)
     ├─ Session: Project (the pydantic scene graph), CommandStack (undo/redo), T0/T1 solvers in-process
     ├─ JobManager ── ProcessPoolExecutor (spawn) ── T2 jobs: FEA, topology optimization, sweeps
     │                 progress / partial results → queue → WebSocket; cancel = event + terminate
     └─ pywebview window → http://127.0.0.1:<random port>/?token=<random>
         (fallback: --browser opens the system browser; --headless runs with no window)
```

- The server binds to **127.0.0.1 only**, on a random port, and checks a per-launch token. No outside access.
- **T0** (< 16 ms) runs inline in the WebSocket handler, so a drag gives an immediate answer.
- **T1** (< 1 s) runs in a thread pool. If a newer intent arrives while one is still solving, the stale one is dropped ("latest wins").
- **T2** runs in separate processes. Each job streams `progress`, `partial` (for example a density field every N iterations) and `result`, and can be cancelled.

## 3. Package layout (Python)

```
flexsynth/
  __main__.py          launcher (window / --browser / --headless)
  cli.py               `flexsynth run script.py`, `flexsynth verify x.flexsynth --report out.html`
  api.py               the friendly scripting façade (Project.new, add_frame, require, synthesize, ...)
  model/               pydantic v2: Frame, Pose, roles, specs, FlexureElement, Joint, Actuator,
                       Material, Project; JSON (de)serialization with a schema version + migrations
  units.py             pint registry; conversion happens only at the API/UI boundary, SI inside
  geometry/            poses, quaternions, Euler conventions, curves (Cartesian/polar/body-frame), meshes
  screw/  fact/        twists, wrenches, adjoints, reciprocity, freedom/constraint spaces, MCM
  prbm/                elements (verified constants), kinetostatics, Jensen bistability, type synthesis
  beams/               elliptic, neb (shooting/FDM/WRM/Taylor-Padé/ADM), bcm (BCM/TBCM/BBCM/CBBCM/CBCM),
                       corotational (3D beam FE + arc-length), cosserat, buckling, contact
  flexures/            notch hinges, leaf/wire/cross-axis/LET/ICB/S-hinge, amplifiers
  energy/              U(q), stability classification, prestress, snap metrics
  fea/                 gmsh meshing, scikit-fem solvers, hyperelastic models + fit tool, adapters/
  optimize/            simp, robust, ground_structure, subdivision (+GA/DE), dimensional, surrogates
  verify/              strength, fatigue, warnings, trade-off metrics
  fabricate/           DFM rules per process, exporters, report (HTML/PDF)
  control/             actuators, inverse statics, identification, controller scaffolding (M10)
  plugins/             discovery (entry points + ~/.flexsynth/plugins/*.py), base classes, examples
  server/              FastAPI app, protocol (pydantic message models), session, job manager
  data/materials.json  each entry: values + source + verified flag
  web/dist/            the prebuilt front end (committed release artefact, built by `make frontend`)
frontend/              TypeScript + Vite + three.js (developers only; the owner never needs npm)
tests/                 pytest: unit, benchmarks/ (Section 9 of the brief), property (hypothesis), e2e (Playwright)
docs/                  references/, ARCHITECTURE.md, PLAN.md, DEPENDENCIES.md, UNVERIFIED.md, USER_GUIDE.md
```

Engineering modules depend only on `model`, `geometry` and `numpy`/`scipy`. They never import `server` or anything else from the GUI. A test enforces this rule (an import-linter contract).

## 4. Data model essentials

- **Scene graph of frames.** A `Frame` has an `id`, a `parent_id` and a local `Pose` (translation in m, a unit quaternion stored w-x-y-z). World poses are computed and cached, never stored. Re-parenting keeps the world pose unless the user asks otherwise.
- **Everything is addressable by id.** Specs, elements, joints and actuators refer to frames by id, so the scene stays consistent when frames move.
- **Commands.** Every change is a `Command` (do/undo, serializable). The GUI, the API and plugins all go through `CommandStack`. That gives undo/redo, a scriptable log, and diffs for the WebSocket.
- **Analyses and variants** hold *inputs + model id + results digest*. Results can be large, so they live in sidecar files (`.npz`/`.vtu`). The `.flexsynth` file is JSON with `schema_version` and a migrations table.
- **Conventions** (also in CLAUDE.md): SI inside; right-handed, Z-up; twist = [ω; v], wrench = [f; τ]; reciprocal product ω·τ + v·f; one adjoint [[R, 0], [p̂R, R]] moves both. A 6×6 stiffness K has rows and columns in twist order and gives the wrench as [τ; f], so it is symmetric with energy ½ tᵀKt (see CLAUDE.md).

## 5. Solver interfaces

```python
class Solver(Protocol):  # every analysis engine
    tier: Literal["T0", "T1", "T2"]

    def capabilities(self) -> set[str]: ...  # e.g. {"static", "large_deflection", "modal"}
    def solve(self, problem: Problem, progress: ProgressSink | None = None) -> Result: ...


class BeamSolver(Solver):  # planar/spatial beam problems
    def solve_beam(
        self, beam: BeamProblem
    ) -> BeamResult: ...  # shape, end pose, end wrench, energy


class ExternalAdapter(Solver):  # file-based: write deck → run → parse
    def available(self) -> bool: ...  # detects the executable/licence; never a hard dependency
```

- **Model-fidelity panel.** Every `Result` carries `model_id`, `assumptions`, `validity` (ok / near / outside, with the reason) and, where it exists, the realized 6×6 output stiffness. That lets PRBM, BCM, beam FE, solid FE and measurements line up in one table.
- **Default solver choice** comes from the benchmark tables (e.g. shooting vs. Galerkin vs. FDM for a given beam), recorded in `beams/registry.py`, not hard-coded at call sites.

## 6. Front end (thin client)

- three.js (WebGL2) scene that mirrors the Python scene graph; instanced glyphs for frames, constraint lines and springs; a shader-based scalar field for stress, safety factor and density.
- UI primitives (brief §3): transform gizmo, editable 3D dimension labels, radial menu, anchored spec cards, billboard mini-plots, motion scrubber, command palette, console overlay (sends code to the Python session, which runs it with the project API in scope).
- **As built in M1:** the viewport does no unit or transform maths. Every snapshot carries a `view` that Python computed: world poses, values already formatted in the display units, spec cards with their fields. Typed text goes back as text (`frame.edit`, `dimension.edit`, `spec.edit`) and Python parses it with pint. Undo keeps the whole project before and after each step (simple, and fine at M1 sizes); gizmo drags carry a `group` id so one drag is one undo step. Measuring two frames is a `measure` request answered by a `measurement` message.
- **As built in M2:** flexure elements (`Wire`, `Blade`, a discriminated union in `model/elements.py`) join two frames, `a` = fixed end, `b` = moving end; empty sizes or material mean an ideal constraint. `fact/mechanism.py` groups frames into rigid bodies (nearest ancestor with a body role), takes the flexures between a body and the ground as parallel constraints, and gives the constraint report (independent, redundant), the freedom space and, if every flexure has sizes and material, the 6×6 stiffness in body coordinates. Spaces are compared after dividing lengths by a length scale (the largest distance of a constraint line from the body origin), so ranks don't depend on units. Python sends each body's freedoms as `axis_view` records (kind, world point and direction, text, stiffness) and each spec's evaluation; the viewport only draws them (`frontend/src/flexures.ts`).
- **Planned, not built yet:** JSON Patch diffs instead of full snapshots, the radial menu, snapping to surfaces (needs M4 geometry).
- State flow (target): `snapshot` on connect, then `patch` messages (JSON Patch on the scene document), plus binary `field`/`mesh` frames keyed by id. Gizmo drags send at most one `intent` per animation frame and render the server's answer, so the display shows what Python computed rather than a local guess.
- Built with Vite into `flexsynth/web/dist`. CI checks that the committed `dist` matches the source.

## 7. Plugins

Drop a `.py` file into `~/.flexsynth/plugins/`, or install a package that declares the `flexsynth.plugins` entry point. Any subclass of `FlexureElement`, `Objective`, `Spec`, `Solver`, `BeamSolver`, `Actuator`, `HyperelasticModel` or `Controller` is registered. Its pydantic parameter model gives the GUI an auto-generated card, so a new element appears in the radial menu with editable fields and no front-end code. A plugin that fails to import is reported in the GUI and skipped; it never stops the app.

## 8. Risks and mitigations

| Risk | Mitigation |
|---|---|
| pywebview on Linux needs a system WebKitGTK or Qt WebEngine; WebGL2 support varies | `--browser` fallback; a startup check for WebGL2 with a clear message; document the apt packages in USER_GUIDE |
| OpenCascade bindings (OCP/build123d) are large and pinned to specific Python versions | Optional extra `flexsynth[cad]`; STEP import/export is disabled with a clear message when missing; pick the Python version that OCP supports (DEPENDENCIES.md) |
| gmsh wheels and licence (GPL) | Optional extra; check the licence before shipping (DEPENDENCIES.md) |
| T2 jobs in processes must not copy huge arrays | Shared memory / memmapped `.npy` for meshes and fields |
| Scope is very large | Milestones are vertical slices, each with benchmarks; nothing is "final" until benchmarks pass (PLAN.md) |
| Thin ribbons and shells (Xiong) are outside the beam/solid tool set | 3D co-rotational beam with torsion first; CalculiX shells for verification (PLAN.md Q4) |
