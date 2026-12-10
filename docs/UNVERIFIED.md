# Unverified values and claims

Anything here must not be presented as verified in the app. The UI shows a warning badge where these are used. Remove an entry only once it has been checked against a primary source; note the source and date when you do.

## Missing or skipped sources

| Source | Why it's missing | Features that depend on it | Tests that depend on it |
|---|---|---|---|
| **Abedi et al. (2023)**, *Precision Engineering* 83:228–236 (R5) | Paywalled; skipped under the standing rule (owner decision, 2026-12-10) | S-shaped flexure hinge element (geometry parameters, stress check); bridge-lever and hybrid amplifier blocks (only their published ratios, not the first-principles models); the "MCM reads less stiff than FEA" note in the model-fidelity panel; the Monte-Carlo workspace/frequency example; the wire-EDM slot-width rule's attribution; Al 7075-T6 σ_y ≈ 503 MPa in `materials.json`. These are built from first principles and marked UNVERIFIED (entries U6, U7). | **2-DOF S-hinge bridge-lever stage** benchmark (brief §9): written as a skipped test, reason "source R5 unavailable (paywalled)". |
| **Howell (2001), Ch. 1** (R3) | Not yet supplied; free from Wiley, the owner will try to download it. Until then it's treated like a missing source. | Classification labels (fully/partially compliant; link and segment types) and the wording of the advantages/challenges warnings in `verify`. Yılmaz (2013) §2.1.1–§2.1.2 is used as a stand-in and cited (entry U13). | None numeric. The type-synthesis figure is "adapted from" Howell, but the count of 29 is taken from Yılmaz Fig. 4-5. |
| **"BBCM modal estimate"** benchmark | Not a missing paper: the brief attributed it to Wu (2023), which contains no natural frequencies | Optional fast modal estimate via BBCM (experimental only) | Replaced (owner decision Q3) by closed-form Euler–Bernoulli frequency tests: cantilever, simply supported, fixed–fixed. Reference values derived in the test from the frequency equations. |
| **Xiong et al. shell model** (R9 SI, Abaqus S4R shells) | Not missing, but FlexSynth approximates it rather than reproducing it (owner decision Q4) | Prestressed hair-clip / ribbon bistability in `beams.corotational` | Prestressed bistable strip benchmark: **qualitative** acceptance only. See U14. |

| # | Item | Where it comes from | Needed for | How to verify |
|---|---|---|---|---|
| U1 | PRBM cantilever with end moment: γ ≈ 0.7346, K_Θ ≈ 1.5164, Θ_max | project brief | `prbm` | Howell (2001) Ch. 5 |
| U2 | Load-angle fits γ(n), K_Θ(n) and Θ_max for fixed–pinned segments | project brief | `prbm` | Howell & Midha (1995), *J. Mech. Des.* |
| U3 | 3R PRBM parameters | project brief | `prbm` | Su (2009); Chen, Xiong & Huang (2011) |
| U4 | Notch-hinge closed-form compliances and validity ranges of t/R | project brief | `flexures` | Paros & Weisbord (1965); Lobontiu (2002/2003; edition year to confirm) |
| U5 | Hopkins' freedom/constraint space library (the "26 pairs") and FACT test cases | project brief | `fact` | Hopkins (2007) thesis; Hopkins & Culpepper (2010) |
| U6 | S-shaped hinge, bridge-lever amplification ≈ 4.5/5.5 (MCM) and ≈ 4.4/5.3 (FEA), "MCM less stiff than FEA", ~5 % frequency gap | project brief, citing Abedi et al. (2023) | `flexures`, benchmarks | Abedi et al. (2023), not available |
| U7 | Al 7075-T6 σ_y ≈ 503 MPa | project brief, citing Abedi et al. (2023) | `materials.json` | Abedi (2023) or a supplier datasheet |
| U8 | 10-bar truss density and ±2 in displacement limit | classic problem, not stated in Hull et al. (2007) | M7 benchmark | Venkayya (1971); Haug & Arora (1979) |
| U9 | Acer & Şabanoviç venue = IEEE ICIT 2013 | file name only | citation | IEEE Xplore entry |
| U10 | Xiong et al. published version (journal, year) | preprint only | citation | publisher site |
| U11 | Yeoh coefficients for the Thuruthel elastomer | not published (ANSYS sample material) | `materials.json` | not recoverable; use measured data |
| U12 | Valid strain range of the NinjaFlex Mooney–Rivlin coefficients (Dragone Table 3, after Tawk et al.) | not stated | `fea.hyperelastic` | Tawk et al. (original fit) |
| U13 | Howell (2001) Ch. 1 classification and advantages/challenges wording | R3 missing; Yılmaz §2.1 used as a stand-in | warnings text | Howell (2001) Ch. 1 (free Wiley sample) |
| U14 | Accuracy of the 3D-beam approximation of Xiong's ribbon. Beam theory assumes width ≪ length and a rigid cross-section; Xiong's FE example has width h = 15 mm on a total length L1 + L2 = 87.5 mm (L1 = 12.5 mm, γ_s = 6), width/length ≈ 0.17, and the ribbon's transverse curvature (a plate effect) is ignored. **Stated limit:** match the number of stable states and the snap direction; tip swing ψ_l within **15 %** of a CalculiX shell model. **The 15 % is a placeholder: engineering judgement, not published** (accepted by the owner as a placeholder, 2026-12-10). When the CalculiX shell cross-check exists, replace it with the measured difference and cite that run. | owner decision Q4 | M10 benchmark | compare with CalculiX S4/S8R shells; record the measured gap |
| U15 | NinjaFlex 5-parameter Mooney–Rivlin coefficients (Dragone Table 3). **Secondary source** (Dragone took them from Tawk et al.); **no test data published**; strain range unknown; C10 < 0, so check Drucker stability before use | Dragone (2022) Table 3 | `materials.json` entry, flagged | Tawk et al. original paper (only if openly available) |
| U16 | Extra enumeration rules for the 29 four-link configurations | Claude's assumptions, `docs/assumptions/type-synthesis-29.md` | type-synthesis test (skipped until reviewed) | owner review |
