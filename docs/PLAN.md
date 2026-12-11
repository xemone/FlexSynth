# FlexSynth plan

**Status:** approved by the owner on 2026-12-10 (decisions in section 3). **M0 signed off 2026-12-10** (CI run 48590488276 green, Windows window test RENDERED; owner's local Windows run RENDERED with GPU, `software=False`). **M1 signed off 2026-12-11** (CI run 48675245816 green, Windows RENDERED; owner's Windows run RENDERED with GPU, all M1 features working). **M2** built; at the owner's M2 review (2026-12-11) seven review items and a copyright audit were added, and M2.1 was inserted before M3 (brief v4, `docs/PROMPT.md`). M2 is signed off only when those are done or deferred and the owner's Windows run is confirmed.

## 1. How the work is staged

Each milestone is a **vertical slice**: engine code, API, GUI where relevant, benchmark tests, a plain-language summary. A milestone is done only when its acceptance tests pass in CI.

| # | Milestone | Acceptance (summary) | Depends on |
|---|---|---|---|
| M0 | **Skeleton:** repo, CI (Windows first, then Linux and macOS), `pip install -e .`, `python -m flexsynth` opens a window with an empty three.js viewport, WebSocket round trip, save/load `.flexsynth`, DEPENDENCIES.md with checked versions and licences | window smoke test reports **RENDERED** (3D view actually drawn; software rendering allowed, the no-3D fallback is not a pass) on Windows (and Linux under Xvfb); the owner's own run on Windows following USER_GUIDE.md; a round-trip test; a save/load property test | — |
| M1 | **Frames and specs:** frame placement, gizmo, relative poses, editable dimension labels, anchored spec cards, undo/redo, command palette; unit-aware inputs | hypothesis tests for frame transforms and unit round trips; Playwright: place, move, type a value, undo | M0 |
| M2 | **Screw theory + FACT:** twist/wrench algebra, freedom ⇄ constraint mapping, rank diagnostics, MCM assembly, eigen-screws, ideal-flexure library, parallel systems from ground to one body | reciprocity identities; dimensions sum to 6; wire = 5 DOF, blade = 3 DOF. **Review items (v4):** unanalysed-element warning (amber), four parallel wires = 3 + 1 redundant, near-singularity warning, freedom threshold on the card, reference point and pitch (asymmetric three-wire test), single wire vs. hand calculation in N/mm and N·mm/rad, `analyze` spelling, Windows test-count gap explained | M1 |
| M2.1 | **Chains + FACT completion:** serial and hybrid flexure systems with intermediate bodies, constraint-line picking from the displayed constraint space, Hopkins' redundant-constraint sub-process, freedom/constraint-space classification | R12 benchmarks: Hopkins' 26 freedom/constraint pairs from his figures (page and figure cited); his three §10.2 case studies; serial stiffness vs. hand calculation; double parallelogram = 1 DOF with an intermediate body (section 5) | M2 |
| M3 | **PRBM:** verified element library, kinetostatics, live overlay, validity warnings, Jensen bistability theorems, energy stability test, type-synthesis gallery, amplifier blocks | PRBM constants with citations; elliptic-integral tip error ≤ 0.5 % inside Θ_max; 29 four-link configurations; Jensen theorems on known cases | M2.1 |
| M4 | **Import + geometry:** STL/OBJ/PLY/glTF/3MF (trimesh), STEP/IGES (OCP, optional extra), import-purpose card, face picking, region painting | round-trip tests on sample files; Playwright drag-and-drop | M1 |
| M5 | **Beam models:** elliptic reference; shooting, FDM, WRM family, Taylor/Padé, ADM; BCM/TBCM/BBCM/CBBCM/CBCM; 3D co-rotational beam FE with arc length; buckling bifurcations; model-fidelity panel | Wu §4.5 straight-beam table (all four cases); Wu Table 4.5 BBCM accuracy; Wu Tables 4.2–4.4 buckling limits; parallelogram and cross-axis vs. BCM; Wu §5.2.3 bistable curves; von Mises truss snap-through (closed form) | M3 |
| M6 | **Solid FEA:** gmsh, scikit-fem linear/modal/buckling, nonlinear, CalculiX adapter (including shells), multi-step prestress, contact, hyperelastic + fit tool, BC picking, stiffness recovery | notch hinge vs. closed form; cantilever modal vs. Euler–Bernoulli; hyperelastic fit recovers synthetic parameters; uniaxial FE = analytical | M4, M5 |
| M7 | **Topology optimization:** 2D SIMP + robust hinge control → 3D voxel; ground structure; subdivision engine with GA/DE; surface post-processing | displacement inverter (qualitative + monotone objective); hinge detector flags one-node hinges with robust filtering off; 10-bar truss near the published masses; Hull & Canfield inverter II (qualitative) | M6 |
| M8 | **Verify + fabricate:** fatigue (Goodman/Gerber/Soderberg, S-N, polymer creep warnings), DFM (wire EDM, AM, sheet, multi-material), exports (STEP/STL/3MF/DXF/CSV), HTML/PDF report, Pareto dashboard, measurement import | report snapshot test; DFM rule unit tests; export round trips | M6 |
| M9 | **Advanced optimization:** dimensional optimization, Monte Carlo/CMA-ES/GA/DE, GP/NN surrogates with Bayesian optimization, level-set/BESO | ICB parallelogram stiffness profile (Wu §5.3) reproduced qualitatively; Pareto front correctness on a toy problem | M7 |
| M10 | **Dynamics + control (optional):** transient snap-through, Cosserat rods, actuator models with hysteresis, inverse statics, parameter identification, controllers, commercial-FEA stubs | prestressed bistable strip: two states and a finite snap time; snap time within the order of magnitude of Xiong's scaling law; Wu Ch. 6 inverse statics on the published geometry | M5, M6 |

