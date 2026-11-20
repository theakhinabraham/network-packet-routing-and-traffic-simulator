// Widgets shared by several pages: packet generator, route preview,
// router table, recent-packets table and the metrics panel.

import { api } from "./api.js";
import { LineChart, hbars, segBar } from "./charts.js";
import { action, store } from "./store.js";
import {
  CONGESTION_COLORS, PRIORITIES, congestionBadge, debounce, emptyState, esc, fmt, icon, icons,
  meter, priorityBadge, routeHtml, routerOptions, statusBadge, toast,
} from "./ui.js";

// ------------------------------------------------------------ generator
export function mountGenerator(el, { onEndpoints } = {}) {
  el.innerHTML = `
    <div class="card-head"><h2>${icon("send")}Packet Generator</h2></div>
    <div class="card-body">
      <div class="form-grid">
        <div class="field"><label>Source</label><select class="input" data-g="source"></select></div>
        <div class="field"><label>Destination</label><select class="input" data-g="destination"></select></div>
        <div class="field"><label>Priority</label><select class="input" data-g="priority">
          ${PRIORITIES.map((p) => `<option ${p === "Normal" ? "selected" : ""}>${p}</option>`).join("")}</select></div>
        <div class="field"><label>Payload (KB)</label><select class="input" data-g="payload">
          ${[1, 4, 16, 64, 128].map((p) => `<option value="${p}" ${p === 4 ? "selected" : ""}>${p} KB</option>`).join("")}</select></div>
        <div class="field full"><label>Burst</label>
          <div class="segmented" data-g="count">${[1, 5, 10].map((n) => `<button data-n="${n}" class="${n === 1 ? "active" : ""}">${n} packet${n > 1 ? "s" : ""}</button>`).join("")}</div>
        </div>
      </div>
      <div class="btn-row" style="margin-top:12px">
        <button class="btn primary grow" data-g="go">${icon("send")}Generate packet</button>
        <button class="btn icon" data-g="swap" title="Swap source and destination">${icon("arrow-left-right")}</button>
      </div>
      <div class="section-title">Automatic traffic</div>
      <label class="toggle"><input type="checkbox" data-g="auto"><span class="track"></span>Generate packets while running</label>
      <div class="field" style="margin-top:10px">
        <label>Rate: <b data-g="rate-val" style="color:var(--text)"></b> packets / tick</label>
        <input type="range" min="0.1" max="4" step="0.1" data-g="rate">
      </div>
    </div>`;
  const q = (k) => el.querySelector(`[data-g="${k}"]`);
  let count = 1;
  let routerSig = "";
  icons(el);

  const emit = () => onEndpoints?.(q("source").value, q("destination").value);

  q("count").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    count = Number(b.dataset.n);
    q("count").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
  });
  q("source").addEventListener("change", emit);
  q("destination").addEventListener("change", emit);
  q("swap").addEventListener("click", () => {
    const s = q("source").value;
    q("source").value = q("destination").value;
    q("destination").value = s;
    emit();
  });
  q("go").addEventListener("click", async () => {
    const src = q("source").value, dst = q("destination").value;
    if (src === dst) { toast("Source and destination must be different", "error"); return; }
    const res = await action("/api/packets", {
      source: src, destination: dst, priority: q("priority").value,
      payload_kb: Number(q("payload").value), count,
    });
    if (res && res.created) {
      const ids = res.created.map((p) => p.id);
      const dropped = res.created.filter((p) => p.status === "Dropped");
      if (dropped.length) toast(`${dropped.length} of ${ids.length} dropped at creation: ${dropped[0].drop_reason}`, "error");
      else toast(`${ids.length > 1 ? ids[0] + "…" + ids[ids.length - 1] : ids[0]} queued at ${src}${res.state === "Running" ? "" : " — press Start or Step"}`, "success");
    }
  });
  q("auto").addEventListener("change", () => action("/api/settings", { auto_generate: q("auto").checked }, "patch"));
  q("rate").addEventListener("input", () => { q("rate-val").textContent = Number(q("rate").value).toFixed(1); });
  q("rate").addEventListener("change", () => action("/api/settings", { generation_rate: Number(q("rate").value) }, "patch"));

  return {
    update(snap) {
      const sig = snap.routers.map((r) => r.id + r.name + r.online).join("|");
      if (sig !== routerSig) {
        routerSig = sig;
        const src = q("source").value || snap.routers[0]?.id;
        let dst = q("destination").value;
        if (!dst || !snap.routers.find((r) => r.id === dst)) {
          dst = snap.routers.find((r) => r.id === "R4")?.id || snap.routers[snap.routers.length - 1]?.id;
        }
        q("source").innerHTML = routerOptions(snap.routers, src);
        q("destination").innerHTML = routerOptions(snap.routers, dst);
        emit();
      }
      q("auto").checked = snap.settings.auto_generate;
      if (document.activeElement !== q("rate")) {
        q("rate").value = snap.settings.generation_rate;
        q("rate-val").textContent = Number(snap.settings.generation_rate).toFixed(1);
      }
    },
    endpoints: () => [q("source").value, q("destination").value],
  };
}

