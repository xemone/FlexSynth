# Claude Code Prompt — FlexSynth: a Unified 3D Compliant-Mechanism Design Application

> Paste everything below the line into Claude Code (start in **plan mode**). Before you start, copy the 12 research PDFs listed in Section 10 into `docs/references/` using the file names given there. "FlexSynth" is a working name; rename it if you like.
>
> **v2 changes:** grounded in the attached corpus. It adds: verified PRBM constants; enumerative type synthesis; the energy stability test; shooting, weighted-residual, Cosserat and body-frame beam-constraint solvers; matrix-based compliance modeling; displacement amplifiers; prestress, snap-through and hyperelastic analysis; multi-material and contact-aided design; control-point/subdivision shape optimization with genetic algorithms; an actuation and control module; and new benchmarks drawn from the papers.
>
> **v3 changes:** Windows 11 is the primary platform (PowerShell setup, WebView2 check, Windows path tests). ANSYS Mechanical APDL via PyMAPDL is a fully supported verification solver, with licence detection, a student problem-size guard, and saved APDL decks. The Sakhaei ratchet paper is removed.
>
> **v4 changes:** the Hopkins FACT thesis (MIT, 2007) joins the local corpus as R12, and the FACT section is rewritten against it. Requirements learned at the M2 review are added: unanalysed-element warnings, redundancy and near-singularity detection, an explicit freedom threshold, reference points and screw pitch, hand-calculation unit checks, and one API spelling. There is a new M2.1 milestone (serial/hybrid chains, constraint-line picking, Hopkins benchmarks) and a reference-PDF policy covering copyright, repo visibility and file size.

---

## 0. Your role and how to work

You are a senior applied mechanical engineer who specializes in compliant mechanisms and flexure design. You are also a senior software engineer. You are building **FlexSynth**, a desktop application for designing, synthesizing, analyzing and exporting compliant mechanisms. Nearly all user interaction happens inside **one unified 3D viewport**.

The owner of this project is a **novice coder**. They will only work directly with the **Python layer**. So:

- Put **all engineering logic** (kinematics, screw theory, PRBM, beam models, FEA, optimization, fatigue, import/export) in a typed, documented **Python package**.
- Make the 3D front end a **thin client**. It renders scene state and sends user intents. It never computes mechanics.
- The user extends the app by writing **Python plugins** (new flexure elements, objectives, materials, solvers). They never edit TypeScript.
- Everything the GUI does can also be done from a **Python scripting API** and a **headless CLI**.

Working rules:

1. **Plan first.** Before writing code, read every PDF in `docs/references/`. Write `docs/references/INDEX.md`, which maps each source to the modules, equations, material models and benchmarks you will take from it (Section 10 gives the expected mapping; correct it where the full text differs). Then write `docs/ARCHITECTURE.md` and `docs/PLAN.md`. Ask me any blocking questions in one batch, then wait for my approval.
2. **Create `CLAUDE.md`** at the repo root. It records the conventions in this prompt (units, frames, sign conventions, test commands, the citation rule) so later sessions follow them.
3. **Platform: Windows 11 x64 is primary.** The owner develops and runs on Windows. Every feature must install and run natively on Windows with `pip` in a normal Python venv, with no WSL, no Docker and no admin rights beyond the Python install. Use `pathlib` everywhere; don't hard-code `/` paths; write PowerShell (`.ps1`) helper scripts, not bash or `make`. Linux and macOS are secondary: keep them working in CI, but a Windows failure blocks a milestone and a Linux-only failure doesn't.
4. **Check current versions.** For every dependency, look up the current stable version and its **Windows** install method (wheel availability for `win_amd64`) before pinning. Don't rely on memory, and record what you checked in `docs/DEPENDENCIES.md`.
5. **Citation rule.** Every engineering constant, empirical fit, or closed-form formula in code must carry a docstring citation (author, year, equation or table number). If you can't verify a value from a source in `docs/references/` or a primary publication, mark it `# UNVERIFIED` and list it in `docs/UNVERIFIED.md`. Never make up coefficients.
6. **Test against analytical benchmarks** (Section 9) before moving to the next milestone. A milestone is done only when its acceptance tests pass in CI.
7. Work in small, reviewable commits. At the end of each milestone, write a short summary in plain language for a novice: what was built, how to run it, and what to try.
8. **Reference PDFs, copyright and repo size.** Record each PDF's licence in `INDEX.md` (open access CC BY, public domain, arXiv, publisher copyright, thesis). **Only commit openly redistributable PDFs to a public repository.** List the others in `.gitignore` and keep them local: they must still be in the owner's working copy, and `INDEX.md` must say where to get each one. Never commit a file over 50 MB (GitHub warns at 50 MB and rejects files over 100 MB). Use Git LFS for large files only if the repo is private and the owner agrees.
9. **Scanned sources.** Some references are scans with machine-read text, notably R12 (Hopkins). Machine-read equations, matrices and table values can be wrong. Before coding any value from a scanned page, check it against the page image, and cite the page and figure or equation number.
10. **No silent wrong answers.** If any part of a model is outside what the current code can analyse (an unsupported element, chain or load case), the result must say so on the card, in the API return value and in the spec status (amber, never green). Unsupported means "warned", never "ignored".

---

## 1. Recommended architecture (ranked)

Choose **Option A** unless planning shows a blocking problem. If it does, explain why in `ARCHITECTURE.md` and propose B.

**Option A (recommended): Python engine + three.js viewport in a native window**
- Backend: Python 3.12+, `numpy`, `scipy`, `FastAPI` + WebSocket for live updates, `pydantic` v2 models for all scene and spec data.
- Frontend: TypeScript + Vite + three.js (WebGL2; WebGPU optional later). Bundle it as static files served by the Python app.
- Shell: `pywebview` opens a native window. On Windows it uses the Edge WebView2 runtime; detect it at startup and give a plain-language message with the download link if it's missing. `python -m flexsynth` launches everything. The user never runs npm. Ship the prebuilt frontend in the Python package, and include a `scripts\build_frontend.ps1` step for developers only.
- Provide `scripts\setup.ps1`, which creates the venv, installs the package and runs a self-check (Python version, WebView2, GPU/WebGL2, optional solvers found). Provide a Start-menu/desktop shortcut option.
- Why: three.js gives the best interactive 3D tooling (gizmos, picking, overlays, instancing, shaders for stress fields). The Python boundary keeps the user in Python.

**Option B (fallback): pure Python with PySide6 + PyVista/VTK**
- Simpler packaging and one language. 3D widgets, gizmos and in-viewport UI are much clunkier, though, so the unified-3D-GUI goal suffers.

**Compute backends (all Python, behind a common `Solver` interface):**

| Tier | Target latency | Use | Implementation |
|---|---|---|---|
| T0 live | < 16 ms per drag frame | PRBM kinetostatics, screw/FACT rank checks, 6×6 compliance-matrix assembly | Own numpy code, vectorized |
| T1 interactive | < 1 s | Large-deflection beam networks (co-rotational 3D beam FE; chained beam-constraint model), notch-hinge compliance, bistability energy sweeps | Own code + `scipy.sparse` |
| T2 batch | seconds–minutes, background worker with progress streaming | 3D solid FEA (linear and geometrically nonlinear), modal, buckling, topology optimization, ML-assisted dimensional optimization | `scikit-fem` (pure pip) by default; optional **CalculiX** or **FEniCSx/dolfinx** adapters for nonlinear solid verification; `gmsh` for meshing; `pyamg` for preconditioning; optional `cupy` for GPU |

