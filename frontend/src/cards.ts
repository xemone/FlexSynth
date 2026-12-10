// Anchored cards: the selected frame's card (name, role, parent, offset, angles) and its spec
// cards. Built from the spec catalogue Python sends, so a new spec type needs no code here.
// Values arrive already formatted; typed text is sent back for Python to read (with units).

import type { FrameDoc, Options, ProjectDoc, SpecView, ViewDoc } from "./connection";

export interface CardEvents {
  editFrame(frameId: string, field: string, text: string): void;
  addSpec(frameId: string, kind: string): void;
  editSpec(specId: string, field: string, payload: { text?: string; value?: unknown }): void;
  removeSpec(specId: string): void;
}

const STATUS_TEXT: Record<string, string> = {
  unevaluated: "not evaluated yet (needs the analyses of later milestones)",
  met: "met", near: "nearly met", violated: "violated",
};

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls = "", text = ""): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text) e.textContent = text;
  return e;
}

/** A text field that sends its value on Enter or when it loses focus; Esc puts it back. */
function textField(name: string, onCommit: (text: string) => void): HTMLInputElement {
  const input = el("input");
  input.name = name;
  input.spellcheck = false;
  input.autocomplete = "off";
  const commit = () => {
    if (input.value === input.dataset.value) return;
    input.dataset.value = input.value; // sent once; the next snapshot sets the real value
    onCommit(input.value);
  };
  input.addEventListener("keydown", (e) => {
    e.stopPropagation(); // keep viewport shortcuts out of typing
    if (e.key === "Enter") { commit(); input.blur(); }
    if (e.key === "Escape") { input.value = input.dataset.value ?? ""; input.blur(); }
  });
  input.addEventListener("blur", commit);
  return input;
}

function setField(input: HTMLInputElement | HTMLSelectElement, value: string): void {
  input.dataset.value = value;
  if (document.activeElement !== input) input.value = value;
}

function select(name: string, options: [string, string][], onChange: (v: string) => void): HTMLSelectElement {
  const s = el("select");
  s.name = name;
  for (const [value, label] of options) {
    const o = el("option", "", label);
    o.value = value;
    s.appendChild(o);
  }
  s.addEventListener("change", () => onChange(s.value));
  s.addEventListener("keydown", (e) => e.stopPropagation());
  return s;
}

export class FrameCard {
  private frameId: string | null = null;
  private structureKey = "";
  /** Spec cards the user has opened (all start collapsed to one line). */
  private readonly openSpecs = new Set<string>();
  private readonly root: HTMLDivElement;
  collapsed = false;

  constructor(host: HTMLElement, private readonly options: () => Options | null, private readonly events: CardEvents) {
    this.root = el("div", "card frame-card");
    this.root.addEventListener("pointerdown", (e) => e.stopPropagation());
    this.root.addEventListener("wheel", (e) => e.stopPropagation());
    host.appendChild(this.root);
  }

  /** Show the card for ``frameId`` (or hide it), with values from the latest snapshot. */
  private last: { frameId: string; project: ProjectDoc; view: ViewDoc } | null = null;

  update(frameId: string | null, project: ProjectDoc, view: ViewDoc): void {
    this.last = frameId ? { frameId, project, view } : null;
    const frame = project.frames.find((f) => f.id === frameId);
    this.root.hidden = !frame;
    if (!frame || !frameId) { this.frameId = null; return; }
    const specs = view.specs.filter((s) => s.frame_id === frameId);
    const key = [frameId, [...this.openSpecs].join(","), project.euler_convention, view.units.length, view.units.angle,
      project.frames.map((f) => `${f.id}:${f.name}`).join(","), specs.map((s) => `${s.id}:${s.kind}`).join(",")].join("|");
    if (key !== this.structureKey || frameId !== this.frameId) {
      this.build(frame, project, view, specs);
      this.structureKey = key;
      this.frameId = frameId;
    }
    this.fill(frame, view, specs);
  }

  private build(frame: FrameDoc, project: ProjectDoc, view: ViewDoc, specs: SpecView[]): void {
    const opts = this.options();
    const id = frame.id;
    this.root.replaceChildren();
    this.root.dataset.frame = id;

    const head = el("div", "card-head");
    const name = textField("name", (t) => this.events.editFrame(id, "name", t));
    name.className = "card-title";
    name.title = "Frame name";
    const collapse = el("button", "icon", this.collapsed ? "▸" : "▾");
    collapse.title = "Collapse or expand this card";
    collapse.onclick = () => {
      this.collapsed = !this.collapsed;
      this.structureKey = "";
      if (this.last) this.update(this.last.frameId, this.last.project, this.last.view);
    };
    head.append(collapse, name);
    this.root.appendChild(head);
    if (this.collapsed) return;

    const grid = el("div", "card-grid");
    const role = select("role", (opts?.roles ?? [frame.role]).map((r) => [r, r]), (v) => this.events.editFrame(id, "role", v));
    const parent = select(
      "parent",
      [["", "(world)"], ...project.frames.filter((f) => f.id !== id).map((f): [string, string] => [f.id, f.name])],
      (v) => this.events.editFrame(id, "parent", v),
    );
    grid.append(el("label", "", "Role"), role, el("span"), el("label", "", "Parent"), parent, el("span"));
    for (const axis of ["x", "y", "z"] as const) {
      grid.append(el("label", "", axis), textField(axis, (t) => this.events.editFrame(id, axis, t)), el("span", "unit", view.units.length));
    }
    const conv = project.euler_convention;
    const names = conv.toLowerCase().split("");
    (["a", "b", "c"] as const).forEach((f, i) => {
      const label = el("label", "", `∠${names[i]}`);
      label.title = `Angle ${i + 1} of the ${conv} Euler convention: ${opts?.euler_conventions[conv] ?? ""}`;
      grid.append(label, textField(f, (t) => this.events.editFrame(id, f, t)), el("span", "unit", view.units.angle));
    });
    const hint = el("div", "card-hint", `Relative to the parent. Type e.g. 12.5, 1 in or 0.2 rad.`);
    hint.title = `A plain number is in ${view.units.length} or ${view.units.angle}. You can also type a unit, or sums like 2 cm + 3 mm.`;
    this.root.append(grid, hint);

    const list = el("div", "spec-list");
    for (const s of specs) list.appendChild(this.buildSpec(s, project));
    this.root.appendChild(list);

    const add = select(
      "add-spec",
      [["", "+ Add a spec…"], ...(opts?.spec_catalog ?? []).map((c): [string, string] => [c.kind, c.title])],
      (v) => { if (v) this.events.addSpec(id, v); add.value = ""; },
    );
    add.className = "add-spec";
    add.title = "Attach a behaviour spec to this frame";
    this.root.appendChild(add);
  }