// --------------------------------------------------------- route preview
export function mountRoutePreview(el, { onResult } = {}) {
  el.innerHTML = `
    <div class="card-head"><h2>${icon("route")}Route Preview</h2><div class="right"><a href="#routing" class="small">Compare in detail →</a></div></div>
    <div class="card-body" data-r="body">${emptyState("Choose a source and destination")}</div>`;
  icons(el);
  const body = el.querySelector('[data-r="body"]');
  let last = { src: null, dst: null, sig: "" };

  const load = debounce(async (src, dst, used) => {
    if (!src || !dst || src === dst) {
      body.innerHTML = emptyState("Choose two different routers", "route");
      icons(body);
      onResult?.(null);
      return;
    }
    try {
      const res = await api.get(`/api/routing/compare?source=${encodeURIComponent(src)}&destination=${encodeURIComponent(dst)}`);
      const row = (key, name, swatch) => {
        const r = res[key];
        const isUsed = res.used === key;
        return `<div class="algo-card ${isUsed ? "used" : ""}" style="padding:10px 12px;margin-bottom:8px">
          <div class="row"><span class="swatch" style="background:${swatch}"></span><b>${name}</b>
            ${isUsed ? `<span class="badge used" style="margin-left:auto">used by simulation</span>` : ""}</div>
          ${r.found ? `<div class="route" style="margin:6px 0 4px;color:var(--text)">${r.path.map(esc).join(" → ")}</div>
            <div class="small muted">${r.hops} hops · ${fmt.ms(r.latency)} total latency</div>`
            : `<div class="small" style="color:var(--danger);margin-top:6px">No route — destination unreachable</div>`}
        </div>`;
      };
      body.innerHTML = row("dijkstra", "Dijkstra · min latency", "var(--accent)") + row("bfs", "BFS · fewest hops", "var(--warning)") +
        `<div class="small faint">Offline routers and inactive links are excluded.</div>`;
      onResult?.(res);
    } catch (e) {
      body.innerHTML = `<div class="small" style="color:var(--danger)">${esc(e.message)}</div>`;
    }
  }, 120);

  return {
    set(src, dst) {
      last.src = src; last.dst = dst;
      load(src, dst);
    },
    update(snap) {
      // recompute when the topology (links / router status) changes
      const sig = snap.links.map((l) => `${l.id}${l.active}${l.latency}`).join() + snap.routers.map((r) => r.id + r.online).join() + snap.settings.algorithm;
      if (sig !== last.sig) { last.sig = sig; if (last.src) load(last.src, last.dst); }
    },
  };
}

