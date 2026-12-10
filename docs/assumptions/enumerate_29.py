"""Enumerate four-link configurations with and without assumption A1.

DOCUMENTATION ONLY, NOT A TEST. Rule A1 is an unreviewed assumption (see
type-synthesis-29.md); no test may use it until the owner approves it.

Run:  python docs/assumptions/enumerate_29.py

Notation (J1, C, J2, O, J3): joints I-C, C-O, O-ground; segments coupler C and output O.
Joints: P = revolute joint, F = flexural pivot, X = clamped connection.
Segments: R = rigid segment, S = compliant segment.
"""

import itertools

# Yilmaz (2013) Fig. 4-5, in the figure's own order, as Claude read it.
FIGURE = {
    "A0": "PRPRP", "A1": "PRPSX", "A2": "PRXSP", "A3": "PRXSX", "A4": "XSPRP", "A5": "PSXRP",
    "A6": "XSXRP",
    "B1": "PSPSX", "B2": "PSXSP", "B3": "PSXSX", "B4": "XSXSX", "B5": "XSXSP", "B6": "XSPSP",
    "B7": "XSPSX",
    "C1": "PRPRF", "C2": "PRFRP", "C3": "FRPRP", "C4": "PRFRF", "C5": "FRPRF", "C6": "FRFRP",
    "C7": "FRFRF",
    "D1": "FRPSX", "D2": "FRXSP", "D3": "FRXSX", "D4": "FRPSP", "D5": "PSXRF", "D6": "XSPRF",
    "D7": "XSXRF", "D8": "PSPRF",
}  # fmt: skip

SYMBOL = {"P": "◎", "F": "⊕", "X": "■", "R": "rigid", "S": "compliant"}


def enumerate_configs(use_a1: bool) -> set[str]:
    out = set()
    for c, o in itertools.product("RS", repeat=2):
        for j1, j2, j3 in itertools.product("PFX", repeat=3):
            seg = {"G": "R", "I": "R", "C": c, "O": o}  # Y1 input rigid; A2 ground rigid
            joints = [("I", "C", j1), ("C", "O", j2), ("O", "G", j3)]
            if any(j == "X" and seg[a] == seg[b] == "R" for a, b, j in joints):
                continue  # Y2: no clamp between two rigid segments
            if any(j == "F" and "S" in (seg[a], seg[b]) for a, b, j in joints):
                continue  # Y3: no flexural pivot on a compliant segment
            if use_a1:
                clamped = {x for a, b, j in joints if j == "X" for x in (a, b)}
                stores = "F" in (j1, j2, j3) or any(seg[k] == "S" and k in clamped for k in "CO")
                if not stores and (c, o, j1, j2, j3) != ("R", "R", "P", "P", "P"):
                    continue  # A1: needs an energy-storing element (except A0, rule Y4)
            out.add(j1 + c + j2 + o + j3)
    return out


def show(code: str) -> str:
    j1, c, j2, o, j3 = code
    return f"{j1} {c} {j2} {o} {j3}  =  {' \u2013 '.join(SYMBOL[x] for x in code)}"


if __name__ == "__main__":
    without, with_a1, fig = enumerate_configs(False), enumerate_configs(True), set(FIGURE.values())
    print(f"Without A1: {len(without)}; with A1: {len(with_a1)}; figure: {len(fig)}")
    print("Removed by A1:", ", ".join(show(x) for x in sorted(without - with_a1)))
    print("With A1 == figure:", with_a1 == fig)
    for label, code in FIGURE.items():
        print(f"{label:3} {show(code)}")
