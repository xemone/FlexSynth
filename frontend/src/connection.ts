// WebSocket link to the Python engine. The viewport only sends requests and renders the answers;
// Python owns the project (see docs/ARCHITECTURE.md §1).

export interface History { can_undo: boolean; can_redo: boolean; undo_label: string | null; redo_label: string | null }

export type ServerMessage =
  | { type: "welcome"; req?: number | null; app_version: string; schema_version: number; native_dialogs: boolean;
      project: ProjectDoc; path: string | null; view: ViewDoc; options: Options; history: History; dirty: boolean }
  | { type: "pong"; req?: number | null; id: number }
  | { type: "project.snapshot"; req?: number | null; project: ProjectDoc; path: string | null; dirty: boolean;
      view: ViewDoc; history: History }
  | { type: "measurement"; req?: number | null; a: string; b: string; distance: string; angle: string }
  | { type: "notice"; req?: number | null; message: string }
  | { type: "error"; req?: number | null; message: string };

export type Vec3 = [number, number, number];
export type Quat = [number, number, number, number]; // (w, x, y, z)
export interface PoseDoc { translation: Vec3; rotation: Quat }
export interface FrameDoc { id: string; name: string; parent_id: string | null; role: string; pose: PoseDoc }
export interface SpecDoc { id: string; kind: string; frame_id: string; [field: string]: unknown }
export interface ProjectDoc {
  name: string; schema_version: number; display_length_unit: string; display_angle_unit: string;
  euler_convention: string; frames: FrameDoc[]; specs: SpecDoc[];
}

/** Computed in Python: world poses and every number already in display units. */
export interface FrameView {
  id: string;
  world: PoseDoc;
  fields: Record<"x" | "y" | "z" | "a" | "b" | "c", string>;
  to_parent?: { distance: string; angle: string };
}
export interface SpecView {
  id: string; frame_id: string; kind: string; title: string; summary: string;
  status: "unevaluated" | "met" | "near" | "violated";
  fields: Record<string, unknown>; units: Record<string, string>;
}
export interface ViewDoc { units: { length: string; angle: string }; frames: Record<string, FrameView>; specs: SpecView[] }
export interface SpecFieldInfo { name: string; label: string; kind: string }
export interface SpecTypeInfo { kind: string; title: string; description: string; fields: SpecFieldInfo[] }
export interface Options {
  roles: string[]; euler_conventions: Record<string, string>; length_units: string[]; angle_units: string[];
  spec_catalog: SpecTypeInfo[];
}

type Listener = (msg: ServerMessage) => void;

export class Connection {
  private ws: WebSocket | null = null;
  private listeners = new Set<Listener>();
  private nextReq = 1;
  private retryMs = 250;
  connected = false;
  onStatus: (connected: boolean) => void = () => {};

  constructor(
    private readonly url: string,
    private readonly webgl2: boolean,
  ) {}

  start(): void {
    const ws = new WebSocket(this.url);
    this.ws = ws;
    ws.onopen = () => {
      this.connected = true;
      this.retryMs = 250;
      this.onStatus(true);
      this.send({ type: "hello", client: "viewport", client_version: "0.2.0", webgl2: this.webgl2 });
    };
    ws.onmessage = (ev) => {
      const msg = JSON.parse(String(ev.data)) as ServerMessage;
      for (const l of this.listeners) l(msg);
    };
    ws.onclose = (ev) => {
      this.connected = false;
      this.onStatus(false);
      if (ev.code === 4401) return; // wrong token: retrying won't help
      setTimeout(() => this.start(), this.retryMs);
      this.retryMs = Math.min(this.retryMs * 2, 5000);
    };
  }

  on(listener: Listener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  /** Send a request; returns the request number the reply will echo. */
  send(msg: Record<string, unknown>): number {
    const req = this.nextReq++;
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify({ ...msg, req }));
    }
    return req;
  }
}
