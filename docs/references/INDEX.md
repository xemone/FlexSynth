# Reference index

What FlexSynth takes from each source, and where the full text differs from what the project brief expected. Read on 2026-12-10.

**Status key:** ✅ in `docs/references/` and read · 🔒 read, but kept out of git (local copy only) · ⛔ missing · ⚠️ the brief's expectation needed correcting.

**Copyright (PROMPT.md working rule 8, audited 2026-12-11).** Only openly redistributable PDFs are committed, because the repository is public. The others are listed in `.gitignore`: keep them in your own `docs/references/` folder, and get them from the place given here. "Unverified" means the licence could not be confirmed from the PDF itself; such files are treated as not redistributable until someone checks.

| # | File | Status | Licence | In git? | Where to get it |
|---|---|---|---|---|---|
| R1 | `wu-2023-thesis.pdf` | 🔒 182 pp. | PhD thesis deposited on HAL (open access to read). The cover shows no Creative Commons licence, so the author keeps the copyright | no | https://inria.hal.science/tel-04160409 |
| R2 | `yilmaz-2013-msc-thesis.pdf` | 🔒 124 pp. | METU MSc thesis; no licence statement in the PDF, so the author keeps the copyright | no | METU open archive (search the title at https://open.metu.edu.tr) |
| R3 | `howell-2001-ch1.pdf` | ⛔ not supplied | Wiley (publisher copyright); free sample chapter | no | catalogimages.wiley.com/images/db/pdf/047138478X.pdf |
| R4 | `dematias-2026-designs-review.pdf` | ✅ 48 pp. | open access, **CC BY** (MDPI, stated on page 1) | **yes** | *Designs* 10(4):70 (MDPI) |
| R5 | `abedi-2023-s-hinge-micropositioner.pdf` | ⛔ not supplied | Elsevier (publisher copyright, paywalled) | no | *Precision Engineering* 83 (2023), paywalled |
| R6 | `acer-sabanovic-3rrr.pdf` | 🔒 6 pp. | conference paper, probably IEEE ICIT (venue unverified, U9); publisher copyright | no | IEEE Xplore, or ask the authors |
| R7 | `dragone-2022-actuators.pdf` | ✅ 19 pp. | open access, **CC BY** (MDPI, stated on page 1) | **yes** | *Actuators* 11, 32 (MDPI) |
| R8 | `thuruthel-2019-bistable-gripper.pdf` | 🔒 7 pp. | arXiv preprint; the arXiv licence chosen by the authors is unverified (arXiv was not reachable from the build machine). The arXiv default licence does not allow others to redistribute | no | https://arxiv.org/abs/1902.04896 |
| R9 | `xiong-prestressed-swimming.pdf` | 🔒 25 pp. (preprint with supplementary information) | preprint; licence unverified | no | search the title on arXiv |
| R10 | `hull-canfield-2004-subdivision.pdf` | 🔒 30 pp. | ASME DETC2004 conference paper (ASME copyright; a university co-author, so not a pure US-Government work) | no | NASA Technical Reports Server (ntrs.nasa.gov), or ASME |
| R11 | `hull-2007-nasa-tp-214960.pdf` | ✅ 36 pp. | NASA Technical Paper, US-Government work, report page: "Unclassified-Unlimited" distribution | **yes** | NASA Technical Reports Server (ntrs.nasa.gov) |
| R12 | `hopkins-2007-fact-thesis.pdf` | ⛔ on the owner's computer only, not read yet; 393 pp., 75 MB, **scanned**: check every value against the page image (working rule 9) | MIT thesis; MIT keeps the copyright, readable free on DSpace | no (too big for git and not redistributable) | https://dspace.mit.edu/handle/1721.1/39879 |

**Still in the Git history.** The six 🔒 files above that were committed on 2026-12-10 (commit 44a5113) are removed from the current files but remain in older commits. Removing them from the history means rewriting every commit and force-pushing; that needs the owner's OK and has not been done.

---

## R1: Wu (2023), PhD thesis, Centrale Lille / Inria, HAL tel-04160409

**Modules:** `beams`, `energy`, `optimize` (ICB parallelogram), `control`.

| Section | What we take | Module |
|---|---|---|
| §2.5, §4.5 | Finite difference method (FDM), shooting method (SH), weighted residual methods (global and local collocation CMG/CML, subdomain SUM, least squares LSM, Galerkin GM, method of moments MOM, Rayleigh–Ritz RRM), Taylor series (TSM) and Padé approximant (PA) | `beams.neb` |
| §2.6, §4.3 | Adomian decomposition, improved ADM (Table 4.1) | `beams.neb` (approximate closed form) |
| §2.7, §4.6 | Lagrange-multiplier formulation (Table 4.16) | `beams.constraints` |
| §3.2 | Beam axis in Cartesian, polar and body-frame coordinates; conversion to body frame (§3.2.5, §4.2) | `geometry.curves` |
| §3.3.1 | Geometrically nonlinear Euler–Bernoulli (NEB) BVP, Eq. (3.100) | `beams.neb` |
| §3.3.2, §3.4.2 | Reduced-mode Cosserat rod, BVP (3.133), energy (3.135) | `beams.cosserat` |
| §3.3.3, §3.4.3 | Full-mode 3D Cosserat rod (only outlined; efficient solvers listed as open work in §7.2.4) | `beams.cosserat` (M10) |
| §3.3.1, Figs. 3.14–3.22 | Buckling and post-buckling under different end conditions; a beam wrapped on a rigid cylinder (Fig. 3.22) | `beams.buckling`, `beams.contact` |
| §4.4.1, Eqs. (4.20)–(4.25) | **BBCM**: the NEB linearized with sin θ ≈ θ, cos θ ≈ 1, plus an axial-stretch correction β = h²/12L² (rectangle) or r²/4L² (round) | `beams.bcm` |
| §4.4.1.2, Tables 4.2–4.4 | Buckling limits for three cases with sub-cases | tests |
| Table 4.5 | BBCM vs. BCM accuracy over f_x, f_y, m_o ∈ [−1, 1] | tests |
| §4.4.2, Eqs. (4.73)–(4.77) | **CBBCM**: chained BBCM, 7n + 4 equations; stored energy Eq. (4.77) | `beams.bcm` |
| §5.2.1 | Straight-beam compliant parallelogram (Fig. 5.1): BBCM vs. BCM vs. solid FEM (SD-FEM) | tests |
| §5.2.2 | Compliant revolute joint (cross-axis pivot): constitutive, equilibrium and compatibility relations | `flexures.cross_axis`, tests |
| §5.2.3, Figs. 5.17–5.20 | Classic bistable mechanism (2 rigid links, stage, 4 beams), reduced-mode Cosserat solved by Galerkin (COR-GM), F–ΔY and energy–ΔY curves, three states | tests |
| §5.2.4 | Kinematic-joint-actuated compliant mechanisms | `model.joints` |
| §5.3 | ICB-based compliant parallelogram: optimization of the primary stiffness K_Y and experiment | `optimize`, tests |
| Ch. 6 | Cable-driven continuum manipulator: inverse statics (Newtonian and Lagrangian), open- and closed-loop control, parameter identification (Table 6.1) | `control` (M10) |
| §7.2.3 | Contact-aided mechanisms (a perspective only, not worked out) | `beams.contact` |

**Benchmark data taken directly.** §4.5 runs every solver on one straight beam: E = 200 GPa, w = 10 mm, h = 4 mm, L = 0.2 m, I = wh³/12, with four end-load cases. FlexSynth's tolerance is checked against the EB-FEM rows:

| Case | Fx (N) | Fy (N) | Mo (N·m) | x(L) (m) | y(L) (m) | θ(L) (rad) |
|---|---|---|---|---|---|---|
| 1 | 1000 | 1000 | 60 | 0.01492 | 0.1599 | 2.3185 |
| 2 | 500 | 500 | 30 | 0.09105 | 0.1527 | 1.6512 |
| 3 | −500 | −500 | −30 | 0.1739 | −0.08817 | −0.8066 |
| 4 | −1000 | −1000 | −60 | 0.1556 | −0.1114 | −1.1092 |

**⚠️ Corrections to the brief and to the thesis:**
1. **No natural frequencies or vibration modes anywhere in the thesis.** The only "mode shapes" are buckling modes (§4.4.1.2). The brief's "BBCM modal estimate vs. SD-FEM mode tables" benchmark has no source. **Decision (Q3):** replaced by closed-form Euler–Bernoulli frequency tests (cantilever, simply supported, fixed–fixed), derived in the test.
2. The solver comparison (Tables 4.6–4.16, Figs. 4.13–4.23) uses the **straight beam** above. The cubic and Archimedean-spiral beams (Figs. 4.1–4.2) are examples of the conversion to body frame. The sine-shaped beam (Fig. 4.24) is the §4.7 comprehensive case. All three are still worth testing, but under their own sections.
3. Thesis typos: the §4.5 text gives Case 4 as Fx = −1000, **Fy = +1000**, Mo = −60, but Tables 4.6–4.16 use Fy = −1000. An independent solve (scipy `solve_bvp`, 2026-12-10) reproduces the tables only with **Fy = −1000**. The tables also print FEM y(L) for Case 3 as −0.8817; it should be **−0.08817**.
4. Table 4.15 (TSM/PA) is in nondimensional loads (f_x, f_y, m_o), not newtons.
5. BBCM is only for small-to-intermediate deflection (Remark 10). CBBCM is how it reaches large deflection.

## R2: Yılmaz (2013), MSc thesis, METU

**Modules:** `prbm`, `beams.neb` (shooting), `energy`, `prbm.typesynth`.

| Section | Verified content |
|---|---|
| §3.1, Eqs. (3.1)–(3.9) | Bernoulli–Euler moment–curvature; large-deflection ODE d²θ/ds² = −(P/EI)(cos θ + n sin θ) |
| §3.2 | PRBM predicts the tip path within **0.5 %** of elliptic integrals "for quite large deflections" (cites Howell [9]) |
| §3.2.1, Eqs. (3.10)–(3.15) | **Small-length flexural pivot:** valid when L ≫ l and (EI)_L ≫ (EI)_l; pivot at the **centre** of the flexure; a = l/2 + (L + l/2) cos Θ, b = (L + l/2) sin Θ; T = KΘ; **K = (EI)_l / l** |
| §3.2.2, Eqs. (3.16)–(3.18) | **Fixed–pinned:** a = l[1 − γ(1 − cos Θ)], b = γl sin Θ, K = γK_Θ EI/l; rule of thumb **γ = 0.85, K_Θ = 2.65** (the layout text extraction shows "2.655", which is an overprint artefact; the raw text reads 2.65) |
| §3.2.3, Eqs. (3.19)–(3.21) | **Fixed–guided** ("fixed–fixed"): same tip equations, two springs, each **K = 2γK_Θ EI/l**, **γ = 0.8517, K_Θ = 2.67**; "less accurate … useful for quick results" |
| §3.3, Eqs. (3.22)–(3.27) | Shooting method for initially curved beams with variable E(u), I(u); normalized Eq. (3.24); BCs (3.25); RK4 plus a correction of the guessed initial condition |
| §3.4, Eq. (3.28) | V = ½ Σ K_i ψ_i²; stable if d²V/dq² > 0, unstable if < 0, neutral if = 0 |
| §3.4 | **Jensen's three bistability theorems** for four-bar PRBMs (Grashof, non-Grashof, change-point, with a spring at one joint). The brief doesn't mention these; add them as a fast bistability check in `prbm.bistability`. |
| §4.3.1, Fig. 4-5 | Type synthesis: **29** four-link configurations (A0–A6, B1–B7, C1–C7, D1–D8). Restrictions: the input link keeps a rigid segment and a revolute joint at ground; no clamp between two rigid segments; no flexural pivot on a compliant segment. Groups: A = one compliant beam, B = two, C = flexural pivots only, D = mixed. Figure "adapted from [9]" (Howell 2001). |
| §4.3.2–§4.3.5 | Complex-number dimensional synthesis (three-position function generation), motion analysis, bistability analysis, spring constants |
| Ch. 5 | Compliant gripper case study (FEA comparison, prototype) |

**⚠️ Note:** Fig. 4-5 is drawn by hand. Getting exactly 29 from code needs rules the thesis doesn't state. Those extra rules are Claude's assumptions, kept separately in `docs/assumptions/type-synthesis-29.md` and **not used by any test until the owner approves them** (decision Q6).

## R3: Howell (2001), Ch. 1 ⛔

Not available yet. The publisher offers it free, so it isn't covered by the paywall rule; the owner will try to download it. Until then everything that depends on it is UNVERIFIED (U13). The brief uses it only for definitions, the classification (fully/partially compliant; link and segment types) and the advantages/challenges list. **Stopgap:** Yılmaz §2.1.1–§2.1.2 summarizes the same classification and the advantages and disadvantages, so we cite Yılmaz until R3 arrives. No numeric constants depend on R3.

## R4: De Matias-Aguilar et al. (2026), *Designs* 10(4):70, doi:10.3390/designs10040070

Received 9 Apr 2026, published 6 Jul 2026. Bibliometric review of 10,425 Scopus documents from 1966 to 2025.

- Method landscape: lumped (PRBM) vs. distributed; 1R PRBM loses end-point accuracy (around line 1265 of the text extraction); SIMP, level-set (refs 175–177, 185–186), BESO (183–186); hinge-free formulations; minimum length scale (Poulsen 2003, ref. 182).
- Section 4 future directions, used to scope plugins and later milestones: (a) smart and self-sensing materials; (b) ML/AI for topology synthesis, motion optimization and performance prediction; (c) additive and 4D manufacturing, functionally graded parts; (d) new application domains. Also: origami/kirigami, metamaterials, piezo/SMA/EAP with hysteresis, dynamics and multiphysics.
- **⚠️** The annual growth rate is **10.35 %** in the abstract (line 35) but **12.02 %** in §3.1.1 / Table 2 and in the Conclusions. Cite 12.02 % (Table 2), and mention the discrepancy if it matters.
- **⚠️** The review cites Lobontiu's *Compliant Mechanisms: Design of Flexure Hinges* as CRC 2003 (1st ed.); the brief says 2002. Check against the book itself before citing.
- The review doesn't use the phrase "gray hinges". Its hinge discussion is about hinge-free level-set methods and minimum length scale. For the TO failure-mode wording, cite Sigmund (1997) and Wang, Lazarov & Sigmund (2011) directly.

## R5: Abedi et al. (2023) ⛔

**Skipped: paywalled** (owner decision, 2026-12-10; standing rule in CLAUDE.md). Everything the brief attributes to it is **UNVERIFIED**, and the S-hinge stage benchmark stays skipped (UNVERIFIED.md, "Missing or skipped sources"): the S-shaped hinge, bridge-lever amplifier ratios (~4.5/5.5 MCM, ~4.4/5.3 FEA), "MCM reads less stiff than FEA", Monte-Carlo search, wire-EDM rules, Al 7075-T6 σ_y ≈ 503 MPa, DIC and the ~5 % frequency gap. MCM itself is standard (series and parallel compliance via adjoints) and needs no R5. Only the benchmark and the bias claim do.

## R6: Acer & Şabanoviç, "Micro Position Control of a 3-RRR Compliant Mechanism"

**Venue:** the paper doesn't print it. The file name (`2013_RA391_icit2013_Merve_Acer`) indicates **IEEE ICIT 2013**. Treat as likely, not confirmed.

- 3-RRR stage with circular notch hinges; wire-EDM in Al 7075; minimum flexure 0.8 mm; part thickness 10 mm; 2D plane-stress FEA in COMSOL; piezo stacks with 40 µm unipolar stroke (55 µm semi-bipolar); hexagonal workspace.
- Control: sliding-mode control with a disturbance observer (DOB) using linear piezo models. Hysteresis is lumped into a disturbance force F_d.
- **⚠️** Kinematics come from an **experimentally identified** transformation matrix A, inverted with a pseudo-inverse. The paper only *cites* the constant-Jacobian method (refs [14], [15]) as earlier work. So `control` should support both a model Jacobian and a measured one, and pseudo-inverse references for redundant actuation.
- Lesson for the model-fidelity panel: FEA disagreed with the built part because of manufacturing and assembly errors.

## R7: Dragone et al. (2022), *Actuators* 11, 32

- Bistable hybrid soft actuator: 3D-printed TPU bellows plus **von Mises elastic trusses**, in an antagonistic PAM joint for a rehabilitation exoskeleton; ANSYS Academic.
- 5-parameter Mooney–Rivlin: W = c10(I1−3) + c01(I2−3) + c20(I1−3)² + c11(I1−3)(I2−3) + c02(I2−3)² + (1/d)(J−1)². Table 3 for NinjaFlex TPU (MPa): **C10 = −0.233, C01 = 2.562, C20 = 0.116, C11 = −0.561, C02 = 0.900**, incompressible; Shore 85A; ρ = 1190 kg/m³.
- **⚠️** Dragone **took these coefficients from Tawk et al. [30]**; they didn't fit them. No stress–strain data are published. So "reproduce their fit" isn't possible. **Decision (Q5):** a materials-library entry labelled "secondary source (Dragone 2022 Table 3, after Tawk et al.); no test data" (U15), plus a fit-tool test on synthetic data generated from known coefficients, which passes only if the fit recovers them within a stated tolerance. C10 < 0 also means the model may lose stability outside the fitted range, so the fit tool must report a valid strain range and a Drucker-stability check.
- **New benchmark:** the von Mises truss has a closed-form snap-through, which suits the arc-length solver.
- Also from this paper: PAM force–contraction–pressure nonlinearity and hysteresis (`control.actuators`), and FDM print parameters (Tables 1–2) for `fabricate`.

## R8: Thuruthel et al. (2019), arXiv:1902.04896

- Soft gripper with tunable bistability: Dragon Skin 30 fingers, an Ecoflex 30 prestressed layer, a ring mechanism. Grasp in **0.02 s**.
- Design model: U = θ²EI/2L (Eq. 1); prestress shifts it to U ∝ (θ − θ0)² (Eq. 2); the ring alone is bistable; **superposition** gives the combined landscape. A useful T0 analytical model for `energy`.
- FEA: **ANSYS**, the "elastomer sample (Yeoh)" material (ANSYS's built-in sample, coefficients not published). **⚠️ The prestress was not modelled in the FEA.** Stabilization was used near the unstable point.
- Time to close ∝ 1/natural frequency (qualitative). Design rules: ring position, ring thickness and finger curvature (0.20 → 0.25 cm⁻¹) tune the snap-through energy.

## R9: Xiong, Chen, Hao, Su, Lipson, "Faster Swimming Robots Based on In-Plane Prestressed Instability" (preprint)

- Hair-clip mechanism (HCM): an angled ribbon pinned at both ends; **lateral-torsional buckling** makes a bistable thin-walled dome. Tip swing ψ_l depends only on the shape factors θ and γ_s = L2/L1 (Eq. 1, within 5 % of experiment).
- Snap time scale **t\* ~ (l²/t)·√(ρ_s/E)** (Eq. 2). A quick check against the paper's own examples gives about 67 ms vs. ~40 ms measured (PET: t = 0.381 mm, E = 1.73 GPa, l = 175 mm) and about 24 ms vs. ~16 ms (steel: t = 0.254 mm, E ≈ 200 GPa). A scaling law, good to order of magnitude: use it for T0 estimates only.
- FEA: **Abaqus/Standard, S4R shell elements** (SI §S2). Assembly then snap.
- **⚠️ Approximation, not reproduction (owner decision Q4, 2026-12-10).** Xiong models the ribbon with shell elements. FlexSynth uses **3D co-rotational beams with torsion** (lateral-torsional buckling is a classical beam-theory effect) and checks them against **CalculiX shells** (S4/S8R). Beam theory ignores the ribbon's transverse curvature and cross-section distortion, and Xiong's FE example is not slender (width 15 mm on 87.5 mm length, ≈ 0.17). **Expected accuracy limit:** the beam model should reproduce the qualitative behaviour (two stable states, snap direction) and the tip swing ψ_l within **15 %** of the CalculiX shell result. The 15 % is engineering judgement, not a sourced number (UNVERIFIED U14). No quantitative agreement with Xiong's own Abaqus or experimental numbers is claimed.
- Published version: not checked yet (network access needed).

## R10: Hull & Canfield (2004), DETC2004-57497

- Control-point parameterization plus **Doo–Sabin / mid-edge subdivision** (C¹; vertex-split, an approximating scheme) of a quadrilateral control mesh. Subdivision adds no design variables.
- Genetic algorithm with ANSYS in the loop (8-node structural solids).
- Examples: compliant inverter I (after Yin), compliant gripper (GA converges in about 80 generations), compliant inverter II (after Saxena; about 11,200 designs evaluated). The "qualitative reproduction" test will use **inverter II**.

## R11: Hull, Tinker & Dozier (2007), NASA/TP-2007-214960

- Block-based design region (binary blocks) plus subdivision; GA and **differential evolution** (Storn & Price) with elitism.
- **10-bar truss benchmark** (Fig. 1, Table 1): bays 360 in, aluminium E = 10⁷ psi, stress limit 25,000 psi, P1 = P2 = 10,000 lb. Published minimum masses: NASTRAN 5,078; Schmitt–Miura 5,074; Schmitt–Farshi 5,108; Venkayya 5,053; Haug–Arora 5,010; Hull et al. (46×23 blocks) **5,133 lb**.
- **⚠️** The TP doesn't state the density or the ±2 in displacement limit of the classic problem. Both are needed to reproduce ~5,060 lb, so they're **UNVERIFIED** until checked against Venkayya (1971) or Haug & Arora (1979).

---

## Mapping summary (module → sources)

| Module | Sources in the corpus | External, still to verify |
|---|---|---|
| `screw`, `fact` | none | Hopkins 2007; Hopkins & Culpepper 2010; Hopkins 2013 |
| `prbm` | R2 §3.2, §3.4, §4.3 | Howell 2001 Ch. 5; Howell & Midha 1995; Su 2009; Chen, Xiong & Huang 2011 |
| `beams` | R1 Ch. 2–4, R2 §3.3 | Awtar et al. (BCM); Ma & Chen 2016 (CBCM) |
| `flexures` | R1 §5.2.2, §5.3; R6 (notch hinges, wire EDM) | Paros & Weisbord 1965; Lobontiu; R5 |
| `energy` | R1 §5.2.3; R2 §3.4; R8; R9; R7 | — |
| `fea` | R7 (Mooney–Rivlin coefficients); R8 (Yeoh, no coefficients); R9 (shells) | — |
| `optimize` | R10, R11, R1 §5.3, R4 | Sigmund 1997; Wang, Lazarov & Sigmund 2011; Svanberg (MMA) |
| `verify`, `fabricate` | R6 (wire EDM, 0.8 mm), R7 (FDM parameters), R4 | S-N and Goodman data from handbooks |
| `control` | R1 Ch. 6, R6, R7 | piezo hysteresis model (choose and cite at M10) |

---

## R12: Hopkins (2007), MS thesis, MIT, *Design of Parallel Flexure Systems via Freedom and Constraint Topologies (FACT)*

**Modules:** `screw`, `fact`. Supervisor M. L. Culpepper. 393 pp. **Scanned with machine-read text** (working rule 9): every value taken from it must be checked against the page image and cited by page and figure or equation number.

| Chapter | What we take | Module |
|---|---|---|
| Ch. 3 | Twists, wrenches and their reciprocity | `screw.algebra` (cross-check of conventions) |
| Ch. 4 | Pure translations and rotational "hoops" | `fact` |
| Ch. 5 | Freedom and constraint spaces | `screw.spaces` |
| Ch. 6 | Hyperboloid and cylindroid | `fact` (space shapes, viewport) |
| Ch. 7–9 | Cases 0–6, their types and the symmetry proof; the 26 freedom/constraint pairs | `fact.library`, tests |
| Ch. 10 | The six-step FACT process, redundant-constraint selection, three case studies (spherical ball joint, five-axis STM probe, rotary flexure) | `fact.synthesis`, tests |

Not yet read: the PDF is on the owner's computer only. Page-by-page entries are added in M2.1 as each value is checked.

