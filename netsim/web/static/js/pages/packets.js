import { api } from "../api.js";
import { openPacket } from "../details.js";
import { PRIORITIES, STATUSES, debounce, esc, icon, icons, routerOptions, toast } from "../ui.js";
import { packetTable } from "../widgets.js";

let els;
const filters = { q: "", status: "", priority: "", router: "", limit: 100 };
let lastFetch = 0;
let busy = false;

export default {
  id: "packets",
  title: "Packet Monitor",
  sub: "Packet history stored in a custom Linked List — search, filter and inspect",

  mount(el) {
    el.innerHTML = `
      <div class="card">
        <div class="card-head" style="flex-wrap:wrap">
          <div class="row" style="min-width:260px">
            <input class="input" placeholder="Search packet ID, e.g. P007" data-p="search" style="width:220px">
            <button class="btn" data-p="find">${icon("search")}Find</button>
          </div>
          <select class="input" data-p="status" style="width:150px"><option value="">All statuses</option>${STATUSES.map((s) => `<option>${s}</option>`).join("")}</select>
          <select class="input" data-p="priority" style="width:140px"><option value="">All priorities</option>${PRIORITIES.map((s) => `<option>${s}</option>`).join("")}</select>
          <select class="input" data-p="router" style="width:180px"></select>
          <select class="input" data-p="limit" style="width:120px">${[50, 100, 250, 500].map((n) => `<option value="${n}" ${n === 100 ? "selected" : ""}>Show ${n}</option>`).join("")}</select>
          <div class="right small muted" data-p="count"></div>
        </div>
        <div class="card-body" style="padding:10px 14px;border-bottom:1px solid var(--border-soft)">
          <div class="row wrap" data-p="chips"></div>
        </div>
        <div class="card-body tight" data-p="table" style="max-height:calc(100vh - 290px);overflow:auto"></div>
      </div>`;
    icons(el);
    els = Object.fromEntries([...el.querySelectorAll("[data-p]")].map((n) => [n.dataset.p, n]));

    const refetch = debounce(() => fetchPackets(true), 200);
    els.search.addEventListener("input", () => { filters.q = els.search.value.trim(); refetch(); });
    els.search.addEventListener("keydown", (e) => { if (e.key === "Enter") find(); });
    els.find.addEventListener("click", find);
    for (const k of ["status", "priority", "router", "limit"]) {
      els[k].addEventListener("change", () => { filters[k] = els[k].value; fetchPackets(true); });
    }
    els.chips.addEventListener("click", (e) => {
      const b = e.target.closest("[data-status]");
      if (!b) return;
      filters.status = filters.status === b.dataset.status ? "" : b.dataset.status;
      els.status.value = filters.status;
      fetchPackets(true);
    });
    els.table.addEventListener("click", (e) => { const tr = e.target.closest("[data-packet]"); if (tr) openPacket(tr.dataset.packet); });
  },

  update(snap) {
    const current = els.router.value;
    const sig = snap.routers.map((r) => r.id).join();
    if (els.router.dataset.sig !== sig) {
      els.router.dataset.sig = sig;
      els.router.innerHTML = routerOptions(snap.routers, current, { includeEmpty: true });
    }
    const c = snap.metrics.status_counts;
    els.chips.innerHTML = STATUSES.map((s) => `<button class="btn sm ${filters.status === s ? "tool active" : ""}" data-status="${s}">${s} <b style="margin-left:4px">${c[s] || 0}</b></button>`).join("");
    if (performance.now() - lastFetch > 500) fetchPackets(false);
  },

  show() { fetchPackets(true); },
};

async function find() {
  const id = els.search.value.trim();
  if (!id) return;
  const norm = /^\d+$/.test(id) ? `P${id.padStart(3, "0")}` : id.toUpperCase();
  try {
    await api.get(`/api/packets/${encodeURIComponent(norm)}`);
    openPacket(norm);
  } catch (e) {
    toast(`${e.message}${e.payload?.nodes_visited !== undefined ? ` (searched ${e.payload.nodes_visited} nodes)` : ""}`, "error");
  }
}

async function fetchPackets(force) {
  if (busy) return;
  if (!force && els.table.matches(":hover")) return;
  busy = true;
  lastFetch = performance.now();
  try {
    const qs = new URLSearchParams(Object.entries(filters).filter(([, v]) => v !== ""));
    const data = await api.get(`/api/packets?${qs}`);
    els.count.innerHTML = `<b style="color:var(--text)">${data.matched}</b> matching of ${data.total} packets · newest first${data.matched > data.packets.length ? ` · showing ${data.packets.length}` : ""}`;
    els.table.innerHTML = packetTable(data.packets);
    icons(els.table);
  } catch (e) {
    els.table.innerHTML = `<div class="empty">${esc(e.message)}</div>`;
  } finally {
    busy = false;
  }
}