// --------------------------------------------------------- router table
export function routerTable(snap, { compact = false } = {}) {
  if (!snap.routers.length) return emptyState("No routers", "router");
  return `<div class="table-wrap"><table>
    <thead><tr><th>Router</th><th class="num">Queue</th><th>Utilization</th><th>Congestion</th>
      ${compact ? "" : `<th class="num">Received</th><th class="num">Forwarded</th><th class="num">Delivered</th><th class="num">Dropped</th>`}
      <th class="num">Throughput</th>${compact ? "" : "<th>Status</th>"}</tr></thead>
    <tbody>${snap.routers.map((r) => `
      <tr class="clickable" data-router="${esc(r.id)}">
        <td><b>${esc(r.id)}</b>${compact ? "" : ` <span class="muted small">${esc(r.name)}</span>`}</td>
        <td class="num mono">${r.occupancy}/${r.buffer_capacity}</td>
        <td style="min-width:90px">${meter(r.utilization, r.congestion)}</td>
        <td>${congestionBadge(r.congestion)}</td>
        ${compact ? "" : `<td class="num">${r.received}</td><td class="num">${r.forwarded}</td><td class="num">${r.delivered}</td><td class="num">${r.dropped}</td>`}
        <td class="num mono" title="packets forwarded per tick">${r.throughput}</td>
        ${compact ? "" : `<td>${r.online ? `<span class="badge s-Delivered">Online</span>` : `<span class="badge c-Offline">Offline</span>`}</td>`}
      </tr>`).join("")}</tbody></table></div>`;
}

// --------------------------------------------------------- packet table
export function packetTable(packets, { compact = false } = {}) {
  if (!packets.length) return emptyState("No packets yet — generate one", "package");
  return `<div class="table-wrap"><table>
    <thead><tr><th>ID</th>${compact ? "" : "<th>Src → Dst</th>"}<th>Priority</th><th>Status</th><th>Route</th>
      <th class="num">Hops</th><th class="num">Latency</th></tr></thead>
    <tbody>${packets.map((p) => `
      <tr class="clickable" data-packet="${esc(p.id)}">
        <td class="mono"><b>${esc(p.id)}</b></td>
        ${compact ? "" : `<td class="mono small">${esc(p.source)} → ${esc(p.destination)}</td>`}
        <td>${priorityBadge(p.priority_name)}</td>
        <td>${statusBadge(p.status)}</td>
        <td>${routeHtml(p)}</td>
        <td class="num">${p.hops}</td>
        <td class="num mono">${p.total_latency !== null ? p.total_latency + " ms" : p.status === "Dropped" ? "—" : `<span class="faint">est ${fmt.num(p.estimated_latency, 1)}</span>`}</td>
      </tr>`).join("")}</tbody></table></div>`;
}

