// The 3D viewport: an empty Z-up scene with a millimetre grid. Draws frames it is told about;
// computes nothing that matters (all mechanics live in Python).

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { FrameDoc } from "./connection";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1); // FlexSynth convention: right-handed, Z up

/** Facts about the first rendered frames, reported to Python (which classifies them). */
export interface RenderReport {
  drawnPixels: number;
  totalPixels: number;
  glRenderer: string;
  glVendor: string;
}

const BACKGROUND = 0x15181d;

export class Viewport {
  /** Called once, after the third frame has been drawn. */
  onRenderReport: (r: RenderReport) => void = () => {};
  private framesDrawn = 0;
  readonly renderer: THREE.WebGLRenderer;
  readonly scene = new THREE.Scene();
  readonly camera: THREE.PerspectiveCamera;
  private readonly controls: OrbitControls;
  private readonly frameGroup = new THREE.Group();

  constructor(private readonly host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(window.devicePixelRatio);
    this.renderer.setClearColor(BACKGROUND);
    host.appendChild(this.renderer.domElement);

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
    this.scene.add(fine, coarse, new THREE.AxesHelper(0.03), this.frameGroup);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x303040, 1.2));

    new ResizeObserver(() => this.resize()).observe(host);
    this.resize();
    this.renderer.setAnimationLoop(() => {
      this.controls.update();
      this.renderer.render(this.scene, this.camera);
      this.framesDrawn += 1;
      if (this.framesDrawn === 3) this.onRenderReport(this.renderReport());
    });
  }

  private resize(): void {
    const w = Math.max(1, this.host.clientWidth);
    const h = Math.max(1, this.host.clientHeight);
    this.renderer.setSize(w, h, false);
    this.renderer.domElement.style.width = `${w}px`;
    this.renderer.domElement.style.height = `${h}px`;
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

  /** Show each frame as a small triad at its pose (poses are relative to the parent). */
  setFrames(frames: FrameDoc[]): void {
    this.frameGroup.clear();
    const objects = new Map<string, THREE.Object3D>();
    for (const f of frames) {
      const o = new THREE.AxesHelper(0.015);
      o.name = f.name;
      const [x, y, z] = f.pose.translation;
      const [qw, qx, qy, qz] = f.pose.rotation;
      o.position.set(x, y, z);
      o.quaternion.set(qx, qy, qz, qw); // three.js order is (x, y, z, w)
      objects.set(f.id, o);
    }
    for (const f of frames) {
      const o = objects.get(f.id)!;
      const parent = f.parent_id ? objects.get(f.parent_id) : undefined;
      (parent ?? this.frameGroup).add(o);
    }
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
