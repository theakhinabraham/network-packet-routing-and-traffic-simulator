import { action, store } from "../store.js";
import { PRIORITIES, icon, icons, toast } from "../ui.js";

let els;

export default {
  id: "settings",
  title: "Settings",
  sub: "Routing, scheduling, congestion thresholds and automatic traffic",

  mount(el) {
    el.innerHTML = `
      <div class="two">
        <div class="card">
          <div class="card-head"><h2>${icon("route")}Routing &amp; scheduling</h2></div>
          <div class="card-body">
            <div class="form-grid">
              <div class="field full"><label>Routing algorithm for new packets</label>
                <select class="input" name="algorithm"><option value="dijkstra">Dijkstra — minimum total latency (Binary heap)</option><option value="bfs">BFS — fewest hops (Queue)</option></select></div>
              <div class="field"><label>Scheduler window (packets)</label><input class="input" type="number" min="1" max="32" name="scheduler_window">
                <span class="help">How many packets each router moves from its FIFO buffer into the priority heap per tick.</span></div>
              <div class="field"><label>Max hops (TTL)</label><input class="input" type="number" min="2" max="64" name="max_hops">
                <span class="help">Packets exceeding this many links are dropped.</span></div>
              <div class="field"><label>Activity-log limit</label><input class="input" type="number" min="200" max="50000" name="log_limit">
                <span class="help">Oldest events are removed from the head of the linked list (O(1)).</span></div>
              <div class="field"><label>Default speed</label><select class="input" name="speed"><option value="0.5">0.5× (2 ticks/s)</option><option value="1">1× (4 ticks/s)</option><option value="2">2× (8 ticks/s)</option><option value="5">5× (20 ticks/s)</option></select></div>
            </div>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h2>${icon("gauge")}Congestion thresholds</h2><span class="sub">buffer utilization %</span></div>
          <div class="card-body">
            <div class="form-grid">
              <div class="field"><label>Low up to</label><input class="input" type="number" min="1" max="98" name="congestion_low"></div>
              <div class="field"><label>Moderate up to</label><input class="input" type="number" min="2" max="99" name="congestion_moderate"></div>
              <div class="field"><label>High up to</label><input class="input" type="number" min="3" max="100" name="congestion_high"></div>
              <div class="field"><label>Critical</label><input class="input" disabled data-s="crit"></div>
            </div>
            <div class="note small mt">Utilization = (packets in FIFO buffer + packets in the scheduler) ÷ buffer capacity × 100. Defaults: 0–30 Low, 31–60 Moderate, 61–85 High, 86–100 Critical.</div>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h2>${icon("shuffle")}Automatic traffic</h2></div>
          <div class="card-body">
            <label class="toggle"><input type="checkbox" name="auto_generate"><span class="track"></span>Generate packets automatically while running</label>
            <div class="form-grid mt">
              <div class="field"><label>Rate (packets / tick)</label><input class="input" type="number" min="0" max="20" step="0.1" name="generation_rate"></div>
              <div class="field"><label>Random seed</label><input class="input" type="number" name="seed"><span class="help">Same seed + same actions ⇒ identical traffic.</span></div>
              <div class="field full"><label>Payload sizes (KB, comma separated)</label><input class="input" name="payload_choices"></div>
            </div>
            <div class="section-title">Priority mix (relative weights)</div>
            <div class="form-grid" style="grid-template-columns:repeat(4,1fr)">
              ${PRIORITIES.map((p) => `<div class="field"><label>${p}</label><input class="input" type="number" min="0" max="100" data-mix="${p}"></div>`).join("")}
            </div>
          </div>
        </div>
        <div class="card">
          <div class="card-head"><h2>${icon("info")}About the model</h2></div>
          <div class="card-body small muted">
            <p style="margin-top:0">1 tick = 1 simulated millisecond. A packet crossing a link takes <b>serialization</b> (⌈size×8 / bandwidth⌉ ticks) + <b>propagation</b> (link latency) time.</p>
            <p>Routes are computed when a packet is created; if its next link or router fails on the way, the current router recomputes the route (local repair).</p>
            <p style="margin-bottom:0">Changing settings does not reset the simulation. Use <b>Reset</b> in the top bar to clear packets and statistics.</p>
          </div>
        </div>
      </div>
      <div class="btn-row mt"><button class="btn primary" data-s="save">${icon("check")}Apply settings</button>
        <button class="btn ghost" data-s="revert">${icon("undo-2")}Revert changes</button></div>`;
    icons(el);
    els = { root: el, save: el.querySelector('[data-s="save"]'), revert: el.querySelector('[data-s="revert"]'), crit: el.querySelector('[data-s="crit"]') };
    els.save.addEventListener("click", save);
    els.revert.addEventListener("click", () => fill(store.snap.settings, true));
    el.querySelector('[name="congestion_high"]').addEventListener("input", (e) => { els.crit.value = `above ${e.target.value}%`; });
  },

  update(snap) { fill(snap.settings, false); },
  show() { if (store.snap) fill(store.snap.settings, true); },
};

let dirty = false;
function fill(s, force) {
  const root = els.root;
  if (!force && (dirty || root.contains(document.activeElement))) return;
  dirty = false;
  root.querySelectorAll("[name]").forEach((i) => {
    const v = s[i.name];
    if (i.type === "checkbox") i.checked = !!v;
    else if (i.name === "payload_choices") i.value = (v || []).join(", ");
    else i.value = v;
    i.oninput = () => { dirty = true; };
  });
  root.querySelectorAll("[data-mix]").forEach((i) => { i.value = s.priority_mix[i.dataset.mix] ?? 0; i.oninput = () => { dirty = true; }; });
  els.crit.value = `above ${s.congestion_high}%`;
}

async function save() {
  const root = els.root;
  const data = {};
  root.querySelectorAll("[name]").forEach((i) => {
    if (i.type === "checkbox") data[i.name] = i.checked;
    else if (i.name === "payload_choices") data[i.name] = i.value.split(",").map((x) => Number(x.trim())).filter((x) => x > 0);
    else if (i.name === "algorithm") data[i.name] = i.value;
    else data[i.name] = Number(i.value);
  });
  data.priority_mix = {};
  root.querySelectorAll("[data-mix]").forEach((i) => { data.priority_mix[i.dataset.mix] = Number(i.value) || 0; });
  dirty = false;
  if (await action("/api/settings", data, "patch")) {
    toast("Settings applied", "success");
    fill(store.snap.settings, true);
  }
}