**Proposed first checkpoint:** after **M3**, stop for your review. By then the app opens, frames and specs work, and the first real engineering (FACT and PRBM) is visible and tested. That's a good point to change direction cheaply.

## 2. Benchmarks: status after reading the sources

| Brief §9 benchmark | Status | Plan |
|---|---|---|
| Cantilever large deflection, PRBM ≤ 0.5 % | ✅ source (Yılmaz §3.2, citing Howell) | M3/M5; Θ_max values need Howell & Midha 1995 (UNVERIFIED until then) |
| Small-deflection convergence | ✅ textbook (Yılmaz Eqs. 3.5–3.6) | M5 |
| Notch hinge vs. solid FEA | ⚠️ Paros–Weisbord and Lobontiu formulas still to be verified | M6 |
| Parallelogram parasitic motion | ✅ Wu §5.2.1 | M5 |
| Screw-theory / FACT cases | ⚠️ Hopkins 2007 (R12) is now available, on the owner's computer only (scanned; not redistributable) | M2.1; every value checked against the page image (working rule 9) |
| Bistable buckled beam | ✅ Wu §3.3.1, §5.2.3; plus the von Mises truss (Dragone) | M5 |
| TO displacement inverter, hinge detector | ⚠️ needs Sigmund 1997 and Wang et al. 2011 | M7 |
| PRBM constants | ✅ fixed–pinned 0.85 / 2.65; fixed–guided 0.8517 / 2.67; SLFP K = EI/l at the centre (Yılmaz §3.2) | M3; end-moment values stay skipped |
| Type synthesis = 29 | ✅ count confirmed (Yılmaz Fig. 4-5); rules partly implicit | M3, see Q6 |
| Beam BVP solvers agree (Wu Ch. 4) | ✅ **straight beam**, four load cases; independently reproduced on 2026-12-10 | M5; cubic, spiral and sine shapes tested separately |
| Parallelogram + cross-axis: BBCM vs. BCM vs. FE | ✅ Wu §5.2.1–5.2.2 | M5/M6 |
| Classic bistable (Wu §5.2.3) | ✅ dimensions in Fig. 5.17 (read from the drawing at M5) | M5 |
| **BBCM modal estimate** | ❌ **no source**: Wu has no natural frequencies | see Q3 |
| **Abedi S-hinge stage** | ⛔ paper missing | see Q2 |
| Prestressed bistable strip (Xiong) | ✅ qualitative; needs shells for fidelity | M10, see Q4 |
| Hyperelastic fit | ⚠️ Dragone published coefficients, not data | synthetic-data test plus a library entry, see Q5 |
| Subdivision + GA; 10-bar truss | ✅ Hull 2004 / 2007; truss density and displacement limit UNVERIFIED | M7 |
| Unit and frame property tests | ✅ | M1 |
| GUI smoke tests (Playwright) | ✅ | from M1 on |

