// Reusable SVG topology view: routers, links, latency labels, congestion,
// animated in-flight packets, path / traversal highlighting and dragging.

import { visualTick } from "./store.js";
import { CONGESTION_COLORS, PRIORITY_COLORS, esc } from "./ui.js";

const NS = "http://www.w3.org/2000/svg";
const W = 1000;
const H = 560;
const R = 22;

function svg(tag, attrs = {}, parent) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) el.setAttribute(k, v);
  if (parent) parent.appendChild(el);
  return el;
}

export class TopologyView {
  constructor(container, opts = {}) {
    this.opts = { draggable: false, showPackets: true, legend: true, packetLabels: true, ...opts };
    this.container = container;
    this.mode = "select";
    this.data = { routers: [], links: [], in_flight: [] };
    this.highlight = {};
    this.dragPos = null;          // {id, x, y} while dragging
    this.connectFrom = null;
    this.mouse = null;

    container.classList.add("topo-wrap");
    this.svg = svg("svg", { class: "topo", viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: "xMidYMid meet" });
    container.appendChild(this.svg);
    this.gLinks = svg("g", {}, this.svg);
    this.gOverlay = svg("g", {}, this.svg);
    this.gLabels = svg("g", {}, this.svg);
    this.gRouters = svg("g", {}, this.svg);
    this.gPackets = svg("g", {}, this.svg);
    this.gGhost = svg("g", {}, this.svg);

    if (this.opts.legend) {
      const legend = document.createElement("div");
      legend.className = "topo-legend";
      legend.innerHTML =
        Object.entries(PRIORITY_COLORS).map(([k, c]) => `<span><i style="background:${c}"></i>${k}</span>`).join("") +
        `<span style="margin-left:6px;color:var(--faint)">ring = congestion</span>` +
        Object.entries(CONGESTION_COLORS).filter(([k]) => k !== "Offline")
          .map(([k, c]) => `<span><i style="background:transparent;border:2px solid ${c}"></i>${k}</span>`).join("");
      container.appendChild(legend);
    }
    this.hint = document.createElement("div");
    this.hint.className = "topo-hint";
    this.hint.style.display = "none";
    container.appendChild(this.hint);

    this._bindEvents();
    this._animate = this._animate.bind(this);
    requestAnimationFrame(this._animate);
  }

  // ------------------------------------------------------------------ public
  setData(snap) {
    this.data = { routers: snap.routers, links: snap.links, in_flight: snap.in_flight || [] };
    this.render();
  }

  setHighlight(h) {
    this.highlight = h || {};
    this.render();
  }

  setMode(mode) {
    this.mode = mode;
    this.connectFrom = null;
    this.svg.classList.remove("mode-select", "mode-add", "mode-connect", "mode-delete");
    this.svg.classList.add(`mode-${mode}`);
    this.render();
  }

  setHint(text) {
    this.hint.textContent = text || "";
    this.hint.style.display = text ? "block" : "none";
  }

  // ------------------------------------------------------------------ render
  pos(r) {
    if (this.dragPos && this.dragPos.id === r.id) return this.dragPos;
    return { x: r.x, y: r.y };
  }

  routerMap() {
    const m = {};
    for (const r of this.data.routers) m[r.id] = r;
    return m;
  }

