import { api } from "../api.js";
import { mountTraversal } from "../traversal.js";
import { PRIORITIES, esc, icon, icons, toast } from "../ui.js";

let els, player, tab = "queue", adjSig = "";
let selectTab = () => {};
const SHORT = { Critical: "Crit", High: "High", Normal: "Norm", Low: "Low" };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export default {
  id: "lab",
  title: "Data Structures Lab",
  sub: "Operate the project's own Queue, Binary Heap, Linked List and Graph step by step",

  mount(el) {
    el.innerHTML = `
      <div class="tabs" data-l="tabs">
        <button data-tab="queue" class="active">${icon("list-ordered")}Queue</button>
        <button data-tab="pq">${icon("list-tree")}Priority Queue (Binary Heap)</button>
        <button data-tab="ll">${icon("link")}Linked List</button>
        <button data-tab="graph">${icon("network")}Graph</button>
      </div>

      <!-- ============================== QUEUE -->
      <div class="tab-panel active" data-panel="queue">
        <div class="split">
          <div class="card">
            <div class="card-head"><h2>${icon("list-ordered")}FIFO Queue — router packet buffer</h2>
              <span class="sub">netsim/data_structures/queue.py · built on the doubly linked list</span></div>
            <div class="card-body" style="border-bottom:1px solid var(--border-soft)">
              <div class="row wrap">
                <input class="input" data-q="label" placeholder="Packet label (auto)" style="width:170px">
                <select class="input" data-q="priority" style="width:120px">${PRIORITIES.map((p) => `<option ${p === "Normal" ? "selected" : ""}>${p}</option>`).join("")}</select>
                <button class="btn primary" data-qop="enqueue">${icon("log-in")}enqueue()</button>
                <button class="btn" data-qop="dequeue">${icon("log-out")}dequeue()</button>
                <button class="btn" data-qop="peek">${icon("eye")}peek()</button>
                <button class="btn ghost" data-qop="clear">${icon("trash-2")}clear()</button>
                <span class="grow"></span>
                <label class="small muted">Capacity</label>
                <input class="input" type="number" min="1" max="12" value="6" data-q="capacity" style="width:70px">
              </div>
            </div>
            <div class="stage" data-q="stage"></div>
            <div class="card-body" style="border-top:1px solid var(--border-soft)">
              <div class="row wrap small" data-q="facts"></div>
            </div>
          </div>
          <div class="side-stack">
            <div class="card"><div class="card-head"><h2>${icon("terminal")}Operations</h2></div><ul class="op-log" data-q="log"></ul></div>
            <div class="card"><div class="card-body small">
              <div class="section-title" style="margin-top:0">How it works</div>
              <p class="muted" style="margin:0 0 8px">enqueue appends a node at the <b>tail</b>; dequeue unlinks the <b>head</b>. Both just move a pointer, so they are <b>O(1)</b> and no elements are shifted.</p>
              <p class="muted" style="margin:0">With a capacity the queue becomes a <b>drop-tail buffer</b>: when full, the arriving packet is dropped — exactly what a router does on congestion.</p>
            </div></div>
          </div>
        </div>
      </div>

      <!-- ============================== PRIORITY QUEUE -->
      <div class="tab-panel" data-panel="pq">
        <div class="split">
          <div class="card">
            <div class="card-head"><h2>${icon("list-tree")}Binary Min-Heap Priority Queue — packet scheduler</h2>
              <span class="sub">binary_heap.py + priority_queue.py</span></div>
            <div class="card-body" style="border-bottom:1px solid var(--border-soft)">
              <div class="row wrap">
                <input class="input" data-h="label" placeholder="Packet label (auto)" style="width:150px">
                <select class="input" data-h="priority" style="width:120px">${PRIORITIES.map((p) => `<option ${p === "Normal" ? "selected" : ""}>${p}</option>`).join("")}</select>
                <button class="btn primary" data-hop="insert">${icon("plus")}insert()</button>
                <button class="btn" data-hop="random">${icon("shuffle")}insert random</button>
                <button class="btn" data-hop="extract">${icon("arrow-up-from-line")}extract_min()</button>
                <button class="btn" data-hop="peek">${icon("eye")}peek()</button>
                <button class="btn" data-hop="heapify">${icon("binary")}heapify(7)</button>
                <button class="btn ghost" data-hop="clear">${icon("trash-2")}clear()</button>
              </div>
            </div>
            <div class="card-body">
              <svg class="heap-svg" data-h="tree"></svg>
              <div class="section-title">Underlying array — parent(i) = (i−1)//2, children 2i+1 and 2i+2</div>
              <div class="heap-array" data-h="array"></div>
              <div class="row" style="margin-top:6px">
                <span class="frame-caption grow" data-h="caption"></span>
                <span class="small" data-h="valid"></span>
              </div>
            </div>
          </div>
          <div class="side-stack">
            <div class="card"><div class="card-head"><h2>${icon("terminal")}Operations</h2>
              <div class="right"><label class="small muted">Animation</label>
                <select class="input" data-h="speed" style="width:96px;height:28px"><option value="900">Slow</option><option value="550" selected>Normal</option><option value="250">Fast</option></select></div></div>
              <ul class="op-log" data-h="log"></ul></div>
            <div class="card"><div class="card-body small">
              <div class="section-title" style="margin-top:0">Ordering rule</div>
              <p class="muted" style="margin:0 0 8px">Key = (priority, arrival sequence). Critical(0) &lt; High(1) &lt; Normal(2) &lt; Low(3); equal priorities leave in <b>arrival order</b>, so the heap is fair without any sorting.</p>
              <p class="muted" style="margin:0"><b>insert</b>: place at the next leaf, sift up — O(log n).<br><b>extract_min</b>: remove root, move last leaf to the root, sift down — O(log n).<br><b>heapify</b>: Floyd's bottom-up build — O(n).</p>
              <div class="row wrap" style="margin-top:10px"><span class="badge" style="color:var(--warning)">■ compared</span><span class="badge" style="color:var(--accent)">■ swapped</span></div>
            </div></div>
          </div>
        </div>
      </div>

      <!-- ============================== LINKED LIST -->
      <div class="tab-panel" data-panel="ll">
        <div class="split">
          <div class="card">
            <div class="card-head"><h2>${icon("link")}Doubly Linked List — packet history &amp; event log</h2>
              <span class="sub">netsim/data_structures/linked_list.py</span></div>
            <div class="card-body" style="border-bottom:1px solid var(--border-soft)">
              <div class="row wrap">
                <input class="input" data-k="label" placeholder="Record label / ID to find" style="width:190px">
                <button class="btn primary" data-kop="append">${icon("arrow-right-to-line")}append()</button>
                <button class="btn" data-kop="prepend">${icon("arrow-left-to-line")}prepend()</button>
                <button class="btn" data-kop="search">${icon("search")}search()</button>
                <button class="btn" data-kop="remove">${icon("x")}remove()</button>
                <button class="btn" data-kop="remove_first">${icon("scissors")}remove_first()</button>
                <button class="btn" data-kop="traverse">${icon("footprints")}traverse()</button>
                <button class="btn" data-kop="load">${icon("download")}Load packet history</button>
                <button class="btn ghost" data-kop="clear">${icon("trash-2")}clear()</button>
              </div>
            </div>
            <div class="stage" data-k="stage" style="min-height:190px"></div>
            <div class="card-body" style="border-top:1px solid var(--border-soft)"><div class="row wrap small" data-k="facts"></div></div>
          </div>
          <div class="side-stack">
            <div class="card"><div class="card-head"><h2>${icon("terminal")}Operations</h2></div><ul class="op-log" data-k="log"></ul></div>
            <div class="card"><div class="card-body small">
              <div class="section-title" style="margin-top:0">How it works</div>
              <p class="muted" style="margin:0 0 8px">Each node stores a value plus <b>prev</b> and <b>next</b> references. The list keeps <b>head</b>, <b>tail</b> and a size counter.</p>
              <p class="muted" style="margin:0">append / prepend / remove_first are <b>O(1)</b>. search and remove-by-value walk from the head — <b>O(n)</b> — which the highlight shows node by node. The simulator's packet history and activity log are instances of this class.</p>
            </div></div>
          </div>
        </div>
      </div>

      <!-- ============================== GRAPH -->
      <div class="tab-panel" data-panel="graph">
        <div class="card">
          <div class="card-head"><h2>${icon("network")}Adjacency lists of the current network</h2>
            <span class="sub">each vertex owns a linked list of AdjEntry nodes (neighbour reference + shared link object)</span></div>
          <div class="card-body" data-l="adj"></div>
        </div>
        <div class="card mt" data-l="player"></div>
      </div>`;
    icons(el);
    els = Object.fromEntries([...el.querySelectorAll("[data-l]")].map((n) => [n.dataset.l, n]));
    els.tabs.addEventListener("click", (e) => {
      const b = e.target.closest("[data-tab]");
      if (!b) return;
      selectTab(b.dataset.tab);
    });
    selectTab = (name) => {
      const b = els.tabs.querySelector(`[data-tab="${name}"]`);
      if (!b) return;
      tab = name;
      els.tabs.querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
      el.querySelectorAll("[data-panel]").forEach((p) => p.classList.toggle("active", p.dataset.panel === tab));
      if (tab === "graph") { adjSig = ""; loadAdjacency(); }
    };
    player = mountTraversal(els.player, { title: "Graph traversal (BFS / Dijkstra)" });
    initQueue(el);
    initHeap(el);
    initList(el);
    api.get("/api/lab/state").then((s) => { renderQueue(s.queue); renderHeap(s.pq.heap, {}); heapValid(s.pq); renderList(s.ll, {}); });
  },

  show(sub) { if (sub) selectTab(sub); },

  update(snap) {
    if (tab === "graph") {
      player.update(snap);
      const s = snap.routers.map((r) => r.id + r.online).join() + snap.links.map((l) => l.id + l.active + l.latency).join();
      if (s !== adjSig) { adjSig = s; loadAdjacency(); }
    }
  },
};