**Added from the sources** (not in the brief): Jensen's bistability theorems (Yılmaz §3.4); the von Mises truss snap-through (Dragone); Xiong's snap-time scaling law as a T0 estimate; Thuruthel's superposition energy model; Acer's measured-Jacobian plus pseudo-inverse path in `control`.

## 3. Decisions (approved by the owner, 2026-12-10)

| # | Question | Decision |
|---|---|---|
| Q1 | Where the code lives | The owner creates an empty private `FlexSynth` repository on GitHub. Until then the work is protected with a git bundle sent to the owner. Push as soon as the owner confirms the repository exists. |
| Q2 | Missing papers | **Abedi 2023: skipped** (paywalled). **Howell Ch. 1:** the owner will try to download Wiley's free sample; until then it's treated as missing. Both are listed in UNVERIFIED.md with the features and tests they affect. **Standing rule:** skip paywalled sources, never look for unofficial copies (CLAUDE.md). |
| Q3 | Modal benchmark | Replaced by closed-form Euler–Bernoulli frequencies derived in the tests: cantilever, simply supported (and fixed–fixed). No handbook values. |
| Q4 | Xiong's ribbon | 3D co-rotational beams with torsion in FlexSynth, checked against CalculiX shells. Documented as an approximation of Xiong's shell model, with a stated accuracy limit (INDEX.md R9; UNVERIFIED.md U14). |
| Q5 | Hyperelastic test | Dragone's coefficients stored as a material entry labelled "secondary source, no test data" (U15). The fit tool is tested on synthetic data from known coefficients and passes only if it recovers them within a stated tolerance. |
| Q6 | 29-configuration test | Extra rules written in `docs/assumptions/type-synthesis-29.md`, marked as Claude's assumptions. No test depends on them until the owner approves. |
| Q7 | Owner's OS | **Windows.** The native window is tested on Windows first (CI `windows-latest`). |

The four corrections to the brief (Wu, Dragone, Xiong, Acer) and the three paper errata in INDEX.md were accepted.

## 4. Next step

Finish the **M2 review items** and the copyright audit; the owner confirms the Windows run; M2 sign-off. Then **M2.1** (section 5), once the owner approves its plan. Then **M3** (PRBM).

## 5. M2.1 plan: chains and FACT completion

**Status: proposed, waiting for the owner's OK.** Nothing here is started.

**Why before M3:** parallelogram and double-parallelogram stages, and M3's type synthesis, all need intermediate bodies (a moving body held by flexures to another moving body). Today those flexures are listed as "not analysed".

### 5.0 Getting at Hopkins (R12) without putting it in git

The thesis is 75 MB and MIT keeps the copyright, so it stays out of the public repository (working rule 8). Proposed route: the owner connects the folder with the PDF to the Claude session (Remote Control, in the Claude desktop app), so Claude can open page images directly, one chapter at a time. Fallback: the owner makes the repository private and agrees to Git LFS. Every value taken from it is checked against the page image and cited as "Hopkins 2007, p. N, Fig. X" (working rule 9). A catalogue `docs/references/hopkins-cases.md` records, for each case: page, figure, the constraint layout read from the figure, and the freedom space he states.

