// The command palette (Ctrl+K, or Cmd+K on a Mac): type to filter, arrows to choose, Enter to run.

export interface Action {
  id: string;
  title: string;
  keys?: string;
  enabled?: () => boolean;
  run: () => void;
}

export class Palette {
  private readonly overlay: HTMLDivElement;
  private readonly input: HTMLInputElement;
  private readonly list: HTMLUListElement;
  private shown: Action[] = [];
  private index = 0;

  constructor(private readonly actions: () => Action[]) {
    this.overlay = document.createElement("div");
    this.overlay.id = "palette";
    this.overlay.hidden = true;
    const box = document.createElement("div");
    box.className = "palette-box";
    this.input = document.createElement("input");
    this.input.placeholder = "Type a command…";
    this.input.setAttribute("aria-label", "Command");
    this.list = document.createElement("ul");
    box.append(this.input, this.list);
    this.overlay.appendChild(box);
    document.body.appendChild(this.overlay);

    this.overlay.addEventListener("pointerdown", (e) => { if (e.target === this.overlay) this.close(); });
    this.input.addEventListener("input", () => { this.index = 0; this.render(); });
    this.input.addEventListener("keydown", (e) => {
      e.stopPropagation();
      if (e.key === "Escape" || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k")) {
        e.preventDefault();
        this.close();
      }
      else if (e.key === "ArrowDown") { this.index = Math.min(this.index + 1, this.shown.length - 1); this.render(); e.preventDefault(); }
      else if (e.key === "ArrowUp") { this.index = Math.max(this.index - 1, 0); this.render(); e.preventDefault(); }
      else if (e.key === "Enter") this.runAt(this.index);
    });
  }

  get isOpen(): boolean { return !this.overlay.hidden; }

  open(): void {
    this.overlay.hidden = false;
    this.input.value = "";
    this.index = 0;
    this.render();
    this.input.focus();
  }

  close(): void {
    this.overlay.hidden = true;
    this.input.blur(); // give the keyboard back to the viewport
  }

  private runAt(i: number): void {
    const a = this.shown[i];
    if (!a) return;
    this.close();
    a.run();
  }

  private render(): void {
    const query = this.input.value.toLowerCase().trim();
    const words = query.split(/\s+/).filter(Boolean);
    const matches = this.actions().filter((a) => (a.enabled?.() ?? true) && words.every((w) => a.title.toLowerCase().includes(w)));
    // Commands that contain the whole typed phrase come first.
    const phrase = (a: Action) => (query && a.title.toLowerCase().includes(query) ? 0 : 1);
    this.shown = matches.map((a, i) => ({ a, i })).sort((x, y) => phrase(x.a) - phrase(y.a) || x.i - y.i).map((x) => x.a);
    this.list.replaceChildren(...this.shown.map((a, i) => {
      const li = document.createElement("li");
      li.className = i === this.index ? "active" : "";
      li.dataset.action = a.id;
      const t = document.createElement("span");
      t.textContent = a.title;
      li.appendChild(t);
      if (a.keys) {
        const k = document.createElement("kbd");
        k.textContent = a.keys;
        li.appendChild(k);
      }
      li.onpointerdown = (e) => { e.preventDefault(); this.runAt(i); };
      return li;
    }));
    if (this.shown.length === 0) {
      const li = document.createElement("li");
      li.className = "empty";
      li.textContent = "No matching command";
      this.list.appendChild(li);
    }
  }
}