function logOp(list, message, complexity) {
  const li = document.createElement("li");
  li.innerHTML = `<span>${esc(message)}</span>${complexity ? `<span class="cx">${esc(complexity)}</span>` : ""}`;
  list.prepend(li);
  while (list.children.length > 40) list.lastChild.remove();
}

// ===================================================================== QUEUE
let Q = {};
function initQueue(root) {
  Q = Object.fromEntries([...root.querySelectorAll("[data-q]")].map((n) => [n.dataset.q, n]));
  root.querySelectorAll("[data-qop]").forEach((b) => b.addEventListener("click", () => queueOp(b.dataset.qop)));
  Q.label.addEventListener("keydown", (e) => { if (e.key === "Enter") queueOp("enqueue"); });
  Q.capacity.addEventListener("change", () => queueOp("capacity"));
}

async function queueOp(op) {
  if (op === "dequeue") {
    const first = Q.stage.querySelector(".ds-node .ds-box:not(.slot-empty)");
    if (first) { first.classList.add("leaving"); await sleep(300); }
  }
  try {
    const res = await api.post("/api/lab/queue", { op, label: Q.label.value || null, priority: Q.priority.value, capacity: Number(Q.capacity.value) });
    Q.label.value = "";
    renderQueue(res.state, op, res);
    logOp(Q.log, res.message, res.complexity);
  } catch (e) { toast(e.message, "error"); }
}

