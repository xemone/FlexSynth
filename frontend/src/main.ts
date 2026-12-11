// Entry point of the FlexSynth viewport: wires the 3D scene, the cards, the command palette
// and the top bar to the Python engine. Every change is a request; Python answers with a
// snapshot, and the screen shows that snapshot.

import "./style.css";
import { ElementCard, FrameCard } from "./cards";
import { Connection, type History, type Options, type ProjectDoc, type ServerMessage, type Vec3, type ViewDoc } from "./connection";
import { Palette, type Action } from "./palette";
import { Viewport, webgl2Available, type GizmoMode, type GizmoSpace } from "./scene";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

/** State exposed for automated GUI tests (Playwright). Not an API for users. */
interface TestHook {
  connected: boolean;
  welcomed: boolean;
  rttMs: number | null;
  project: ProjectDoc | null;
  view: ViewDoc | null;
  history: History | null;
  path: string | null;
  selected: string | null;
  secondary: string | null;
  element: string | null;
  snapshots: number;
  messages: ServerMessage[];
  renderReport: Record<string, unknown> | null;
  send: (msg: Record<string, unknown>) => number;
  select: (id: string | null) => void;
  selectElement: (id: string | null) => void;
  screenOf: (world: Vec3) => { x: number; y: number } | null;
  gizmoHandle: (axis: string) => { x: number; y: number } | null;
}
declare global {
  interface Window { __flexsynth: TestHook }
}

function toast(text: string, kind: "info" | "error" = "info"): void {
  const el = document.createElement("div");
  el.className = `toast ${kind}`;
  el.textContent = text;
  $("toasts").appendChild(el);
  setTimeout(() => el.remove(), kind === "error" ? 8000 : 3000);
}

/** Whether keys should go to a text box rather than to the viewport's shortcuts. A ticked
 *  checkbox keeps focus but takes no typing, so shortcuts (Esc, Delete, ...) still work. */
const isTyping = () => {
  const a = document.activeElement;
  if (!a) return false;
  if (a instanceof HTMLInputElement) return !["checkbox", "radio", "button"].includes(a.type);
  return a.tagName === "SELECT" || a.tagName === "TEXTAREA";
};

