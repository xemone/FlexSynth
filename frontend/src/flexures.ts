// Flexures and motions in the 3D view: wires and blades between frames, and glyphs for the
// motions Python worked out (allowed = green, extra = orange, asked for but blocked = red).
// Everything is drawn where Python says; nothing is computed here.

import * as THREE from "three";
import { CSS2DObject } from "three/addons/renderers/CSS2DRenderer.js";
import type { AxisView, ElementView, Vec3 } from "./connection";

const COLORS = { wire: 0xe0b050, blade: 0x6fc3df, selected: 0xffffff };
export const GLYPH_COLORS = { free: 0x3fbf7f, extra: 0xf0a030, missing: 0xe5534b } as const;
export type GlyphStyle = keyof typeof GLYPH_COLORS;

const MIN_VISIBLE = 0.0004; // m: thinner parts are drawn at this size so they stay visible
const GLYPH = 0.01; // m: size of a motion glyph

interface ElementObj { mesh: THREE.Mesh; label: CSS2DObject }

const v3 = (a: Vec3) => new THREE.Vector3(a[0], a[1], a[2]);

export class FlexureLayer {
  readonly group = new THREE.Group();
  readonly glyphs = new THREE.Group();
  /** Anchor for the selected element's card (at the element's middle). */
  readonly cardAnchor: CSS2DObject;
  onSelect: (id: string) => void = () => {};
  private readonly objs = new Map<string, ElementObj>();

  constructor(scene: THREE.Scene) {
    const el = document.createElement("div");
    el.className = "card-anchor";
    this.cardAnchor = new CSS2DObject(el);
    this.cardAnchor.center.set(0, 0.08);
    this.cardAnchor.visible = false;
    scene.add(this.group, this.glyphs, this.cardAnchor);
  }

  /** Meshes that can be clicked to select an element (``userData.elementId``). */
  pickables(): THREE.Object3D[] {
    return [...this.objs.values()].map((o) => o.mesh);
  }

  setElements(list: ElementView[], selected: string | null, showCard: boolean): void {
    const seen = new Set<string>();
    for (const e of list) {
      seen.add(e.id);
      const o = this.objs.get(e.id) ?? this.create(e.id);
      this.shape(o.mesh, e);
      const mat = o.mesh.material as THREE.MeshStandardMaterial;
      const base = e.kind === "blade" ? COLORS.blade : COLORS.wire;
      mat.color.setHex(e.id === selected ? COLORS.selected : base);
      mat.emissive.setHex(e.id === selected ? 0x333333 : 0x000000);
      const [a, b] = e.ends.map(v3);
      o.label.position.copy(a.clone().add(b).multiplyScalar(0.5));
      const lab = o.label.element;
      lab.textContent = e.label;
      lab.dataset.element = e.id;
      lab.dataset.kind = e.kind;
      lab.classList.toggle("selected", e.id === selected);
      if (e.id === selected) this.cardAnchor.position.copy(o.label.position);
    }
    for (const [id, o] of this.objs) {
      if (seen.has(id)) continue;
      this.group.remove(o.mesh, o.label);
      o.mesh.geometry.dispose();
      o.label.element.remove();
      this.objs.delete(id);
    }
    this.cardAnchor.visible = showCard && !!selected && seen.has(selected);
  }

  private create(id: string): ElementObj {
    const mesh = new THREE.Mesh(
      new THREE.BoxGeometry(1, 1, 1),
      new THREE.MeshStandardMaterial({ roughness: 0.5, metalness: 0.2 }),
    );
    mesh.userData.elementId = id;
    const el = document.createElement("div");
    el.className = "element-label";
    el.title = "Click to select this flexure";
    el.onpointerdown = (e) => e.stopPropagation();
    el.onclick = (e) => { e.stopPropagation(); this.onSelect(id); };
    const label = new CSS2DObject(el);
    label.center.set(-0.15, 0.5);
    this.group.add(mesh, label);
    const o = { mesh, label };
    this.objs.set(id, o);
    return o;
  }