function renderQueue(state, op, res) {
  const parts = [];
  state.items.forEach((it, i) => {
    const isNew = op === "enqueue" && i === state.items.length - 1 && !res?.result?.dropped;
    const peek = op === "peek" && i === 0;
    parts.push(`<div class="ds-node">
      ${i === 0 ? `<span class="tag">HEAD · front</span>` : ""}
      ${i === state.items.length - 1 ? `<span class="tag bottom">TAIL · back</span>` : ""}
      <div class="ds-box p-${it.priority_name}${isNew ? " enter" : ""}${peek ? " hit" : ""}">
        <div class="val"><b>${esc(it.label)}</b><span>${esc(it.priority_name)} · #${it.arrival}</span></div>
        <div class="ptr">next</div>
      </div></div>`);
    parts.push(`<div class="ds-arrow">→</div>`);
  });
  for (let i = state.items.length; i < state.capacity; i++) {
    parts.push(`<div class="ds-node"><div class="ds-box slot-empty"><div class="val"><b>free</b><span>slot ${i + 1}</span></div></div></div>`);
    if (i < state.capacity - 1) parts.push(`<div class="ds-arrow" style="opacity:.2">·</div>`);
  }
  if (!state.items.length && !state.capacity) parts.push(`<div class="ds-null">empty</div>`);
  if (state.items.length) parts.splice(state.items.length * 2 - 1, 1, `<div class="ds-arrow">→</div><div class="ds-null">None</div><div style="width:18px"></div>`);
  Q.stage.innerHTML = `<div class="ds-row">${parts.join("")}</div>`;
  if (res?.result?.dropped) {
    Q.stage.insertAdjacentHTML("beforeend", `<div class="ds-node" style="margin-left:16px"><div class="ds-box p-Critical leaving" style="animation-delay:.4s"><div class="val"><b>${esc(res.result.dropped.label)}</b><span style="color:var(--danger)">DROPPED</span></div></div></div>`);
  }
  Q.facts.innerHTML = `<span class="chip">size() = ${state.size}</span><span class="chip">capacity = ${state.capacity}</span>
    <span class="chip">is_empty() = ${state.is_empty}</span><span class="chip">is_full() = ${state.is_full}</span>
    <span class="chip">front = ${esc(state.front ?? "None")}</span><span class="chip">back = ${esc(state.back ?? "None")}</span>`;
}

