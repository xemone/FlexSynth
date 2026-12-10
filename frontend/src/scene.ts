// The 3D viewport: an empty Z-up scene with a millimetre grid. Draws frames it is told about;
// computes nothing that matters (all mechanics live in Python).

import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { FrameDoc } from "./connection";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1); // FlexSynth convention: right-handed, Z up

export class Viewport {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene = new THREE.Scene();
  readonly camera: THREE.PerspectiveCamera;
  private readonly controls: OrbitControls;
  private readonly frameGroup = new THREE.Group();

  constructor(private readonly host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(window.devicePixelRatio);
    this.renderer.setClearColor(0x15181d);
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
  try {
    return !!document.createElement("canvas").getContext("webgl2");
  } catch {
    return false;
  }
}
