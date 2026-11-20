// Detail drawers for a packet and a router.

import { api } from "./api.js";
import { action, store } from "./store.js";
import {
  congestionBadge, drawer, esc, fmt, icon, icons, meter, priorityBadge, routeHtml, statusBadge, toast,
} from "./ui.js";

export async function openPacket(id) {
  let data;
  try {
    data = await api.get(`/api/packets/${encodeURIComponent(id)}`);
  } catch (e) {
    toast(e.message, "error");
    return;
  }
  const p = data.packet;
  drawer.open(`
    <div class="card-head"><h2>${icon("package")}Packet <span class="mono">${esc(p.id)}</span></h2>
      <div class="right"><button class="btn ghost icon" data-close>${icon("x")}</button></div></div>
    <div class="card-body">
      <div class="note small" style="margin-bottom:14px">${icon("search")} Found by linear search of the packet-history
        <b>Linked List</b>: index ${data.index}, ${data.nodes_visited} node(s) visited — O(n).</div>
      <div class="row wrap" style="margin-bottom:12px">${statusBadge(p.status)} ${priorityBadge(p.priority_name)}
        <span class="chip">${esc(p.algorithm)}</span><span class="chip">${esc(p.origin)}</span></div>
      <dl class="kv">
        <dt>Source → Destination</dt><dd class="mono">${esc(p.source)} → ${esc(p.destination)}</dd>
        <dt>Current router</dt><dd class="mono">${esc(p.link_from ? `${p.link_from} → ${p.link_to} (on link)` : p.current || "—")}</dd>
        <dt>Route</dt><dd>${routeHtml(p)}</dd>
        <dt>Route position</dt><dd>${p.route_index} of ${Math.max(0, p.route.length - 1)}</dd>
        <dt>Payload</dt><dd>${p.payload_kb} KB</dd>
        <dt>Created</dt><dd>tick ${p.created_tick} <span class="faint">(${esc(p.created_at)})</span></dd>
        <dt>Delivered</dt><dd>${p.delivered_tick !== null ? `tick ${p.delivered_tick}` : "—"}</dd>
        <dt>Hops (links traversed)</dt><dd>${p.hops}</dd>
        <dt>Estimated latency</dt><dd>${fmt.ms(p.estimated_latency)} <span class="faint">(route cost)</span></dd>
        <dt>Total latency</dt><dd>${p.total_latency !== null ? fmt.ms(p.total_latency) : "—"}</dd>
        <dt>Link time / queueing</dt><dd>${fmt.ms(p.link_latency)} / ${fmt.ms(p.queue_delay)}</dd>
        <dt>Reroutes</dt><dd>${p.reroutes}</dd>
        ${p.drop_reason ? `<dt>Drop reason</dt><dd style="color:var(--danger)">${esc(p.drop_reason)}${p.drop_router ? ` at ${esc(p.drop_router)}` : ""} (tick ${p.dropped_tick})</dd>` : ""}
      </dl>
      <div class="section-title">Event history</div>
      ${data.history.length ? `<ul class="timeline">${data.history.map((e) => `<li><span class="t">t=${e.tick}</span>${esc(e.message)}</li>`).join("")}</ul>`
        : `<div class="faint small">Older events were trimmed from the activity log.</div>`}
    </div>`);
}

export function openRouter(id) {
  const r = store.snap?.routers.find((x) => x.id === id);
  if (!r) return;
  const d = drawer.open(`
    <div class="card-head"><h2>${icon("router")}Router <span class="mono">${esc(r.id)}</span></h2>
      <span class="sub">${esc(r.name)}</span>
      <div class="right"><button class="btn ghost icon" data-close>${icon("x")}</button></div></div>
    <div class="card-body">${routerDetailBody(r)}</div>`);
  bindRouterForm(d, r);
}

export function routerDetailBody(r) {
  return `
    <div class="row wrap" style="margin-bottom:12px">${congestionBadge(r.congestion)}
      ${r.online ? `<span class="badge s-Delivered">Online</span>` : `<span class="badge c-Offline">Offline</span>`}
      <span class="chip">degree ${r.degree}</span></div>
    <div class="row"><div class="grow">${meter(r.utilization, r.congestion)}</div><span class="mono small">${r.occupancy}/${r.buffer_capacity} · ${r.utilization}%</span></div>
    <div class="section-title">FIFO buffer (Queue) — head → tail</div>
    ${queueSlots(r)}
    <div class="section-title">Priority scheduler (Binary heap, array order) — window ${store.snap?.settings.scheduler_window ?? ""}</div>
    ${r.scheduler.length ? `<div class="slots">${r.scheduler.map((e, i) => `<div class="slot filled p-${e.priority_name}" title="index ${i}, arrival #${e.seq}">${esc(e.id)}</div>`).join("")}</div>`
      : `<div class="faint small">empty</div>`}
    <div class="counters">
      <div><span>Received</span><b>${r.received}</b></div><div><span>Forwarded</span><b>${r.forwarded}</b></div>
      <div><span>Delivered</span><b>${r.delivered}</b></div><div><span>Dropped</span><b>${r.dropped}</b></div>
      <div><span>Peak</span><b>${r.peak_occupancy}</b></div>
    </div>
    <div class="section-title">Configuration</div>
    <div class="form-grid" data-router-form>
      <div class="field full"><label>Name</label><input class="input" name="name" value="${esc(r.name)}"></div>
      <div class="field"><label>Buffer capacity</label><input class="input" type="number" min="1" max="64" name="buffer_capacity" value="${r.buffer_capacity}"></div>
      <div class="field"><label>Processing rate (pkt/tick)</label><input class="input" type="number" min="1" max="16" name="processing_rate" value="${r.processing_rate}"></div>
    </div>
    <div class="btn-row" style="margin-top:12px">
      <button class="btn primary" data-act="save">${icon("check")}Apply</button>
      <button class="btn ${r.online ? "warning" : "success"}" data-act="toggle">${icon(r.online ? "power-off" : "power")}${r.online ? "Take offline" : "Bring online"}</button>
      <button class="btn danger" data-act="delete">${icon("trash-2")}Remove</button>
    </div>`;
}

export function queueSlots(r) {
  const slots = [];
  for (let i = 0; i < r.buffer_capacity; i++) {
    const p = r.buffer[i];
    slots.push(p ? `<div class="slot filled p-${p.priority_name}" title="${esc(p.id)} (${p.priority_name})">${esc(p.id)}</div>` : `<div class="slot">·</div>`);
  }
  return `<div class="slots">${slots.join("")}</div>`;
}

export function bindRouterForm(root, r, after) {
  icons(root);
  const form = root.querySelector("[data-router-form]");
  root.querySelector('[data-act="save"]')?.addEventListener("click", async () => {
    const data = {};
    form.querySelectorAll("input").forEach((i) => { data[i.name] = i.type === "number" ? Number(i.value) : i.value; });
    if (await action(`/api/routers/${encodeURIComponent(r.id)}`, data, "patch")) toast(`${r.id} updated`, "success");
    after?.();
  });
  root.querySelector('[data-act="toggle"]')?.addEventListener("click", async () => {
    await action(`/api/routers/${encodeURIComponent(r.id)}`, { online: !r.online }, "patch");
    drawer.close();
    after?.();
  });
  root.querySelector('[data-act="delete"]')?.addEventListener("click", async () => {
    if (!confirm(`Remove router ${r.id} and all its links? Packets inside it will be dropped.`)) return;
    await action(`/api/routers/${encodeURIComponent(r.id)}`, undefined, "del");
    drawer.close();
    after?.("deleted");
  });
}