**External solver adapters (behind the same `Solver` interface):** the reference papers validate with commercial FEA: ANSYS (Hull & Canfield 2004; Hull et al. 2007; Dragone et al. 2022), Abaqus/Standard (Xiong et al.), and COMSOL with a Monte-Carlo parameter search (Abedi et al. 2023). Define one adapter contract (model in → mesh, materials, BCs, load steps; results out → displacements, reactions, stresses, energies, modes) so any backend can verify any design. Never make a commercial tool a **hard** dependency: the app must install and run fully without it.

- **ANSYS Mechanical APDL: first-class, fully supported verification solver.** The owner has ANSYS installed on this Windows machine. Build this adapter properly, not as a stub, using **PyMAPDL** (`ansys-mapdl-core`; `launch_mapdl()` finds and starts a local MAPDL install and connects over gRPC). In planning, check the current PyMAPDL docs for Windows setup, version compatibility with the installed ANSYS release, and how it locates the executable and the licence.
  - **What is installed on the owner's machine** (checked 10 Dec 2026, read-only): **Ansys Student**, not a commercial licence. The install is under `C:\Program Files\ANSYS Inc\ANSYS Student\`:
    - `v261`: **2026 R1** (package R261RC2P01). This is the **target**. MAPDL is at `v261\ansys\bin\winx64\ANSYS261.exe`.
    - `v242`: 2024 R2 (package R242RC1P01). Fallback.
    - `v252`: 2025 R2, Electronics Desktop only, with no MAPDL. Ignore it.
    - `v271`: looks incomplete. It has no build date, install ID or uninstaller, and its MAPDL binaries are named `ANSYS261.exe`. Don't use it unless the self-check confirms it's a valid 2027 R1 install.
  - **Student-edition launch rules:**
    - This is a non-standard install path, so pass the executable to `launch_mapdl(exec_file=...)` explicitly and store it in the user settings. Don't rely on PyMAPDL's default search location.
    - Launch in **shared-memory mode (`-smp`)** by default. Ansys forum users report that switching to SMP fixes MPI/distributed start-up failures on Student installs.
    - Default to **4 cores and no GPU**. An Ansys employee advises at most 4 cores and 0 GPUs for the free Student version; older Student FAQs mention up to 16 SMP cores. Make both settings user-adjustable, and have the self-check probe what actually works.
    - Use the 128K structural node/element limit from the next bullet as the default guard.
    - Check whether PyMAPDL's gRPC mode works with Ansys Student 2026 R1. If it doesn't, fall back to batch mode: write an APDL deck, run `ANSYS261.exe -b -smp -i deck.inp -o out.out`, and parse the result files (for example with `ansys-mapdl-reader` or DPF). Ansys staff have not confirmed in public whether PyMechanical works with Student licences, so use MAPDL, not Mechanical, for automation.
  - **Detection:** at startup, find the installed ANSYS versions and the licence type. Show the result in the self-check and in the solver picker. If MAPDL can't start, show the exact reason (no licence, wrong version, executable not found) in plain language, and fall back to the built-in solvers.
  - **Licence limits:** the owner's Student licence caps problem size, so this guard is required, not optional. Ansys staff on the official student forum give 128K nodes/elements for structural physics; older releases used 32K. Contact and remote-point elements are added at solve time, so they count too. Read the actual limit from the licence where possible, otherwise make it a user setting. Estimate the node and element count before submitting, warn before exceeding it, and offer automatic mesh coarsening. Record which licence tier produced each result in the design report.
  - **Capabilities to map:** linear static; large-deflection static (`NLGEOM,ON`) with arc-length (`ARCLEN`) for snap-through; multi-step prestress (assembly step, then operation); modal; linear and nonlinear buckling; transient (full) for snap time; contact (CONTA/TARGE pairs from faces tagged in the viewport); hyperelastic materials (`TB,HYPER` with neo-Hookean, Yeoh and Mooney–Rivlin options, matching the in-app fit tool); and beam models (BEAM188/189) for cross-checking the beam solvers.
  - **Workflow:** mesh in gmsh (or let MAPDL mesh imported STEP geometry), map the viewport's Ground/Input/Output faces to rigid remote points (CERIG or MPC184), solve in a background worker, and stream progress (substep, convergence) to the viewport. Parse results back into the common result object, and show them in the model-fidelity panel next to the PRBM, beam and scikit-fem predictions.
  - **Optimization in the loop:** the subdivision + GA engine (Hull & Canfield 2004) and the dimensional optimizer can use ANSYS as the evaluator, with a persistent MAPDL session, batching, and a result cache keyed by geometry hash.
  - **Always keep the deck:** save each generated APDL input file with the project, so any result can be reproduced or opened in ANSYS directly.
- **CalculiX:** a working open-source fallback adapter. Use a Windows build, and record its source in `DEPENDENCIES.md`.
- **Abaqus** (Python input file) and **COMSOL** (`mph` / LiveLink): stubs that activate only when a licensed install is detected.

Run T2 jobs in a separate process (a job queue). Stream intermediate results (density field, deformed mesh, convergence plot) to the viewport. Make every job cancellable.

**Geometry and I/O:** `trimesh` (STL, OBJ, PLY, GLB/glTF, 3MF), OpenCascade via `OCP`/`cadquery-ocp` or `build123d` (STEP and IGES import; STEP export of synthesized B-rep), `meshio`, `ezdxf` (DXF export for planar laser/waterjet/wire-EDM parts). Before adding any dependency, verify its license and pip/conda availability, and record both in `DEPENDENCIES.md`.

---

## 2. Core data model (Python, pydantic)

Store all state as a **scene graph of frames**. Positions and orientations are always **relative to a parent frame**, which matches how the user thinks ("this output point is 40 mm above and rotated 15° from the input").

