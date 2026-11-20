import { api } from "../api.js";
import { fetchLogs } from "../store.js";
import { debounce, emptyState, icon, icons, logItem, toast } from "../ui.js";

const TYPES = [
  "packet_created", "packet_enqueued", "packet_dequeued", "packet_scheduled", "packet_transmitted",
  "packet_received", "packet_delivered", "packet_dropped", "packet_rerouted", "router_added", "router_removed",
  "router_updated", "router_online", "router_offline", "link_added", "link_removed", "link_activated",
  "link_deactivated", "link_updated", "simulation",
];

let els;
const f = { type: "", q: "", live: true };
let busy = false;
let last = 0;

export default {
  id: "logs",
  title: "Activity Logs",
  sub: "Every simulation event, stored in a custom Linked List (oldest trimmed beyond the limit)",

  mount(el) {
    el.innerHTML = `
      <div class="card">
        <div class="card-head" style="flex-wrap:wrap">
          <select class="input" data-o="type" style="width:200px"><option value="">All event types</option>${TYPES.map((t) => `<option>${t}</option>`).join("")}</select>
          <input class="input" data-o="q" placeholder="Search messages (e.g. P012, R3, dropped)" style="width:280px">
          <label class="toggle"><input type="checkbox" data-o="live" checked><span class="track"></span>Live</label>
          <div class="right"><span class="small muted" data-o="info"></span>
            <button class="btn sm danger" data-o="clear">${icon("trash-2")}Clear log</button></div>
        </div>
        <div class="card-body tight" style="max-height:calc(100vh - 220px);overflow:auto"><ul class="log-list" data-o="list"></ul></div>
      </div>`;
    icons(el);
    els = Object.fromEntries([...el.querySelectorAll("[data-o]")].map((n) => [n.dataset.o, n]));
    els.type.addEventListener("change", () => { f.type = els.type.value; load(); });
    els.q.addEventListener("input", debounce(() => { f.q = els.q.value.trim(); load(); }, 200));
    els.live.addEventListener("change", () => { f.live = els.live.checked; if (f.live) load(); });
    els.clear.addEventListener("click", async () => {
      if (!confirm("Clear the activity log? (Packets and statistics are kept.)")) return;
      await api.del("/api/logs");
      await fetchLogs(true);
      load();
      toast("Activity log cleared", "success");
    });
  },

  update() {
    if (f.live && performance.now() - last > 600) load();
  },

  show() { load(); },
};

async function load() {
  if (busy) return;
  busy = true;
  last = performance.now();
  try {
    const qs = new URLSearchParams({ limit: 500 });
    if (f.type) qs.set("type", f.type);
    if (f.q) qs.set("q", f.q);
    const data = await api.get(`/api/logs?${qs}`);
    els.info.textContent = `${data.events.length} shown · ${data.size} stored (limit ${data.limit})`;
    els.list.innerHTML = data.events.length ? data.events.map((ev) => logItem(ev)).join("") : `<li style="display:block">${emptyState("No matching events")}</li>`;
    icons(els.list);
  } finally {
    busy = false;
  }
}
