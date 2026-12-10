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

### Updating to a new version

In the FlexSynth folder, with `(.venv)` active:

```powershell
git pull
python -m pip install -e ".[dev]"
```

Run the install line again after every update: a new version can need new packages (M1 added **scipy**).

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

**Specs.** At the bottom of the card, the **+ Add a spec…** list offers the spec types: Freedom (which directions may move), Range (how far), Stiffness, Stiffness ratio, Natural frequency, Safety factor. Click a spec's title to open or fold it. Its grey dot means "not checked yet": the engineering that checks specs arrives from M2 on. The starting numbers in a new spec are placeholders to edit, not recommendations.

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

## 4. Use FlexSynth from Python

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

## 5. Check that everything works

```powershell
python -m pytest
```

You should see a line ending in `passed`. One test is "skipped" on purpose: it opens a real window and only runs when `FLEXSYNTH_WINDOW_TESTS` is set. To run it yourself:

```powershell
$env:FLEXSYNTH_WINDOW_TESTS = "1"; python -m pytest tests/window -v
```

A window flashes up and closes, and the test reports `passed`.

## 6. If something goes wrong

| Problem | What to do |
|---|---|
| `py` or `python` is not recognised | Reinstall Python and tick "Add python.exe to PATH" |
| The window doesn't open | Use `python -m flexsynth --browser`. On Windows, make sure Microsoft Edge is up to date (FlexSynth's window uses Edge's WebView2) |
| The window says "FlexSynth needs WebGL2" | Update your graphics driver, or use `--browser` |
| The badge says **offline** | The Python engine stopped. Look in the PowerShell window for an error message |
| `No module named 'scipy'` after an update | Run `python -m pip install -e ".[dev]"` again |