  render() {
    const { routers, links } = this.data;
    const h = this.highlight;
    const rm = this.routerMap();
    this.gLinks.replaceChildren();
    this.gOverlay.replaceChildren();
    this.gLabels.replaceChildren();
    this.gRouters.replaceChildren();

    // links
    for (const l of links) {
      const a = rm[l.source], b = rm[l.target];
      if (!a || !b) continue;
      const pa = this.pos(a), pb = this.pos(b);
      const g = svg("g", { class: `link${l.active ? "" : " inactive"}${h.selectedLink === l.id ? " selected" : ""}`, "data-link": l.id }, this.gLinks);
      svg("line", { class: `link-line${l.active ? "" : " inactive"}`, x1: pa.x, y1: pa.y, x2: pb.x, y2: pb.y }, g);
      if (l.busy && l.busy.length) svg("line", { class: "link-busy", x1: pa.x, y1: pa.y, x2: pb.x, y2: pb.y }, g);
      svg("line", { class: "link-hit", x1: pa.x, y1: pa.y, x2: pb.x, y2: pb.y }, g);
      const mx = (pa.x + pb.x) / 2, my = (pa.y + pb.y) / 2;
      // labels live in their own layer so highlighted paths never cover them
      const lg = svg("g", { class: `link${l.active ? "" : " inactive"}`, "data-link": l.id }, this.gLabels);
      const label = svg("g", { class: "link-label", transform: `translate(${mx},${my})` }, lg);
      const text = `${fmtLat(l.latency)}ms`;
      const w = text.length * 6.6 + 10;
      svg("rect", { x: -w / 2, y: -9, width: w, height: 18, rx: 9 }, label);
      svg("text", { "text-anchor": "middle", "dominant-baseline": "central" }, label).textContent = text;
      const title = svg("title", {}, g);
      title.textContent = `${l.id}: ${l.source} ↔ ${l.target}\nlatency ${l.latency} ms · bandwidth ${l.bandwidth} Mbps · ${l.active ? "active" : "inactive"}\npackets carried: ${l.packets_carried}`;
    }

    // overlays: traversal edges and highlighted paths
    for (const [a, b, cls] of h.edges || []) {
      const ra = rm[a], rb = rm[b];
      if (!ra || !rb) continue;
      const pa = this.pos(ra), pb = this.pos(rb);
      svg("line", { class: cls || "trav-edge", x1: pa.x, y1: pa.y, x2: pb.x, y2: pb.y }, this.gOverlay);
    }
    for (const p of h.paths || []) {
      const pts = (p.path || []).map((id) => rm[id]).filter(Boolean).map((r) => this.pos(r));
      if (pts.length < 2) continue;
      svg("polyline", { class: `path-line ${p.cls || "path-a"}`, points: pts.map((q) => `${q.x},${q.y}`).join(" ") }, this.gOverlay);
    }

    // routers
    const rc = h.routerClasses || {};
    for (const r of routers) {
      const p = this.pos(r);
      const classes = ["router"];
      if (!r.online) classes.push("offline");
      if (h.selectedRouter === r.id) classes.push("selected");
      if (h.endpoints && h.endpoints.includes(r.id)) classes.push("endpoint");
      if (rc[r.id]) classes.push(rc[r.id]);
      if (this.connectFrom === r.id) classes.push("connect-from");
      const g = svg("g", { class: classes.join(" "), transform: `translate(${p.x},${p.y})`, "data-router": r.id }, this.gRouters);
      const color = CONGESTION_COLORS[r.congestion] || CONGESTION_COLORS.Low;
      svg("circle", { class: "halo", r: R + 5, stroke: color, "stroke-dasharray": r.online ? null : "3 4" }, g);
      svg("circle", { class: "core", r: R }, g);
      svg("text", { class: "rid" }, g).textContent = r.id;
      svg("text", { class: "rname", y: R + 15 }, g).textContent = r.name.length > 16 ? r.name.slice(0, 15) + "…" : r.name;
      const bw = 40;
      svg("rect", { class: "qbar-bg", x: -bw / 2, y: R + 21, width: bw, height: 4, rx: 2 }, g);
      svg("rect", { class: "qbar", x: -bw / 2, y: R + 21, width: (bw * Math.min(100, r.utilization)) / 100, height: 4, rx: 2, fill: color }, g);
      if (r.occupancy > 0) {
        const badge = svg("g", { transform: `translate(${R - 2},${-R + 2})` }, g);
        svg("circle", { r: 9, fill: color, stroke: "#0b0d12", "stroke-width": 2 }, badge);
        svg("text", { "text-anchor": "middle", "dominant-baseline": "central", fill: "#0b0d12", "font-size": 10, "font-weight": 800 }, badge).textContent = r.occupancy;
      }
      if (h.labels && h.labels[r.id] !== undefined) {
        svg("text", { class: "dist", y: -R - 11 }, g).textContent = h.labels[r.id];
      }
      const title = svg("title", {}, g);
      title.textContent = `${r.id} · ${r.name}\n${r.online ? "online" : "OFFLINE"} · congestion ${r.congestion}\nbuffer ${r.occupancy}/${r.buffer_capacity} (${r.utilization}%) · rate ${r.processing_rate}/tick`;
    }

    // ghost line while connecting
    this.gGhost.replaceChildren();
    if (this.mode === "connect" && this.connectFrom && this.mouse && rm[this.connectFrom]) {
      const p = this.pos(rm[this.connectFrom]);
      svg("line", { class: "ghost-line", x1: p.x, y1: p.y, x2: this.mouse.x, y2: this.mouse.y }, this.gGhost);
    }
  }