// ====================================================================== HEAP
let H = {};
let heapAnim = 0;
function initHeap(root) {
  H = Object.fromEntries([...root.querySelectorAll("[data-h]")].map((n) => [n.dataset.h, n]));
  root.querySelectorAll("[data-hop]").forEach((b) => b.addEventListener("click", () => heapOp(b.dataset.hop)));
  H.label.addEventListener("keydown", (e) => { if (e.key === "Enter") heapOp("insert"); });
}

async function heapOp(op) {
  try {
    const res = await api.post("/api/lab/pq", { op, label: H.label.value || null, priority: H.priority.value, count: 7 });
    H.label.value = "";
    logOp(H.log, res.message, res.complexity);
    heapValid(res.state);
    if (op === "peek") {
      renderHeap(res.state.heap, { hit: res.result ? 0 : -1 });
      H.caption.textContent = res.message;
      return;
    }
    if (!res.frames.length) { renderHeap(res.state.heap, {}); H.caption.textContent = res.message; return; }
    const run = ++heapAnim;
    for (const f of res.frames) {
      if (run !== heapAnim) return;   // a newer operation started
      renderHeap(f.heap, f);
      H.caption.textContent = caption(f, res);
      await sleep(Number(H.speed.value));
    }
    H.caption.textContent = res.message;
  } catch (e) { toast(e.message, "error"); }
}

function caption(f, res) {
  const lbl = (i) => (f.heap[i] ? `${f.heap[i].label}[${i}]` : `[${i}]`);
  switch (f.event) {
    case "append": return `Place ${lbl(f.i)} at the next free leaf (index ${f.i})`;
    case "compare": return `Compare ${lbl(f.i)} with ${lbl(f.j)}`;
    case "swap": return `Swap ${lbl(f.i)} ↔ ${lbl(f.j)} — heap property restored one level`;
    case "remove-root": return `Remove the root ${f.heap[0]?.label} (highest priority, earliest arrival)`;
    case "move-last-to-root": return `Move the last leaf to the root, then sift down`;
    case "array": return `Unordered array of ${f.heap.length} packets — heapify sifts down from the last parent to the root`;
    case "done": return res.message;
    default: return f.event;
  }
}

