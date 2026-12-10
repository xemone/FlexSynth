# ASSUMPTION – NOT REVIEWED: rules that reproduce Yılmaz's 29 four-link configurations

**Status:** Claude's assumptions, written 2026-12-10. **Not approved by the owner.** No test may depend on this file until the owner approves it (CLAUDE.md, "Assumptions awaiting the owner's review"). The type-synthesis test exists but is skipped with that reason.

## Why this file exists

Yılmaz (2013) §4.3.1 states that type synthesis gives **29** configurations (Fig. 4-5) and names three restrictions. Those three alone give **32**, not 29. One extra rule, inferred from the figure, closes the gap. This file separates what Yılmaz says from what Claude inferred.

## The model being enumerated

Four links: ground G, input link I, coupler C, output link O. Joints: J1 (I–C), J2 (C–O), J3 (O–G). The joint between G and I is fixed by the design requirement.

- A segment is **R** (rigid) or **S** (compliant).
- A joint is **P** (revolute pin), **F** (flexural pivot) or **X** (clamped connection).

## Rules stated by Yılmaz (sourced)

| # | Rule | Source |
|---|---|---|
| Y1 | The input link has a rigid segment and a conventional revolute joint at ground | Yılmaz §4.3.1 (p. 36) |
| Y2 | No clamped connection between two rigid segments ("just creates a longer rigid segment") | Yılmaz §4.3.1 |
| Y3 | No flexural pivot connected to a compliant segment ("undistinguished compliance") | Yılmaz §4.3.1 |
| Y4 | The all-rigid linkage is included as the initial topology (A0) | Yılmaz §4.3.1 ("One of them is a rigid body mechanism which is the initial topology") |
| Y5 | Groups: A = one compliant segment, B = two compliant segments, C = flexural pivots only, D = both kinds of compliant element | Yılmaz §4.3.1.1 |

## Rules inferred by Claude (assumptions)

| # | Assumption | Why |
|---|---|---|
| **A1** | **Every configuration except A0 must contain at least one energy-storing element:** a flexural pivot, or a compliant segment with at least one clamped end. A compliant segment pinned at both ends carries only axial force and stores no bending energy, so on its own it adds no compliance. | Without A1 the enumeration gives 32. The three extra cases are exactly the ones where every compliant segment is pinned at both ends and there is no flexural pivot: (P, R, P, S, P), (P, S, P, R, P) and (P, S, P, S, P). None of them appears in Fig. 4-5. A pin–pin compliant segment *is* allowed when something else stores energy (see B1, D4, D8), which supports this reading. |
| A2 | The ground counts as a rigid segment for rules Y2 and Y3 | Needed so that a rigid output link can't be clamped to ground (which would immobilise it). Consistent with every drawing in Fig. 4-5. |
| A3 | A compliant segment pinned at both ends still counts as compliant for the grouping in Y5 | B1 and D8 are grouped this way in the figure. |

No mirror-image rule is needed, because the input link is fixed by Y1 and so the linkage has no symmetry to remove.

## Result

Rules Y1–Y4 plus A1–A3 give **exactly the 29 configurations in Fig. 4-5**: 7 + 7 + 7 + 8, the same set with nothing extra and nothing missing. Checked by enumeration on 2026-12-10.

## Claude's reading of Fig. 4-5 (please check this too)

Notation: (J1, C, J2, O, J3), read from the upright figure. The left vertical link is the input, the top link the coupler, the right vertical link the output.

| | | | | | | | |
|---|---|---|---|---|---|---|---|
| A0 P R P R P | A1 P R P S X | A2 P R X S P | A3 P R X S X | A4 X S P R P | A5 P S X R P | A6 X S X R P | |
| B1 P S P S X | B2 P S X S P | B3 P S X S X | B4 X S X S X | B5 X S X S P | B6 X S P S P | B7 X S P S X | |
| C1 P R P R F | C2 P R F R P | C3 F R P R P | C4 P R F R F | C5 F R P R F | C6 F R F R P | C7 F R F R F | |
| D1 F R P S X | D2 F R X S P | D3 F R X S X | D4 F R P S P | D5 P S X R F | D6 X S P R F | D7 X S X R F | D8 P S P R F |

## What the owner needs to decide

1. Is A1 an acceptable engineering rule for FlexSynth's type synthesis in general (not just for reproducing the count)?
2. Is the transcription above correct?

Once approved, change the status line at the top, remove the skip from `tests/benchmarks/test_type_synthesis.py` (written at M3), and remove U16 from `docs/UNVERIFIED.md`.
