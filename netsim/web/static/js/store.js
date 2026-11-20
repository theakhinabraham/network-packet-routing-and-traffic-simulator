// Client-side state: the latest server snapshot plus the simulation clock loop.
//
// The server owns the simulation. While the state is "Running" this loop asks
// for the next tick every (250 ms / speed): 1x = 4 ticks/s, 5x = 20 ticks/s.
// Between ticks the topology view interpolates packet positions so motion is smooth.

import { api } from "./api.js";
import { toast } from "./ui.js";

const listeners = new Set();
const logListeners = new Set();

export const store = {
  snap: null,
  receivedAt: 0,
  events: [],          // newest first, display copy of the server's linked-list log
  lastLogSeq: 0,
};

export function subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); }
export function onLogs(fn) { logListeners.add(fn); return () => logListeners.delete(fn); }

export function apply(snap) {
  if (!snap || !snap.routers) return;
  const epochChanged = store.snap && store.snap.epoch !== snap.epoch;
  store.snap = snap;
  store.receivedAt = performance.now();
  for (const fn of listeners) {
    try { fn(snap); } catch (e) { console.error(e); }
  }
  if (epochChanged) fetchLogs(true);
  else if (snap.last_log_seq !== store.lastLogSeq) fetchLogs();
}

export function tickInterval() {
  const speed = store.snap?.settings?.speed || 1;
  return 250 / speed;
}

// Fractional simulation time used for packet animation.
export function visualTick() {
  const s = store.snap;
  if (!s) return 0;
  if (s.state !== "Running") return s.tick;
  return s.tick + Math.min(1, (performance.now() - store.receivedAt) / tickInterval());
}

let logBusy = false;
let pendingReset = false;
export async function fetchLogs(reset = false) {
  if (logBusy) { if (reset) pendingReset = true; return; }
  logBusy = true;
  if (pendingReset) { reset = true; pendingReset = false; }
  try {
    if (reset) { store.events = []; store.lastLogSeq = 0; }
    const after = store.events.length ? store.events[0].seq : 0;
    const data = await api.get(`/api/logs?after=${after}&limit=300`);
    const fresh = data.events;
    store.events = fresh.concat(store.events).slice(0, 300);
    store.lastLogSeq = data.last_seq;
    store.logSize = data.size;
    for (const fn of logListeners) fn(store.events, fresh);
  } catch (e) {
    console.error(e);
  } finally {
    logBusy = false;
    if (pendingReset) fetchLogs(true);
  }
}

// ------------------------------------------------------------------ actions
export async function action(url, data, method = "post") {
  try {
    const snap = await api[method](url, data);
    apply(snap);
    return snap;
  } catch (err) {
    toast(err.message, "error");
    return null;
  }
}

// --------------------------------------------------------------- clock loop
let loopTimer = null;
let inFlight = false;

async function loop() {
  clearTimeout(loopTimer);
  const s = store.snap;
  let delay = 1500;
  if (s && s.state === "Running" && !inFlight) {
    const started = performance.now();
    inFlight = true;
    try {
      apply(await api.post("/api/sim/tick", { count: 1 }));
    } catch (e) {
      console.error(e);
    } finally {
      inFlight = false;
    }
    delay = Math.max(0, tickInterval() - (performance.now() - started));
  } else if (!document.hidden) {
    try { apply(await api.get("/api/state")); } catch { /* server stopped */ }
  }
  loopTimer = setTimeout(loop, store.snap?.state === "Running" ? delay : 1500);
}

export function kick() {
  // restart the loop immediately (after Start/Resume)
  clearTimeout(loopTimer);
  loopTimer = setTimeout(loop, tickInterval());
}

export async function init() {
  apply(await api.get("/api/state"));
  await fetchLogs(true);
  loopTimer = setTimeout(loop, 500);
}
