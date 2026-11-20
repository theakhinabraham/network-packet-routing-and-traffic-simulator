// Small DOM / formatting helpers shared by all pages.

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

export function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

export function icons(root) {
  if (window.lucide) window.lucide.createIcons({ root: root || document, attrs: { "aria-hidden": "true" } });
}

export function icon(name) {
  return `<i data-lucide="${name}"></i>`;
}

export function toast(message, type = "info") {
  const box = document.getElementById("toasts");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  const ic = type === "error" ? "triangle-alert" : type === "success" ? "check" : "info";
  el.innerHTML = `${icon(ic)}<div>${esc(message)}</div>`;
  box.appendChild(el);
  icons(el);
  setTimeout(() => { el.style.opacity = "0"; el.style.transition = "opacity .3s"; }, 3200);
  setTimeout(() => el.remove(), 3600);
}

export async function guard(promise, okMessage) {
  try {
    const result = await promise;
    if (okMessage) toast(okMessage, "success");
    return result;
  } catch (err) {
    toast(err.message || String(err), "error");
    return null;
  }
}

export const fmt = {
  num: (v, d = 0) => (v === null || v === undefined || Number.isNaN(v) ? "—" : Number(v).toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: 0 })),
  pct: (v) => (v === null || v === undefined ? "—" : `${Number(v).toFixed(1)}%`),
  ms: (v) => (v === null || v === undefined ? "—" : `${Number(v).toLocaleString(undefined, { maximumFractionDigits: 2 })} ms`),
};

export const PRIORITIES = ["Critical", "High", "Normal", "Low"];
export const STATUSES = ["Created", "Queued", "Processing", "In Transit", "Delivered", "Dropped"];
export const PRIORITY_COLORS = { Critical: "#ff5d6c", High: "#ffb547", Normal: "#7c9eff", Low: "#8d97a8" };
export const CONGESTION_COLORS = { Low: "#3ddc97", Moderate: "#ffd166", High: "#ff9f45", Critical: "#ff5d6c", Offline: "#5d677a" };

export function priorityBadge(name) {
  return `<span class="badge p-${esc(name)}"><span class="dot"></span>${esc(name)}</span>`;
}
export function statusBadge(status) {
  return `<span class="badge s-${esc(String(status).replace(/\s/g, ""))}">${esc(status)}</span>`;
}
export function congestionBadge(level) {
  return `<span class="badge c-${esc(level)}"><span class="dot"></span>${esc(level)}</span>`;
}
export function meter(util, level) {
  return `<div class="meter c-${esc(level)}"><span style="width:${Math.min(100, util)}%"></span></div>`;
}

export function routeHtml(packet) {
  if (!packet.route || !packet.route.length) return `<span class="faint">no route</span>`;
  const idx = packet.status === "Delivered" ? packet.route.length - 1 : packet.route_index;
  return `<span class="route">${packet.route.map((r, i) => {
    const cls = i < idx ? "done" : i === idx ? "here" : "";
    return `<span class="${cls}">${esc(r)}</span>`;
  }).join(" → ")}</span>`;
}

export function routerOptions(routers, selected, { includeEmpty = false } = {}) {
  const opts = includeEmpty ? [`<option value="">All routers</option>`] : [];
  for (const r of routers) {
    opts.push(`<option value="${esc(r.id)}" ${r.id === selected ? "selected" : ""}>${esc(r.id)} · ${esc(r.name)}${r.online ? "" : " (offline)"}</option>`);
  }
  return opts.join("");
}

export function emptyState(text, ic = "inbox") {
  return `<div class="empty">${icon(ic)}${esc(text)}</div>`;
}

export function debounce(fn, ms = 250) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

// Right-hand drawer used for packet / router details.
export const drawer = {
  open(html) {
    const d = document.getElementById("drawer");
    d.innerHTML = html;
    d.classList.add("open");
    document.getElementById("drawer-backdrop").classList.add("open");
    icons(d);
    d.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => drawer.close()));
    return d;
  },
  close() {
    document.getElementById("drawer").classList.remove("open");
    document.getElementById("drawer-backdrop").classList.remove("open");
  },
};
document.addEventListener("keydown", (e) => { if (e.key === "Escape") drawer.close(); });
document.getElementById("drawer-backdrop")?.addEventListener("click", () => drawer.close());

export const LOG_ICONS = {
  packet_created: "package-plus", packet_enqueued: "log-in", packet_dequeued: "log-out",
  packet_scheduled: "list-ordered", packet_transmitted: "send", packet_received: "inbox",
  packet_delivered: "circle-check", packet_dropped: "circle-x", packet_rerouted: "shuffle",
  router_added: "plus", router_removed: "trash-2", router_updated: "pencil",
  router_online: "power", router_offline: "power-off", link_added: "cable", link_removed: "unplug",
  link_activated: "zap", link_deactivated: "zap-off", link_updated: "pencil", simulation: "activity",
};

export function logItem(ev, fresh = false) {
  return `<li class="ev-${esc(ev.type)}${fresh ? " fresh" : ""}"><span class="t">t=${ev.tick}</span><span class="ic">${icon(LOG_ICONS[ev.type] || "dot")}</span><span class="msg"><span class="type">${esc(ev.type)}</span>${esc(ev.message)}</span></li>`;
}
