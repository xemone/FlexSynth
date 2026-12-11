// The 3D viewport. It draws what Python computed (world poses, formatted values) and turns
// mouse actions into requests. It does no mechanics and no unit conversion of its own.

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { TransformControls } from "three/addons/controls/TransformControls.js";
import { CSS2DObject, CSS2DRenderer } from "three/addons/renderers/CSS2DRenderer.js";
import type { AxisView, FrameDoc, PoseDoc, Quat, Vec3, ViewDoc } from "./connection";
import { FlexureLayer, type GlyphStyle } from "./flexures";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1); // FlexSynth convention: right-handed, Z up

/** Facts about the first rendered frames, reported to Python (which classifies them). */
export interface RenderReport {
  drawnPixels: number;
  totalPixels: number;
  glRenderer: string;
  glVendor: string;
}

export type GizmoMode = "translate" | "rotate";
export type GizmoSpace = "local" | "parent" | "world";

export interface SceneEvents {
  select(id: string | null, additive: boolean): void;
  place(world: Vec3): void;
  drag(frameId: string, world: PoseDoc, group: string): void;
  dragEnd(): void;
  editDimension(a: string, b: string, kind: "distance" | "angle", text: string): void;
  selectElement(id: string): void;
  join(kind: "wire" | "blade"): void;
}

const BACKGROUND = 0x15181d;
const AXIS_LEN = 0.012; // m
const ROLE_COLORS: Record<string, number> = {
  Ground: 0x9aa3b2, Input: 0xf0a030, Output: 0x4fa3ff, RigidBody: 0xb08cff, Waypoint: 0x3fbf7f,
  KeepOut: 0xe5534b, DesignDomain: 0x55c8c8, Mount: 0xd29ad0, None: 0xdfe3ea,
};

const toThreeQuat = (q: Quat) => new THREE.Quaternion(q[1], q[2], q[3], q[0]); // three: (x,y,z,w)
const fromThreeQuat = (q: THREE.Quaternion): Quat => [q.w, q.x, q.y, q.z];

interface FrameObj {
  group: THREE.Group;
  handle: THREE.Mesh;
  label: CSS2DObject;
  link: THREE.Line;
  dim: CSS2DObject;
}

/** An inline-editable value in a label: click to type, Enter to send, Esc to cancel. */
export function editableSpan(
  cls: string, title: string, onCommit: (text: string) => void,
): HTMLSpanElement {
  const span = document.createElement("span");
  span.className = `editable ${cls}`;
  span.title = title;
  span.tabIndex = 0;
  const begin = () => {
    if (span.querySelector("input")) return;
    const input = document.createElement("input");
    input.value = (span.dataset.value ?? span.textContent ?? "").trim();
    input.size = Math.max(6, input.value.length + 2);
    span.textContent = "";
    span.appendChild(input);
    input.focus();
    input.select();
    let done = false;
    const finish = (commit: boolean) => {
      if (done) return;
      done = true;
      const text = input.value;
      span.textContent = span.dataset.shown ?? "";
      if (commit && text.trim() !== (span.dataset.value ?? "").trim()) onCommit(text);
    };
    input.onkeydown = (e) => {
      e.stopPropagation();
      if (e.key === "Enter") finish(true);
      if (e.key === "Escape") finish(false);
    };
    input.onblur = () => finish(false);
  };
  span.onclick = (e) => { e.stopPropagation(); begin(); };
  span.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); begin(); } };
  span.onpointerdown = (e) => e.stopPropagation();
  return span;
}

/** Set what an editable span shows (unless it is being edited). */
export function setSpan(span: HTMLElement, shown: string, value: string): void {
  span.dataset.shown = shown;
  span.dataset.value = value;
  if (!span.querySelector("input")) span.textContent = shown;
}

export class Viewport {
  /** Called once, after the third frame has been drawn. */
  onRenderReport: (r: RenderReport) => void = () => {};
  events: SceneEvents | null = null;

