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

## Result: how many designs, with and without the extra rule

Counted by `docs/assumptions/enumerate_29.py` (documentation only, not a test), 2026-12-10.

| Rules used | Designs produced | Compared with Fig. 4-5 |
|---|---|---|
| Yılmaz's rules Y1–Y4 (with A2, A3) **without A1** | **32** | all 29 of the figure, plus 3 that are not in it |
| The same **plus A1** | **29** | **identical** to the figure: nothing extra, nothing missing |

**The three designs that rule A1 removes** (each has only pin–pin compliant segments and no flexural pivot, so nothing in it stores bending energy):

| Removed design | Letters (J1, C, J2, O, J3) | Symbols |
|---|---|---|
| 1 | P R P S P | ◎ – rigid – ◎ – compliant – ◎ |
| 2 | P S P R P | ◎ – compliant – ◎ – rigid – ◎ |
| 3 | P S P S P | ◎ – compliant – ◎ – compliant – ◎ |

## The full list of 29, in Fig. 4-5's order and notation (please check one against another)

Legend, as printed in Yılmaz's Fig. 4-5 (p. 37): **◎ revolute joint**, **⊕ flexural pivot**, **■ clamped connection**, **rigid segment** (drawn as a hollow double-line bar), **compliant segment** (drawn as a thick single line).

How to read a row: every design starts the same way, ground ◎ rigid input link (rule Y1). The row then lists, in order, joint J1 (input–coupler), the coupler C, joint J2 (coupler–output), the output link O, and joint J3 (output–ground). Letters: P = ◎, F = ⊕, X = ■, R = rigid, S = compliant. Read with the page turned so the labels are upright, the left vertical link is the input, the top link the coupler and the right vertical link the output.

| Label | Letters (J1, C, J2, O, J3) | Symbols |
|---|---|---|
| A0 | P R P R P | ◎ – rigid – ◎ – rigid – ◎ |
| A1 | P R P S X | ◎ – rigid – ◎ – compliant – ■ |
| A2 | P R X S P | ◎ – rigid – ■ – compliant – ◎ |
| A3 | P R X S X | ◎ – rigid – ■ – compliant – ■ |
| A4 | X S P R P | ■ – compliant – ◎ – rigid – ◎ |
| A5 | P S X R P | ◎ – compliant – ■ – rigid – ◎ |
| A6 | X S X R P | ■ – compliant – ■ – rigid – ◎ |
| B1 | P S P S X | ◎ – compliant – ◎ – compliant – ■ |
| B2 | P S X S P | ◎ – compliant – ■ – compliant – ◎ |
| B3 | P S X S X | ◎ – compliant – ■ – compliant – ■ |
| B4 | X S X S X | ■ – compliant – ■ – compliant – ■ |
| B5 | X S X S P | ■ – compliant – ■ – compliant – ◎ |
| B6 | X S P S P | ■ – compliant – ◎ – compliant – ◎ |
| B7 | X S P S X | ■ – compliant – ◎ – compliant – ■ |
| C1 | P R P R F | ◎ – rigid – ◎ – rigid – ⊕ |
| C2 | P R F R P | ◎ – rigid – ⊕ – rigid – ◎ |
| C3 | F R P R P | ⊕ – rigid – ◎ – rigid – ◎ |
| C4 | P R F R F | ◎ – rigid – ⊕ – rigid – ⊕ |
| C5 | F R P R F | ⊕ – rigid – ◎ – rigid – ⊕ |
| C6 | F R F R P | ⊕ – rigid – ⊕ – rigid – ◎ |
| C7 | F R F R F | ⊕ – rigid – ⊕ – rigid – ⊕ |
| D1 | F R P S X | ⊕ – rigid – ◎ – compliant – ■ |
| D2 | F R X S P | ⊕ – rigid – ■ – compliant – ◎ |
| D3 | F R X S X | ⊕ – rigid – ■ – compliant – ■ |
| D4 | F R P S P | ⊕ – rigid – ◎ – compliant – ◎ |
| D5 | P S X R F | ◎ – compliant – ■ – rigid – ⊕ |
| D6 | X S P R F | ■ – compliant – ◎ – rigid – ⊕ |
| D7 | X S X R F | ■ – compliant – ■ – rigid – ⊕ |
| D8 | P S P R F | ◎ – compliant – ◎ – rigid – ⊕ |

Count by group: A 7 (A0–A6), B 7 (B1–B7), C 7 (C1–C7), D 8 (D1–D8) = 29.

## What the owner needs to decide

1. Is A1 an acceptable engineering rule for FlexSynth's type synthesis in general (not just for reproducing the count)?
2. Is the transcription above correct?

Once approved, change the status line at the top, remove the skip from `tests/benchmarks/test_type_synthesis.py` (written at M3), and remove U16 from `docs/UNVERIFIED.md`.
