// Pan and zoom for the observation map: wheel zooms about the cursor, drag pans, double-click resets.
(() => {
  const svg = document.getElementById('aw-map');
  if (!svg) return;
  const b0 = svg.viewBox.baseVal, size = b0.width;
  // The server draws a square; widen or heighten it to the element's shape so the map fills it.
  const fit = () => {
    const ar = svg.clientWidth / Math.max(1, svg.clientHeight);
    return ar >= 1 ? { x: -(size * ar - size) / 2, y: 0, w: size * ar, h: size } : { x: 0, y: -(size / ar - size) / 2, w: size, h: size / ar };
  };
  let vb = fit(), drag = null, moved = false;
  const mPerUnit = parseFloat(svg.dataset.mPerUnit || '0'), bar = svg.parentElement.querySelector('.aw-map-scale-bar'),
        barText = svg.parentElement.querySelector('.aw-map-scale-text');
  const scale = (mPerPx) => {   // the longest 1/2/5 × 10^n distance that fits in 120 px
    if (!bar || !mPerUnit) return;
    const max = 120 * mPerPx, p = 10 ** Math.floor(Math.log10(max));
    const d = [5, 2, 1].map(k => k * p).find(v => v <= max);
    bar.style.width = (d / mPerPx) + 'px';
    barText.textContent = d >= 1000 ? `${d / 1000} km` : `${d} m`;
  };
  const r0 = 6, px = () => vb.w / svg.clientWidth;   // SVG units per screen pixel
  const apply = () => {
    svg.setAttribute('viewBox', `${vb.x} ${vb.y} ${vb.w} ${vb.h}`);
    const s = px();
    svg.querySelectorAll('.aw-map-dot').forEach(c => c.setAttribute('r', r0 * s));
    scale(s * mPerUnit);
  };
  const toSvg = (e) => {
    const b = svg.getBoundingClientRect();
    return { x: vb.x + (e.clientX - b.left) / b.width * vb.w, y: vb.y + (e.clientY - b.top) / b.height * vb.h };
  };
  const zoomAt = (p, f) => {   // scale the view by f about the SVG point p
    const w = Math.min(size * 4 * Math.max(1, vb.w / vb.h), Math.max(size / 200, vb.w * f));
    const k = w / vb.w;
    vb = { x: p.x - (p.x - vb.x) * k, y: p.y - (p.y - vb.y) * k, w, h: vb.h * k };
    apply();
  };
  svg.addEventListener('wheel', (e) => { e.preventDefault(); zoomAt(toSvg(e), Math.exp(Math.sign(e.deltaY) * 0.2)); }, { passive: false });
  const touches = new Map(); let pinch = null;
  const mid = () => { const [a, b] = [...touches.values()]; return { clientX: (a.x + b.x) / 2, clientY: (a.y + b.y) / 2, d: Math.hypot(a.x - b.x, a.y - b.y) }; };
  svg.addEventListener('pointerdown', (e) => {
    touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (touches.size === 2) { drag = null; moved = true; pinch = mid(); return; }
    if (e.button !== 0) return;
    drag = { x: e.clientX, y: e.clientY, vb: { ...vb } }; moved = false;
  });
  window.addEventListener('pointermove', (e) => {
    if (touches.has(e.pointerId)) touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch && touches.size === 2) { const m = mid(); zoomAt(toSvg(m), pinch.d / Math.max(1, m.d)); pinch = m; return; }
    if (!drag) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!moved && Math.hypot(dx, dy) < 4) return;   // a click on a dot must still open it
    moved = true; svg.classList.add('is-panning');
    const s = drag.vb.w / svg.clientWidth;
    vb = { ...vb, x: drag.vb.x - dx * s, y: drag.vb.y - dy * s };
    apply();
  });
  const end = (e) => { touches.delete(e.pointerId); if (touches.size < 2) pinch = null; drag = null; svg.classList.remove('is-panning'); };
  window.addEventListener('pointerup', end); window.addEventListener('pointercancel', end);
  svg.addEventListener('click', (e) => { if (moved) { e.preventDefault(); moved = false; } }, true);
  svg.addEventListener('dblclick', (e) => { e.preventDefault(); vb = fit(); apply(); });
  window.addEventListener('resize', () => {   // keep the centre and scale, adapt to the new shape
    const cx = vb.x + vb.w / 2, cy = vb.y + vb.h / 2, s = vb.w / Math.max(1, prevW);
    prevW = svg.clientWidth; const w = svg.clientWidth * s, h = svg.clientHeight * s;
    vb = { x: cx - w / 2, y: cy - h / 2, w, h }; apply();
  });
  let prevW = svg.clientWidth;
  // Which cruises are shown and how the dots are coloured. Both are chosen in the browser and kept in the page URL.
  const links = [...svg.querySelectorAll('.aw-map-dots a[data-cruise]')], filter = document.getElementById('map-cruises');
  const chosen = () => new Set(filter ? [...filter.querySelectorAll('input[name=cruise]:checked')].map(i => i.value) : links.map(a => a.dataset.cruise));
  const startInput = document.getElementById("map-start"), endInput = document.getElementById("map-end");
  const remember = (key, values) => {
    const url = new URL(location.href); url.searchParams.delete(key);
    values.forEach(v => url.searchParams.append(key, v)); history.replaceState(null, '', url);
  };
  const fitShown = () => {   // the view that holds the points shown, with a margin; everything when none is shown
    const shown = links.filter(a => !a.classList.contains('is-hidden')).map(a => a.querySelector('circle'));
    if (!shown.length) { vb = fit(); apply(); return; }
    const xs = shown.map(c => +c.getAttribute('cx')), ys = shown.map(c => +c.getAttribute('cy'));
    const ar = svg.clientWidth / Math.max(1, svg.clientHeight), cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    let w = Math.max(Math.max(...xs) - Math.min(...xs), size / 25) * 1.3, h = Math.max(Math.max(...ys) - Math.min(...ys), size / 25) * 1.3;
    if (w / h < ar) w = h * ar; else h = w / ar;
    vb = { x: cx - w / 2, y: cy - h / 2, w, h }; apply();
  };
  const applyFilters = (fitView) => {
    const on = chosen(), preset = document.querySelector('input[name=preset]:checked')?.value || 'all';
    const now = Date.now(), days = preset === '1h' ? 1 / 24 : preset === '24h' ? 1 : 0;
    const range = document.querySelector('.aw-map-date-range'); if (range) range.hidden = preset !== 'custom';
    const lo = days ? now - days * 86400000 : startInput && startInput.value ? Date.parse(startInput.value + "T00:00:00") : -Infinity;
    const hi = days ? Infinity : endInput && endInput.value ? Date.parse(endInput.value + "T23:59:59.999") : Infinity;
    links.forEach(a => {
      const at = a.dataset.timestamp ? Date.parse(a.dataset.timestamp) : NaN;
      const byTime = days ? Number.isFinite(at) && at >= lo && at <= hi : !startInput?.value && !endInput?.value || Number.isFinite(at) && at >= lo && at <= hi;
      a.classList.toggle('is-hidden', !on.has(a.dataset.cruise) || !byTime);
    });
    document.querySelectorAll('.aw-map-legend-cruise [data-cruise]').forEach(li => { li.hidden = !on.has(li.dataset.cruise); });
    const all = new Set(links.map(a => a.dataset.cruise));
    remember('cruise', on.size === all.size ? [] : [...on]);
    remember('start', days || !startInput?.value ? [] : [startInput.value]);
    remember('end', days || !endInput?.value ? [] : [endInput.value]);
    remember('preset', preset === 'all' ? [] : [preset]);
    if (fitView) fitShown();
  };
  const colourBy = (mode) => {
    const attr = 'fill' + mode[0].toUpperCase() + mode.slice(1);
    links.forEach(a => { const c = a.querySelector('circle'); c.setAttribute('fill', c.dataset[attr] || c.dataset.fillCruise); });
    svg.classList.toggle('is-by-concentration', mode === 'concentration');
    ['cruise', 'concentration', 'annotation', 'icewatch'].forEach(name =>
      document.querySelector('.aw-map-legend-' + name)?.toggleAttribute('hidden', mode !== name));
    remember('colour', mode === 'cruise' ? [] : [mode]);
  };
  filter?.addEventListener('change', () => applyFilters(true));
  [startInput, endInput].filter(Boolean).forEach(input => input.addEventListener('change', () => {
    const custom = document.querySelector('input[name=preset][value=custom]'); if (custom) custom.checked = true;
    applyFilters(true);
  }));
  [startInput, endInput].filter(Boolean).forEach(input => input.addEventListener('input', () => {
    const custom = document.querySelector('input[name=preset][value=custom]'); if (custom) custom.checked = true;
    applyFilters(true);
  }));
  document.querySelectorAll('input[name=preset]').forEach(r => r.addEventListener('change', () => {
    if (r.checked) { if (r.value !== 'custom') { if (startInput) startInput.value = ""; if (endInput) endInput.value = ""; } applyFilters(true); }
  }));
  document.querySelectorAll('input[name=colour]').forEach(r => r.addEventListener('change', () => { if (r.checked) colourBy(r.value); }));

  // The card shown while the pointer rests on a point (or a point has the keyboard focus).
  const card = document.getElementById('aw-map-card'), frame = svg.parentElement;
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  const showCard = (a, x, y) => {
    if (!card) return;
    const d = JSON.parse(a.dataset.card || '{}');
    card.replaceChildren();
    if (d.thumb) { const img = el('img'); img.src = d.thumb; img.alt = ''; card.append(img); }
    const text = el('div', 'aw-map-card-text');
    text.append(el('strong', '', d.title || ''));
    [d.time, d.where, d.status].filter(Boolean).forEach(t => text.append(el('span', '', t)));
    if (d.concentration) {
      const conc = el('span', 'aw-map-card-conc'), dot = el('span', 'aw-map-swatch');
      dot.style.background = a.querySelector('circle').dataset.fillConcentration;
      conc.append(dot, document.createTextNode(`Ice ${d.concentration}`)); text.append(conc);
    }
    card.append(text); card.hidden = false;
    const f = frame.getBoundingClientRect(), w = card.offsetWidth, h = card.offsetHeight;
    card.style.left = Math.max(8, Math.min(x - f.left + 16, f.width - w - 8)) + 'px';
    card.style.top = Math.max(8, Math.min(y - f.top + 16, f.height - h - 8)) + 'px';
  };
  const hideCard = () => { if (card) card.hidden = true; };
  svg.addEventListener('pointerover', (e) => { const a = e.target.closest('a[data-card]'); if (a && !drag) showCard(a, e.clientX, e.clientY); });
  svg.addEventListener('pointerout', (e) => { if (e.target.closest('a[data-card]')) hideCard(); });
  svg.addEventListener('focusin', (e) => { const a = e.target.closest('a[data-card]'); if (a) { const r = a.getBoundingClientRect(); showCard(a, r.right, r.bottom); } });
  svg.addEventListener('focusout', hideCard);
  svg.addEventListener('pointerdown', hideCard);

  apply();
  const mode = document.querySelector('input[name=colour]:checked');
  if (mode) colourBy(mode.value);
  applyFilters(chosen().size < new Set(links.map(a => a.dataset.cruise)).size || !!startInput?.value || !!endInput?.value);
})();
