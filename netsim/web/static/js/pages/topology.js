import { api } from "../api.js";
import { bindRouterForm, routerDetailBody } from "../details.js";
import { action, store } from "../store.js";
import { TopologyView } from "../topology.js";
import { emptyState, esc, icon, icons, toast } from "../ui.js";

const LS_KEY = "netsim.network";
let view, els;
let mode = "select";
let selected = null;   // {type:'router'|'link', id}
const defaults = { latency: 5, bandwidth: 100, buffer_capacity: 6, processing_rate: 1 };

const HINTS = {
  select: "Drag routers to move them · click a router or link to edit it",
  add: "Click on an empty spot to place a new router",
  connect: "Click a router, then a second router to connect them",
  delete: "Click a router or link to remove it",
};

export default {
  id: "topology",
  title: "Network Topology",
  sub: "Build and edit the network graph (routers = vertices, links = weighted edges)",

  mount(el) {
    el.innerHTML = `
      <div class="split">
        <div class="card">
          <div class="card-head">
            <div class="toolbar" data-t="modes">
              <button class="btn sm tool" data-mode="select">${icon("mouse-pointer-2")}Select / move</button>
              <button class="btn sm tool" data-mode="add">${icon("circle-plus")}Add router</button>
              <button class="btn sm tool" data-mode="connect">${icon("cable")}Connect</button>
              <button class="btn sm tool" data-mode="delete">${icon("trash-2")}Delete</button>
            </div>
            <div class="right toolbar">
              <button class="btn sm" data-t="save" title="Save to saved/network.json and browser LocalStorage">${icon("save")}Save</button>
              <button class="btn sm" data-t="load" title="Load the saved network">${icon("folder-open")}Load</button>
              <button class="btn sm icon" data-t="export" title="Export JSON">${icon("download")}</button>
              <button class="btn sm icon" data-t="import" title="Import JSON">${icon("upload")}</button>
              <input type="file" accept="application/json,.json" data-t="file" hidden>
              <span class="sep"></span>
              <button class="btn sm danger" data-t="reset" title="Restore the default 8-router demo network">${icon("rotate-ccw")}Default network</button>
            </div>
          </div>
          <div data-t="topo"></div>
        </div>
        <div class="card" data-t="inspector"></div>
      </div>
      <div class="card mt">
        <div class="card-head"><h2>${icon("cable")}Links (graph edges)</h2><span class="sub">each undirected link is stored once and referenced from both routers' adjacency lists</span></div>
        <div class="card-body tight" data-t="links"></div>
      </div>`;
    icons(el);
    els = Object.fromEntries([...el.querySelectorAll("[data-t]")].map((n) => [n.dataset.t, n]));

    view = new TopologyView(els.topo, {
      draggable: true,
      onRouterMove: (id, x, y) => action(`/api/routers/${encodeURIComponent(id)}`, { x, y }, "patch"),
      onRouterClick: async (id) => {
        if (mode === "delete") {
          if (confirm(`Remove router ${id} and all of its links?`)) {
            await action(`/api/routers/${encodeURIComponent(id)}`, undefined, "del");
            if (selected?.id === id) selected = null;
          }
          return;
        }
        selected = { type: "router", id };
        renderInspector(true);
      },
      onLinkClick: async (id) => {
        if (mode === "delete") {
          if (confirm(`Remove link ${id}?`)) {
            await action(`/api/links/${encodeURIComponent(id)}`, undefined, "del");
            if (selected?.id === id) selected = null;
          }
          return;
        }
        selected = { type: "link", id };
        renderInspector(true);
      },
      onCanvasClick: async (p) => {
        if (mode === "add") {
          const res = await action("/api/routers", { x: p.x, y: p.y, buffer_capacity: defaults.buffer_capacity, processing_rate: defaults.processing_rate });
          if (res) { selected = { type: "router", id: res.router_id }; toast(`Router ${res.router_id} added`, "success"); renderInspector(true); }
        } else if (mode === "select") {
          selected = null;
          renderInspector(true);
        }
      },
      onConnect: async (a, b) => {
        const res = await action("/api/links", { source: a, target: b, latency: defaults.latency, bandwidth: defaults.bandwidth });
        if (res) { selected = { type: "link", id: res.link_id }; toast(`Link ${a} ↔ ${b} added`, "success"); renderInspector(true); }
      },
    });
    setMode("select");

    els.modes.addEventListener("click", (e) => { const b = e.target.closest("[data-mode]"); if (b) setMode(b.dataset.mode); });
    els.save.addEventListener("click", async () => {
      const res = await action("/api/topology/save", {});
      if (res) {
        try { localStorage.setItem(LS_KEY, JSON.stringify(await api.get("/api/topology/export"))); } catch { /* storage unavailable */ }
        toast("Network saved (saved/network.json + browser storage)", "success");
      }
    });
    els.load.addEventListener("click", async () => {
      if (!confirm("Load the saved network? The current simulation will be reset.")) return;
      try {
        const snap = await api.post("/api/topology/load", {});
        (await import("../store.js")).apply(snap);
        toast("Saved network loaded", "success");
      } catch (e) {
        let local = null;
        try { local = JSON.parse(localStorage.getItem(LS_KEY) || "null"); } catch { local = null; }
        if (local && (await action("/api/topology/import", local))) toast("Loaded the copy from browser storage", "success");
        else toast(e.message, "error");
      }
      selected = null;
      renderInspector(true);
    });
    els.export.addEventListener("click", async () => {
      const doc = await api.get("/api/topology/export");
      const blob = new Blob([JSON.stringify(doc, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "network.json";
      a.click();
      URL.revokeObjectURL(a.href);
    });
    els.import.addEventListener("click", () => els.file.click());
    els.file.addEventListener("change", async () => {
      const f = els.file.files[0];
      if (!f) return;
      try {
        const doc = JSON.parse(await f.text());
        if (await action("/api/topology/import", doc)) toast(`Imported ${f.name}`, "success");
      } catch (e) {
        toast(`Invalid JSON: ${e.message}`, "error");
      }
      els.file.value = "";
      selected = null;
      renderInspector(true);
    });
    els.reset.addEventListener("click", async () => {
      if (!confirm("Restore the default demo network? The current topology and simulation will be replaced.")) return;
      if (await action("/api/topology/reset", {})) toast("Default network restored", "success");
      selected = null;
      renderInspector(true);
    });
    els.links.addEventListener("click", async (e) => {
      const b = e.target.closest("[data-link-act]");
      const tr = e.target.closest("[data-link]");
      if (!tr) return;
      const id = tr.dataset.link;
      if (b?.dataset.linkAct === "toggle") {
        const l = store.snap.links.find((x) => x.id === id);
        await action(`/api/links/${encodeURIComponent(id)}`, { active: !l.active }, "patch");
      } else if (b?.dataset.linkAct === "delete") {
        if (confirm(`Remove link ${id}?`)) await action(`/api/links/${encodeURIComponent(id)}`, undefined, "del");
      } else {
        selected = { type: "link", id };
        renderInspector(true);
      }
    });
  },

  update(snap) {
    view.setData(snap);
    if (selected && !(selected.type === "router" ? snap.routers : snap.links).some((x) => x.id === selected.id)) selected = null;
    view.setHighlight({ selectedRouter: selected?.type === "router" ? selected.id : null, selectedLink: selected?.type === "link" ? selected.id : null });
    renderInspector(false);
    renderLinks(snap);
  },
};

function setMode(m) {
  mode = m;
  view.setMode(m);
  view.setHint(HINTS[m]);
  els.modes.querySelectorAll("[data-mode]").forEach((b) => b.classList.toggle("active", b.dataset.mode === m));
}

function renderInspector(force) {
  const box = els.inspector;
  if (!force && box.contains(document.activeElement) && document.activeElement.matches("input,select")) return;
  if (!force && box.matches(":hover")) return;   // don't replace buttons under the pointer
  const snap = store.snap;
  if (!snap) return;
  view.setHighlight({ selectedRouter: selected?.type === "router" ? selected.id : null, selectedLink: selected?.type === "link" ? selected.id : null });

  if (selected?.type === "router") {
    const r = snap.routers.find((x) => x.id === selected.id);
    if (!r) return;
    box.innerHTML = `<div class="card-head"><h2>${icon("router")}<span class="mono">${esc(r.id)}</span></h2><span class="sub">${esc(r.name)}</span>
      <div class="right"><button class="btn ghost sm icon" data-x>${icon("x")}</button></div></div>
      <div class="card-body">${routerDetailBody(r)}</div>`;
    bindRouterForm(box, r, (what) => { if (what === "deleted") { selected = null; renderInspector(true); } });
  } else if (selected?.type === "link") {
    const l = snap.links.find((x) => x.id === selected.id);
    if (!l) return;
    box.innerHTML = `<div class="card-head"><h2>${icon("cable")}Link <span class="mono">${esc(l.id)}</span></h2><span class="sub mono">${esc(l.source)} ↔ ${esc(l.target)}</span>
      <div class="right"><button class="btn ghost sm icon" data-x>${icon("x")}</button></div></div>
      <div class="card-body">
        <div class="row wrap" style="margin-bottom:12px">${l.active ? `<span class="badge s-Delivered">Active</span>` : `<span class="badge c-Offline">Inactive</span>`}
          <span class="chip">${l.packets_carried} packets carried</span>${l.busy.length ? `<span class="chip">transmitting ${esc(l.busy.join(", "))}</span>` : ""}</div>
        <div class="form-grid">
          <div class="field"><label>Latency (ms)</label><input class="input" type="number" min="1" max="500" step="1" name="latency" value="${l.latency}"><span class="help">edge weight for Dijkstra</span></div>
          <div class="field"><label>Bandwidth (Mbps)</label><input class="input" type="number" min="1" max="10000" name="bandwidth" value="${l.bandwidth}"><span class="help">sets serialization delay</span></div>
        </div>
        <div class="btn-row" style="margin-top:12px">
          <button class="btn primary" data-a="save">${icon("check")}Apply</button>
          <button class="btn ${l.active ? "warning" : "success"}" data-a="toggle">${icon(l.active ? "zap-off" : "zap")}${l.active ? "Deactivate" : "Activate"}</button>
          <button class="btn danger" data-a="delete">${icon("unplug")}Disconnect</button>
        </div>
        <div class="note small mt">Serialization delay = ⌈payload × 8 / bandwidth⌉ ticks (min 1). A packet occupies the link's transmitter
          for that time; the link is full-duplex (each direction has its own transmitter).</div>
      </div>`;
    icons(box);
    box.querySelector('[data-a="save"]').addEventListener("click", async () => {
      const latency = Number(box.querySelector('[name="latency"]').value);
      const bandwidth = Number(box.querySelector('[name="bandwidth"]').value);
      if (await action(`/api/links/${encodeURIComponent(l.id)}`, { latency, bandwidth }, "patch")) toast(`${l.id} updated`, "success");
      renderInspector(true);
    });
    box.querySelector('[data-a="toggle"]').addEventListener("click", async () => { await action(`/api/links/${encodeURIComponent(l.id)}`, { active: !l.active }, "patch"); renderInspector(true); });
    box.querySelector('[data-a="delete"]').addEventListener("click", async () => {
      if (!confirm(`Remove link ${l.id}?`)) return;
      await action(`/api/links/${encodeURIComponent(l.id)}`, undefined, "del");
      selected = null;
      renderInspector(true);
    });
  } else {
    box.innerHTML = `<div class="card-head"><h2>${icon("info")}Inspector</h2></div>
      <div class="card-body">
        <p class="muted small" style="margin-top:0">Select a router or link to edit it. Use the toolbar to add routers, connect them or delete elements. Changes apply instantly, even while the simulation runs.</p>
        <dl class="kv"><dt>Routers (V)</dt><dd>${snap.routers.length}</dd><dt>Links (E)</dt><dd>${snap.links.length}</dd>
          <dt>Active links</dt><dd>${snap.metrics.active_links}</dd><dt>Offline routers</dt><dd>${snap.routers.filter((r) => !r.online).length}</dd></dl>
        <div class="section-title">Defaults for new elements</div>
        <div class="form-grid" data-defaults>
          <div class="field"><label>Link latency (ms)</label><input class="input" type="number" min="1" name="latency" value="${defaults.latency}"></div>
          <div class="field"><label>Link bandwidth</label><input class="input" type="number" min="1" name="bandwidth" value="${defaults.bandwidth}"></div>
          <div class="field"><label>Router buffer</label><input class="input" type="number" min="1" name="buffer_capacity" value="${defaults.buffer_capacity}"></div>
          <div class="field"><label>Processing rate</label><input class="input" type="number" min="1" name="processing_rate" value="${defaults.processing_rate}"></div>
        </div>
        <div class="note small mt">Inactive links (dashed) are ignored by BFS and Dijkstra. Offline routers drop every packet they hold and are skipped by routing.</div>
      </div>`;
    icons(box);
    box.querySelectorAll("[data-defaults] input").forEach((i) => i.addEventListener("change", () => { defaults[i.name] = Math.max(1, Number(i.value) || 1); }));
  }
  box.querySelector("[data-x]")?.addEventListener("click", () => { selected = null; renderInspector(true); });
}

function renderLinks(snap) {
  if (els.links.matches(":hover")) return;
  if (!snap.links.length) { els.links.innerHTML = emptyState("No links", "cable"); icons(els.links); return; }
  els.links.innerHTML = `<div class="table-wrap"><table><thead><tr><th>ID</th><th>Endpoints</th><th class="num">Latency</th><th class="num">Bandwidth</th>
    <th>Status</th><th class="num">Packets carried</th><th></th></tr></thead><tbody>
    ${snap.links.map((l) => `<tr class="clickable ${selected?.id === l.id ? "selected" : ""}" data-link="${esc(l.id)}">
      <td class="mono"><b>${esc(l.id)}</b></td><td class="mono">${esc(l.source)} ↔ ${esc(l.target)}</td>
      <td class="num mono">${l.latency} ms</td><td class="num mono">${l.bandwidth} Mbps</td>
      <td>${l.active ? `<span class="badge s-Delivered">Active</span>` : `<span class="badge c-Offline">Inactive</span>`}</td>
      <td class="num">${l.packets_carried}</td>
      <td style="text-align:right;white-space:nowrap"><button class="btn sm" data-link-act="toggle">${l.active ? "Deactivate" : "Activate"}</button>
        <button class="btn sm ghost icon" data-link-act="delete" title="Disconnect">${icon("trash-2")}</button></td></tr>`).join("")}
    </tbody></table></div>`;
  icons(els.links);
}