  readonly renderer: THREE.WebGLRenderer;
  readonly css: CSS2DRenderer;
  readonly scene = new THREE.Scene();
  readonly camera: THREE.PerspectiveCamera;
  readonly controls: OrbitControls;
  readonly gizmo: TransformControls;
  /** Card anchor: follows the selected frame; the frame card is its DOM element's child. */
  readonly cardAnchor: CSS2DObject;
  /** Measurement between two selected frames. */
  readonly measure: { line: THREE.Line; label: CSS2DObject; dist: HTMLSpanElement; ang: HTMLSpanElement };
  /** Wires, blades and motion glyphs. */
  readonly flex: FlexureLayer;

  private framesDrawn = 0;
  private readonly objs = new Map<string, FrameObj>();
  private readonly root = new THREE.Group();
  private readonly proxy = new THREE.Object3D();
  private readonly raycaster = new THREE.Raycaster();
  private readonly ghost: THREE.Mesh;
  private frames: FrameDoc[] = [];
  private view: ViewDoc | null = null;
  private primary: string | null = null;
  private secondary: string | null = null;
  private element: string | null = null;
  private placing = false;
  private dragging = false;
  private dragGroup = "";
  private dragStartProxyQ = new THREE.Quaternion();
  private dragStartFrameQ = new THREE.Quaternion();
  private pendingDrag = false;
  private space: GizmoSpace = "parent";
  private snapStep = 0.001; // m (used for placement and translate snapping)
  private snapOn = true;

