// Entry point: page routing, the global simulation controls and the update loop.

import dashboard from "./pages/dashboard.js";
import docs from "./pages/docs.js";
import lab from "./pages/lab.js";
import logs from "./pages/logs.js";
import packets from "./pages/packets.js";
import routers from "./pages/routers.js";
import routing from "./pages/routing.js";
import settings from "./pages/settings.js";
import topology from "./pages/topology.js";
import { action, init, kick, store, subscribe } from "./store.js";
import { $, $$, icons, toast } from "./ui.js";

const pages = [dashboard, topology, packets, routers, routing, logs, lab, docs, settings];
const byId = Object.fromEntries(pages.map((p) => [p.id, p]));
const mounted = new Set();
let current = null;

function show(hash) {
  const [id, sub] = String(hash || "").split("/");
  const page = byId[id] || dashboard;
  const el = $(`[data-page="${page.id}"]`);
  if (!mounted.has(page.id)) {
    page.mount(el);
    mounted.add(page.id);
  }
  current = page;
  $$(".page").forEach((p) => p.classList.toggle("active", p === el));
  $$("[data-nav]").forEach((a) => a.classList.toggle("active", a.dataset.nav === page.id));
  $("#page-title").textContent = page.title;
  $("#page-sub").textContent = page.sub;
  $("#mobile-nav").value = page.id;
  document.title = `${page.title} · Packet Routing Simulator`;
  $("#content").scrollTop = 0;
  if (store.snap) page.update(store.snap);
  page.show?.(sub);
}

// ------------------------------------------------------------ top controls
function renderControls(snap) {
  const st = snap.state;
  $("#state-badge").dataset.state = st;
  $("#state-text").textContent = st;
  $("#tick").textContent = snap.tick.toLocaleString();
  const start = $("#btn-start");
  const label = st === "Running" ? "Pause" : st === "Paused" ? "Resume" : "Start";
  if (start.dataset.label !== label) {
    start.dataset.label = label;
    start.className = `btn ${st === "Running" ? "warning" : "primary"}`;
    start.innerHTML = `<i data-lucide="${st === "Running" ? "pause" : "play"}"></i><span>${label}</span>`;
    icons(start);
  }
  $("#btn-step").disabled = st === "Running";
  $$("#speed button").forEach((b) => b.classList.toggle("active", Number(b.dataset.speed) === Number(snap.settings.speed)));
  $("#foot-algo").textContent = snap.settings.algorithm === "bfs" ? "BFS" : "Dijkstra";
  $("#foot-auto").textContent = snap.settings.auto_generate ? `on · ${snap.settings.generation_rate}/tick` : "off";
  $("#foot-log").textContent = (store.logSize ?? 0).toLocaleString();
}

$("#btn-start").addEventListener("click", async () => {
  const st = store.snap?.state;
  const verb = st === "Running" ? "pause" : st === "Paused" ? "resume" : "start";
  const snap = await action(`/api/sim/${verb}`, {});
  if (snap && verb !== "pause") {
    kick();
    if (snap.metrics.generated === 0 && !snap.settings.auto_generate) {
      toast("Simulation running — generate a packet or turn on automatic traffic", "info");
    }
  }
});
$("#btn-step").addEventListener("click", () => action("/api/sim/step", {}));
$("#btn-reset").addEventListener("click", async () => {
  if (!confirm("Reset the simulation? All packets, statistics and log entries are cleared; the topology is kept.")) return;
  if (await action("/api/sim/reset", {})) toast("Simulation reset", "success");
});
$("#speed").addEventListener("click", (e) => {
  const b = e.target.closest("[data-speed]");
  if (b) action("/api/settings", { speed: Number(b.dataset.speed) }, "patch");
});
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input, select, textarea")) return;
  if (e.code === "Space") { e.preventDefault(); $("#btn-start").click(); }
  else if (e.key === "s" || e.key === "S") $("#btn-step").click();
});

// ------------------------------------------------------------------ routing
const mobile = $("#mobile-nav");
mobile.innerHTML = pages.map((p) => `<option value="${p.id}">${p.title}</option>`).join("");
mobile.addEventListener("change", () => { location.hash = mobile.value; });
const mq = window.matchMedia("(max-width: 900px)");
const applyMq = () => { mobile.style.display = mq.matches ? "block" : "none"; };
mq.addEventListener("change", applyMq);
applyMq();

window.addEventListener("hashchange", () => show(location.hash.slice(1)));

subscribe((snap) => {
  renderControls(snap);
  if (current) {
    try { current.update(snap); } catch (e) { console.error(e); }
  }
});

icons();
init()
  .then(() => show(location.hash.slice(1) || "dashboard"))
  .catch((e) => {
    console.error(e);
    toast(`Cannot reach the simulator server: ${e.message}`, "error");
  });
