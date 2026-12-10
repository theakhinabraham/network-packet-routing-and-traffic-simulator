// Front end of the simulator. All simulation logic lives in Python;
// this file only draws the state the server sends and animates packets.

const NS = "http://www.w3.org/2000/svg";
const COLORS = ["#6ea8ff", "#3ddc97", "#ffb547", "#ff7ab6", "#b48cff", "#4dd4e6", "#ff8c5a", "#c6e05a"];
const RADIUS = 30;
const $ = (id) => document.getElementById(id);

let state = null;
let selected = "R4";
let playing = false;
let busy = false;
let tickMs = 650;
let routePath = null;

// ---------- talking to the server ----------

async function api(path, body) {
  const response = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const text = await response.text();
    const match = text.match(/<p>(.*?)<\/p>/);
    throw new Error(match ? match[1] : "Request failed");
  }
  return response.json();
}

async function run(action) {
  // Runs one action at a time so animations do not overlap
  while (busy) await sleep(20);
  busy = true;
  try { await action(); }
  catch (error) { toast(error.message); }
  finally { busy = false; }
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const colorOf = (router) => COLORS[Number(router.slice(1)) - 1];
const routerByName = (name) => state.routers.find((r) => r.name === name);

function el(tag, attrs = {}, parent) {
  const node = document.createElementNS(NS, tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (parent) parent.appendChild(node);
  return node;
}

function toast(message) {
  const box = $("toast");
  box.textContent = message;
  box.classList.add("show");
  clearTimeout(box.timer);
  box.timer = setTimeout(() => box.classList.remove("show"), 2500);
}

// ---------- drawing ----------

function render(newState) {
  state = newState;
  $("time").textContent = state.time;
  renderStats();
  renderLinks();
  renderNodes();
  renderInspector();
  renderChart();
  renderLog();
  renderSettings();
}

function renderStats() {
  const s = state.stats;
  const values = { generated: s.generated, delivered: s.delivered, dropped: s.dropped,
                   waiting: s.waiting, delay: s.delay, rate: s.rate + "%" };
  for (const [key, value] of Object.entries(values)) {
    const node = $("s-" + key);
    if (node.textContent !== String(value)) {
      node.textContent = value;
      node.classList.remove("bump");
      void node.offsetWidth; // restart the animation
      node.classList.add("bump");
    }
  }
}

function renderLinks() {
  const group = $("g-links");
  group.innerHTML = "";
  for (const link of state.links) {
    const a = routerByName(link.a), b = routerByName(link.b);
    const coords = { x1: a.x, y1: a.y, x2: b.x, y2: b.y };
    const hit = el("line", { ...coords, class: "link-hit" }, group);
    el("title", {}, hit).textContent =
      `${link.a}–${link.b}: click to take this link ${link.up ? "down" : "up"}`;
    hit.addEventListener("click", () => run(async () => {
      render(await api("/api/link", { a: link.a, b: link.b }));
      if (routePath) await showRoute();
    }));
    el("line", { ...coords, class: "link" + (link.up ? "" : " down") }, group);
  }
}

function renderNodes() {
  const group = $("g-nodes");
  group.innerHTML = "";
  const circumference = 2 * Math.PI * (RADIUS + 6);
  for (const r of state.routers) {
    const g = el("g", { class: "node" + (r.name === selected ? " selected" : ""),
                        transform: `translate(${r.x},${r.y})` }, group);
    g.addEventListener("click", () => { selected = r.name; renderNodes(); renderInspector(); });

    // Ring around the router shows how full its queue is
    const fill = r.size / r.capacity;
    const ringColor = fill >= 1 ? "var(--bad)" : fill >= 0.6 ? "var(--warn)" : "var(--good)";
    el("circle", { r: RADIUS + 6, class: "ring-bg" }, g);
    if (r.size > 0) {
      el("circle", { r: RADIUS + 6, class: "ring", stroke: ringColor, transform: "rotate(-90)",
                     "stroke-dasharray": `${fill * circumference} ${circumference}` }, g);
    }
    el("circle", { r: RADIUS, class: "body" }, g);
    el("text", { y: -1, class: "name" }, g).textContent = r.name;
    el("text", { y: 14, class: "count" }, g).textContent = `${r.size}/${r.capacity}`;

    // Small boxes under the router: the queue from front (left) to rear (right)
    const size = 10, gap = 3;
    const width = r.capacity * (size + gap) - gap;
    for (let i = 0; i < r.capacity; i++) {
      const color = i < r.size ? colorOf(r.colors[i]) : "#0d1528";
      el("rect", { x: -width / 2 + i * (size + gap), y: RADIUS + 14, width: size, height: size,
                   rx: 2.5, fill: color, class: "slot" }, g);
    }

    if (r.dropped > 0) {
      el("circle", { cx: RADIUS - 2, cy: -RADIUS + 2, r: 10, class: "dropbadge" }, g);
      el("text", { x: RADIUS - 2, y: -RADIUS + 5.5, class: "dropbadge-t" }, g).textContent =
        r.dropped > 99 ? "99+" : r.dropped;
    }
    el("title", {}, g).textContent =
      `${r.name}: ${r.size}/${r.capacity} waiting, ${r.forwarded} forwarded, ${r.dropped} dropped`;
  }
}

function renderInspector() {
  const r = routerByName(selected);
  $("insp-name").textContent = r.name;
  $("insp-meta").textContent = `front=${r.front} · size=${r.size} · capacity=${r.capacity}`;
  const box = $("array");
  box.innerHTML = "";
  r.array.forEach((packet, index) => {
    const cell = document.createElement("div");
    cell.className = "cell";
    let pointer = "";
    if (r.size > 0 && index === r.front) pointer += '<span class="f">F</span>';
    if (r.size > 0 && index === r.rear) pointer += '<span class="r">R</span>';
    const position = (index - r.front + r.capacity) % r.capacity; // place in line
    const color = packet === null ? "" : `background:${colorOf(r.colors[position])}`;
    cell.innerHTML = `<div class="idx">[${index}]</div>
      <div class="box ${packet === null ? "" : "full"}" style="${color}">${packet === null ? "empty" : "P" + packet}</div>
      <div class="ptr">${pointer}</div>`;
    box.appendChild(cell);
  });
  $("order").textContent = r.size
    ? "dequeue order: " + r.queue.map((n) => "P" + n).join(" → ")
    : "queue is empty";
}

function renderChart() {
  const svg = $("chart");
  svg.innerHTML = "";
  const data = state.history;
  const W = 400, H = 170, pad = 8;
  const max = Math.max(5, ...data.map((d) => d.waiting), ...data.map((d) => d.dropped));
  $("chart-max").textContent = `max ${max}`;
  for (let i = 1; i <= 3; i++) {
    const y = pad + ((H - 2 * pad) * i) / 4;
    el("line", { x1: 0, x2: W, y1: y, y2: y, stroke: "#1a2540", "stroke-width": 1 }, svg);
  }
  if (data.length < 2) return;
  const x = (i) => (i / 59) * W;
  const y = (v) => H - pad - (v / max) * (H - 2 * pad);

  const barWidth = W / 60 - 2;
  data.forEach((d, i) => {
    if (d.dropped) el("rect", { x: x(i) - barWidth / 2, y: y(d.dropped), width: barWidth,
                                height: H - pad - y(d.dropped), rx: 2, fill: "var(--bad)", opacity: 0.75 }, svg);
  });

  const points = data.map((d, i) => `${x(i)},${y(d.waiting)}`).join(" ");
  const gradient = el("linearGradient", { id: "area", x1: 0, x2: 0, y1: 0, y2: 1 }, svg);
  el("stop", { offset: "0%", "stop-color": "#6ea8ff", "stop-opacity": 0.35 }, gradient);
  el("stop", { offset: "100%", "stop-color": "#6ea8ff", "stop-opacity": 0 }, gradient);
  el("polygon", { points: `${x(0)},${H - pad} ${points} ${x(data.length - 1)},${H - pad}`, fill: "url(#area)" }, svg);
  el("polyline", { points, fill: "none", stroke: "var(--accent)", "stroke-width": 2,
                   "vector-effect": "non-scaling-stroke", "stroke-linejoin": "round" }, svg);
}

function renderLog() {
  const list = $("log");
  list.innerHTML = state.log.map((entry) =>
    `<li><time>t${entry.time}</time><i class="k ${entry.kind}"></i><span>${entry.text}</span></li>`
  ).join("") || '<li><span class="hint">Press Play to start the traffic.</span></li>';
  $("log-count").textContent = state.log.length ? `latest ${state.log.length}` : "";
}

function renderSettings() {
  for (const key of ["traffic", "capacity", "rate"]) {
    const input = $(key);
    if (document.activeElement !== input) input.value = state.settings[key];
  }
  const s = state.settings;
  $("v-traffic").textContent = s.traffic ? `${s.traffic} packet${s.traffic > 1 ? "s" : ""} / tick` : "off";
  $("v-capacity").textContent = `${s.capacity} packet${s.capacity > 1 ? "s" : ""}`;
  $("v-rate").textContent = `${s.rate} packet${s.rate > 1 ? "s" : ""} / tick`;
}

// ---------- animation ----------

function pulse(at, color) {
  const r = routerByName(at);
  const ring = el("circle", { cx: r.x, cy: r.y, r: RADIUS, class: "pulse", stroke: color }, $("g-fx"));
  setTimeout(() => ring.remove(), 650);
}

function animatePackets(events, duration) {
  const moves = events.filter((e) => e.type === "move");
  const start = performance.now();
  const dots = moves.map((move) => {
    const from = routerByName(move.from), to = routerByName(move.to);
    const g = el("g", {}, $("g-fx"));
    el("circle", { r: 9, fill: colorOf(move.dest), class: "packet" }, g);
    el("text", { y: 3, class: "packet-label" }, g).textContent = move.id;
    return { g, from, to };
  });

  return new Promise((resolve) => {
    function frame(now) {
      const t = Math.min(1, (now - start) / duration);
      const ease = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
      for (const d of dots) {
        const x = d.from.x + (d.to.x - d.from.x) * ease;
        const y = d.from.y + (d.to.y - d.from.y) * ease;
        d.g.setAttribute("transform", `translate(${x},${y})`);
      }
      if (t < 1) return requestAnimationFrame(frame);
      dots.forEach((d) => d.g.remove());
      resolve();
    }
    requestAnimationFrame(frame);
  });
}

function showEffects(events) {
  for (const e of events) {
    if (e.type === "new") pulse(e.at, colorOf(e.to));
    if (e.type === "deliver") pulse(e.at, "var(--good)");
    if (e.type === "drop") pulse(e.at, "var(--bad)");
  }
}

// ---------- actions ----------

function step() {
  return run(async () => {
    const next = await api("/api/step", {});
    const created = next.events.filter((e) => e.type === "new");
    showEffects(created);
    await animatePackets(next.events, tickMs * 0.75);
    render(next);
    showEffects(next.events.filter((e) => e.type !== "new"));
  });
}

async function playLoop() {
  while (playing) {
    const started = performance.now();
    await step();
    await sleep(Math.max(0, tickMs - (performance.now() - started)));
  }
}

function setPlaying(value) {
  playing = value;
  $("play").textContent = playing ? "❚❚ Pause" : "▶ Play";
  $("status").classList.toggle("running", playing);
  $("status").querySelector("span").textContent = playing ? "Running" : "Paused";
  if (playing) playLoop();
}

async function showRoute() {
  const source = $("src").value, destination = $("dst").value;
  const result = await api("/api/route", { source, destination });
  routePath = result.path;
  $("route-card").hidden = false;
  $("path").innerHTML = result.path
    ? result.path.map((n) => `<span class="chip hl">${n}</span>`).join('<span class="arrow">→</span>') +
      `<span class="hint">&nbsp;${result.path.length - 1} hops</span>`
    : `<span class="chip">No route from ${source} to ${destination}</span>`;
  const chips = (list) => list.map((n) => `<span class="chip">${n}</span>`).join(" ") || "–";
  $("trace").innerHTML = result.trace.map((s, i) =>
    `<tr><td>${i + 1}</td><td><span class="chip hl">${s.visit}</span></td>
     <td>${chips(s.added)}</td><td>${chips(s.queue)}</td></tr>`).join("");
  drawRoute();
}

function drawRoute() {
  const group = $("g-route");
  group.innerHTML = "";
  if (!routePath) return;
  for (let i = 0; i + 1 < routePath.length; i++) {
    const a = routerByName(routePath[i]), b = routerByName(routePath[i + 1]);
    const coords = { x1: a.x, y1: a.y, x2: b.x, y2: b.y };
    el("line", { ...coords, class: "route-line" }, group);
    el("line", { ...coords, class: "route-flow" }, group);
  }
}

function saveSettings() {
  run(async () => render(await api("/api/settings", {
    traffic: Number($("traffic").value),
    capacity: Number($("capacity").value),
    rate: Number($("rate").value),
  })));
}

// ---------- start up ----------

function setup() {
  const names = state.routers.map((r) => r.name);
  for (const [id, value] of [["src", "R1"], ["dst", "R8"]]) {
    $(id).innerHTML = names.map((n) => `<option>${n}</option>`).join("");
    $(id).value = value;
  }
  $("legend").innerHTML = "Packet colour = destination:&nbsp;" +
    names.map((n) => `<span><i style="background:${colorOf(n)}"></i>${n}</span>`).join("");

  $("play").onclick = () => setPlaying(!playing);
  $("step").onclick = () => { if (!playing) step(); };
  $("reset").onclick = () => run(async () => {
    setPlaying(false);
    routePath = null;
    $("route-card").hidden = true;
    drawRoute();
    render(await api("/api/reset", {}));
  });
  document.querySelectorAll("#speed button").forEach((button) => {
    button.onclick = () => {
      tickMs = Number(button.dataset.ms);
      document.querySelectorAll("#speed button").forEach((b) => b.classList.toggle("on", b === button));
    };
  });
  document.querySelectorAll("[data-count]").forEach((button) => {
    button.onclick = () => run(async () => {
      const next = await api("/api/send", { source: $("src").value, destination: $("dst").value,
                                            count: Number(button.dataset.count) });
      render(next);
      showEffects(next.events);
    });
  });
  $("swap").onclick = () => { [$("src").value, $("dst").value] = [$("dst").value, $("src").value]; };
  $("show-route").onclick = () => run(showRoute);
  $("clear-route").onclick = () => { routePath = null; $("route-card").hidden = true; drawRoute(); };
  for (const id of ["traffic", "capacity", "rate"]) {
    $(id).oninput = () => { $("v-" + id).textContent = $(id).value; };
    $(id).onchange = saveSettings;
  }
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "SELECT" || e.target.tagName === "INPUT") return;
    if (e.code === "Space") { e.preventDefault(); setPlaying(!playing); }
    if (e.key === "s" && !playing) step();
  });
}

api("/api/state").then((first) => { state = first; setup(); render(first); });