function heapValid(state) {
  H.valid.innerHTML = state.size ? (state.valid ? `<span style="color:var(--success)">✓ heap property holds</span> · size ${state.size}` : `<span style="color:var(--danger)">✗ heap property violated</span>`) : `<span class="faint">size 0</span>`;
}

function renderHeap(heap, f) {
  const cls = (i) => {
    if (f.event === "swap" && (i === f.i || i === f.j)) return "swp";
    if (f.event === "compare" && (i === f.i || i === f.j)) return "cmp";
    if (f.event === "append" && i === f.i) return "swp";
    if (f.event === "remove-root" && i === 0) return "root-out";
    if (f.event === "move-last-to-root" && i === 0) return "swp";
    if (f.hit === i) return "swp";
    return "";
  };
  // tree
  const svg = H.tree;
  const width = Math.max(600, svg.clientWidth || 600);
  const depth = Math.max(1, Math.floor(Math.log2(Math.max(1, heap.length))) + 1);
  const levelH = Math.min(78, 300 / depth);
  const pos = heap.map((_, i) => {
    const level = Math.floor(Math.log2(i + 1));
    const idxInLevel = i - (2 ** level - 1);
    const slots = 2 ** level;
    return { x: ((idxInLevel + 0.5) / slots) * width, y: 36 + level * levelH };
  });
  const parts = [];
  heap.forEach((_, i) => { if (i > 0) { const p = pos[Math.floor((i - 1) / 2)]; parts.push(`<line class="edge" x1="${p.x}" y1="${p.y}" x2="${pos[i].x}" y2="${pos[i].y}"/>`); } });
  heap.forEach((n, i) => {
    parts.push(`<g class="node p-${n.priority_name} ${cls(i)}" transform="translate(${pos[i].x},${pos[i].y})">
      <circle r="27"/><text class="lbl" y="-5">${esc(n.label)}</text><text class="pr" y="9">${SHORT[n.priority_name] || esc(n.priority_name)} #${n.seq}</text>
      <text class="ix" y="40">[${i}]</text></g>`);
  });
  if (!heap.length) parts.push(`<text x="${width / 2}" y="120" text-anchor="middle" fill="var(--faint)" font-size="13">Empty heap — insert some packets</text>`);
  svg.setAttribute("viewBox", `0 0 ${width} ${Math.max(140, 60 + depth * levelH)}`);
  svg.style.height = `${Math.max(140, 60 + depth * levelH)}px`;
  svg.innerHTML = parts.join("");
  // array
  H.array.innerHTML = heap.map((n, i) => `<div class="cell ${cls(i)}"><b>${esc(n.label)}</b><span>${esc(n.priority_name)} #${n.seq}</span><i>${i}</i></div>`).join("") || `<span class="faint small">[]</span>`;
}

// ================================================================ LINKED LIST
let K = {};
let listState = null;
function initList(root) {
  K = Object.fromEntries([...root.querySelectorAll("[data-k]")].map((n) => [n.dataset.k, n]));
  root.querySelectorAll("[data-kop]").forEach((b) => b.addEventListener("click", () => listOp(b.dataset.kop)));
  K.label.addEventListener("keydown", (e) => { if (e.key === "Enter") listOp("append"); });
}

