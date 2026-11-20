// Lightweight SVG charts (no library). Thin marks, recessive grid, legend for
// 2+ series plus end-of-line direct labels, crosshair tooltip on hover.

import { esc } from "./ui.js";

const NS = "http://www.w3.org/2000/svg";

function niceMax(v) {
  if (v <= 0) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * p >= v) return m * p;
  return 10 * p;
}

export class LineChart {
  constructor(container, { series, height = 210, xLabel = "tick" }) {
    this.el = container;
    this.series = series;
    this.height = height;
    this.xLabel = xLabel;
    this.data = [];
    container.classList.add("chart");
    container.innerHTML =
      `<div class="chart-legend">${series.map((s) => `<span><i style="background:${s.color}"></i>${esc(s.label)}</span>`).join("")}</div>` +
      `<svg></svg><div class="tooltip" style="display:none"></div>`;
    this.svg = container.querySelector("svg");
    this.tip = container.querySelector(".tooltip");
    this.svg.addEventListener("mousemove", (e) => this.hover(e));
    this.svg.addEventListener("mouseleave", () => { this.hoverIdx = null; this.tip.style.display = "none"; this.draw(); });
  }

  update(data) {
    this.data = data || [];
    this.draw();
  }

  geometry() {
    const w = Math.max(280, this.el.clientWidth || 600);
    const h = this.height;
    const m = { l: 40, r: 74, t: 8, b: 24 };
    const n = this.data.length;
    const x0 = n ? this.data[0].tick : 0;
    const x1 = n ? this.data[n - 1].tick : 1;
    let ymax = 0;
    for (const d of this.data) for (const s of this.series) ymax = Math.max(ymax, d[s.key] || 0);
    ymax = Math.max(4, niceMax(ymax));   // counts: keep whole-number ticks
    const sx = (x) => m.l + ((x - x0) / Math.max(1, x1 - x0)) * (w - m.l - m.r);
    const sy = (y) => m.t + (1 - y / ymax) * (h - m.t - m.b);
    return { w, h, m, x0, x1, ymax, sx, sy };
  }

  draw() {
    const g = this.geometry();
    const { w, h, m, ymax, sx, sy } = g;
    const parts = [];
    for (let i = 0; i <= 4; i++) {
      const v = Math.round((ymax * i) / 4 * 100) / 100;
      const y = sy(v);
      parts.push(`<line class="grid-line" x1="${m.l}" x2="${w - m.r}" y1="${y}" y2="${y}"/>`);
      parts.push(`<text class="axis-label" x="${m.l - 8}" y="${y + 3.5}" text-anchor="end">${Number.isInteger(v) ? v : v.toFixed(1)}</text>`);
    }
    if (this.data.length) {
      parts.push(`<text class="axis-label" x="${m.l}" y="${h - 4}">t=${g.x0}</text>`);
      parts.push(`<text class="axis-label" x="${w - m.r}" y="${h - 4}" text-anchor="end">t=${g.x1} ms</text>`);
    }
    if (this.data.length > 1) {
      const ends = [];
      for (const s of this.series) {
        const pts = this.data.map((d) => `${sx(d.tick).toFixed(1)},${sy(d[s.key] || 0).toFixed(1)}`).join(" ");
        parts.push(`<polyline class="series-line" stroke="${s.color}" points="${pts}"/>`);
        const last = this.data[this.data.length - 1];
        ends.push({ y: sy(last[s.key] || 0), label: `${s.label} ${last[s.key] || 0}` });
      }
      // direct end labels, nudged apart to avoid collisions
      ends.sort((a, b) => a.y - b.y);
      for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13;
      for (const e of ends) parts.push(`<text class="end-label" x="${w - m.r + 6}" y="${e.y + 4}">${esc(e.label)}</text>`);
    } else {
      parts.push(`<text class="axis-label" x="${(w - m.r + m.l) / 2}" y="${h / 2}" text-anchor="middle">Run the simulation to collect samples</text>`);
    }
    if (this.hoverIdx != null && this.data[this.hoverIdx]) {
      const d = this.data[this.hoverIdx];
      const x = sx(d.tick);
      parts.push(`<line class="crosshair" x1="${x}" x2="${x}" y1="${m.t}" y2="${h - m.b}"/>`);
      for (const s of this.series) parts.push(`<circle class="hover-dot" cx="${x}" cy="${sy(d[s.key] || 0)}" r="4.5" fill="${s.color}"/>`);
    }
    this.svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    this.svg.setAttribute("height", h);
    this.svg.innerHTML = parts.join("");
  }

  hover(e) {
    if (this.data.length < 2) return;
    const g = this.geometry();
    const rect = this.svg.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * g.w;
    let best = 0, bestDist = Infinity;
    this.data.forEach((d, i) => { const dist = Math.abs(g.sx(d.tick) - x); if (dist < bestDist) { bestDist = dist; best = i; } });
    this.hoverIdx = best;
    const d = this.data[best];
    this.tip.innerHTML = `<div class="tt-title">t = ${d.tick} ms</div>` +
      this.series.map((s) => `<div class="tt-row"><span><i style="background:${s.color}"></i> ${esc(s.label)}</span><b>${d[s.key] ?? 0}</b></div>`).join("");
    this.tip.style.display = "block";
    this.tip.style.left = `${(g.sx(d.tick) / g.w) * rect.width}px`;
    this.tip.style.top = `${30}px`;
    this.draw();
  }
}

// Horizontal bars: rows = [{name, value, max, color, text, tip}]
export function hbars(container, rows) {
  if (!rows.length) { container.innerHTML = `<div class="empty">No data</div>`; return; }
  container.classList.add("chart");
  container.innerHTML = rows.map((r, i) => `
    <div class="hbar-row" data-i="${i}">
      <span class="name">${esc(r.name)}</span>
      <div class="hbar-track"><div class="hbar-fill" style="width:${r.max ? Math.min(100, (r.value / r.max) * 100) : 0}%;background:${r.color}"></div></div>
      <span class="val">${esc(r.text)}</span>
    </div>`).join("") + `<div class="tooltip" style="display:none"></div>`;
  const tip = container.querySelector(".tooltip");
  container.querySelectorAll(".hbar-row").forEach((row) => {
    row.addEventListener("mouseenter", () => {
      const r = rows[Number(row.dataset.i)];
      tip.innerHTML = r.tip;
      tip.style.display = "block";
      tip.style.left = `${row.offsetLeft + row.offsetWidth / 2}px`;
      tip.style.top = `${row.offsetTop}px`;
    });
    row.addEventListener("mouseleave", () => { tip.style.display = "none"; });
  });
}

// Segmented 100 % bar with a legend: segments = [{label, value, color}]
export function segBar(container, segments, unit = "") {
  const total = segments.reduce((a, s) => a + s.value, 0);
  container.innerHTML =
    `<div class="seg-bar">${total ? segments.filter((s) => s.value > 0).map((s) =>
      `<div style="flex-grow:${s.value};background:${s.color}" title="${esc(s.label)}: ${s.value}${unit}"></div>`).join("") : ""}</div>` +
    `<div class="chart-legend" style="margin:8px 0 0">${segments.map((s) =>
      `<span><i class="box" style="background:${s.color}"></i>${esc(s.label)} <b style="color:var(--text)">${s.value}</b></span>`).join("")}</div>`;
}