- `Frame`: id, name, parent id, local pose (translation + unit quaternion; show Euler angles in the UI with a selectable convention), role.
- **Roles:** `Ground`, `Input` (actuation port), `Output` (end-effector or stage), `RigidBody` (stage/link), `Waypoint` (path point), `KeepOut`, `DesignDomain`, `Mount` (bolt/clamp interface).
- `BehaviorSpec` attached to a frame or a frame pair (Section 4).
- `FlexureElement` (blade/leaf, wire, notch: circular / elliptical / corner-filleted / V, **S-shaped hinge** (Abedi et al. 2023), cross-axis pivot, LET joint, curved beam, folded beam, initially curved beam (ICB), user plugin). Each has geometry, material, the two frames it connects, and a `compliance_6x6()` method valid near the current configuration. A beam's axis curve can be defined in Cartesian, polar, or body-frame (intrinsic, angle-vs-arc-length) form, with conversion to the body frame (Wu 2023, Ch. 3–4). Cross-section I(s) and modulus E(s) may vary along the arc length (Yilmaz 2013, Eq. 3.24).
- `Joint`: besides flexures, conventional revolute/prismatic joints are allowed. This supports **partially compliant** mechanisms (Howell's classification, Ch. 1) and **kinematic-joint-actuated** compliant mechanisms (Wu 2023, §5.2.4).
- `Actuator` (Section 5.10): piezo stack, pneumatic artificial muscle, cable/tendon, motor, SMA, or user plugin, attached to Input frames.
- `Material`: E, ν, ρ, σ_y, ultimate strength, endurance/fatigue strength (with the cycles it refers to), S-N data optional, creep/stress-relaxation flag for polymers, process tags, and an optional **hyperelastic model** (neo-Hookean, Yeoh, 5-parameter Mooney–Rivlin) with fitted parameters and the strain range of the fit. Soft TPU and elastomer designs need these (Dragone et al. 2022 use 5-parameter Mooney–Rivlin for NinjaFlex TPU; Thuruthel et al. use a Yeoh elastomer). A part can have **multiple material regions** for multi-material additive manufacturing (the Designs review names multi-material 3D/4D printing as a fast-growing front). Load the library from `materials.json`. Every entry has a `source` field and a `verified: bool` flag. The UI shows unverified materials with a warning badge and the reminder "check against your supplier datasheet".
- `Project`: frames, specs, elements, imported geometry, analyses, design variants, undo history. Save as a versioned JSON (`.flexsynth`) plus sidecar binary meshes.

**Conventions:** SI internally (m, N, Pa, rad). The UI defaults to mm, N, MPa, degrees with unit-aware inputs (`pint`). Right-handed frames, Z-up. Twists are `[ω; v]` and wrenches `[f; τ]`, both 6-vectors in a stated frame. Use the reciprocal product `ω·τ + v·f`. Write all of this in `CLAUDE.md`.

---

## 3. The unified 3D interface

Nearly every action happens in the viewport. Allowed non-viewport UI: a slim top bar (mode switcher, undo/redo, project name), a command palette (Ctrl/Cmd+K), and **floating panels anchored to 3D objects**. No traditional property-sheet sidebar.

### 3.1 Interaction primitives
- **Place frames** by clicking in space, on a grid, on imported geometry (surface snapping with the normal aligned to Z), or relative to a selected frame (typed offset).
- **Transform gizmo** (translate/rotate, local/parent/world space, snapping by increment). Click any **dimension label** drawn in 3D (distance or angle between frames) to type an exact value.
- **Radial context menu** on right-click: role, add behavior spec, connect with flexure, duplicate with symmetry, mirror plane, circular pattern.
- **Anchored spec cards:** small HUD cards attached to frames. They show and edit the behavior spec, collapse to icons, and are color-coded by spec satisfaction (met / near / violated).
- **Direct-manipulation behavior authoring:**
  - Drag an "intent arrow" or "intent arc" out of a frame to declare a desired translation or rotation DOF. Arrow length sets the range of motion.
  - Draw a 3D path through waypoints for path generation.
  - Sketch a **force–displacement curve** on a mini-plot billboard next to the frame (presets: linear spring, constant-force, bistable, snap-through, zero-stiffness, progressive).
- **Visual layers (toggleable):** freedom space (twist axes as colored lines, helical pitch glyphs), constraint space (wrench lines), PRBM overlay (rigid links plus torsion-spring glyphs at characteristic pivots), stress/strain contour, safety-factor contour, fatigue-life contour, density field (TO), deformed shape with scale slider, parasitic-motion error vectors, compliance eigen-screws, energy landscape.
- **Motion scrubber:** a timeline at the bottom of the viewport animates the mechanism through its input range. Plots (force, stress, energy) show as billboards that update as you scrub.
- **Region painting:** paint material regions directly onto a solid or voxel domain (multi-material AM). Tag faces as **contact surfaces** (contact-aided mechanisms, interlocking geometry).
- **Assembly/prestress step:** declare that a part is made in one shape (for example flat) and then assembled into a constrained, prestressed state. Drag the clamp frames to their assembled poses. The viewport shows the as-fabricated shape as a ghost and the prestressed shape as the live one (Xiong et al., in-plane prestressed bistable mechanisms).
- **Actuator placement:** drop actuators onto Input frames (piezo stack, pneumatic muscle, cable). Their stroke and blocked force show as glyphs.
- **Compare mode:** ghost overlays of design variants. Click a variant to promote it.
- **Python console overlay** (toggle with the backtick key): an embedded REPL bound to the live project API.

### 3.2 Modes (same viewport, different tools)
1. **Specify:** frames, behaviors, envelopes, materials, process.
2. **Synthesize:** FACT/screw-theory concept generation, PRBM type synthesis, topology optimization, dimensional optimization.
3. **Analyze:** kinetostatics, large-deflection, FEA, modal, buckling, bistability.
4. **Verify:** stress limits, fatigue, parasitic error, manufacturability checks; generates a pass/fail checklist.
5. **Fabricate:** export and DFM report.

---

## 4. Behavior specification (what users can request of points)

Each spec is a typed object that can be evaluated against any candidate design and returns a normalized residual. That makes specs usable as both checks and optimization objectives or constraints.

- **Degrees of freedom:** a desired freedom space as a set of twists (pure rotation axes, translations, screws with pitch) relative to a reference frame; everything else is to be constrained.
- **Range of motion** per DOF.
- **Stiffness:** a target stiffness per DOF, or a full target 6×6 stiffness/compliance matrix. Also **stiffness ratios** (off-axis / on-axis), which is the key precision-flexure metric.
- **Force–displacement curve** (sampled), including constant-force and bistable targets: number and location of stable equilibria, energy barrier height, peak snap force.
- **Path generation / motion generation** (positions, optionally with orientations).
- **Transmission:** geometric advantage, mechanical advantage, **displacement amplification ratio** (lever, bridge, or bridge-lever amplifiers; Abedi et al. 2023), and input–output coupling between frame pairs.
- **Workspace:** the reachable output region for given actuator strokes (for example a rectangular XY workspace for a 2-DOF stage), and cross-axis coupling between stages.
- **Multistability details:** number of stable states and their poses; whether **bistability is tunable** (for example by prestress or geometry; Thuruthel et al. 2019); the **trigger** (input force or contact force that releases stored energy); and **snap-through time**, which needs transient dynamics (the Thuruthel gripper grasps in about 0.02 s).
- **Directional behavior:** contact engagement and travel limiters (contact-aided mechanisms; Wu 2023 §7.2.3).
- **Parasitic motion limits** (for example, the cross-axis drift of a parallelogram guide).
- **Dynamics:** minimum first natural frequency; mode-shape separation; flapping or oscillation frequency and amplitude for locomotion-type mechanisms (Xiong et al.); and closed-loop bandwidth when an actuator and controller are attached.
- **Strength and life:** minimum safety factor on yield; required fatigue cycles; maximum strain (important for polymers).
- **Envelope:** design domain, keep-out volumes, mounting interfaces, symmetry.
- **Manufacturing:** process (FDM, SLA, SLS/MJF, metal LPBF, CNC, wire-EDM, laser/waterjet sheet, injection molding, MEMS), minimum feature size, minimum flexure thickness, build direction, planar-only constraint, monolithic vs. allowed part count.

---

## 5. Engineering methods to implement

Implement each method as a Python module with a stable API, docstring citations, and benchmark tests.

### 5.1 Screw theory and FACT (`flexsynth.screw`, `flexsynth.fact`)
- Twist and wrench algebra, adjoint transforms, the reciprocal product, and the reciprocal-complement subspace (via SVD/nullspace).
- Model each ideal flexure element as **constraint lines (pure-force wrenches)**. A wire flexure is one constraint line; a blade flexure is a planar set of constraint lines; and so on.
- **Freedom ⇄ constraint mapping:** given the user's desired freedom space (dimension *n*), compute the complementary constraint space (dimension 6 − *n*), and the reverse.
- **FACT synthesis** (primary source R12, Hopkins 2007 MIT thesis; its abstract states that 26 unique matching freedom/constraint space pairs were identified and proven to embody all parallel-flexure solutions). Use Ch. 3 for twists, wrenches and their reciprocity; Ch. 4 for pure translations and rotational "hoops"; Ch. 5 for freedom and constraint spaces; Ch. 6 for the hyperboloid and cylindroid; Ch. 7–9 for the Cases 0–6, their sub-types and the symmetry proof; and Ch. 10 for the six-step FACT design process. Classify the freedom and constraint spaces into this library of pairs. Render the constraint space as geometric shapes (lines, planes, line bundles, hyperboloids, and so on) in the viewport. Let the user **pick constraint lines from the shown space** to build concepts. Generate candidate layouts automatically by sampling lines in the space.
- **Redundant constraints are allowed, not just flagged.** Hopkins (Ch. 10) gives a sub-process for choosing redundant constraints that add stiffness or symmetry without changing the kinematics. Support it: the card reports "N flexures · r independent constraints (N − r redundant) → 6 − r freedoms", highlights the redundant elements, and says whether they keep the freedoms unchanged.
- **Near-singularity:** use the singular values of the stacked wrench matrix. Report the condition number, warn when it passes a documented threshold, and show which flexures are nearly dependent. A near-singular layout must not get a confident freedom count.
- **What counts as a "freedom" with real sizes:** real flexures are stiff in every direction to some degree. Call a direction free when its stiffness is below a stated threshold relative to the stiffest constrained direction. Show that threshold on the card, let the user change it, and tie it to the Stiffness ratio spec.
- **Reference point and screw pitch:** every reported motion states the frame and point it is measured about, and whether it is a pure translation, a pure rotation, or a screw with a stated pitch. In asymmetric layouts a "slide" may be coupled with a turn; the label and arrow must show that. Translational stiffness is in N/mm; rotational stiffness is in N·mm/rad.
- **Constraint diagnostics:** check the rank of the stacked wrench matrix to flag under-constraint (unwanted DOF), over-constraint/redundancy (with the redundant lines highlighted), and singular configurations.
- Support parallel, serial, and hybrid flexure systems (serial = chain of parallel modules, with intermediate bodies). Until chains are supported, apply working rule 10: any flexure between two moving bodies triggers a visible "not analysed" warning on every body it touches.
- **API spelling:** use US spelling (`analyze`, `analyze_body`). Keep any British-spelled names as deprecated aliases and document them in `USER_GUIDE.md`.
- **Compliance-matrix assembly / Matrix-based Compliance Modeling (MCM):** combine element 6×6 stiffness in parallel and compliance in series using adjoint transforms. Abedi et al. (2023) use this as the fast analytical model for a 2-DOF bridge-lever micropositioner, and find it reads slightly **less stiff than FEA**. Surface that known bias in the model-fidelity panel. Visualize the **eigen-screws** of the compliance matrix so the user sees the true free motions and their stiffness ranking.
- **Small-motion Jacobian export:** for micro-positioning stages, compute the linearized input→output Jacobian (constant-Jacobian assumption; Acer & Şabanoviç, 3-RRR compliant stage) and pass it to the control module (5.10).

### 5.2 Pseudo-Rigid-Body Model (`flexsynth.prbm`)
- A library of PRBM elements per Howell (2001) and Howell & Midha (1995, 1996), each with characteristic radius factor γ, stiffness coefficient K_Θ, torsional spring constant K, and **parametric-angle validity limit** Θ_max. Values to implement and **verify against the source**:
  - **Small-length flexural pivot** (verified, Yilmaz 2013 Eqs. 3.10–3.15, after Howell): two rigid links with the pivot at the **center** of the flexure. Valid when L ≫ l and (EI)_L ≫ (EI)_l. Tip: a = l/2 + (L + l/2)cos Θ, b = (L + l/2)sin Θ. Spring K = (EI)_l / l.
  - **Fixed–pinned segment / cantilever with end force** (verified, Yilmaz 2013 Eqs. 3.16–3.18): a = l[1 − γ(1 − cos Θ)], b = γl sin Θ, K = γ K_Θ EI / l. Rule-of-thumb values γ = 0.85 and K_Θ = 2.65. Also implement the **load-angle-dependent fits γ(n) and K_Θ(n)** (Howell & Midha 1995) and enforce the Θ_max limit for the 0.5 % tip-error criterion (the BYU page and Yilmaz both state the 0.5 % accuracy versus elliptic integrals).
  - **Fixed–guided segment** (Yilmaz calls it "fixed-fixed"; verified, Yilmaz 2013 Eqs. 3.19–3.21): same tip equations, two springs, each K = 2γ K_Θ EI / l, with rule-of-thumb **γ = 0.8517 and K_Θ = 2.67** (different from fixed–pinned). Howell describes it as less accurate than the other PRBMs, but useful early on.
  - Cantilever with end moment: γ ≈ 0.7346, K_Θ ≈ 1.5164, with its own Θ_max. **Not in the attached corpus; put it in `UNVERIFIED.md`** until it is checked against Howell (2001) Ch. 5.
  - Initially curved beams, pinned–pinned segments, and the 2R/3R PRBM variants (for example, Su 2009; Chen, Xiong & Huang 2011 on 3R) for better large-deflection fidelity. The Designs review (De Matias-Aguilar et al. 2026) notes that the 1R PRBM loses tip accuracy at large deflection; that is why the beam-constraint and elliptic models in 5.3 exist.
- **Kinetostatic solver:** Use rigid-body loop-closure kinematics plus the principle of virtual work / potential energy minimization. Output input force/torque vs. input displacement, output motion, mechanical advantage, stored energy, and an estimate of maximum stress per segment (bending plus axial).
- **Enumerative type synthesis** (Yilmaz 2013 §4.3.1, adapted from Howell): start from a rigid-body topology (four-bar, slider-crank, parallel guide, Roberts, etc.; the user can sketch one in 3D). Enumerate variants by changing each connection (pin, flexural pivot, clamped) and each segment type (rigid, compliant). Apply the pruning rules:
  - Never clamp two rigid segments together; that just makes a longer rigid segment.
  - Never attach a flexural pivot to a compliant segment; the compliance becomes indistinguishable.
  - Honor user-fixed links (for example "the input link keeps a rigid segment and a real revolute joint at ground").

  Group the survivors as Yilmaz does: one compliant beam, two compliant beams, flexural pivots only, or mixed. Score them on the user's criteria (guaranteed bistability, stiffness at stable positions, flexure life, manufacturability). Show them as a ranked gallery of 3D thumbnails. Yilmaz enumerates 29 four-link configurations; reproduce that count as a test.
- **Energy-based behavior synthesis:** choose spring placements and stiffnesses (Yilmaz §4.3.5, "determination of spring constants") to hit constant-force, bistable or zero-stiffness targets.
- Show PRBM validity live. When Θ exceeds Θ_max or a segment leaves PRBM assumptions, turn the overlay amber and recommend the T1 beam solver.

### 5.3 Large-deflection beam models (`flexsynth.beams`)
Wu (2023, Centrale Lille / Inria, HAL tel-04160409) is the primary reference for this module. It gives a unified treatment of planar large-deflection beams in both a **Newtonian (moment-balance)** framework and a **Lagrangian (energy)** framework, compares many solvers against solid FEM ("SD-FEM"), and covers their use in design, optimization and control. Implement behind one `BeamSolver` interface:

- **Elliptic-integral solutions** for end-loaded cantilevers. These are the reference "truth" for tests and PRBM calibration.
- **Geometrically nonlinear Euler-Bernoulli (NEB) BVP solvers** for initially straight or curved beams with arbitrary end loads and boundary types (Wu Ch. 3–4; Yilmaz §3.3):
  - **Shooting method:** turn the BVP into an IVP, integrate with RK4, and correct the guessed initial condition until the far boundary condition holds. Use Yilmaz's normalized governing equation (Eq. 3.24), including variable E(u) and I(u).
  - **Finite difference method.**
  - **Weighted residual methods:** collocation (global and local), subdomain, least squares, Galerkin, method of moments, Rayleigh–Ritz.
  - Taylor series / Padé approximant and the (improved) Adomian decomposition method, as approximate closed forms.
  - Benchmark them against each other the way Wu does (Figs. 4.13–4.22). Pick the default per case by speed and accuracy.
- **Beam Constraint Model (BCM)** (Awtar et al.) and **Timoshenko BCM (TBCM)** for intermediate deflections. They capture load-stiffening and kinematic parasitic motion.
- **Body-frame Beam Constraint Model (BBCM)** and its **chained** version **CBBCM** (Wu §4.4) for intermediate-to-large deflections of arbitrary (including initially curved) beams. Wu also computes **mode shapes and natural frequencies** with BBCM and compares them to SD-FEM. Use this as a fast T1 modal estimate.
- **Chained Beam-Constraint Model (CBCM)** (Chen and co-workers) for large deflections of beam networks.
- **Cosserat rod models:** a reduced-mode rod (planar, fast) and a full-mode 3D rod (Wu §3.3.2–3.3.3) for spatial beams and continuum/cable-driven structures. Wu lists efficient numerical methods for the full-mode model as open work, so treat it as T1/T2 and profile it.
- **Constrained problems via Lagrange multipliers** (Wu §2.7, §4.6): beams constrained by mechanisms or by contact with rigid bodies (Wu Fig. 3.22: a beam wrapped against a rigid cylinder). This is the entry point for **contact-aided compliant mechanisms**.
- **Buckling and post-buckling:** bifurcation diagrams for axially loaded beams under different end constraints (Wu Figs. 3.14–3.21, 4.5–4.10). This is needed for buckled-beam bistable and prestressed designs.
- **Geometrically nonlinear 3D co-rotational beam FE** (Timoshenko/Euler-Bernoulli option, arbitrary cross-sections, initially curved segments). This is the general 3D workhorse. Use Newton-Raphson with **arc-length continuation** so snap-through and bistable branches are traced, and detect limit and bifurcation points.

### 5.4 Lumped vs. distributed compliance (`flexsynth.flexures`)
- **Lumped:** notch-hinge library (circular, elliptical, corner-filleted, V-shaped, hybrid) with closed-form compliance (Paros & Weisbord 1965; Lobontiu 2002 compliance matrices; other published simplified fits), stress-concentration estimates, and **rotation-center drift** (parasitic motion). Flag where the closed-form ranges of t/R are exceeded.
- **Distributed:** leaf/blade, wire, cross-axis pivots (Wu §5.2.2 gives the constitutive, equilibrium and compatibility relations), folded beams, LET joints (for lamina emergent mechanisms), curved beams, and **initially-curved-beam (ICB) parallelograms**, which Wu §5.3 optimizes for a primary-stiffness profile and tests experimentally.
- **S-shaped flexure hinge** (Abedi et al. 2023): parameterized, with MCM compliance and a stress check.
- **Displacement amplifiers** as composite building blocks: lever, bridge, and hybrid bridge-lever (Abedi et al. 2023), each with an analytical amplification ratio, input stiffness and output stiffness. Show the amplification ratio live as a 3D label between the Input and Output frames.
- A **"lumped ↔ distributed" slider** on a selected joint morphs the geometry between a notch hinge and a long leaf of equal rotational stiffness. It displays live trade-offs: peak stress, fatigue life, rotation-center drift, off-axis stiffness, and footprint. This directly teaches the trade-off.

### 5.5 Strain energy, returnability and multistability (`flexsynth.energy`)
- Plot strain energy U(q), force F = dU/dq, and stiffness d²U/dq² over the motion range. For PRBM models use V = ½ Σ Kᵢ ψᵢ² (Yilmaz Eq. 3.28). For beam and solid models use the solver's strain energy.
- **Stability test** (Yilmaz §3.4): equilibria are where dV/dq = 0. They are stable if d²V/dq² > 0, unstable if < 0, and neutrally stable if = 0. Show the "ball-on-the-hill" energy curve as a billboard beside the Output frame, synced to the motion scrubber.
- Classify the result: monostable (returns to neutral), bistable or multistable (count minima, barrier heights), constant-force (flatness metric over a stated range), zero/negative stiffness regions. Wu (2023, §5.2.3) gives force–displacement and energy–displacement curves for the classic compliant bistable mechanism; use it as a test case.
- **Prestress-induced multistability:** first solve the assembly/prestress step (Section 3.1), then the energy landscape from the prestressed state. This covers in-plane prestressed snap-through mechanisms (Xiong et al.: a hairclip-inspired bistable flapping mechanism) and prestressed soft grippers whose bistability can be tuned (Thuruthel et al. 2019).
- **Trigger and release:** the force needed to cross the barrier, and the energy released on snap-through.
- **Snap-through dynamics:** a transient (time-domain) solve of the snap gives snap time and peak velocity. Static analysis can't predict the speeds these papers rely on.
- Static balancing: suggest preloaded springs or buckled beams to cancel stiffness.

### 5.6 FEA (`flexsynth.fea`)
- Mesh imported or synthesized solids with gmsh (tetrahedral, second order, local refinement at flexures). Run a mesh-convergence study at the press of a button.
- Analyses: linear static; geometrically nonlinear static (large displacement, small strain); modal; linear buckling; **multi-step analysis** (assembly/prestress step, then operation step); **transient dynamics** for snap-through; and **contact** (self-contact and contact with rigid bodies, needed for contact-aided designs and travel limiters; Wu 2023 Fig. 3.22 and §7.2.3).
- **Hyperelastic large-strain** analysis for soft materials: neo-Hookean, Yeoh, and 5-parameter Mooney–Rivlin. Ship a fit tool: the user pastes stress–strain test data and gets fitted parameters plus the valid strain range. Dragone et al. (2022) fit 5-parameter Mooney–Rivlin to NinjaFlex TPU for ANSYS; reproduce their fit as a test if the paper's data are complete.
- **Multi-material:** a separate material per painted region, with bonded or contact interfaces.
- Boundary conditions are set by clicking faces in the viewport and linking them to frames (Ground, Input, Output). Use rigid multi-point constraints from faces to the frame.
- Outputs go to the viewport: von Mises stress, principal strain, safety factor, displacement, mode shapes. The output frame's realized 6×6 stiffness is recovered by unit-load cases, so FEA results can be compared one-to-one with the PRBM and screw-theory predictions in a **model-fidelity panel** (PRBM vs. BCM vs. beam FE vs. solid FE).

### 5.7 Topology and dimensional optimization (`flexsynth.optimize`)
- **Continuum topology optimization** on a voxel grid inside the design domain, minus keep-outs:
  - SIMP with density filter + Heaviside projection; MMA optimizer (use `nlopt`'s MMA or a verified Python port).
  - Compliant-mechanism objectives: maximize output displacement with input and output springs (the classic force-inverter / displacement-inverter formulation), geometric/mechanical advantage targets, target stiffness matrix, and path targets.
  - **Hinge control:** use the robust formulation (eroded / intermediate / dilated designs) and a minimum length scale to suppress one-node hinges and gray regions, which are known TO failure modes. Add a hinge-detection check on results.
  - Geometric nonlinearity option for large-displacement objectives.
  - Stress constraints (p-norm aggregated) and manufacturing filters (minimum member size, overhang/AM build direction, symmetry, extrusion for planar parts).
  - Level-set and BESO as alternative engines behind the same interface (later milestone).
- **Ground-structure beam optimization:** a beam network connecting frames and grid nodes, with cross-section sizing and topology variables. It is fast and gives clean beam-like flexure layouts.
- **Post-processing:** threshold → smooth surface (marching cubes + smoothing) → optional B-rep fit → re-verify in FEA. **Never present a TO result as final until it has passed nonlinear FEA and fatigue verification.**
- **Control-point + subdivision shape/topology parameterization** (Hull & Canfield 2004; Hull, Tinker & Dozier 2007). The design is a coarse control mesh whose points are the design variables. Subdivision refines it into a smooth, manufacturable solid (the continuity order depends on the subdivision scheme chosen) **without adding design variables**. This separates the design variables from the analysis mesh and avoids the checkerboard and hinge instabilities of density methods. Each candidate is analyzed by FEA, internally or through an external adapter (the papers use ANSYS), and evolved with a **genetic algorithm** and/or **differential evolution**. It generalizes to 3D. Offer it as a third topology engine next to SIMP and the ground structure. It is the closest to "task definition → CNC/AM-ready solid".
- **Dimensional optimization** of parametric designs (from FACT/PRBM concepts) using gradient-based methods where sensitivities exist, CMA-ES / genetic algorithms / differential evolution for nonsmooth problems, and a **Monte-Carlo parameter search** baseline. Abedi et al. (2023) use a Monte-Carlo search to maximize workspace and natural frequency together. Always show the Pareto front instead of one "optimum" when the objectives conflict.
- **ML-assisted optimization (later milestone):** Gaussian-process or neural-network surrogates trained on T1/T2 evaluations, used with Bayesian optimization. The Designs review names ML/AI for topology synthesis, motion optimization and performance prediction as a leading future direction. Report surrogate uncertainty, and always re-verify the final candidates with the full solver.

### 5.8 Fatigue, strength and trade-off management (`flexsynth.verify`)
- Static: yield safety factor; buckling of compressed flexures.
- Fatigue: alternating and mean stress from the motion cycle; modified Goodman (and Gerber/Soderberg options) for metals; S-N lookup where data exists; strain-based limits and **creep/stress-relaxation warnings for polymers**; surface-finish and size factors with cited defaults.
- **Trade-off dashboard** (floating panel): travel vs. peak stress vs. fatigue life vs. parasitic error vs. off-axis stiffness ratio vs. footprint vs. part count. Include a Pareto view across design variants.
- Explicit warnings for the classic compliant-mechanism limitations: nonlinear behavior beyond the model's validity, stress concentrations at notches, limited travel (no continuous rotation), parasitic motion, energy stored rather than transmitted, and fatigue under cyclic loading.

### 5.9 Monolithic architecture and manufacturing (`flexsynth.fabricate`)
- Part-count report: monolithic vs. assembled.
- DFM checks per process: minimum thickness, aspect ratio, AM overhangs and build orientation relative to flexure bending direction (layer-line orientation matters for FDM flexure life), planar-only check for sheet processes, and draft/parting line for molding (optional).
  - **Wire-EDM:** every slot or gap must be wider than the wire diameter (Abedi et al. 2023 apply this to S-hinge thickness and gap dimensions in Al 7075-T6).
  - **Multi-material AM:** interface geometry and the stiffness contrast between material regions (Designs review, multi-material AM).
  - **Minimum feature size** per process (Designs review).
- Flag the **frontier** design categories that the Designs review identifies (origami/kirigami, mechanical metamaterials, functionally graded and 4D-printed compliant parts) as plugin-extension targets. Don't build them into the core.
- Exports: STEP (B-rep where available), STL, 3MF (with build orientation and **per-region materials**), DXF for planar parts, a CSV of all curves, and an **HTML/PDF design report** with specs, assumptions, model-fidelity comparison, verification checklist, and the citation list.

### 5.10 Actuation, sensing and model-based control (`flexsynth.control`)
Several references go past geometry into actuation and control: Wu (2023) Ch. 6; Acer & Şabanoviç (3-RRR); Abedi et al. (2023); Dragone et al. (2022); Thuruthel et al. (2019). The Designs review also flags dynamics, smart materials and control as growing fronts. Keep this module **Python-only and optional**. It is a later milestone, not core.
- **Actuator models:**
  - Piezo stack: stroke, blocked force, stiffness, and **hysteresis** (Acer & Şabanoviç model hysteresis as a disturbance). Make the hysteresis model a plugin choice; record which published model and parameters you use.
  - Pneumatic artificial muscle: force–contraction–pressure map, hysteresis (Dragone et al. 2022, in an antagonistic variable-compliance joint).
  - Cable/tendon drive (Wu Ch. 6, a cable-driven continuum manipulator).
  - Motor, SMA, user plugin.
- **Inverse statics/kinematics:** from a desired Output pose, solve for actuator inputs using the PRBM, beam or Cosserat models (Wu §6.2, Newtonian and Lagrangian forms).
- **Parameter identification:** fit effective material and geometry parameters to measured poses or force data (Wu §6.4.2) so the model matches the real prototype. Pair this with the measurement-import tool.
- **Controller scaffolding:** open-loop model-based control (Wu §6.3.1); closed-loop PID; and sliding-mode control with a disturbance observer (Acer & Şabanoviç). Export a linearized plant (Jacobian, stiffness, modal mass) as Python/`python-control` objects. Don't build a full control IDE.
- **Embedded sensing hooks:** declare sensor locations (strain or contact) on the mechanism and predict signal versus motion. Thuruthel et al. embed sensing mechanically to trigger a passive grasp.
- **Measurement import:** load test data (CSV force–displacement, DIC/camera poses, frequency response) and overlay it on predictions in the model-fidelity panel. Abedi et al. validate with DIC and report about a 5 % natural-frequency gap to FEA; the app should make gaps like that visible.

---

## 6. 3D model import

- Formats: STEP/STP, IGES, STL, OBJ, PLY, glTF/GLB, 3MF. Use drag-and-drop into the viewport.
- On import, ask (via an anchored card) what the model is for:
  1. **Context / keep-out** (housing, actuator, neighbouring parts).
  2. **Rigid body** (attach frames to its faces and features).
  3. **Design domain** (voxelize for topology optimization).
  4. **Existing flexure design to analyze** (mesh it and run FEA; optionally auto-detect thin regions as candidate flexures and fit PRBM/notch-hinge models to them).
- Unit detection and override; repair (watertightness, normals) via trimesh; decimation for display only (keep the full-resolution mesh for analysis).
- Picking imported faces, edges and vertices to snap frames (for example, at a hole axis or face center with its normal).

---

## 7. Python API and plugins (the owner's layer)

```python
from flexsynth import Project, Frame, specs, elements, materials

p = Project.new("xy_stage", units="mm")
ground = p.add_frame("ground", role="Ground")
stage  = p.add_frame("stage", role="Output", parent=ground, xyz=(0, 0, 20))
stage.require(specs.Freedom(translations=["x", "y"]))      # 2-DOF XY stage
stage.require(specs.Range(x=(-0.5, 0.5), y=(-0.5, 0.5)))   # mm
stage.require(specs.StiffnessRatio(min_off_axis_ratio=100))
concepts = p.synthesize.fact(stage, ground, max_concepts=12)
best = p.analyze.compare(concepts, model="beam_fe").rank_by("stiffness_ratio")
p.verify(best[0], material=materials.get("Ti-6Al-4V"), cycles=1e7)
p.export(best[0], "stage.step")
```

- Treat this as an illustrative target. Refine the API during planning, but keep it this readable.
- Plugins: drop a `.py` file in `%USERPROFILE%\.flexsynth\plugins\` (resolve the location with `platformdirs` so it is correct on every OS) that subclasses `FlexureElement`, `Objective`, `Spec`, `Solver`, `BeamSolver`, `Actuator`, `HyperelasticModel`, or `Controller`. It appears in the GUI's radial menus automatically. Provide two fully commented example plugins.
- Headless CLI: `flexsynth run script.py`, `flexsynth verify project.flexsynth --report out.html`.
- Write `docs/USER_GUIDE.md` for a novice: install, first mechanism in 10 minutes, how to write a plugin.

---

## 8. Milestones (each ends with passing tests and a short demo)

1. **M0 Skeleton:** repo, CI, `python -m flexsynth` opens the native window with an empty three.js viewport, a WebSocket round-trip, and project save/load.
2. **M1 Frames and specs:** frame placement, gizmos, relative poses, editable 3D dimension labels, anchored spec cards, undo/redo, command palette.
3. **M2 Screw theory + FACT:** freedom/constraint visualization, rank diagnostics, compliance-matrix assembly with eigen-screws, an ideal-flexure library, parallel systems from ground to one body. Signed off only when the M2 review items are done: unanalysed-element warning, redundancy and near-singularity, freedom threshold, reference point and pitch, unit hand-checks, API spelling, and the Windows test-count gap explained.
3a. **M2.1 Chains + FACT completion:** serial and hybrid flexure systems with intermediate bodies, constraint-line picking from the displayed constraint space, Hopkins' redundant-constraint sub-process, and the R12 benchmarks in Section 9. This must be done before M3, because parallelogram and double-parallelogram stages and the type synthesis in M3 need intermediate bodies.
4. **M3 PRBM:** element library (verified constants), kinetostatic solver, live overlay while dragging, validity warnings, enumerative type-synthesis gallery, energy stability test, MCM and amplifier blocks.
5. **M4 Import + geometry:** all formats, the import-purpose workflow, face picking, region painting.
6. **M5 Beam models:** elliptic-integral reference; shooting, FDM and weighted-residual NEB solvers; BCM/TBCM/BBCM/CBBCM/CBCM; co-rotational beam FE with arc-length; buckling bifurcation; energy/bistability tools; the model-fidelity panel.
7. **M6 Solid FEA:** gmsh meshing, scikit-fem linear/modal/buckling, **full ANSYS/PyMAPDL adapter** (licence detection, problem-size guard, deck export), CalculiX adapter, multi-step prestress, contact, hyperelastic models with the fit tool, BC picking, stiffness recovery.
8. **M7 Topology optimization:** 2D first (fast tests), then 3D voxel; robust hinge control; ground-structure; control-point/subdivision engine with GA/DE; post-processing to surface.
9. **M8 Verification and fabrication:** fatigue, DFM (including wire-EDM and multi-material rules), exports, design report, trade-off/Pareto dashboard, measurement import.
10. **M9 Advanced optimization:** dimensional optimization, Monte-Carlo/CMA-ES/GA/DE, ML surrogates with Bayesian optimization, level-set/BESO engines.
11. **M10 Dynamics and control (optional):** transient snap-through, Cosserat rods, actuator models with hysteresis, inverse statics, parameter identification, controller scaffolding, Abaqus/COMSOL adapter stubs.

---

## 9. Required verification benchmarks (automated tests)

- **Cantilever large deflection:** co-rotational beam FE and BCM tip position vs. the elliptic-integral solution across load angles. PRBM tip error ≤ 0.5 % within Θ_max (as Howell & Midha report).
- **Small deflection:** all models converge to Euler-Bernoulli linear results.
- **Notch hinge:** closed-form rotational compliance vs. solid FEA within the documented validity range.
- **Parallelogram flexure:** parasitic motion vs. BCM predictions; stiffness ratio vs. solid FEA.
- **Screw theory:** reciprocity identities; freedom/constraint dimension sums to 6; single wire = 5 DOF; blade = 3 DOF.
- **FACT library (R12):** each of Hopkins' 26 freedom/constraint pairs (Ch. 7–9, Cases 0–6 and their types), built from a representative constraint layout taken from his figures, classifies into the right pair. Cite the page and figure number for each case.
- **FACT case studies (R12 §10.2):** reproduce the freedom spaces of his three designs: the compliant spherical ball joint, the five-axis STM probe (including his redundant-constraint selection), and the compliant rotary flexure.
- **Diagnostics:** four parallel wires report 3 independent constraints and 1 redundant; a nearly parallel or nearly coplanar three-wire layout triggers the near-singularity warning; an asymmetric three-wire layout reports coupled (screw) motions with a pitch; a single wire matches the hand calculation k = EA/L in N/mm.
- **No silent wrong answers:** a model with a flexure between two moving bodies returns amber status with a "not analysed" warning until M2.1 lands, and a test enforces it.
- **Bistable buckled beam:** the arc-length solver finds both stable states and the snap-through force; the energy landscape has two minima.
- **Topology optimization:** the 2D displacement-inverter benchmark reproduces the qualitative literature topology and a monotonically converging objective; the hinge detector flags one-node hinges when robust filtering is turned off.
- **PRBM constants:** unit tests assert the verified values (fixed–pinned γ = 0.85, K_Θ = 2.65; fixed–guided γ = 0.8517, K_Θ = 2.67; SLFP K = EI/l with the pivot at center), each with its citation. The end-moment values stay skipped until verified.
- **Type synthesis:** the four-link enumeration with Yilmaz's pruning rules yields 29 configurations (Yilmaz 2013, Fig. 4-5). If the full rule set in the thesis gives a different count, document why.
- **Beam BVP solvers** (Wu 2023, Ch. 4): shooting, FDM, and each weighted-residual method agree with each other and with the elliptic-integral solution on Wu's cubic, spiral and sine-shaped initially curved beams. Record the accuracy/runtime table.
- **Compliant parallelogram and cross-axis pivot** (Wu §5.2.1–5.2.2): BBCM vs. BCM vs. solid FE deflection and stored energy.
- **Classic bistable mechanism** (Wu §5.2.3): force–displacement and energy–displacement curves; stable states found by the dV/dq, d²V/dq² test.
- **BBCM modal estimate:** natural frequencies within a documented tolerance of solid-FE modal results (Wu's BBCM vs. SD-FEM mode tables).
- **2-DOF S-hinge bridge-lever stage** (Abedi et al. 2023): if the paper gives complete dimensions, rebuild the stage. MCM should give an amplification ratio near the paper's analytical about 4.5 / 5.5 (inner/outer), FEA near 4.4 / 5.3, and FEA natural frequency within a few percent of the paper's FEA. Confirm MCM reads less stiff than FEA.
- **Prestressed bistable strip:** the assembly step plus snap-through gives two stable states and a finite snap time in transient analysis (qualitative, after Xiong et al.).
- **Hyperelastic fit:** neo-Hookean/Yeoh/Mooney–Rivlin fitting recovers known parameters from synthetic data; uniaxial FE matches the analytical response.
- **Subdivision + GA engine:** reproduces the qualitative result of one example in Hull & Canfield (2004). On the 10-bar truss benchmark it reaches a feasible design comparable to Hull et al. (2007).
- **ANSYS cross-check** (skipped automatically when MAPDL isn't available): a cantilever, a notch hinge and a parallelogram flexure solved in MAPDL agree with scikit-fem and CalculiX within a documented tolerance; the problem-size guard triggers on a deliberately oversized mesh; the saved APDL deck re-runs to the same result.
- **Windows path tests:** project save/load with spaces and non-ASCII characters in paths (for example `C:\Users\<name>\OneDrive\Projects`).
- **Unit round-trip and frame-transform property tests** (hypothesis-based).
- **GUI smoke tests** with Playwright: place frames, add spec, run PRBM, export.

---

## 10. Reference material

Read everything in `docs/references/` first. When the code relies on a source, cite it. The tables give the suggested file name and the expected use; confirm or correct the use in `INDEX.md`.

### 10.1 Local corpus (`docs/references/`)

| # | File | Source | Use it for |
|---|---|---|---|
| R1 | `wu-2023-thesis.pdf` | Ke Wu, *Design, Modeling, Optimization and Control of Compliant Mechanisms*, PhD thesis, Centrale Lille / Inria (CRIStAL), defended 31 Mar 2023, HAL tel-04160409 | Primary source for `beams` (NEB, weighted residual, shooting, FDM, Taylor/Padé, Adomian, BCM/TBCM/BBCM/CBBCM, Cosserat, buckling, Lagrange-multiplier constraints and contact), model-based optimization (ICB parallelogram), and `control` (inverse statics, parameter ID, cable-driven continuum manipulator) |
| R2 | `yilmaz-2013-msc-thesis.pdf` | Alikan Yılmaz, *Design of Compliant Mechanisms for Industrial Applications*, MSc thesis, METU, 2013 | Verified PRBM equations and constants (§3.2), shooting method for variable-E/I curved beams (§3.3), stability test (§3.4), enumerative type synthesis (§4.3.1), the bistable FOV-switching mechanism and compliant-gripper case studies |
| R3 | `howell-2001-ch1.pdf` | Howell, *Compliant Mechanisms*, Wiley, 2001, **Chapter 1 only** | Definitions, the classification (fully/partially compliant; structural/functional link types; segment kind and category), the advantages/challenges list for the trade-off warnings. It has **no PRBM parameters**; Ch. 5 of the full book is needed for those |
| R4 | `dematias-2026-designs-review.pdf` | De Matias-Aguilar et al., "Design Methods for Compliant Mechanisms: A Systematic Review Supported by Bibliometric Analysis," *Designs* 10(4):70, 2026 | Method landscape (lumped/distributed, PRBM limits, SIMP/level-set/BESO, gray hinges), manufacturing constraints, future directions (AM/4D, smart materials, ML, dynamics). Note: its abstract and §3.1.1 give different annual growth rates (10.35 % vs 12.02 %) |
| R5 | `abedi-2023-s-hinge-micropositioner.pdf` | Abedi, Shakhesi, Seraj, Mahnama, Shirazi, *Precision Engineering* 83 (2023) 228–236 | S-shaped hinge, bridge-lever amplifier, MCM vs. FEA vs. experiment, Monte-Carlo search, wire-EDM DFM, Al 7075-T6 (σ_y ≈ 503 MPa as stated there) |
| R6 | `acer-sabanovic-3rrr.pdf` | Acer & Şabanoviç, "Micro Position Control of a 3 RRR Compliant Mechanism" (conference paper; check the venue and year) | Constant-Jacobian kinematics, piezo hysteresis, sliding-mode control with disturbance observer |
| R7 | `dragone-2022-actuators.pdf` | Dragone et al., *Actuators* 11, 32 (2022) | Bistable hybrid soft actuators, PAMs, 5-parameter Mooney–Rivlin for NinjaFlex TPU in ANSYS, hysteresis |
| R8 | `thuruthel-2019-bistable-gripper.pdf` | Thuruthel, Abidi, Cianchetti, Laschi, Falotico, arXiv:1902.04896 (2019) | Tunable bistability, prestress, Yeoh elastomer FEA, contact-triggered snap, about 0.02 s grasp |
| R9 | `xiong-prestressed-swimming.pdf` | Xiong, Chen, Hao, Su, Lipson, "Faster Swimming Robots Based on In-Plane Prestressed Instability" (preprint; check the published version) | In-plane prestress, buckled bistable flapping, Abaqus/Standard, dynamic performance |
| R10 | `hull-canfield-2004-subdivision.pdf` | Hull & Canfield, "Optimal Synthesis of Compliant Mechanisms using Subdivision and Commercial FEA," ASME DETC2004-57497 | Control-point + subdivision parameterization, GA, ANSYS in the loop |
| R11 | `hull-2007-nasa-tp-214960.pdf` | Hull, Tinker & Dozier, *Evolutionary Optimization of a Geometrically Refined Truss*, NASA/TP-2007-214960 | Subdivision + GA + differential evolution; 10-bar truss benchmark |
| R12 | `hopkins-2007-fact-thesis.pdf` | Jonathan B. Hopkins, *Design of Parallel Flexure Systems via Freedom and Constraint Topologies (FACT)*, MS thesis, MIT, June 2007 (supervisor M. L. Culpepper), 393 pp. **Scanned with machine-read text; follow working rule 9.** 75 MB, so keep it out of git (working rule 8) | `screw` and `fact`: twists, wrenches and reciprocity (Ch. 3); translations and hoops (Ch. 4); freedom and constraint spaces (Ch. 5); hyperboloid and cylindroid (Ch. 6); Cases 0–6, types and symmetry (Ch. 7–9); six-step FACT process, redundant-constraint selection and three case studies (Ch. 10) |

**Ignore** "A Game-theoretic Analysis of QoS in Wireless MAC" (IEEE INFOCOM 2008). It was attached by mistake and is unrelated. Sakhaei et al. (2018), the multi-material ratchet paper, is deliberately excluded: the attached copy was incomplete. Don't use it. The two copies of the Wu thesis, the three copies of the Yılmaz thesis, and the two copies of the Designs review are duplicates; keep one of each.

### 10.2 External sources to locate and verify

1. BYU Compliant Mechanisms Research Group, "About Compliant Mechanisms." https://compliantmechanisms.byu.edu/about-compliant-mechanisms
2. Howell, *Compliant Mechanisms*, Wiley, 2001 — full book, Ch. 5 (PRBM tables, including the end-moment case).
3. Howell & Midha, "Parametric Deflection Approximations for End-Loaded, Large-Deflection Beams in Compliant Mechanisms," *J. Mech. Des.*, 1995/1996.
4. Hopkins & Culpepper, FACT Part I/II, *Precision Engineering* 34(2), 2010; Hopkins, "Hybrid flexure synthesis using FACT," *Mechanical Sciences* 4, 2013.
5. Chen, Xiong & Huang (2011), 3R PRBM optimal parameters.
6. Lobontiu (2002), *Compliant Mechanisms: Design of Flexure Hinges*; Paros & Weisbord (1965).
7. Awtar et al., Beam Constraint Model papers; Sigmund (1997) and Wang, Lazarov & Sigmund (2011) on compliant-mechanism topology optimization and robust formulations.

The attached corpus doesn't contain the items in 10.2, so treat them as pointers: locate each exact citation and verify it before using any value from it.

---

## 11. Definition of done

- On Windows 11, `scripts\setup.ps1` followed by `python -m flexsynth` launches the app with no extra steps. CI also passes on Linux and macOS.
- With ANSYS present, any design can be sent to MAPDL from the viewport in one click. The ANSYS result appears in the model-fidelity panel, and the APDL deck is saved with the project. With ANSYS absent, everything else still works.
- A novice can, without touching anything but the viewport: import a housing STEP, place a ground and an output frame, declare "rotate about this axis ±10°, stiff otherwise", get FACT concepts, pick one, see PRBM behavior live, refine with beam FE, verify with solid FEA and fatigue, and export STEP plus a report.
- The same workflow runs from a Python script in fewer than 30 lines.
- A second novice workflow also works: from a flat strip, declare an assembly prestress, get a bistable mechanism, see its energy landscape and snap time, and export a 3MF.
- All benchmarks pass. `UNVERIFIED.md` is empty or every entry has been reviewed by me.