// --------------------------------------------------------- metrics panel
export function mountMetrics(el) {
  el.innerHTML = `
    <div class="card-head"><h2>${icon("gauge")}Performance Metrics</h2>
      <span class="sub">computed from simulation events</span>
      <div class="right"><a href="#docs" class="small">How are these defined?</a></div></div>
    <div class="card-body">
      <div class="kpis" data-m="kpis"></div>
      <div class="two mt">
        <div><div class="section-title" style="margin-top:4px">Packets over time (cumulative)</div><div data-m="line"></div></div>
        <div><div class="section-title" style="margin-top:4px">Router buffer utilization</div><div data-m="util"></div></div>
      </div>
      <div class="two mt">
        <div><div class="section-title" style="margin-top:0">Network congestion (routers per level)</div><div data-m="cong"></div></div>
        <div><div class="section-title" style="margin-top:0">Average latency by priority (delivered packets)</div><div data-m="prio"></div></div>
      </div>
    </div>`;
  icons(el);
  const q = (k) => el.querySelector(`[data-m="${k}"]`);
  const chart = new LineChart(q("line"), {
    series: [
      { key: "delivered", label: "Delivered", color: "#3987e5" },
      { key: "dropped", label: "Dropped", color: "#d95926" },
      { key: "in_network", label: "In network", color: "#199e70" },
    ],
  });
  let lastHistoryTick = -1;
  let busy = false;

  async function refreshHistory(snap) {
    if (busy || snap.tick === lastHistoryTick) return;
    busy = true;
    try {
      const { samples } = await api.get("/api/metrics/history");
      lastHistoryTick = snap.tick;
      chart.update(samples.map((s) => ({ ...s, in_network: s.generated - s.delivered - s.dropped })));
    } finally { busy = false; }
  }

  return {
    update(snap) {
      const m = snap.metrics;
      q("kpis").innerHTML = [
        ["Packet delivery ratio", fmt.pct(m.delivery_ratio), `${m.delivered}/${m.generated} generated · completed-only ${fmt.pct(m.completed_delivery_ratio)}`],
        ["Packet loss ratio", fmt.pct(m.loss_ratio), `${m.dropped} dropped / ${m.generated} generated`],
        ["Average latency", `${fmt.num(m.avg_latency, 2)}<small>ms</small>`, `delivered packets · ${fmt.num(m.avg_queue_delay, 2)} ms of it queueing`],
        ["Average hop count", `${fmt.num(m.avg_hops, 2)}<small>links</small>`, "links traversed by delivered packets"],
        ["Throughput", `${fmt.num(m.throughput, 3)}<small>pkt/ms</small>`, `last 50 ticks: ${fmt.num(m.recent_throughput, 3)} pkt/ms`],
      ].map(([l, v, h]) => `<div class="kpi"><div class="label">${l}</div><div class="value">${v}</div><div class="hint">${h}</div></div>`).join("");

      hbars(q("util"), m.utilization.map((u) => ({
        name: u.id, value: u.utilization, max: 100,
        color: CONGESTION_COLORS[u.level],
        text: `${u.utilization}% · ${u.level}`,
        tip: `<div class="tt-title">${esc(u.id)}</div><div class="tt-row"><span>Occupancy</span><b>${u.occupancy}/${u.capacity}</b></div><div class="tt-row"><span>Utilization</span><b>${u.utilization}%</b></div><div class="tt-row"><span>Congestion</span><b>${u.level}</b></div>`,
      })));

      segBar(q("cong"), ["Low", "Moderate", "High", "Critical", "Offline"].map((k) => ({ label: k, value: m.congestion[k] || 0, color: CONGESTION_COLORS[k] })), " routers");

      const maxLat = Math.max(1, ...m.per_priority.map((p) => p.avg_latency || 0));
      hbars(q("prio"), m.per_priority.map((p) => ({
        name: p.priority.slice(0, 4), value: p.avg_latency || 0, max: maxLat, color: "#3987e5",
        text: p.avg_latency !== null ? `${p.avg_latency} ms` : "—",
        tip: `<div class="tt-title">${p.priority}</div><div class="tt-row"><span>Generated</span><b>${p.generated}</b></div><div class="tt-row"><span>Delivered</span><b>${p.delivered}</b></div><div class="tt-row"><span>Dropped</span><b>${p.dropped}</b></div><div class="tt-row"><span>Avg latency</span><b>${p.avg_latency ?? "—"} ms</b></div>`,
      })));
      refreshHistory(snap);
    },
  };
}

export function overviewStats(m) {
  const items = [
    ["router", "Routers", m.routers, "", ""],
    ["cable", "Connections", m.links, `${m.active_links} active`, ""],
    ["zap", "Active links", m.active_links, `${m.links - m.active_links} inactive`, "accent"],
    ["package", "Generated", m.generated, "total packets", ""],
    ["circle-check", "Delivered", m.delivered, fmt.pct(m.delivery_ratio), "good"],
    ["circle-x", "Dropped", m.dropped, fmt.pct(m.loss_ratio), "bad"],
    ["send", "In transit", m.in_transit, "on links now", "accent"],
    ["layers", "Queued", m.queued, "in router buffers", "warn"],
  ];
  return items.map(([ic, l, v, h, cls]) => `<div class="stat ${cls}"><div class="label">${icon(ic)}${l}</div><div class="value">${fmt.num(v)}</div><div class="hint">${h || "&nbsp;"}</div></div>`).join("");
}

export { store };
