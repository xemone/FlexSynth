# FlexSynth user guide

This guide grows with each milestone. It is written for people who are new to coding. Commands are for **Windows PowerShell**; Linux and macOS versions follow where they differ.

## 1. Install (once)

1. **Install Python 3.13** from <https://www.python.org/downloads/> (or the Microsoft Store). In the installer, tick **"Add python.exe to PATH"**.
2. **Get the FlexSynth folder.** From GitHub (once the repository is set up):
   ```powershell
   git clone https://github.com/<your-account>/FlexSynth.git
   cd FlexSynth
   ```
   Or from the backup bundle file:
   ```powershell
   git clone FlexSynth_planning.bundle FlexSynth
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

## 3. Use FlexSynth from Python

Make a file called `first.py`:

```python
from flexsynth import Pose, Project

p = Project.new("my_first_mechanism")
ground = p.add_frame("ground", role="Ground")
stage = p.add_frame(
    "stage", role="Output", parent=ground, pose=Pose(translation=(0.0, 0.0, 0.020))
)  # 20 mm above ground (metres!)
p.save("my_first_mechanism.flexsynth")
print("saved", len(p.frames), "frames")
```

Run it with `python -m flexsynth run first.py`, then open the result with `python -m flexsynth my_first_mechanism.flexsynth`. You'll see two small axis markers, one 20 mm above the other.

> Inside FlexSynth every length is in **metres** and every angle in **radians**. From M1 on, the app shows and accepts millimetres and degrees for you.

## 4. Check that everything works

```powershell
python -m pytest
```

You should see a line ending in `passed`. One test is "skipped" on purpose: it opens a real window and only runs when `FLEXSYNTH_WINDOW_TESTS` is set. To run it yourself:

```powershell
$env:FLEXSYNTH_WINDOW_TESTS = "1"; python -m pytest tests/window -v
```

A window flashes up and closes, and the test reports `passed`.

## 5. If something goes wrong

| Problem | What to do |
|---|---|
| `py` or `python` is not recognised | Reinstall Python and tick "Add python.exe to PATH" |
| The window doesn't open | Use `python -m flexsynth --browser`. On Windows, make sure Microsoft Edge is up to date (FlexSynth's window uses Edge's WebView2) |
| The window says "FlexSynth needs WebGL2" | Update your graphics driver, or use `--browser` |
| The badge says **offline** | The Python engine stopped. Look in the PowerShell window for an error message |
