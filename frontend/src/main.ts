// Entry point of the FlexSynth viewport.

import "./style.css";
import { Connection, type ServerMessage, type ProjectDoc } from "./connection";
import { Viewport, webgl2Available } from "./scene";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

/** State exposed for automated GUI tests (Playwright). Not an API for users. */
interface TestHook {
  connected: boolean;
  welcomed: boolean;
  rttMs: number | null;
  project: ProjectDoc | null;
  path: string | null;
  messages: ServerMessage[];
  renderReport: Record<string, unknown> | null;
  send: (msg: Record<string, unknown>) => number;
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
  let nativeDialogs = false;
  const pingSent = new Map<number, number>();

  const hook: TestHook = {
    connected: false, welcomed: false, rttMs: null, project: null, path: null, messages: [],
    renderReport: null,
    send: (m) => conn.send(m),
  };
  window.__flexsynth = hook;

  const status = $("status");
  conn.onStatus = (ok) => {
    hook.connected = ok;
    status.className = `status ${ok ? "online" : "offline"}`;
    status.textContent = ok ? "connected" : "offline";
  };

  const showProject = (project: ProjectDoc, path: string | null, dirty: boolean) => {
    hook.project = project;
    hook.path = path;
    $("project-name").textContent = path ? `${project.name} — ${path}` : `${project.name} (not saved yet)`;
    $("dirty").hidden = !dirty;
    document.title = `FlexSynth — ${project.name}`;
    viewport?.setFrames(project.frames);
  };

  conn.on((msg) => {
    hook.messages.push(msg);
    if (hook.messages.length > 200) hook.messages.shift();
    switch (msg.type) {
      case "welcome":
        hook.welcomed = true;
        sendStatus(); // if the first frames were drawn before the link was up
        nativeDialogs = msg.native_dialogs;
        showProject(msg.project, msg.path, false);
        break;
      case "project.snapshot":
        showProject(msg.project, msg.path, msg.dirty);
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
        toast(msg.message, "error");
        break;
    }
  });

  // In browser mode there is no native file dialog, so ask for a path instead.
  const askPath = (question: string): string | null | undefined =>
    nativeDialogs ? undefined : window.prompt(question) || null;

  $("btn-new").onclick = () => {
    const name = window.prompt("Name of the new project:", "untitled");
    if (name) conn.send({ type: "project.new", name });
  };
  $("btn-open").onclick = () => {
    const path = askPath("Path of the .flexsynth file to open:");
    if (path !== null) conn.send({ type: "project.open", ...(path ? { path } : {}) });
  };
  const save = (saveAs: boolean) => {
    const path = saveAs || !hook.path ? askPath("Save to path:") : undefined;
    if (path !== null) conn.send({ type: "project.save", save_as: saveAs, ...(path ? { path } : {}) });
  };
  $("btn-save").onclick = () => save(false);
  $("btn-save-as").onclick = () => save(true);
  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      save(e.shiftKey);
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