### 5.1 One method for parallel, serial and hybrid systems

- **Body graph.** Bodies are the nodes (Ground, Output, Input, RigidBody frames, as now); flexures are the edges. The graph says whether a system is parallel, serial (a chain of parallel modules) or hybrid (anything else), and finds bodies that touch no flexure path to ground.
- **Freedoms (ideal constraints).** Unknowns: the twists of every moving body, 6 per body. Each constraint line between bodies i and j says the relative twist does no work against it: wᵀΔ(t_j − t_i) = 0, with t_ground = 0. The null space of the stacked equations gives every allowed motion; the output body's freedom space is its projection. This covers parallel, serial and hybrid systems with one method, and reproduces today's parallel result as a special case (a regression test checks this).
- **Internal freedoms.** Motions of intermediate bodies that don't move the output (for example an under-constrained middle stage) are reported separately, as "internal freedoms", with a warning, because in practice they rattle or buckle.
- **Stiffness.** Assemble every flexure's 6×6 stiffness into one big matrix over all body twists (adjoint transforms into a common frame), fix the ground, and condense onto the output body (Schur complement). For a pure chain this equals adding compliances in series (`screw.stiffness.series`), which a test checks. An intermediate body with no stiffness in some direction gives a warning, never a silent number.
- **Spec checks** use the condensed result, so Freedom, Stiffness and Stiffness ratio work on chains. The amber "not analysed" warning from the M2 review goes away only for the cases this handles.

### 5.2 Constraint-line picking

- For the selected frame's Freedom spec, compute the constraint space (6 − n dimensions) and show it in the viewport as a family of sample lines in a distinct colour, drawn through the body, with Hopkins' geometric shapes (planes, line bundles through a point, hyperboloids, cylindroids) where the classification in 5.3 names them.
- Click a sample line to place a wire along it: FlexSynth adds the two end frames (on ground and on the body) and the wire, as one undoable step.
- **Suggest layouts:** sample sets of 6 − n lines from the space and keep the best-conditioned ones (largest smallest singular value), shown as ghost layouts to accept or reject.

### 5.3 Classification against Hopkins' library

- Classify a freedom space and its constraint space into Hopkins' Cases 0–6 and their types (Ch. 7–9), using only properties he states and that are checked against the page images (dimension, number of rotations, pitches, how the lines meet).
- The card shows the case, e.g. "Hopkins Case 2, type 1 (p. N)".

### 5.4 Redundant-constraint sub-process (Hopkins Ch. 10)

- Given a layout, list constraint lines that can be added **without changing the freedoms** (they lie in the existing constraint space), and show what each adds: stiffness in the constrained directions, symmetry, load sharing.
- The card's redundancy report from the M2 review ("N flexures · r independent (N − r redundant)") is reused, and says whether the freedoms are unchanged.

### 5.5 Tests (acceptance)

| Test | Source |
|---|---|
| Each of Hopkins' 26 freedom/constraint pairs, built from a layout in his figures, classifies into the right pair | R12 Ch. 7–9, page and figure cited per case |
| His three case studies: spherical ball joint, five-axis STM probe (including his redundant-constraint choice), rotary flexure | R12 §10.2 |
| Double parallelogram (two parallelograms in series, with an intermediate body): 1 freedom (slide); stiffness equals the series sum | hand calculation in the test |
| A simple chain of two wire modules: freedoms = span of the two modules' freedoms | hand derivation in the test |
| Parallel systems give the same answer as M2 | regression |
| An under-constrained intermediate body triggers the "internal freedom" warning | test |
| Playwright: show the constraint space, click a line, a wire appears; undo removes it | browser test |

### 5.6 Risks and limits

- The Hopkins catalogue depends on reading 26 cases from a scan. If a figure is unreadable, that case is skipped with the reason (UNVERIFIED.md), never guessed.
- Everything stays small-deflection (linear). Large motions come with M3 (PRBM) and M5 (beams).
- Joints that are not flexures (revolute, prismatic) are not part of M2.1.