function main(): void {
  const webgl2 = webgl2Available();
  let viewport: Viewport | null = null;
  if (webgl2) {
    viewport = new Viewport($("viewport"));
  } else {
    // Still connect to Python (so the problem is reported there), but explain it here.
    $("viewport").innerHTML =
      '<div class="fatal"><h1>FlexSynth needs WebGL2</h1><p>This window cannot draw 3D graphics. ' +
      "Update your graphics driver, or start FlexSynth with <code>--browser</code> to use a modern web browser.</p></div>";
  }

  const token = new URLSearchParams(location.search).get("token") ?? "";
  const wsUrl = `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws?token=${encodeURIComponent(token)}`;
  const conn = new Connection(wsUrl, webgl2);

  // ---------------------------------------------------------------- state
  let options: Options | null = null;
  let project: ProjectDoc | null = null;
  let view: ViewDoc | null = null;
  let history: History | null = null;
  let selected: string | null = null;
  let secondary: string | null = null;
  let element: string | null = null;
  let placing = false;
  let gizmoMode: GizmoMode = "translate";
  let gizmoSpace: GizmoSpace = "parent";
  let snapOn = true;
  let snapMm = 1;
  let nativeDialogs = false;
  let firstView = true;

  const command = (cmd: Record<string, unknown>, group?: string) =>
    conn.send({ type: "command", command: cmd, ...(group ? { group } : {}) });

  const hook: TestHook = {
    connected: false, welcomed: false, rttMs: null, project: null, view: null, history: null, path: null,
    selected: null, secondary: null, element: null, snapshots: 0, messages: [], renderReport: null,
    send: (m) => conn.send(m),
    select: (id) => select(id, false),
    selectElement: (id) => selectElement(id),
    screenOf: (w) => viewport?.screenOf(w) ?? null,
    gizmoHandle: (axis) => viewport?.gizmoHandle(axis) ?? null,
  };
  window.__flexsynth = hook;

  // Report what the viewport could draw; Python decides what it means (server/smoke.py).
  let renderReport: Record<string, unknown> | null = webgl2
    ? null
    : { webgl2: false, drawn_pixels: 0, total_pixels: 0, gl_renderer: "", gl_vendor: "" };
  const sendStatus = () => {
    if (renderReport && conn.connected) conn.send({ type: "viewport.status", ...renderReport });
  };
  if (viewport) {
    viewport.onRenderReport = (r) => {
      renderReport = {
        webgl2: true, drawn_pixels: r.drawnPixels, total_pixels: r.totalPixels,
        gl_renderer: r.glRenderer, gl_vendor: r.glVendor,
      };
      hook.renderReport = renderReport;
      if (hook.welcomed) sendStatus();
    };
  }

  // ---------------------------------------------------------------- cards
  const card = viewport
    ? new FrameCard(viewport.cardAnchor.element, () => options, {
        editFrame: (frame_id, field, text) => conn.send({ type: "frame.edit", frame_id, field, text }),
        addSpec: (frame_id, kind) => conn.send({ type: "spec.add", frame_id, kind }),
        editSpec: (spec_id, field, payload) => conn.send({ type: "spec.edit", spec_id, field, ...payload }),
        removeSpec: (spec_id) => command({ kind: "remove_spec", spec_id }),
      })
    : null;
  const elementCard = viewport
    ? new ElementCard(viewport.flex.cardAnchor.element, () => options, {
        editElement: (element_id, field, payload) => conn.send({ type: "element.edit", element_id, field, ...payload }),
        removeElement: (element_id) => command({ kind: "remove_element", element_id }),
      })
    : null;

  // ---------------------------------------------------------------- selection and display
  const refresh = () => {
    hook.selected = selected;
    hook.secondary = secondary;
    hook.element = element;
    if (!project || !view) return;
    // Scene first (the new snapshot), then the selection that may refer to new items in it.
    viewport?.setScene(project.frames, view);
    viewport?.setSelection(selected, secondary, element);
    card?.update(selected, project, view);
    elementCard?.update(element, project, view);
    if (selected && secondary) conn.send({ type: "measure", a: selected, b: secondary });
    updateHud();
  };

  const select = (id: string | null, additive: boolean) => {
    if (additive && selected && id && id !== selected) {
      secondary = id;
    } else {
      selected = id;
      secondary = null;
    }
    element = null;
    refresh();
  };

  const selectElement = (id: string | null) => {
    element = id;
    selected = null;
    secondary = null;
    refresh();
  };

  const showSnapshot = (p: ProjectDoc, v: ViewDoc, h: History, path: string | null, dirty: boolean) => {
    project = p;
    view = v;
    history = h;
    hook.project = p;
    hook.view = v;
    hook.history = h;
    hook.path = path;
    hook.snapshots += 1;
    const name = $("project-name");
    name.textContent = p.name;
    name.title = path ? `${p.name} — ${path} (click to rename)` : `${p.name} (not saved yet; click to rename)`;
    $("dirty").hidden = !dirty;
    document.title = `${dirty ? "● " : ""}FlexSynth — ${p.name}`;
    const undoBtn = $<HTMLButtonElement>("btn-undo");
    const redoBtn = $<HTMLButtonElement>("btn-redo");
    undoBtn.disabled = !h.can_undo;
    redoBtn.disabled = !h.can_redo;
    undoBtn.title = h.undo_label ? `Undo ${h.undo_label} (Ctrl+Z)` : "Nothing to undo";
    redoBtn.title = h.redo_label ? `Redo ${h.redo_label} (Ctrl+Shift+Z)` : "Nothing to redo";
    if (selected && !p.frames.some((f) => f.id === selected)) selected = null;
    if (secondary && !p.frames.some((f) => f.id === secondary)) secondary = null;
    if (element && !v.elements.some((e) => e.id === element)) element = null;
    refresh();
    if (firstView && p.frames.length > 0) { viewport?.frameAll(); firstView = false; }
  };

  // ---------------------------------------------------------------- scene events
  let nextFrameNo = 1;
  const newFrameName = () => {
    const names = new Set(project?.frames.map((f) => f.name));
    while (names.has(`frame ${nextFrameNo}`)) nextFrameNo += 1;
    return `frame ${nextFrameNo}`;
  };
  let pendingSelectName: string | null = null;
  let pendingJoin: { a: string; b: string } | null = null;

  const join = (kind: "wire" | "blade") => {
    if (!selected || !secondary) {
      toast("Select one frame, then Shift+click a second frame to join them.", "error");
      return;
    }
    pendingJoin = { a: selected, b: secondary };
    conn.send({ type: "element.add", kind, a: selected, b: secondary });
  };

  const setPlacing = (on: boolean) => {
    placing = on;
    viewport?.setPlacing(on);
    updateHud();
  };

  if (viewport) {
    viewport.events = {
      select: (id, additive) => select(id, additive),
      place: (world) => {
        const name = newFrameName();
        pendingSelectName = name;
        command({ kind: "add_frame", name, parent_id: selected, pose: { translation: world }, world: true });
        setPlacing(false);
      },
      drag: (frame_id, pose, group) => command({ kind: "set_pose", frame_id, pose, world: true }, group),
      dragEnd: () => {},
      editDimension: (a, b, kind, text) => conn.send({ type: "dimension.edit", a, b, kind, text }),
      selectElement: (id) => selectElement(id),
      join,
    };
  }

  const addAtOffset = () => {
    if (!selected) { toast("Select a frame first: the new frame is placed relative to it.", "error"); return; }
    const name = newFrameName();
    pendingSelectName = name;
    command({ kind: "add_frame", name, parent_id: selected });
    toast(`Added "${name}" at the selected frame. Type its offset in the card.`);
  };

  const deleteSelected = () => {
    if (element) command({ kind: "remove_element", element_id: element });
    else if (selected) command({ kind: "remove_frame", frame_id: selected });
  };
  const undo = () => conn.send({ type: "undo" });
  const redo = () => conn.send({ type: "redo" });

  // ---------------------------------------------------------------- HUD (gizmo settings)
  const hudButton = (name: string) => $("hud").querySelector<HTMLButtonElement>(`[data-hud=${name}]`)!;
  const updateHud = () => {
    hudButton("mode").textContent = gizmoMode === "translate" ? "Move (W)" : "Turn (E)";
    hudButton("space").textContent = `${gizmoSpace} axes (Q)`;
    hudButton("snap").textContent = snapOn ? `snap ${snapMm} mm / 15° (X)` : "snap off (X)";
    $("hud").querySelector<HTMLElement>("[data-hud=hint]")!.textContent = placing
      ? "Click on the grid to place a frame (Esc to cancel)"
      : element
        ? "Flexure selected: edit it in its card · Del deletes it · Esc clears"
        : selected
          ? secondary
            ? "Second frame picked: type its distance or angle on the yellow label, or join them with + wire / + blade"
            : "Drag the gizmo or type values in the card · Shift+click another frame to measure or join · Del deletes"
          : "P: place a frame · click a frame to select it · Ctrl+K: all commands";
  };
  const applyGizmo = () => {
    viewport?.setGizmo(gizmoMode, gizmoSpace);
    viewport?.setSnap(snapOn, snapMm / 1000);
    updateHud();
  };
  const cycleSpace = () => {
    const order: GizmoSpace[] = ["parent", "local", "world"];
    gizmoSpace = order[(order.indexOf(gizmoSpace) + 1) % order.length];
    applyGizmo();
  };
  hudButton("mode").onclick = () => { gizmoMode = gizmoMode === "translate" ? "rotate" : "translate"; applyGizmo(); };
  hudButton("space").onclick = cycleSpace;
  hudButton("snap").onclick = () => { snapOn = !snapOn; applyGizmo(); };
  applyGizmo();

  // ---------------------------------------------------------------- files
  const askPath = (question: string): string | null | undefined =>
    nativeDialogs ? undefined : window.prompt(question) || null;
  const newProject = () => {
    const name = window.prompt("Name of the new project:", "untitled");
    if (name) conn.send({ type: "project.new", name });
  };
  const openProject = () => {
    const path = askPath("Path of the .flexsynth file to open:");
    if (path !== null) conn.send({ type: "project.open", ...(path ? { path } : {}) });
  };
  const save = (saveAs: boolean) => {
    const path = saveAs || !hook.path ? askPath("Save to path:") : undefined;
    if (path !== null) conn.send({ type: "project.save", save_as: saveAs, ...(path ? { path } : {}) });
  };
  const renameProject = () => {
    const name = window.prompt("Project name:", project?.name ?? "");
    if (name && name !== project?.name) command({ kind: "set_settings", name });
  };

  // ---------------------------------------------------------------- command palette
  const settings = (s: Record<string, unknown>) => command({ kind: "set_settings", ...s });
  const actions = (): Action[] => {
    const list: Action[] = [
      { id: "place", title: "Place a frame by clicking", keys: "P", run: () => setPlacing(true) },
      { id: "add-offset", title: "Add a frame at an offset from the selected frame", enabled: () => !!selected, run: addAtOffset },
      { id: "delete", title: "Delete the selected frame", keys: "Del", enabled: () => !!selected && !element, run: deleteSelected },
      { id: "join-wire", title: "Join the two selected frames with a wire", enabled: () => !!selected && !!secondary, run: () => join("wire") },
      { id: "join-blade", title: "Join the two selected frames with a blade", enabled: () => !!selected && !!secondary, run: () => join("blade") },
      { id: "delete-element", title: "Delete the selected flexure", keys: "Del", enabled: () => !!element, run: deleteSelected },
      { id: "undo", title: history?.undo_label ? `Undo: ${history.undo_label}` : "Undo", keys: "Ctrl+Z", enabled: () => !!history?.can_undo, run: undo },
      { id: "redo", title: history?.redo_label ? `Redo: ${history.redo_label}` : "Redo", keys: "Ctrl+Shift+Z", enabled: () => !!history?.can_redo, run: redo },
      { id: "move", title: "Gizmo: move", keys: "W", run: () => { gizmoMode = "translate"; applyGizmo(); } },
      { id: "turn", title: "Gizmo: turn", keys: "E", run: () => { gizmoMode = "rotate"; applyGizmo(); } },
      { id: "space-parent", title: "Gizmo axes: parent frame", run: () => { gizmoSpace = "parent"; applyGizmo(); } },
      { id: "space-local", title: "Gizmo axes: the frame's own (local)", run: () => { gizmoSpace = "local"; applyGizmo(); } },
      { id: "space-world", title: "Gizmo axes: world", run: () => { gizmoSpace = "world"; applyGizmo(); } },
      { id: "snap", title: snapOn ? "Snapping off" : "Snapping on", keys: "X", run: () => { snapOn = !snapOn; applyGizmo(); } },
      ...[0.1, 0.5, 1, 5, 10].map((mm): Action => ({
        id: `snap-${mm}`, title: `Snap step ${mm} mm`, run: () => { snapOn = true; snapMm = mm; applyGizmo(); },
      })),
      { id: "frame-all", title: "Zoom to show all frames", keys: "F", run: () => viewport?.frameAll() },
      { id: "rename", title: "Rename the project", run: renameProject },
      { id: "new", title: "New project", run: newProject },
      { id: "open", title: "Open a project…", run: openProject },
      { id: "save", title: "Save", keys: "Ctrl+S", run: () => save(false) },
      { id: "save-as", title: "Save as…", keys: "Ctrl+Shift+S", run: () => save(true) },
      ...(options?.length_units ?? []).map((u): Action => ({
        id: `len-${u}`, title: `Show lengths in ${u}`, run: () => settings({ display_length_unit: u }),
      })),
      ...(options?.angle_units ?? []).map((u): Action => ({
        id: `ang-${u}`, title: `Show angles in ${u === "deg" ? "degrees" : "radians"}`, run: () => settings({ display_angle_unit: u }),
      })),
      ...Object.entries(options?.euler_conventions ?? {}).map(([c, d]): Action => ({
        id: `euler-${c}`, title: `Euler angles: ${c} — ${d}`, run: () => settings({ euler_convention: c }),
      })),
    ];
    for (const r of options?.roles ?? []) {
      list.push({
        id: `role-${r}`, title: `Set role of the selected frame: ${r}`, enabled: () => !!selected,
        run: () => conn.send({ type: "frame.edit", frame_id: selected, field: "role", text: r }),
      });
    }
    for (const c of options?.spec_catalog ?? []) {
      list.push({
        id: `spec-${c.kind}`, title: `Add spec to the selected frame: ${c.title}`, enabled: () => !!selected,
        run: () => conn.send({ type: "spec.add", frame_id: selected, kind: c.kind }),
      });
    }
    return list;
  };
  const palette = new Palette(actions);

  // ---------------------------------------------------------------- top bar
  $("btn-new").onclick = newProject;
  $("btn-open").onclick = openProject;
  $("btn-save").onclick = () => save(false);
  $("btn-save-as").onclick = () => save(true);
  $("btn-undo").onclick = undo;
  $("btn-redo").onclick = redo;
  $("btn-palette").onclick = () => palette.open();
  $("btn-place").onclick = () => setPlacing(!placing);
  $("project-name").onclick = renameProject;

  // ---------------------------------------------------------------- keyboard
  window.addEventListener("keydown", (e) => {
    const mod = e.ctrlKey || e.metaKey;
    const key = e.key.toLowerCase();
    if (mod && key === "k") {
      e.preventDefault();
      if (palette.isOpen) palette.close(); else palette.open();
      return;
    }
    if (mod && key === "s") { e.preventDefault(); save(e.shiftKey); return; }
    if (palette.isOpen || isTyping()) return;
    if (mod && key === "z") { e.preventDefault(); if (e.shiftKey) redo(); else undo(); return; }
    if (mod && key === "y") { e.preventDefault(); redo(); return; }
    if (mod) return;
    switch (key) {
      case "p": setPlacing(!placing); break;
      case "escape": if (placing) setPlacing(false); else { element = null; select(null, false); } break;
      case "delete": case "backspace": deleteSelected(); break;
      case "w": gizmoMode = "translate"; applyGizmo(); break;
      case "e": gizmoMode = "rotate"; applyGizmo(); break;
      case "q": cycleSpace(); break;
      case "x": snapOn = !snapOn; applyGizmo(); break;
      case "f": viewport?.frameAll(); break;
      default: return;
    }
    e.preventDefault();
  });

  // ---------------------------------------------------------------- connection
  const status = $("status");
  conn.onStatus = (ok) => {
    hook.connected = ok;
    status.className = `status ${ok ? "online" : "offline"}`;
    status.textContent = ok ? "connected" : "offline";
  };
  const pingSent = new Map<number, number>();

  conn.on((msg) => {
    hook.messages.push(msg);
    if (hook.messages.length > 200) hook.messages.shift();
    switch (msg.type) {
      case "welcome":
        hook.welcomed = true;
        sendStatus(); // if the first frames were drawn before the link was up
        nativeDialogs = msg.native_dialogs;
        options = msg.options;
        showSnapshot(msg.project, msg.view, msg.history, msg.path, msg.dirty);
        break;
      case "project.snapshot":
        if (pendingSelectName) {
          const added = msg.project.frames.find((f) => f.name === pendingSelectName);
          if (added) { selected = added.id; secondary = null; pendingSelectName = null; }
        }
        if (pendingJoin) {
          const { a, b } = pendingJoin;
          const added = [...msg.view.elements].reverse().find((e) => e.a_id === a && e.b_id === b);
          if (added) { element = added.id; selected = null; secondary = null; }
          pendingJoin = null;
        }
        showSnapshot(msg.project, msg.view, msg.history, msg.path, msg.dirty);
        break;
      case "measurement":
        if (msg.a === selected && msg.b === secondary) viewport?.setMeasurement(msg);
        break;
      case "pong": {
        const t0 = pingSent.get(msg.id);
        if (t0 !== undefined) {
          hook.rttMs = performance.now() - t0;
          pingSent.delete(msg.id);
          status.title = `Connection to the Python engine (round trip ${hook.rttMs.toFixed(1)} ms)`;
        }
        break;
      }
      case "notice":
        if (msg.message !== "Cancelled") toast(msg.message);
        break;
      case "error":
        pendingSelectName = null;
        pendingJoin = null;
        toast(msg.message, "error");
        break;
    }
  });

  // Measure the round trip to Python every 2 s (shown when hovering the status badge).
  let pingId = 0;
  setInterval(() => {
    if (!conn.connected) return;
    pingId += 1;
    pingSent.set(pingId, performance.now());
    conn.send({ type: "ping", id: pingId });
  }, 2000);

  conn.start();
}

main();
