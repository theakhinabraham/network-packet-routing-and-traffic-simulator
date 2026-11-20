// Step-by-step BFS / Dijkstra player. The steps come from the Python
// implementations (bfs.py / dijkstra.py record a snapshot after every
// dequeue / extract-min), so the animation shows exactly what the code did.

import { api } from "./api.js";
import { store } from "./store.js";
import { TopologyView } from "./topology.js";
import { esc, icon, icons, routerOptions, toast } from "./ui.js";

export function mountTraversal(el, { title = "Traversal Player" } = {}) {
  el.innerHTML = `
    <div class="card-head" style="flex-wrap:wrap">
      <h2>${icon("footprints")}${title}</h2>
      <div class="right toolbar">
        <select class="input" data-v="src" style="width:150px"></select>
        <span class="muted">→</span>
        <select class="input" data-v="dst" style="width:150px"></select>
        <div class="segmented" data-v="algo"><button data-a="bfs" class="active">BFS (Queue)</button><button data-a="dijkstra">Dijkstra (Heap)</button></div>
        <button class="btn primary sm" data-v="run">${icon("play")}Run</button>
      </div>
    </div>
    <div class="split" style="grid-template-columns:minmax(0,1fr) 360px;gap:0">
      <div style="border-right:1px solid var(--border-soft)"><div data-v="topo"></div></div>
      <div class="card-body trace-panel" data-v="panel"></div>
    </div>
    <div class="card-body" style="border-top:1px solid var(--border-soft)">
      <div class="row">
        <button class="btn sm icon" data-v="first" title="First">${icon("undo-2")}</button>
        <button class="btn sm icon" data-v="prev" title="Previous step">${icon("chevron-left")}</button>
        <button class="btn sm" data-v="play">${icon("play")}<span>Play</span></button>
        <button class="btn sm icon" data-v="next" title="Next step">${icon("chevron-right")}</button>
        <button class="btn sm icon" data-v="last" title="Final result">${icon("skip-forward")}</button>
        <input type="range" min="0" max="0" value="0" data-v="scrub" class="grow">
        <span class="mono small muted" data-v="pos" style="min-width:90px;text-align:right">—</span>
      </div>
    </div>`;
  icons(el);
  const q = (k) => el.querySelector(`[data-v="${k}"]`);
  const view = new TopologyView(q("topo"), { legend: false, showPackets: false });
  let algo = "bfs";
  let result = null;   // {bfs, dijkstra, source, destination}
  let idx = 0;
  let timer = null;
  let sig = "";

  q("algo").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    algo = b.dataset.a;
    q("algo").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
    if (result) { idx = 0; render(); }
  });
  q("run").addEventListener("click", run);
  q("first").addEventListener("click", () => go(0));
  q("prev").addEventListener("click", () => go(idx - 1));
  q("next").addEventListener("click", () => go(idx + 1));
  q("last").addEventListener("click", () => go(total()));
  q("scrub").addEventListener("input", () => go(Number(q("scrub").value)));
  q("play").addEventListener("click", () => (timer ? stop() : play()));

  function steps() { return result ? result[algo].steps : []; }
  function total() { return steps().length; }   // index == total -> final route

  async function run() {
    stop();
    const src = q("src").value, dst = q("dst").value;
    if (src === dst) { toast("Choose two different routers", "error"); return; }
    try {
      result = await api.get(`/api/routing/compare?source=${encodeURIComponent(src)}&destination=${encodeURIComponent(dst)}`);
      idx = 0;
      render();
      play();
    } catch (e) { toast(e.message, "error"); }
  }

  function play() {
    if (!result) { run(); return; }
    if (idx >= total()) idx = 0;
    q("play").querySelector("span").textContent = "Pause";
    timer = setInterval(() => {
      if (idx >= total()) { stop(); return; }
      go(idx + 1);
    }, 900);
  }
  function stop() {
    clearInterval(timer);
    timer = null;
    q("play").querySelector("span").textContent = "Play";
  }
  function go(i) {
    if (!result) return;
    idx = Math.max(0, Math.min(total(), i));
    render();
  }

  function render() {
    const snap = store.snap;
    if (snap) view.setData({ ...snap, in_flight: [] });
    if (!result) {
      view.setHighlight({});
      q("panel").innerHTML = `<p class="muted small" style="margin-top:0">Pick a source and destination, choose an algorithm and press <b>Run</b>.
        Each step shows the data structure exactly as the Python code held it after removing the next vertex.</p>
        <div class="note small"><b>BFS</b> uses the custom <b>Queue</b> and finds the path with the fewest links.<br><br>
        <b>Dijkstra</b> uses the custom <b>Binary-heap Priority Queue</b> keyed by distance and finds the lowest total latency.</div>`;
      q("pos").textContent = "—";
      return;
    }
    const st = steps();
    const r = result[algo];
    q("scrub").max = st.length;
    q("scrub").value = idx;
    q("pos").textContent = idx >= st.length ? `result (${st.length} steps)` : `step ${idx + 1} / ${st.length}`;
    const endpoints = [result.source, result.destination];

    if (idx >= st.length) {
      // final: route reconstruction
      view.setHighlight({
        endpoints,
        paths: r.found ? [{ path: r.path, cls: algo === "bfs" ? "path-b" : "path-a" }] : [],
        routerClasses: Object.fromEntries(r.visit_order.map((v) => [v, "visited"])),
        labels: algo === "dijkstra" && st.length ? fmtDist(st[st.length - 1].distances) : {},
      });
      q("panel").innerHTML = `
        <div class="section-title" style="margin-top:0">Route reconstruction</div>
        ${r.found ? `<p class="small">Follow the <b>parent</b> pointers from ${esc(result.destination)} back to ${esc(result.source)}, then reverse:</p>
          <div class="route" style="font-size:14px;color:var(--text);margin:8px 0">${r.path.map(esc).join(" → ")}</div>
          <dl class="kv"><dt>Hops (links)</dt><dd>${r.hops}</dd><dt>Total latency</dt><dd>${r.latency} ms</dd>
            <dt>Vertices ${algo === "bfs" ? "visited" : "settled"}</dt><dd>${r.visit_order.length}</dd></dl>`
          : `<p style="color:var(--danger)">Destination unreachable — the ${algo === "bfs" ? "queue" : "heap"} emptied without reaching it.</p>`}
        <div class="note small mt">${algo === "bfs"
          ? "BFS minimises the number of links. It ignores latency, so its route is not necessarily the fastest."
          : "Dijkstra minimises the sum of link latencies. Its route can use more hops than the BFS route."}</div>
        ${result.bfs.found && result.dijkstra.found ? `<div class="small muted mt">BFS: ${result.bfs.hops} hops / ${result.bfs.latency} ms · Dijkstra: ${result.dijkstra.hops} hops / ${result.dijkstra.latency} ms</div>` : ""}`;
      return;
    }

    const s = st[idx];
    if (algo === "bfs") {
      const tree = [];
      for (let k = 0; k <= idx; k++) for (const d of st[k].discovered) tree.push([st[k].current, d, "tree-edge"]);
      const cls = {};
      for (const v of s.visited) cls[v] = "visited";
      for (const v of s.queue) cls[v] = "frontier";
      cls[s.current] = "current";
      view.setHighlight({ endpoints, routerClasses: cls, edges: [...tree, ...s.explored.map(([a, b]) => [a, b, "trav-edge"])] });
      q("panel").innerHTML = `
        <div class="section-title" style="margin-top:0">Step ${idx + 1}: dequeue <span class="mono" style="color:var(--warning)">${esc(s.current)}</span></div>
        <div class="small muted">Examined ${s.explored.length} neighbour(s)${s.skipped.length ? `, skipped ${s.skipped.length} (inactive link / offline router)` : ""}.
          Newly discovered: <b style="color:var(--text)">${s.discovered.length ? s.discovered.map(esc).join(", ") : "none"}</b></div>
        <div class="section-title">Queue (front → back)</div>
        <div class="ds-line">${s.queue.length ? s.queue.map((v, i) => `<span class="chip" ${i === 0 ? 'style="border-color:var(--accent)"' : ""}>${esc(v)}</span>`).join('<span class="faint">←</span>') : '<span class="faint small">empty</span>'}</div>
        <div class="section-title">Visit order</div>
        <div class="ds-line">${s.visited.map((v) => `<span class="chip">${esc(v)}</span>`).join("")}</div>
        <div class="small faint">Green edges = BFS tree (parent pointers). Orange = edges examined in this step.</div>`;
    } else {
      const cls = {};
      for (const v of s.settled) cls[v] = "visited";
      for (const [v] of s.heap) if (!s.settled.includes(v)) cls[v] = "frontier";
      cls[s.current] = "current";
      view.setHighlight({
        endpoints, routerClasses: cls, labels: fmtDist(s.distances),
        edges: s.relaxed.filter((x) => x.improved).map((x) => [x.from, x.to, "trav-edge"]),
      });
      const rows = Object.entries(s.distances).map(([v, d]) => `<tr class="${s.settled.includes(v) ? "settled" : ""}"><td class="mono">${esc(v)}</td><td class="num mono ${d === null ? "inf" : ""}">${d === null ? "∞" : d}</td><td>${s.settled.includes(v) ? "settled" : ""}</td></tr>`).join("");
      q("panel").innerHTML = `
        <div class="section-title" style="margin-top:0">Step ${idx + 1}: extract-min <span class="mono" style="color:var(--warning)">${esc(s.current)}</span> (d = ${s.distance})</div>
        ${s.stale ? `<div class="note warn small">Stale heap entry — ${esc(s.current)} was already settled with a shorter distance, so it is skipped (lazy deletion).</div>` : `
        <div class="small muted">${s.relaxed.length ? s.relaxed.map((x) => `relax ${esc(x.from)}→${esc(x.to)}: ${x.old === null ? "∞" : x.old} → ${x.new} ${x.improved ? '<b style="color:var(--success)">improved</b>' : "(no change)"}`).join("<br>") : "No edges relaxed."}</div>`}
        <div class="section-title">Min-heap (array order) [vertex, distance]</div>
        <div class="ds-line">${s.heap.length ? s.heap.map(([v, d], i) => `<span class="chip" ${i === 0 ? 'style="border-color:var(--accent)"' : ""}>${esc(v)}:${d}</span>`).join("") : '<span class="faint small">empty</span>'}</div>
        <div class="section-title">Distance table</div>
        <table class="trace-table"><thead><tr><th>Vertex</th><th class="num">dist</th><th></th></tr></thead><tbody>${rows}</tbody></table>`;
    }
  }

  return {
    update(snap) {
      const s = snap.routers.map((r) => r.id + r.online).join() + snap.links.map((l) => l.id + l.active + l.latency).join();
      if (s !== sig) {
        const src = q("src").value || "R1";
        const dst = q("dst").value || (snap.routers.find((r) => r.id === "R4") ? "R4" : snap.routers[snap.routers.length - 1]?.id);
        q("src").innerHTML = routerOptions(snap.routers, src);
        q("dst").innerHTML = routerOptions(snap.routers, dst);
        if (sig && result) { result = null; stop(); }   // topology changed: old trace is stale
        sig = s;
        render();
      } else if (!result) {
        view.setData({ ...snap, in_flight: [] });
      }
    },
    setEndpoints(src, dst) { q("src").value = src; q("dst").value = dst; },
  };
}

function fmtDist(distances) {
  const out = {};
  for (const [v, d] of Object.entries(distances || {})) out[v] = d === null ? "∞" : d;
  return out;
}
