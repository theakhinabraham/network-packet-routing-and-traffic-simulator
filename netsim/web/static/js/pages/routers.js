import { openRouter, queueSlots } from "../details.js";
import { action } from "../store.js";
import { congestionBadge, esc, icon, icons, meter } from "../ui.js";
import { routerTable } from "../widgets.js";

let els;

export default {
  id: "routers",
  title: "Router Monitor",
  sub: "Per-router FIFO buffers, priority schedulers, congestion and throughput",

  mount(el) {
    el.innerHTML = `
      <div class="note small" style="margin-bottom:14px">${icon("info")}
        Each router holds packets in a <b>FIFO buffer (Queue)</b>. Every tick it moves up to <i>window</i> packets, in arrival order,
        into its <b>priority scheduler (Binary min-heap)</b>, which releases the highest-priority packet first
        (Critical → High → Normal → Low; ties by arrival). Utilization = (buffer + scheduler) / capacity.</div>
      <div class="router-grid" data-r="grid"></div>
      <div class="card mt">
        <div class="card-head"><h2>${icon("rows-3")}All routers</h2><span class="sub">throughput = packets forwarded per tick</span></div>
        <div class="card-body tight" data-r="table"></div>
      </div>`;
    icons(el);
    els = Object.fromEntries([...el.querySelectorAll("[data-r]")].map((n) => [n.dataset.r, n]));
    els.grid.addEventListener("click", async (e) => {
      const b = e.target.closest("[data-act]");
      const card = e.target.closest("[data-router]");
      if (!b || !card) return;
      const id = card.dataset.router;
      if (b.dataset.act === "details") openRouter(id);
      if (b.dataset.act === "toggle") await action(`/api/routers/${encodeURIComponent(id)}`, { online: b.dataset.online !== "true" }, "patch");
    });
    els.table.addEventListener("click", (e) => { const tr = e.target.closest("[data-router]"); if (tr) openRouter(tr.dataset.router); });
  },

  update(snap) {
    if (!els.grid.matches(":hover")) {
      els.grid.innerHTML = snap.routers.map((r) => `
        <div class="card rcard" data-router="${esc(r.id)}">
          <div class="card-head"><span class="rid mono">${esc(r.id)}</span><span class="sub">${esc(r.name)}</span>
            <div class="right">${congestionBadge(r.congestion)}</div></div>
          <div class="card-body">
            <div class="row"><div class="grow">${meter(r.utilization, r.congestion)}</div>
              <span class="mono small">${r.occupancy}/${r.buffer_capacity} · ${r.utilization}%</span></div>
            <div class="section-title">FIFO buffer · ${r.queue_length} queued</div>
            ${queueSlots(r)}
            <div class="section-title">Scheduler heap · ${r.scheduler_size} waiting</div>
            ${r.scheduler.length ? `<div class="slots">${r.scheduler.map((e, i) => `<div class="slot filled p-${e.priority_name}" title="heap index ${i} · ${e.priority_name} · arrival #${e.seq}">${esc(e.id)}</div>`).join("")}</div>` : `<div class="faint small">empty</div>`}
            <div class="counters">
              <div><span>Received</span><b>${r.received}</b></div><div><span>Forwarded</span><b>${r.forwarded}</b></div>
              <div><span>Delivered</span><b>${r.delivered}</b></div><div><span>Dropped</span><b style="color:${r.dropped ? "var(--danger)" : "inherit"}">${r.dropped}</b></div>
              <div><span>Pkt/tick</span><b>${r.throughput}</b></div>
            </div>
            <div class="btn-row" style="margin-top:12px">
              <button class="btn sm" data-act="details">${icon("settings-2")}Configure</button>
              <button class="btn sm ${r.online ? "warning" : "success"}" data-act="toggle" data-online="${r.online}">${icon(r.online ? "power-off" : "power")}${r.online ? "Take offline" : "Bring online"}</button>
              <span class="small faint" style="margin-left:auto">rate ${r.processing_rate}/tick · peak ${r.peak_occupancy}</span>
            </div>
          </div>
        </div>`).join("");
      icons(els.grid);
    }
    if (!els.table.matches(":hover")) els.table.innerHTML = routerTable(snap);
  },
};
