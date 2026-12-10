// WebSocket link to the Python engine. The viewport only sends requests and renders the answers;
// Python owns the project (see docs/ARCHITECTURE.md §1).

export type ServerMessage =
  | { type: "welcome"; req?: number | null; app_version: string; schema_version: number; native_dialogs: boolean; project: ProjectDoc; path: string | null }
  | { type: "pong"; req?: number | null; id: number }
  | { type: "project.snapshot"; req?: number | null; project: ProjectDoc; path: string | null; dirty: boolean }
  | { type: "notice"; req?: number | null; message: string }
  | { type: "error"; req?: number | null; message: string };

export interface PoseDoc { translation: [number, number, number]; rotation: [number, number, number, number] }
export interface FrameDoc { id: string; name: string; parent_id: string | null; role: string; pose: PoseDoc }
export interface ProjectDoc { name: string; schema_version: number; display_length_unit: string; frames: FrameDoc[] }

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
      this.send({ type: "hello", client: "viewport", client_version: "0.1.0", webgl2: this.webgl2 });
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
