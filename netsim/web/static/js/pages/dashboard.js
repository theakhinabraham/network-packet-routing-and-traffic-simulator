import { openPacket, openRouter } from "../details.js";
import { onLogs, store } from "../store.js";
import { TopologyView } from "../topology.js";
import { emptyState, icon, icons, logItem } from "../ui.js";
import { mountGenerator, mountMetrics, mountRoutePreview, overviewStats, packetTable, routerTable } from "../widgets.js";

let view, gen, preview, metrics, els, compare = null;

export default {
  id: "dashboard",
  title: "Dashboard",
  sub: "Live overview of the simulated network",

  mount(el) {
    el.innerHTML = `
      <div class="stats" data-d="stats"></div>
      <div class="dash-main">
        <div class="card fill">
          <div class="card-head"><h2>${icon("network")}Network Topology</h2>
            <span class="sub" data-d="topo-sub"></span>
            <div class="right"><a class="btn sm" href="#topology">${icon("pencil")}Edit</a></div></div>
          <div data-d="topo"></div>
        </div>
        <div class="side-stack">
          <div class="card" data-d="gen"></div>
          <div class="card" data-d="preview"></div>
        </div>
      </div>
      <div class="card mt" data-d="metrics"></div>
      <div class="three mt">
        <div class="card"><div class="card-head"><h2>${icon("router")}Router Monitor</h2><div class="right"><a href="#routers" class="small">All →</a></div></div>
          <div class="card-body tight" data-d="routers" style="max-height:360px;overflow:auto"></div></div>
        <div class="card"><div class="card-head"><h2>${icon("package")}Packet Monitor</h2><span class="sub">latest 10</span><div class="right"><a href="#packets" class="small">All →</a></div></div>
          <div class="card-body tight" data-d="packets" style="max-height:360px;overflow:auto"></div></div>
        <div class="card"><div class="card-head"><h2>${icon("scroll-text")}Activity Log</h2><span class="sub">Linked List</span><div class="right"><a href="#logs" class="small">All →</a></div></div>
          <div class="card-body tight" style="max-height:360px;overflow:auto"><ul class="log-list" data-d="log"></ul></div></div>
      </div>`;
    icons(el);
    els = Object.fromEntries([...el.querySelectorAll("[data-d]")].map((n) => [n.dataset.d, n]));

    view = new TopologyView(els.topo, { onRouterClick: (id) => openRouter(id) });
    preview = mountRoutePreview(els.preview, {
      onResult: (res) => { compare = res; highlight(); },
    });
    gen = mountGenerator(els.gen, { onEndpoints: (s, d) => preview.set(s, d) });
    metrics = mountMetrics(els.metrics);

    els.routers.addEventListener("click", (e) => { const tr = e.target.closest("[data-router]"); if (tr) openRouter(tr.dataset.router); });
    els.packets.addEventListener("click", (e) => { const tr = e.target.closest("[data-packet]"); if (tr) openPacket(tr.dataset.packet); });

    onLogs((events, fresh) => {
      const freshIds = new Set(fresh.map((f) => f.seq));
      els.log.innerHTML = events.length ? events.slice(0, 40).map((ev) => logItem(ev, freshIds.has(ev.seq))).join("") : `<li style="display:block">${emptyState("No events yet")}</li>`;
      icons(els.log);
    });
  },

  update(snap) {
    els.stats.innerHTML = overviewStats(snap.metrics);
    icons(els.stats);
    els["topo-sub"].textContent = `${snap.routers.length} routers · ${snap.metrics.active_links}/${snap.links.length} links active · routing: ${snap.settings.algorithm === "bfs" ? "BFS" : "Dijkstra"}`;
    view.setData(snap);
    gen.update(snap);
    preview.update(snap);
    metrics.update(snap);
    if (!els.routers.matches(":hover")) els.routers.innerHTML = routerTable(snap, { compact: true });
    if (!els.packets.matches(":hover")) {
      els.packets.innerHTML = packetTable(snap.recent_packets, { compact: true });
      icons(els.packets);
    }
  },
};

function highlight() {
  if (!compare) { view.setHighlight({}); return; }
  const used = compare.used;
  const other = used === "bfs" ? "dijkstra" : "bfs";
  const paths = [];
  if (compare[used]?.found) paths.push({ path: compare[used].path, cls: used === "bfs" ? "path-b" : "path-a" });
  if (compare[other]?.found) paths.push({ path: compare[other].path, cls: other === "bfs" ? "path-b" : "path-a" });
  view.setHighlight({ paths, endpoints: [compare.source, compare.destination] });
}

export { store };