  /** Place a unit box so it becomes the wire (a square rod) or blade (a thin plate). */
  private shape(mesh: THREE.Mesh, e: ElementView): void {
    const [a, b] = e.ends.map(v3);
    const axis = b.clone().sub(a);
    const length = axis.length();
    if (length < 1e-9) { mesh.visible = false; return; }
    mesh.visible = true;
    axis.normalize();
    let x = new THREE.Vector3();
    if (e.width_dir) x = v3(e.width_dir);
    if (x.lengthSq() < 1e-12 || Math.abs(x.dot(axis)) > 0.999) {
      x = Math.abs(axis.z) < 0.9 ? new THREE.Vector3(0, 0, 1) : new THREE.Vector3(1, 0, 0);
    }
    x.sub(axis.clone().multiplyScalar(x.dot(axis))).normalize();
    const z = new THREE.Vector3().crossVectors(x, axis);
    let w: number;
    let t: number;
    if (e.kind === "blade") {
      w = e.size.width ?? Math.min(0.3 * length, 0.012);
      t = Math.max(e.size.thickness ?? MIN_VISIBLE, MIN_VISIBLE);
    } else {
      w = t = Math.max(e.size.diameter ?? MIN_VISIBLE * 2, MIN_VISIBLE);
    }
    const m = new THREE.Matrix4().makeBasis(x, axis, z);
    mesh.quaternion.setFromRotationMatrix(m);
    mesh.scale.set(w, length, t);
    mesh.position.copy(a.clone().add(b).multiplyScalar(0.5));
  }

  // ------------------------------------------------------------------ motion glyphs
  setGlyphs(sets: { axes: AxisView[]; style: GlyphStyle }[]): void {
    for (const c of [...this.glyphs.children]) {
      this.glyphs.remove(c);
      c.traverse((o) => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        (m.material as THREE.Material | undefined)?.dispose?.();
      });
    }
    for (const { axes, style } of sets) {
      for (const ax of axes) this.glyphs.add(this.glyph(ax, style));
    }
  }

  private glyph(ax: AxisView, style: GlyphStyle): THREE.Object3D {
    const color = GLYPH_COLORS[style];
    const g = new THREE.Group();
    g.userData.glyph = style;
    g.userData.kind = ax.kind;
    const p = v3(ax.point);
    const d = v3(ax.direction).normalize();
    if (ax.kind === "translation") {
      for (const s of [1, -1]) {
        g.add(new THREE.ArrowHelper(d.clone().multiplyScalar(s), p, GLYPH * 1.3, color, GLYPH * 0.35, GLYPH * 0.22));
      }
      return g;
    }
    const lineMat = style === "missing"
      ? new THREE.LineDashedMaterial({ color, dashSize: 0.0015, gapSize: 0.001 })
      : new THREE.LineBasicMaterial({ color });
    const axisLine = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints([
        p.clone().addScaledVector(d, -GLYPH * 1.8), p.clone().addScaledVector(d, GLYPH * 1.8),
      ]),
      lineMat,
    );
    axisLine.computeLineDistances();
    g.add(axisLine);
    // A 3/4 circle round the axis with an arrowhead: "turns about this line".
    const u = new THREE.Vector3(1, 0, 0);
    if (Math.abs(u.dot(d)) > 0.9) u.set(0, 1, 0);
    u.sub(d.clone().multiplyScalar(u.dot(d))).normalize();
    const v = new THREE.Vector3().crossVectors(d, u);
    const r = GLYPH * 0.55;
    const pts: THREE.Vector3[] = [];
    const end = Math.PI * 1.5;
    for (let i = 0; i <= 36; i++) {
      const a = (end * i) / 36;
      pts.push(p.clone().addScaledVector(u, r * Math.cos(a)).addScaledVector(v, r * Math.sin(a)));
    }
    const arc = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), lineMat.clone());
    arc.computeLineDistances();
    g.add(arc);
    const tip = pts[pts.length - 1];
    const tangent = u.clone().multiplyScalar(-Math.sin(end)).addScaledVector(v, Math.cos(end)).normalize();
    g.add(new THREE.ArrowHelper(tangent, tip.clone().addScaledVector(tangent, -GLYPH * 0.3), GLYPH * 0.3, color, GLYPH * 0.3, GLYPH * 0.2));
    if (ax.kind === "screw") {
      g.add(new THREE.ArrowHelper(d, p.clone().addScaledVector(d, GLYPH * 1.8), GLYPH * 0.4, color, GLYPH * 0.3, GLYPH * 0.2));
    }
    return g;
  }
}