  private buildSpec(s: SpecView, project: ProjectDoc): HTMLElement {
    const info = this.options()?.spec_catalog.find((c) => c.kind === s.kind);
    const open = this.openSpecs.has(s.id);
    const card = el("div", `card spec-card status-${s.status}`);
    card.dataset.spec = s.id;
    card.dataset.open = String(open);
    const head = el("div", "card-head");
    head.classList.add("clickable");
    head.title = open ? "Click to fold this spec" : "Click to edit this spec";
    head.onclick = () => {
      if (open) this.openSpecs.delete(s.id); else this.openSpecs.add(s.id);
      this.structureKey = "";
      if (this.last) this.update(this.last.frameId, this.last.project, this.last.view);
    };
    const dot = el("span", "status-dot");
    dot.title = `Status: ${STATUS_TEXT[s.status] ?? s.status}`;
    const title = el("span", "spec-title", s.title);
    title.title = info?.description ?? "";
    const summary = el("span", "spec-summary");
    const del = el("button", "icon", "×");
    del.title = "Delete this spec";
    del.onclick = (e) => { e.stopPropagation(); this.events.removeSpec(s.id); };
    head.append(dot, title, summary, del);
    card.appendChild(head);
    if (!open) return card;

    const grid = el("div", "card-grid");
    for (const f of info?.fields ?? []) {
      const label = el("label", "", f.label);
      let input: HTMLElement;
      if (f.kind === "dof") {
        input = select(f.name, ["x", "y", "z", "rx", "ry", "rz"].map((d) => [d, d]), (v) => this.events.editSpec(s.id, f.name, { value: v }));
      } else if (f.kind === "frame") {
        input = select(
          f.name,
          [["", "this frame"], ...project.frames.map((fr): [string, string] => [fr.id, fr.name])],
          (v) => this.events.editSpec(s.id, f.name, { value: v }),
        );
      } else if (f.kind === "axes") {
        input = el("span", "axes");
        input.dataset.name = f.name;
        for (const a of ["x", "y", "z"]) {
          const box = el("input");
          box.type = "checkbox";
          box.value = a;
          box.title = `${f.label}: ${a}`;
          const lab = el("label", "axis");
          lab.append(box, a);
          box.onchange = () => {
            const chosen = [...input.querySelectorAll<HTMLInputElement>("input:checked")].map((b) => b.value);
            this.events.editSpec(s.id, f.name, { value: chosen });
          };
          input.appendChild(lab);
        }
      } else if (f.kind === "text") {
        input = textField(f.name, (t) => this.events.editSpec(s.id, f.name, { value: t }));
      } else {
        input = textField(f.name, (t) => this.events.editSpec(s.id, f.name, { text: t }));
      }
      input.dataset.field = f.name;
      const unit = el("span", "unit");
      unit.dataset.unitFor = f.name;
      grid.append(label, input, unit);
    }
    card.appendChild(grid);
    return card;
  }

  private fill(frame: FrameDoc, view: ViewDoc, specs: SpecView[]): void {
    const q = <T extends Element>(sel: string, root: ParentNode = this.root) => root.querySelector<T>(sel);
    const name = q<HTMLInputElement>("input[name=name]");
    if (name) setField(name, frame.name);
    if (this.collapsed) return;
    const fv = view.frames[frame.id];
    const role = q<HTMLSelectElement>("select[name=role]");
    if (role) setField(role, frame.role);
    const parent = q<HTMLSelectElement>("select[name=parent]");
    if (parent) setField(parent, frame.parent_id ?? "");
    for (const f of ["x", "y", "z", "a", "b", "c"] as const) {
      const input = q<HTMLInputElement>(`.frame-card > .card-grid input[name=${f}]`);
      if (input && fv) setField(input, fv.fields[f]);
    }
    for (const s of specs) {
      const card = q<HTMLElement>(`[data-spec="${s.id}"]`);
      if (!card) continue;
      card.className = `card spec-card status-${s.status}`;
      const summary = q<HTMLElement>(".spec-summary", card);
      if (summary) summary.textContent = s.summary;
      for (const [field, value] of Object.entries(s.fields)) {
        const input = q<HTMLElement>(`[data-field="${field}"]`, card);
        const unit = q<HTMLElement>(`[data-unit-for="${field}"]`, card);
        if (unit) unit.textContent = s.units[field] ?? "";
        if (!input) continue;
        if (input.classList.contains("axes")) {
          const chosen = new Set(value as string[]);
          input.querySelectorAll<HTMLInputElement>("input").forEach((b) => { b.checked = chosen.has(b.value); });
        } else {
          setField(input as HTMLInputElement, value === null || value === undefined ? "" : String(value));
        }
      }
    }
  }
}
