import { api } from "../api.js";
import { action, store } from "../store.js";
import { TopologyView } from "../topology.js";
import { mountTraversal } from "../traversal.js";
import { esc, icon, icons, routerOptions, toast } from "../ui.js";

let els, view, player, result = null, sig = "";

export default {
  id: "routing",
  title: "Routing Algorithms",
  sub: "Compare BFS (fewest hops) with Dijkstra (lowest latency) on the current network",

  mount(el) {
    el.innerHTML = `
      <div class="card">
        <div class="card-head" style="flex-wrap:wrap">
          <h2>${icon("git-compare")}Route comparison</h2>
          <div class="right toolbar">
            <select class="input" data-g="src" style="width:170px"></select><span class="muted">→</span>
            <select class="input" data-g="dst" style="width:170px"></select>
            <button class="btn primary sm" data-g="go">${icon("route")}Compare</button>
          </div>
        </div>
        <div class="split" style="grid-template-columns:minmax(0,1fr) 380px;gap:0">
          <div style="border-right:1px solid var(--border-soft)"><div data-g="topo"></div></div>
          <div class="card-body" data-g="cards"></div>
        </div>
      </div>
      <div class="card mt" data-g="player"></div>`;
    icons(el);
    els = Object.fromEntries([...el.querySelectorAll("[data-g]")].map((n) => [n.dataset.g, n]));
    view = new TopologyView(els.topo, { legend: false, showPackets: false });
    player = mountTraversal(els.player, { title: "Step-by-step traversal" });
    els.go.addEventListener("click", compare);
    els.src.addEventListener("change", compare);
    els.dst.addEventListener("change", compare);
    els.cards.addEventListener("click", async (e) => {
      const b = e.target.closest("[data-use]");
      if (b && (await action("/api/settings", { algorithm: b.dataset.use }, "patch"))) {
        toast(`New packets will be routed with ${b.dataset.use === "bfs" ? "BFS" : "Dijkstra"}`, "success");
        compare();
      }
    });
  },

  update(snap) {
    const s = snap.routers.map((r) => r.id + r.online + r.name).join() + snap.links.map((l) => l.id + l.active + l.latency).join() + snap.settings.algorithm;
    view.setData({ ...snap, in_flight: [] });
    player.update(snap);
    if (s !== sig) {
      const first = !sig;
      sig = s;
      const src = els.src.value || "R1";
      const dst = els.dst.value || (snap.routers.find((r) => r.id === "R4") ? "R4" : snap.routers[snap.routers.length - 1]?.id);
      els.src.innerHTML = routerOptions(snap.routers, src);
      els.dst.innerHTML = routerOptions(snap.routers, dst);
      if (first || result) compare();
    }
  },
};

async function compare() {
  const src = els.src.value, dst = els.dst.value;
  if (!src || !dst) return;
  if (src === dst) { els.cards.innerHTML = `<div class="empty">Choose two different routers</div>`; view.setHighlight({}); return; }
  try {
    result = await api.get(`/api/routing/compare?source=${encodeURIComponent(src)}&destination=${encodeURIComponent(dst)}`);
  } catch (e) { toast(e.message, "error"); return; }
  player.setEndpoints(src, dst);
  const paths = [];
  if (result.dijkstra.found) paths.push({ path: result.dijkstra.path, cls: "path-a" });
  if (result.bfs.found) paths.push({ path: result.bfs.path, cls: "path-b" });
  view.setHighlight({ paths, endpoints: [src, dst] });

  const card = (key, name, swatch, what) => {
    const r = result[key];
    const used = result.used === key;
    return `<div class="algo-card ${used ? "used" : ""}" style="margin-bottom:12px">
      <h3><span class="swatch" style="background:${swatch}${key === "bfs" ? ";background:repeating-linear-gradient(90deg,var(--warning) 0 3px,transparent 3px 7px)" : ""}"></span>${name}
        ${used ? `<span class="badge used" style="margin-left:auto">${icon("check")}used by simulation</span>`
          : `<button class="btn sm" style="margin-left:auto" data-use="${key}">Use for simulation</button>`}</h3>
      <div class="small muted">${what}</div>
      ${r.found ? `<div class="path">${r.path.map(esc).join(" → ")}</div>
        <div class="figures"><div><span>Hops</span><b>${r.hops}</b></div><div><span>Total latency</span><b>${r.latency} ms</b></div>
          <div><span>${key === "bfs" ? "Visited" : "Settled"}</span><b>${r.visit_order.length}</b></div><div><span>Steps</span><b>${r.steps.length}</b></div></div>`
        : `<div class="path" style="color:var(--danger)">No route — destination unreachable</div>`}
    </div>`;
  };
  const b = result.bfs, d = result.dijkstra;
  let verdict = "";
  if (b.found && d.found) {
    if (b.latency === d.latency && b.hops === d.hops) verdict = "Both algorithms found routes with the same hop count and latency.";
    else verdict = `BFS uses ${b.hops} hops but ${b.latency} ms; Dijkstra uses ${d.hops} hops and only ${d.latency} ms. `
      + (d.latency < b.latency ? `Dijkstra's route is ${Math.round((1 - d.latency / b.latency) * 100)}% faster.` : "");
  }
  els.cards.innerHTML =
    card("dijkstra", "Dijkstra", "var(--accent)", "Binary-heap priority queue keyed by distance · weight = latency · O((V+E) log V)") +
    card("bfs", "Breadth-First Search", "var(--warning)", "FIFO queue · counts links, ignores latency · O(V+E)") +
    (verdict ? `<div class="note small">${esc(verdict)}</div>` : "") +
    `<div class="small faint mt">Inactive links and offline routers are excluded from both searches. Packets already in the network keep their route; the choice applies to new packets.</div>`;
  icons(els.cards);
}

export { store };