  // Packet animation runs every frame (only when visible).
  _animate() {
    requestAnimationFrame(this._animate);
    if (!this.opts.showPackets || !this.container.offsetParent) return;
    const rm = this.routerMap();
    const t = visualTick();
    const flights = this.data.in_flight;
    const showLabels = this.opts.packetLabels && flights.length <= 14;
    this.gPackets.replaceChildren();
    for (const f of flights) {
      const a = rm[f.from], b = rm[f.to];
      if (!a || !b) continue;
      const pa = this.pos(a), pb = this.pos(b);
      const span = Math.max(1, f.arrive - f.depart);
      const k = Math.max(0, Math.min(1, (t - f.depart) / span));
      // keep the dot just outside the router circles
      const dx = pb.x - pa.x, dy = pb.y - pa.y;
      const len = Math.hypot(dx, dy) || 1;
      const inset = Math.min(R + 4, len / 3);
      const sx = pa.x + (dx / len) * inset, sy = pa.y + (dy / len) * inset;
      const ex = pb.x - (dx / len) * inset, ey = pb.y - (dy / len) * inset;
      const x = sx + (ex - sx) * k, y = sy + (ey - sy) * k;
      const g = svg("g", { class: "packet", transform: `translate(${x},${y})` }, this.gPackets);
      svg("circle", { r: f.priority === 0 ? 7 : 6, fill: PRIORITY_COLORS[f.priority_name] }, g);
      if (showLabels) svg("text", { x: 9, y: -7 }, g).textContent = f.id;
      svg("title", {}, g).textContent = `${f.id} (${f.priority_name}) ${f.from} → ${f.to}, destination ${f.destination}\narrives at t=${f.arrive}`;
    }
  }

  // ------------------------------------------------------------------ events
  toSvg(evt) {
    const pt = this.svg.createSVGPoint();
    pt.x = evt.clientX; pt.y = evt.clientY;
    const m = this.svg.getScreenCTM();
    if (!m) return { x: 0, y: 0 };
    const p = pt.matrixTransform(m.inverse());
    return { x: Math.round(p.x), y: Math.round(p.y) };
  }

  _bindEvents() {
    // Clicks are resolved from pointerdown/pointerup (not "click") because the
    // router elements are re-rendered on every simulation tick.
    let down = null;
    this.svg.addEventListener("pointerdown", (evt) => {
      if (evt.button !== 0) return;
      const rEl = evt.target.closest("[data-router]");
      const lEl = evt.target.closest("[data-link]");
      const p = this.toSvg(evt);
      down = {
        router: rEl ? rEl.getAttribute("data-router") : null,
        link: lEl ? lEl.getAttribute("data-link") : null,
        point: p, moved: false, startX: evt.clientX, startY: evt.clientY,
      };
      if (down.router && this.opts.draggable && this.mode === "select") {
        const r = this.routerMap()[down.router];
        down.drag = { ox: p.x - r.x, oy: p.y - r.y };
      }
      evt.preventDefault();
    });
    this.svg.addEventListener("pointermove", (evt) => {
      if (down && down.drag) {
        if (Math.abs(evt.clientX - down.startX) + Math.abs(evt.clientY - down.startY) > 3) down.moved = true;
        if (down.moved) {
          const p = this.toSvg(evt);
          this.dragPos = { id: down.router, x: clamp(p.x - down.drag.ox, 30, W - 30), y: clamp(p.y - down.drag.oy, 30, H - 50) };
          this.render();
        }
      } else if (this.mode === "connect" && this.connectFrom) {
        this.mouse = this.toSvg(evt);
        this.render();
      }
    });
    const finishDrag = () => {
      const { x, y } = this.dragPos;
      const id = this.dragPos.id;
      const r = this.routerMap()[id];
      if (r) { r.x = x; r.y = y; }
      this.dragPos = null;
      this.opts.onRouterMove?.(id, x, y);
      this.render();
    };
    this.svg.addEventListener("pointerleave", () => {
      if (down && down.moved && this.dragPos) finishDrag();
      down = null;
    });
    this.svg.addEventListener("pointerup", (evt) => {
      if (!down) return;
      const d = down;
      down = null;
      if (d.moved && this.dragPos) { finishDrag(); return; }
      this.dragPos = null;
      if (d.router) {
        const id = d.router;
        if (this.mode === "connect") {
          if (!this.connectFrom) { this.connectFrom = id; this.render(); }
          else if (this.connectFrom === id) { this.connectFrom = null; this.render(); }
          else {
            const from = this.connectFrom;
            this.connectFrom = null;
            this.mouse = null;
            this.opts.onConnect?.(from, id);
            this.render();
          }
          return;
        }
        this.opts.onRouterClick?.(id, evt);
      } else if (d.link) {
        this.opts.onLinkClick?.(d.link, evt);
      } else {
        if (this.mode === "connect") { this.connectFrom = null; this.render(); }
        this.opts.onCanvasClick?.(d.point, evt);
      }
    });
  }
}

function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function fmtLat(v) { return Number.isInteger(v) ? v : Number(v).toFixed(1); }

export { esc };
