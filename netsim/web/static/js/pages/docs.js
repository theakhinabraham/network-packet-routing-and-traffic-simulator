import { api } from "../api.js";
import { esc } from "../ui.js";

let loaded = false;
let el;

export default {
  id: "docs",
  title: "Documentation",
  sub: "Problem statement, data structures, algorithms, complexity, limitations",

  mount(root) {
    el = root;
    el.innerHTML = `<div class="docs-layout"><nav class="docs-toc" data-doc="toc"></nav><article class="prose" data-doc="body"><p class="muted">Loading…</p></article></div>`;
  },

  update() {},

  async show() {
    if (loaded) return;
    try {
      const { html, toc } = await api.get("/api/docs");
      el.querySelector('[data-doc="body"]').innerHTML = html;
      el.querySelector('[data-doc="toc"]').innerHTML = toc
        .map((t) => `<a class="l${t.level}" href="#docs" data-target="${esc(t.id)}">${esc(t.text)}</a>`).join("");
      el.querySelector('[data-doc="toc"]').addEventListener("click", (e) => {
        const a = e.target.closest("[data-target]");
        if (!a) return;
        e.preventDefault();
        document.getElementById(a.dataset.target)?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
      loaded = true;
    } catch (e) {
      el.querySelector('[data-doc="body"]').innerHTML = `<p>${esc(e.message)}</p>`;
    }
  },
};
