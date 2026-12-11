# FlexSynth user guide

This guide grows with each milestone. It is written for people who are new to coding. Commands are for **Windows PowerShell**; Linux and macOS versions follow where they differ.

## 1. Install (once)

1. **Install Python 3.13** from <https://www.python.org/downloads/> (or the Microsoft Store). In the installer, tick **"Add python.exe to PATH"**.
2. **Get the FlexSynth folder** from GitHub:
   ```powershell
   git clone https://github.com/xemone/FlexSynth.git
   cd FlexSynth
   ```
3. **Make a private Python environment for FlexSynth** (so it doesn't disturb anything else):
   ```powershell
   py -3.13 -m venv .venv
   .venv\Scripts\activate
   ```
   Your prompt now starts with `(.venv)`. Do the `activate` line again each time you open a new PowerShell window.
   - If PowerShell says running scripts is disabled, run this once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
4. **Install FlexSynth:**
   ```powershell
   python -m pip install -e ".[dev]"
   ```
   The `-e` means "editable": when you change the Python code, FlexSynth uses your change straight away.

### Is my folder a real clone?

`git pull` only works in a folder made by `git clone`. To check, in the FlexSynth folder run:

```powershell
git remote -v
```

It should print two lines with `https://github.com/xemone/FlexSynth.git`. If it prints nothing, or says "not a git repository", the folder is a plain copy: make a fresh one with step 2 above (in a different folder, e.g. `FlexSynth-github`), then do steps 3 and 4 inside it.

### Updating to a new version

In the FlexSynth folder, with `(.venv)` active:

```powershell
git pull
python -m pip install -e ".[dev]"
```

Run the install line again after every update: a new version can need new packages (M1 added **scipy**).

### Reference PDFs (the papers FlexSynth is built from)

Only papers that may be shared freely are in the repository (`docs/references/INDEX.md` lists each one, its licence and where to get it). Put the others in your own `docs\references\` folder by hand, with the file names given in INDEX.md; git ignores them, so they are never uploaded.

> **One-time note (December 2026):** six PDFs were taken out of the repository because their licences don't allow sharing. The first `git pull` after that change deletes them from your folder too. To get them back afterwards, run this once in the FlexSynth folder (they stay on your computer only):
>
> ```powershell
> git restore --source=1c68701 -- "docs/references/*.pdf"
> ```

*Linux:* `python3.13 -m venv .venv`, `source .venv/bin/activate`, `pip install -e ".[dev,linux-window]"`. The window also needs some system libraries, listed in `docs/DEPENDENCIES.md`. *macOS:* the same as Linux, without `linux-window`.

## 2. Start the app

```powershell
python -m flexsynth
```

A window opens with a dark 3D view, a grid, and a small red/green/blue axis marker (X/Y/Z, with **Z pointing up**). The badge in the top-right corner says **connected** when the 3D view is talking to the Python engine.

- **Turn the view:** drag with the left mouse button. **Pan:** right button. **Zoom:** scroll wheel.
- **Grid:** each small square is 10 mm; each large square is 50 mm.
- **Save / Save as… / Open… / New** are in the top bar. Ctrl+S saves. Projects are `.flexsynth` files: plain text (JSON) you can open in any editor.

Other ways to start it:

| Command | What it does |
|---|---|
| `python -m flexsynth my_design.flexsynth` | open the app with that project |
| `python -m flexsynth --browser` | use your web browser instead of a window (if the window won't open) |
| `python -m flexsynth --headless` | start the engine only, and print the address to open |
| `python -m flexsynth run my_script.py` | run a Python script, no window |
| `python -m flexsynth --version` | show the version |

## 3. Frames and specs in the app (M1)

A **frame** is a named point with its own little set of axes: a place on your mechanism, such as the fixed base (**ground**), the part that should move (**output**) or where you push (**input**). A **spec** is a requirement you attach to a frame, for example "this frame may only slide along x and y".

![A selected frame with its card](images/m1-frame-card.png)

**Place a frame.** Press **P** (or **+ Frame**). A ghost marker follows the mouse on the flat plane; click to drop the frame there. It snaps to 1 mm. The new frame is a child of the frame that was selected.

**Select and move.** Click a frame's name label. Arrows appear (the *gizmo*): drag an arrow to move along it, or press **E** and drag a ring to turn. The card next to the frame shows its position and angles **relative to its parent**.

**Type exact values.** Click a box in the card, type, press **Enter** (Escape cancels). A plain number uses the unit shown (mm or deg). You can also type a unit: `12.5`, `1 in`, `0.2 rad`, `3 cm`. Wrong input gives a message and nothing changes.

**Dimensions on the dashed lines.** Each frame is joined to its parent by a dashed line with a label such as `20 mm · ∠ 0 deg`. Click the distance or the angle and type a new value.

**Measure between any two frames.** Select one frame, then **Shift+click** another. A yellow label shows the distance and angle between them; click it to type a new distance or angle (the second frame moves).

![Measuring between two frames](images/m1-measure.png)

**Specs.** At the bottom of the card, the **+ Add a spec…** list offers the spec types: Freedom (which directions may move), Range (how far), Stiffness, Stiffness ratio, Natural frequency, Safety factor. Click a spec's title to open or fold it. Its grey dot means "not checked yet"; from M2 on, Freedom, Stiffness and Stiffness ratio specs are checked against your flexures (see section 4). The starting numbers in a new spec are placeholders to edit, not recommendations.

**Commands (Ctrl+K).** Press **Ctrl+K** (or **Commands**) and type part of what you want, e.g. `undo`, `inch`, `gizmo`, `delete`. Enter runs the highlighted command.

![The command palette](images/m1-palette.png)

**Undo and redo.** Every change can be undone, including a whole gizmo drag as one step. The ↶ ↷ buttons show what they will undo when you hover over them. A dot after the project name means there are unsaved changes.

| Key | Does |
|---|---|
| P | place a frame (P or Escape to stop) |
| W / E | gizmo: move / turn |
| Q | gizmo axes: parent → own (local) → world |
| X | snapping on/off (1 mm, 15°) |
| F | fit all frames in view |
| Delete | delete the selected frame (its children move up to its parent and stay where they are) |
| Shift+click | pick a second frame to measure |
| Escape | stop placing, or clear the selection |
| Ctrl+Z / Ctrl+Shift+Z (or Ctrl+Y) | undo / redo |
| Ctrl+K | command palette |
| Ctrl+S | save |

## 4. Flexures (M2)

A **flexure** is a thin, bendy part that joins two rigid bodies. FlexSynth M2 has two kinds:

- a **wire** (a thin rod): it stops the body moving *along* the wire and lets it do everything else (5 freedoms);
- a **blade** (a thin sheet): it stops movement in its own plane and lets the body tilt and slide across it (3 freedoms).

Put several flexures between the ground and a moving body, and FlexSynth works out which movements are left. This is called *Freedom and Constraint Topology* (FACT).

**Bodies.** A frame with role **Ground**, **Output**, **Input** or **RigidBody** stands for a rigid part. Every frame under it in the tree (its children, their children, …) is a point on that same part. So put a frame where each flexure is clamped, as a child of the ground or of the moving part.

![An xy stage held by three wires](images/m2-stage.png)

**Join two frames with a flexure.** Select the frame where it is clamped to the ground, **Shift+click** the frame on the moving part, then click **+ wire** or **+ blade** in the yellow measuring label (or use the command palette: `wire`, `blade`). The flexure is drawn between the two frames and its card opens.

![Adding a blade from the measuring label](images/m2-join-blade.png)

**The flexure card.** Type a name, change its ends, and give the material and size: **E** (Young's modulus, in GPa: steel is about 200, aluminium about 70), **Poisson ν** (about 0.3 for metals), the wire **Diameter**, or the blade's **Width** and **Thickness** and which axis of the fixed-end frame its width runs along. FlexSynth has no built-in materials: you type what you will use.

**Empty boxes are allowed.** A flexure with no size or material is an *ideal* constraint: FlexSynth can still work out the freedoms, but not how stiff they are.

![The card of a selected wire](images/m2-wire-card.png)

**What the body can do.** Select a frame on the moving part. Its card shows **Flexures on stage**: for example `3 flexures · 3 constraints → 3 freedoms`, and a list such as "slide along x", "slide along y", "turn about z through the body origin". When the sizes and material are given, each freedom has its stiffness (how hard it is to push, e.g. `0.345 N/mm`). If flexures double up (*redundant* constraints, which fight each other when parts are made slightly wrong), the card says so. Warnings appear when a flexure is too short and thick for the formulas to hold.

**Arrows in the viewport.** The freedoms of the selected body are drawn on it: double arrows for sliding, a curved arrow around a line for turning. Colours: **green** = a freedom you asked for; **orange** = a freedom you did *not* ask for (an extra one); **red dashed** = a freedom you asked for that the flexures block.

**Specs are checked now.** The dot on a spec turns **green** (met), **red** (not met) or stays **grey** (not checked yet). Under the spec title the card says why, for example "The flexures allow 4 freedoms: 2 more than asked; 1 asked for but blocked.", followed by lines listing the extra and the blocked movements. Checked in M2:

| Spec | Checked how |
|---|---|
| Freedom | the flexures must allow exactly the ticked directions |
| Stiffness | stiffness of the body in that direction (needs sizes and material) |
| Stiffness ratio | stiffest blocked direction ÷ softest free direction (needs a Freedom spec on the same frame) |
| Range, Natural frequency, Safety factor | not yet: these need the large-deflection and dynamics milestones |

**Delete** removes the selected flexure, and **Ctrl+Z** brings it back, as with frames. Deleting a frame also deletes the flexures attached to it.

| Key | Does |
|---|---|
| Shift+click, then **+ wire** / **+ blade** | join the two frames with a flexure |
| click a flexure | select it and open its card |
| Delete | delete the selected flexure |
| Escape | clear the selection |

## 5. Use FlexSynth from Python

Make a file called `first.py`:

```python
from flexsynth import Project, specs
from flexsynth.units import deg, mm

p = Project.new("my_first_mechanism")
ground = p.add_frame("ground", role="Ground")
stage = p.add_frame("stage", role="Output", parent=ground, xyz=(0, 0, 20 * mm))
tip = p.add_frame("tip", parent=stage, xyz=(30 * mm, 0, 0), euler=(0, 0, 30 * deg))

# The stage may slide in x and y, by at most ±0.5 mm in x.
p.require(stage, specs.Freedom(translations=["x", "y"]), *specs.ranges(x=(-0.5 * mm, 0.5 * mm)))

print("ground to tip:", round(p.distance(ground, tip) / mm, 3), "mm")
p.save("my_first_mechanism.flexsynth")
```

Run it with `python -m flexsynth run first.py`, then open the result with `python -m flexsynth my_first_mechanism.flexsynth`.

> Inside FlexSynth every length is in **metres** and every angle in **radians**. Multiplying by `mm` or `deg` converts for you (`20 * mm` is 0.020). You can also give text: `xyz=("0", "0", "20 mm")`. The app shows millimetres and degrees; the command palette switches to cm, µm, inches or radians.

### Flexures from Python (M2)

```python
from flexsynth import Project, specs
from flexsynth.fact.mechanism import analyse_body, evaluate
from flexsynth.units import mm

p = Project.new("xy_stage")
ground = p.add_frame("ground", role="Ground")
stage = p.add_frame("stage", role="Output", parent=ground, xyz=(0, 0, 40 * mm))

# Three upright steel wires, 0.5 mm thick, from the ground up to the stage.
for i, (x, y) in enumerate([(20 * mm, 0), (-10 * mm, 17 * mm), (-10 * mm, -17 * mm)]):
    g = p.add_frame(f"g{i}", parent=ground, xyz=(x, y, 0))
    s = p.add_frame(f"s{i}", parent=stage, xyz=(x, y, 0))
    p.add_wire(g, s, diameter="0.5 mm", youngs="200 GPa", poisson=0.3)

# What may the stage do?
a = analyse_body(p, stage)
for axis in a.freedom.readable():
    print("free:", axis.kind, [round(c, 3) for c in axis.direction])

# The stage should slide in x and y and turn about z.
(free,) = p.require(stage, specs.Freedom(translations=["x", "y"], rotations=["z"]))
result = evaluate(p, free)
print(result.status, "-", result.message)
p.save("xy_stage.flexsynth")
```

It prints the three freedoms (slide x, slide y, turn about z) and `met - The flexures allow exactly these 3 freedoms.` Open `xy_stage.flexsynth` in the app to see it. Blades work the same way: `p.add_blade(g, s, width_axis="y", width="10 mm", thickness="0.2 mm", youngs="70 GPa", poisson=0.33)`.

## 6. Check that everything works

```powershell
python -m pytest
```

You should see a line ending in `passed`. One test is "skipped" on purpose: it opens a real window and only runs when `FLEXSYNTH_WINDOW_TESTS` is set. To run it yourself:

```powershell
$env:FLEXSYNTH_WINDOW_TESTS = "1"; python -m pytest tests/window -v
```

A window flashes up and closes, and the test reports `passed`.

## 7. If something goes wrong

| Problem | What to do |
|---|---|
| `py` or `python` is not recognised | Reinstall Python and tick "Add python.exe to PATH" |
| The window doesn't open | Use `python -m flexsynth --browser`. On Windows, make sure Microsoft Edge is up to date (FlexSynth's window uses Edge's WebView2) |
| The window says "FlexSynth needs WebGL2" | Update your graphics driver, or use `--browser` |
| The badge says **offline** | The Python engine stopped. Look in the PowerShell window for an error message |
| `No module named 'scipy'` after an update | Run `python -m pip install -e ".[dev]"` again |