async function listOp(op) {
  if ((op === "search" || op === "remove") && !K.label.value.trim()) { toast("Enter the label to search for", "error"); return; }
  try {
    const res = await api.post("/api/lab/ll", { op, label: K.label.value || null });
    logOp(K.log, res.message, res.complexity);
    if (["search", "remove", "traverse"].includes(op)) {
      // animate the walk over the list as it was BEFORE the operation
      const before = listState;
      for (const i of res.visited) {
        renderList(before, { visit: i });
        await sleep(op === "traverse" ? 320 : 420);
      }
      if (res.found_index >= 0) { renderList(before, { hit: res.found_index }); await sleep(650); }
    }
    if (op !== "search") K.label.value = op === "remove" ? "" : K.label.value;
    if (op === "append" || op === "prepend") K.label.value = "";
    renderList(res.state, { added: op === "append" ? res.state.size - 1 : op === "prepend" ? 0 : -1, hit: op === "search" ? res.found_index : -1 });
  } catch (e) { toast(e.message, "error"); }
}

function renderList(state, f) {
  if (!state) return;
  listState = state;
  const n = state.nodes.length;
  if (!n) {
    K.stage.innerHTML = `<div class="ds-row"><div class="ds-node"><span class="tag">HEAD</span><div class="ds-null">None</div></div><div style="width:20px"></div><div class="ds-node"><span class="tag bottom">TAIL</span><div class="ds-null">None</div></div><span class="faint small" style="margin-left:18px">Empty list — append a record or load the packet history</span></div>`;
  } else {
    const parts = [`<div class="ds-null">None</div><div class="ds-arrow">⇠<br>⇢</div>`];
    state.nodes.forEach((nd, i) => {
      const c = [f.visit === i ? "visit" : "", f.hit === i ? "hit" : "", f.added === i ? "enter" : ""].join(" ");
      parts.push(`<div class="ds-node">${i === 0 ? `<span class="tag">HEAD</span>` : ""}${i === n - 1 ? `<span class="tag bottom">TAIL</span>` : ""}
        <div class="ds-box ${c}"><div class="ptr prev">prev</div><div class="val"><b>${esc(nd.label)}</b><span>${esc(nd.detail || "")}</span></div><div class="ptr">next</div></div>
        ${i !== 0 && i !== n - 1 ? `<span class="idx">[${i}]</span>` : ""}</div>`);
      parts.push(`<div class="ds-arrow">⇢<br>⇠</div>`);
    });
    parts.push(`<div class="ds-null">None</div>`);
    K.stage.innerHTML = `<div class="ds-row">${parts.join("")}</div>`;
    const focus = f.visit ?? (f.hit >= 0 ? f.hit : f.added);
    if (focus !== undefined && focus >= 0) {
      const node = K.stage.querySelectorAll(".ds-node")[focus];
      if (node) K.stage.scrollLeft = node.offsetLeft - K.stage.clientWidth / 2 + node.offsetWidth / 2;
    }
  }
  K.facts.innerHTML = `<span class="chip">size() = ${state.size}</span><span class="chip">head = ${esc(state.head ?? "None")}</span><span class="chip">tail = ${esc(state.tail ?? "None")}</span>`;
}

// ===================================================================== GRAPH
async function loadAdjacency() {
  try {
    const { vertices } = await api.get("/api/graph/adjacency");
    els.adj.innerHTML = vertices.map((v) => `
      <div class="adj-row"><span class="adj-head ${v.online ? "" : "offline"}">${esc(v.id)}</span><span class="adj-arrow">→</span>
        ${v.adjacency.map((a) => `<span class="adj-node ${a.active ? "" : "inactive"}" title="link ${esc(a.link)}${a.active ? "" : " (inactive)"}">${esc(a.to)} <small>${a.latency}ms</small></span><span class="adj-arrow">⇄</span>`).join("")}
        <span class="ds-null" style="padding:3px 8px">None</span>
        <span class="small faint" style="margin-left:12px;white-space:nowrap">degree ${v.degree}</span></div>`).join("") +
      `<div class="small faint" style="margin-top:10px">Dashed entries are inactive links: they stay in the adjacency list but BFS / Dijkstra skip them. Space O(V + E): each undirected link appears in two lists but is one shared object.</div>`;
  } catch (e) { toast(e.message, "error"); }
}
