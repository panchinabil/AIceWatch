// Shared pan/zoom viewport for the annotation and rectified images.
(function () {
  "use strict";
  const states = new Map();

  function target(id) { return document.getElementById(id); }
  function host(t) { return t && t.closest(".aw-viewport-host"); }
  function state(id) {
    if (!states.has(id)) {
      const t = target(id);
      if (!t) return null;
      states.set(id, { id, target: t, host: host(t), scale: 1, x: 0, y: 0, pan: false, drag: null });
    }
    return states.get(id);
  }
  function controls(id) { return document.querySelectorAll('[data-viewport-target="' + CSS.escape(id) + '"]'); }
  function scales(id) { return document.querySelectorAll('[data-viewport-scale="' + CSS.escape(id) + '"]'); }
  function paint(s) {
    if (!s || !s.target) return;
    s.target.style.transformOrigin = "center center";
    s.target.style.transform = `translate(${s.x}px, ${s.y}px) scale(${s.scale})`;
    s.host && s.host.classList.toggle("is-panning", !!s.pan);
    s.target.classList.toggle("is-pan-active", !!s.pan);
    scales(s.id).forEach(e => e.textContent = Math.round(s.scale * 100) + "%");
    controls(s.id).forEach(e => {
      if (e.dataset.viewportAction === "pan") {
        e.classList.toggle("is-selected", s.pan);
        e.setAttribute("aria-pressed", String(s.pan));
      }
    });
  }
  function zoom(s, factor, at) {
    if (!s || !s.host) return;
    const old = s.scale, next = Math.max(1, Math.min(8, old * factor));
    if (next === old) return;
    if (at) {
      const r = s.host.getBoundingClientRect(), cx = at.clientX - r.left - r.width / 2,
            cy = at.clientY - r.top - r.height / 2, k = next / old;
      s.x = cx - (cx - s.x) * k;
      s.y = cy - (cy - s.y) * k;
    }
    s.scale = next;
    if (next === 1) { s.x = s.y = 0; }
    clamp(s);
    paint(s);
  }
  function clamp(s) {
    if (!s.host || !s.target) return;
    const hr = s.host.getBoundingClientRect(), tr = s.target.getBoundingClientRect();
    const maxX = Math.max(0, (tr.width - hr.width) / 2), maxY = Math.max(0, (tr.height - hr.height) / 2);
    s.x = Math.max(-maxX, Math.min(maxX, s.x)); s.y = Math.max(-maxY, Math.min(maxY, s.y));
  }
  function reset(s) { s.scale = 1; s.x = s.y = 0; s.pan = false; s.drag = null; paint(s); }
  document.addEventListener("click", function (e) {
    const button = e.target.closest("[data-viewport-action][data-viewport-target]");
    if (!button) return;
    const s = state(button.dataset.viewportTarget); if (!s) return;
    const action = button.dataset.viewportAction;
    if (action === "pan") s.pan = !s.pan;
    else if (action === "in") zoom(s, 1.25);
    else if (action === "out") zoom(s, 0.8);
    else if (action === "reset") reset(s);
    paint(s);
  });
  document.addEventListener("pointerdown", function (e) {
    if (e.target.closest("[data-viewport-action]")) return;
    const h = e.target.closest(".aw-viewport-host");
    if (!h || e.button !== 0) return;
    const entry = [...states.values()].find(s => s.host === h && s.pan);
    if (!entry) return;
    e.preventDefault(); e.stopImmediatePropagation();
    entry.drag = { id: e.pointerId, x: e.clientX, y: e.clientY, tx: entry.x, ty: entry.y };
    try { h.setPointerCapture(e.pointerId); } catch (_) {}
  }, true);
  document.addEventListener("pointermove", function (e) {
    const entry = [...states.values()].find(s => s.drag && s.drag.id === e.pointerId);
    if (!entry) return;
    e.preventDefault(); e.stopImmediatePropagation();
    entry.x = entry.drag.tx + e.clientX - entry.drag.x; entry.y = entry.drag.ty + e.clientY - entry.drag.y;
    clamp(entry); paint(entry);
  }, true);
  function end(e) {
    const entry = [...states.values()].find(s => s.drag && s.drag.id === e.pointerId);
    if (!entry) return;
    try { entry.host.releasePointerCapture(e.pointerId); } catch (_) {}
    entry.drag = null;
  }
  document.addEventListener("pointerup", end, true);
  document.addEventListener("pointercancel", end, true);
  document.addEventListener("wheel", function (e) {
    if (!e.ctrlKey && !e.metaKey) return;
    const h = e.target.closest(".aw-viewport-host");
    if (!h) return;
    const entry = [...states.values()].find(s => s.host === h);
    if (!entry) return;
    e.preventDefault(); zoom(entry, e.deltaY > 0 ? 0.88 : 1.14, e);
  }, { passive: false, capture: true });
  document.addEventListener("aw-mode", function () {
    states.forEach(s => { s.x = s.y = 0; s.scale = 1; s.pan = false; paint(s); });
  });
  document.addEventListener("aw-view", function (e) { const s = state("canvas-stack"); if (s) reset(s); });
  window.AWViewport = {
    isPanning: id => !!(state(id) && state(id).pan),
    reset: id => { const s = state(id); if (s) reset(s); }
  };
  document.querySelectorAll("[data-viewport-target]").forEach(b => state(b.dataset.viewportTarget));
  states.forEach(paint);
})();