  constructor(private readonly host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(window.devicePixelRatio);
    this.renderer.setClearColor(BACKGROUND);
    host.appendChild(this.renderer.domElement);
    this.css = new CSS2DRenderer();
    this.css.domElement.className = "css-layer";
    host.appendChild(this.css.domElement);

    // Scene units are metres. Typical flexures are millimetres to centimetres.
    this.camera = new THREE.PerspectiveCamera(45, 1, 0.0005, 50);
    this.camera.position.set(0.18, -0.24, 0.16);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.target.set(0, 0, 0);
    this.controls.enableDamping = true;

    const fine = new THREE.GridHelper(0.2, 20, 0x2c323c, 0x23282f); // 10 mm cells
    fine.rotation.x = Math.PI / 2; // GridHelper lies in XZ; turn it into the XY plane
    const coarse = new THREE.GridHelper(0.2, 4, 0x3a4250, 0x3a4250); // 50 mm cells
    coarse.rotation.x = Math.PI / 2;
    this.scene.add(fine, coarse, new THREE.AxesHelper(0.03), this.root, this.proxy);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x303040, 1.2));

    this.ghost = new THREE.Mesh(
      new THREE.SphereGeometry(0.0015, 16, 12),
      new THREE.MeshBasicMaterial({ color: 0x4fa3ff, transparent: true, opacity: 0.6 }),
    );
    this.ghost.visible = false;
    this.scene.add(this.ghost);

    const cardEl = document.createElement("div");
    cardEl.className = "card-anchor";
    this.cardAnchor = new CSS2DObject(cardEl);
    this.cardAnchor.center.set(0, 0.08); // card top just above the frame, to its right
    this.cardAnchor.visible = false;
    this.scene.add(this.cardAnchor);

    const mLine = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]),
      new THREE.LineDashedMaterial({ color: 0xf0d060, dashSize: 0.002, gapSize: 0.0015 }),
    );
    mLine.visible = false;
    const mEl = document.createElement("div");
    mEl.className = "dim measure";
    const dist = editableSpan("dist", "Distance between the two selected frames: click to type a value (moves the second one)", (t) => {
      if (this.primary && this.secondary) this.events?.editDimension(this.primary, this.secondary, "distance", t);
    });
    const ang = editableSpan("ang", "Angle between the two selected frames: click to type a value (turns the second one)", (t) => {
      if (this.primary && this.secondary) this.events?.editDimension(this.primary, this.secondary, "angle", t);
    });
    const join = document.createElement("span");
    join.className = "join";
    for (const kind of ["wire", "blade"] as const) {
      const b = document.createElement("button");
      b.textContent = `+ ${kind}`;
      b.dataset.join = kind;
      b.title = kind === "wire"
        ? "Join these two frames with a wire (a slender rod: 1 constraint)"
        : "Join these two frames with a blade (a thin sheet: 3 constraints), its width along the first frame's y axis";
      b.onpointerdown = (e) => e.stopPropagation();
      b.onclick = (e) => { e.stopPropagation(); this.events?.join(kind); };
      join.appendChild(b);
    }
    mEl.append(dist, " · ∠ ", ang, join);
    const mLabel = new CSS2DObject(mEl);
    mLabel.visible = false;
    this.scene.add(mLine, mLabel);
    this.measure = { line: mLine, label: mLabel, dist, ang };

    this.flex = new FlexureLayer(this.scene);
    this.flex.onSelect = (id) => this.events?.selectElement(id);

    this.gizmo = new TransformControls(this.camera, this.renderer.domElement);
    this.gizmo.setSize(0.8);
    this.scene.add(this.gizmo.getHelper());
    this.gizmo.addEventListener("dragging-changed", (e) => this.onDragging(Boolean(e.value)));
    this.gizmo.addEventListener("objectChange", () => {
      if (!this.dragging || this.pendingDrag) return;
      this.pendingDrag = true; // at most one request per animation frame
      requestAnimationFrame(() => { this.pendingDrag = false; this.sendDrag(); });
    });
    this.applySnap();

    this.setupPointer();
    new ResizeObserver(() => this.resize()).observe(host);
    this.resize();
    this.renderer.setAnimationLoop(() => {
      this.controls.update();
      this.renderer.render(this.scene, this.camera);
      this.css.render(this.scene, this.camera);
      this.cardAnchor.element.style.zIndex = "100000"; // the card stays above every label
      this.flex.cardAnchor.element.style.zIndex = "100000";
      this.fitCard(this.cardAnchor);
      this.fitCard(this.flex.cardAnchor);
      this.framesDrawn += 1;
      if (this.framesDrawn === 3) this.onRenderReport(this.renderReport());
    });
  }

  /** The card ends above the hint line at the bottom; anything below that scrolls inside it. */
  private fitCard(anchor: CSS2DObject): void {
    const card = anchor.element.firstElementChild as HTMLElement | null;
    if (!card || !anchor.visible) return;
    const room = this.host.getBoundingClientRect().bottom - 56 - card.getBoundingClientRect().top;
    const want = `${Math.max(160, Math.floor(room))}px`;
    if (card.style.maxHeight !== want) card.style.maxHeight = want;
  }

  // ------------------------------------------------------------------ layout
  private resize(): void {
    const w = Math.max(1, this.host.clientWidth);
    const h = Math.max(1, this.host.clientHeight);
    this.renderer.setSize(w, h, false);
    this.renderer.domElement.style.width = `${w}px`;
    this.renderer.domElement.style.height = `${h}px`;
    this.css.setSize(w, h);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  /** Count the pixels that differ from the background in the frame just drawn. Read right
   *  after rendering, before the browser composites, so the drawing buffer is still valid. */
  private renderReport(): RenderReport {
    const gl = this.renderer.getContext();
    const w = gl.drawingBufferWidth;
    const h = gl.drawingBufferHeight;
    const px = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    const br = (BACKGROUND >> 16) & 255;
    const bg = (BACKGROUND >> 8) & 255;
    const bb = BACKGROUND & 255;
    let drawn = 0;
    for (let i = 0; i < px.length; i += 4) {
      if (Math.abs(px[i] - br) + Math.abs(px[i + 1] - bg) + Math.abs(px[i + 2] - bb) > 12) drawn += 1;
    }
    const info = gl.getExtension("WEBGL_debug_renderer_info");
    const renderer = String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
    const vendor = String(gl.getParameter(info ? info.UNMASKED_VENDOR_WEBGL : gl.VENDOR));
    return { drawnPixels: drawn, totalPixels: w * h, glRenderer: renderer, glVendor: vendor };
  }

  // ------------------------------------------------------------------ scene contents
  /** Show the frames at the world poses Python computed. */
  setScene(frames: FrameDoc[], view: ViewDoc): void {
    this.frames = frames;
    this.view = view;
    const seen = new Set<string>();
    for (const f of frames) {
      const fv = view.frames[f.id];
      if (!fv) continue;
      seen.add(f.id);
      const o = this.objs.get(f.id) ?? this.createFrame(f.id);
      const [x, y, z] = fv.world.translation;
      o.group.position.set(x, y, z);
      o.group.quaternion.copy(toThreeQuat(fv.world.rotation));
      const color = ROLE_COLORS[f.role] ?? ROLE_COLORS.None;
      (o.handle.material as THREE.MeshBasicMaterial).color.setHex(color);
      const el = o.label.element;
      const badges = view.specs.filter((sp) => sp.frame_id === f.id).map((sp) => {
        const b = document.createElement("span");
        b.className = `badge status-${sp.status}`;
        b.title = `${sp.title}: ${sp.summary} — ${sp.result.message}`;
        return b;
      });
      el.replaceChildren(document.createTextNode(f.name), ...badges);
      el.dataset.role = f.role;
      el.dataset.frame = f.id;
      el.classList.toggle("selected", f.id === this.primary || f.id === this.secondary);

      const parent = f.parent_id ? view.frames[f.parent_id] : undefined;
      o.link.visible = !!parent;
      o.dim.visible = !!parent && !!fv.to_parent;
      if (parent && fv.to_parent) {
        const a = new THREE.Vector3(...parent.world.translation);
        const b = new THREE.Vector3(...fv.world.translation);
        o.link.geometry.setFromPoints([a, b]);
        o.link.computeLineDistances();
        o.dim.position.copy(a.clone().add(b).multiplyScalar(0.5));
        const [dist, ang] = o.dim.element.querySelectorAll<HTMLSpanElement>(".editable");
        setSpan(dist, fv.to_parent.distance, fv.to_parent.distance);
        setSpan(ang, fv.to_parent.angle, fv.to_parent.angle);
        const near = f.id === this.primary || f.parent_id === this.primary;
        o.dim.element.classList.toggle("near", near);
      }
    }
    for (const [id, o] of this.objs) {
      if (!seen.has(id)) {
        this.root.remove(o.group, o.link, o.dim);
        o.label.element.remove();
        o.dim.element.remove();
        this.objs.delete(id);
      }
    }
    if (this.primary && !seen.has(this.primary)) this.primary = null;
    if (this.secondary && !seen.has(this.secondary)) this.secondary = null;
    if (this.element && !view.elements.some((e) => e.id === this.element)) this.element = null;
    this.flex.setElements(view.elements, this.element, !this.placing);
    this.flex.setGlyphs(this.glyphSets(view));
    this.updateSelectionVisuals();
  }

  /** Motions to draw: those of the selected frame's body (or of the body the selected flexure
   *  holds), plus what a violated Freedom spec on the selected frame has extra or misses. */
  private glyphSets(view: ViewDoc): { axes: AxisView[]; style: GlyphStyle }[] {
    let bodyId: string | undefined;
    if (this.primary) bodyId = view.frames[this.primary]?.body_id;
    if (this.element) bodyId = Object.values(view.bodies).find((b) => b.elements.includes(this.element!))?.body_id;
    const body = bodyId ? view.bodies[bodyId] : undefined;
    const sets: { axes: AxisView[]; style: GlyphStyle }[] = [];
    if (body?.freedoms) sets.push({ axes: body.freedoms, style: "free" });
    if (this.primary) {
      for (const sp of view.specs) {
        if (sp.frame_id !== this.primary || sp.status !== "violated") continue;
        if (sp.result.extra?.length) sets.push({ axes: sp.result.extra, style: "extra" });
        if (sp.result.missing?.length) sets.push({ axes: sp.result.missing, style: "missing" });
      }
    }
    return sets;
  }

  private createFrame(id: string): FrameObj {
    const group = new THREE.Group();
    const axes = new THREE.LineSegments(
      new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(), new THREE.Vector3(AXIS_LEN, 0, 0),
        new THREE.Vector3(), new THREE.Vector3(0, AXIS_LEN, 0),
        new THREE.Vector3(), new THREE.Vector3(0, 0, AXIS_LEN),
      ]),
      new THREE.LineBasicMaterial({ vertexColors: true }),
    );
    const c = [1, 0.33, 0.33, 1, 0.33, 0.33, 0.35, 0.85, 0.35, 0.35, 0.85, 0.35, 0.35, 0.55, 1, 0.35, 0.55, 1];
    axes.geometry.setAttribute("color", new THREE.Float32BufferAttribute(c, 3));
    const handle = new THREE.Mesh(new THREE.SphereGeometry(0.0012, 16, 12), new THREE.MeshBasicMaterial());
    handle.userData.frameId = id;
    const labelEl = document.createElement("div");
    labelEl.className = "frame-label";
    labelEl.title = "Click to select (Shift+click: select a second frame to measure)";
    labelEl.onpointerdown = (e) => e.stopPropagation();
    labelEl.onclick = (e) => { e.stopPropagation(); this.events?.select(id, e.shiftKey); };
    const label = new CSS2DObject(labelEl);
    label.center.set(0.5, 1.6);
    group.add(axes, handle, label);

    const link = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]),
      new THREE.LineDashedMaterial({ color: 0x6b7585, dashSize: 0.002, gapSize: 0.0015 }),
    );
    const dimEl = document.createElement("div");
    dimEl.className = "dim";
    const parentOf = () => this.frames.find((f) => f.id === id)?.parent_id ?? null;
    const dist = editableSpan("dist", "Distance from the parent frame: click to type a value", (t) => {
      const p = parentOf();
      if (p) this.events?.editDimension(p, id, "distance", t);
    });
    const ang = editableSpan("ang", "Angle from the parent frame's axes: click to type a value", (t) => {
      const p = parentOf();
      if (p) this.events?.editDimension(p, id, "angle", t);
    });
    dimEl.append(dist, " · ∠ ", ang);
    dimEl.dataset.frame = id;
    const dim = new CSS2DObject(dimEl);
    this.root.add(group, link, dim);
    const o = { group, handle, label, link, dim };
    this.objs.set(id, o);
    return o;
  }

  // ------------------------------------------------------------------ selection
  setSelection(primary: string | null, secondary: string | null, element: string | null = null): void {
    this.primary = primary;
    this.secondary = secondary;
    this.element = element;
    if (this.view) this.setScene(this.frames, this.view);
  }

  /** Show the measured distance/angle between the two selected frames (values from Python). */
  setMeasurement(m: { distance: string; angle: string } | null): void {
    const show = !!m && !!this.primary && !!this.secondary && !!this.view;
    this.measure.line.visible = show;
    this.measure.label.visible = show;
    if (!show || !m) return;
    const a = new THREE.Vector3(...this.view!.frames[this.primary!].world.translation);
    const b = new THREE.Vector3(...this.view!.frames[this.secondary!].world.translation);
    this.measure.line.geometry.setFromPoints([a, b]);
    this.measure.line.computeLineDistances();
    this.measure.label.position.copy(a.clone().add(b).multiplyScalar(0.5));
    setSpan(this.measure.dist, m.distance, m.distance);
    setSpan(this.measure.ang, m.angle, m.angle);
  }

  private updateSelectionVisuals(): void {
    const fv = this.primary && this.view ? this.view.frames[this.primary] : undefined;
    // The card steps aside while placing, and while measuring between two frames.
    this.cardAnchor.visible = !!fv && !this.placing && !this.secondary;
    if (fv) this.cardAnchor.position.set(...fv.world.translation);
    if (!this.secondary) this.setMeasurement(null);
    for (const [id, o] of this.objs) {
      o.handle.scale.setScalar(id === this.primary ? 1.6 : id === this.secondary ? 1.3 : 1);
    }
    if (fv && !this.placing) {
      if (this.gizmo.object !== this.proxy) this.gizmo.attach(this.proxy);
      if (!this.dragging) this.syncProxy();
    } else if (this.gizmo.object) {
      this.gizmo.detach();
    }
  }

  // ------------------------------------------------------------------ gizmo
  setGizmo(mode: GizmoMode, space: GizmoSpace): void {
    this.gizmo.setMode(mode);
    this.space = space;
    // "parent" uses the gizmo's local mode on a proxy turned like the parent frame.
    this.gizmo.setSpace(space === "world" ? "world" : "local");
    if (!this.dragging) this.syncProxy();
  }

  setSnap(on: boolean, step: number): void {
    this.snapOn = on;
    this.snapStep = step;
    this.applySnap();
  }

  private applySnap(): void {
    this.gizmo.setTranslationSnap(this.snapOn ? this.snapStep : null);
    this.gizmo.setRotationSnap(this.snapOn ? THREE.MathUtils.degToRad(15) : null);
  }

  private parentWorldQuat(): THREE.Quaternion {
    const f = this.frames.find((x) => x.id === this.primary);
    const pv = f?.parent_id && this.view ? this.view.frames[f.parent_id] : undefined;
    return pv ? toThreeQuat(pv.world.rotation) : new THREE.Quaternion();
  }

  private syncProxy(): void {
    const fv = this.primary && this.view ? this.view.frames[this.primary] : undefined;
    if (!fv) return;
    this.proxy.position.set(...fv.world.translation);
    this.proxy.quaternion.copy(this.space === "parent" ? this.parentWorldQuat() : toThreeQuat(fv.world.rotation));
    this.proxy.updateMatrixWorld();
  }

  private onDragging(on: boolean): void {
    this.controls.enabled = !on;
    if (on) {
      this.dragging = true;
      this.dragGroup = `drag-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      this.dragStartProxyQ.copy(this.proxy.quaternion);
      const fv = this.view!.frames[this.primary!];
      this.dragStartFrameQ.copy(toThreeQuat(fv.world.rotation));
    } else {
      this.sendDrag();
      this.dragging = false;
      this.events?.dragEnd();
      this.syncProxy();
    }
  }

  /** New world pose of the frame = proxy position; rotation = (proxy turn since start) · start. */
  private sendDrag(): void {
    if (!this.primary || !this.dragging) return;
    const delta = this.proxy.quaternion.clone().multiply(this.dragStartProxyQ.clone().invert());
    const q = delta.multiply(this.dragStartFrameQ).normalize();
    const p = this.proxy.position;
    this.events?.drag(this.primary, { translation: [p.x, p.y, p.z], rotation: fromThreeQuat(q) }, this.dragGroup);
  }

  // ------------------------------------------------------------------ pointer: pick and place
  setPlacing(on: boolean): void {
    this.placing = on;
    this.ghost.visible = false;
    this.host.classList.toggle("placing", on);
    this.updateSelectionVisuals();
  }

  private pointerNdc(e: PointerEvent | MouseEvent): THREE.Vector2 {
    const r = this.renderer.domElement.getBoundingClientRect();
    return new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  }

  /** Point under the mouse on the XY plane through the selected frame (or z = 0), snapped. */
  private placePoint(e: PointerEvent | MouseEvent): Vec3 | null {
    this.raycaster.setFromCamera(this.pointerNdc(e), this.camera);
    const z = this.primary && this.view ? this.view.frames[this.primary].world.translation[2] : 0;
    const hit = new THREE.Vector3();
    if (!this.raycaster.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 0, 1), -z), hit)) return null;
    const s = this.snapStep;
    const snap = (v: number) => (this.snapOn ? Math.round(v / s) * s : v);
    return [snap(hit.x), snap(hit.y), z];
  }

  private setupPointer(): void {
    const el = this.renderer.domElement;
    let down: { x: number; y: number } | null = null;
    el.addEventListener("pointerdown", (e) => { down = { x: e.clientX, y: e.clientY }; });
    el.addEventListener("pointermove", (e) => {
      if (!this.placing) return;
      const p = this.placePoint(e);
      this.ghost.visible = !!p;
      if (p) this.ghost.position.set(...p);
    });
    el.addEventListener("pointerup", (e) => {
      if (!down || e.button !== 0) return;
      const moved = Math.hypot(e.clientX - down.x, e.clientY - down.y);
      down = null;
      if (moved > 4 || this.dragging || this.gizmo.axis) return; // a camera turn or a gizmo drag
      if (this.placing) {
        const p = this.placePoint(e);
        if (p) this.events?.place(p);
        return;
      }
      this.raycaster.setFromCamera(this.pointerNdc(e), this.camera);
      const handles = [...this.objs.values()].map((o) => o.handle);
      const hit = this.raycaster.intersectObjects([...handles, ...this.flex.pickables()], false)[0];
      if (hit?.object.userData.elementId) {
        this.events?.selectElement(String(hit.object.userData.elementId));
        return;
      }
      const id = hit ? String(hit.object.userData.frameId) : null;
      this.events?.select(id, e.shiftKey);
    });
  }

  // ------------------------------------------------------------------ view helpers
  frameAll(): void {
    if (!this.view || Object.keys(this.view.frames).length === 0) return;
    const box = new THREE.Box3();
    for (const fv of Object.values(this.view.frames)) box.expandByPoint(new THREE.Vector3(...fv.world.translation));
    const c = box.getCenter(new THREE.Vector3());
    const r = Math.max(0.03, box.getSize(new THREE.Vector3()).length());
    const dir = this.camera.position.clone().sub(this.controls.target).normalize();
    this.controls.target.copy(c);
    this.camera.position.copy(c.clone().add(dir.multiplyScalar(r * 2.2)));
  }

  /** Screen position (CSS pixels, page coordinates) of a world point. For tests. */
  screenOf(world: Vec3): { x: number; y: number } {
    this.camera.updateMatrixWorld();
    const v = new THREE.Vector3(...world).project(this.camera);
    const r = this.renderer.domElement.getBoundingClientRect();
    return { x: r.left + ((v.x + 1) / 2) * r.width, y: r.top + ((1 - v.y) / 2) * r.height };
  }

  /** Screen position of a gizmo handle ("X", "Y", "Z", ...) of the current mode. For tests. */
  gizmoHandle(axis: string): { x: number; y: number } | null {
    const helper = this.gizmo.getHelper();
    helper.updateMatrixWorld(true);
    const gizmo = helper.children[0] as unknown as { picker: Record<string, THREE.Object3D> };
    const picker = gizmo.picker[this.gizmo.mode];
    const wasVisible = picker.visible;
    picker.visible = true;
    let found: THREE.Object3D | null = null;
    picker.traverse((o) => { if (!found && o.name === axis) found = o; });
    if (!found) { picker.visible = wasVisible; return null; }
    const box = new THREE.Box3().setFromObject(found as THREE.Object3D, true);
    picker.visible = wasVisible;
    const c = box.getCenter(new THREE.Vector3());
    return this.screenOf([c.x, c.y, c.z]);
  }
}

export function webgl2Available(): boolean {
  // Testing aid: `?force_no_webgl=1` simulates a machine without 3D graphics.
  if (new URLSearchParams(location.search).get("force_no_webgl") === "1") return false;
  try {
    return !!document.createElement("canvas").getContext("webgl2");
  } catch {
    return false;
  }
}
