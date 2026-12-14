// Rectified view of the observation page: preview of the sea-plane projection with a metre grid, and extracting a
// rectification from a marker (corners and size, copied from another observation or placed by hand, then saved).
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var base = "/api/rectify/" + encodeURIComponent(window.CRUISE) + "/" + encodeURIComponent(window.STEM);
  var ref = new URLSearchParams(location.search).get("ref"), refq = ref ? "?ref=" + encodeURIComponent(ref) : "";   // an earlier version or a proposal
  var loaded = false, view = null, unsaved = false, markerSea = null;

  function status(text, kind) { var s = $("rect-status"); if (s) { s.textContent = text || ""; s.dataset.kind = kind || ""; } }
  function num(id) { var v = parseFloat(($(id) || {}).value); return isFinite(v) ? v : null; }
  function marker() {
    return { corners: AIceWatch.getCorners(), width_m: num("rect-width"), length_m: num("rect-length"),
             height_m: num("rect-height") || 0, camera_height_m: num("rect-camera-height"), title: (($("rect-title") || {}).value || "").trim() };
  }
  function complete() { var m = marker(); return m.corners.length === 4 && m.width_m > 0 && m.length_m > 0; }
  function setButtons() {
    var ok = complete();
    if ($("rect-run")) $("rect-run").disabled = !ok;
    if ($("rect-save")) $("rect-save").disabled = !(ok && unsaved);
  }
  function markChanged() { unsaved = true; status("Marker not saved."); setButtons(); }

  function fill(m) {
    if (!m) return;
    var set = function (id, v) { if ($(id) && v !== null && v !== undefined) $(id).value = v; };
    set("rect-width", m.width_m); set("rect-length", m.length_m); set("rect-height", m.height_m || 0);
    if (m.camera_height_m) set("rect-camera-height", m.camera_height_m);
    var pairs = []; for (var i = 0; i < 8; i += 2) pairs.push([m.corners[i], m.corners[i + 1]]);
    AIceWatch.setCorners(pairs);
  }

  async function call(url, opts) {
    var r = await fetch(url, opts), d = await r.json().catch(function () { return {}; });
    if (!r.ok) throw new Error(d.error || ("Request failed (" + r.status + ")"));
    return d;
  }
  function post(url, body) { return call(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }

  document.addEventListener("aw-view", function () { if (view) preview(lastStored); });

  async function load() {
    try {
      var d = await call(base + refq);
      if (d.marker) { fill(d.marker); unsaved = false; }
      $("rect-source").textContent = d.source ? "Homography: " + d.source : "";
      setButtons();
      if (d.has_homography) await preview(true);   // a saved marker is shown as saved, under its name
      status(d.marker ? "Marker loaded." : d.has_homography ? "Showing the image with the rectification in use." : "");
    } catch (e) { status(e.message, "error"); }
  }

  var lastStored = true;
  async function preview(stored) {
    var body = stored ? {} : marker();
    body.range_m = num("rect-range") || 100;
    if (window.AW_VIEW >= 0) body.view = window.AW_VIEW;   // project the view shown on the canvas
    lastStored = stored;
    var run = $("rect-run"); if (run) run.classList.add("htmx-request");
    status("Projecting the image…");
    try {
      var d = await post(base + "/preview" + refq, body);
      view = d; markerSea = d.marker_sea;
      var img = $("rect-img");
      img.onload = function () { $("rect-stack").style.setProperty("--ar", img.naturalWidth / img.naturalHeight); $("rect-stack").hidden = false; $("rect-empty").hidden = true; drawGrid(); };
      img.src = d.image;
      $("rect-source").textContent = "Homography: " + d.source;
      status(unsaved ? "Previewed with the marker above. Save it to use it for this image." : "Projected.", unsaved ? "" : "ok");
    } catch (e) { status(e.message, "error"); }
    finally { if (run) run.classList.remove("htmx-request"); }
  }

  function drawGrid() {
    var img = $("rect-img"), c = $("rect-grid-canvas");
    if (!view || !img.naturalWidth) return;
    var w = img.clientWidth, h = img.clientHeight, dpr = window.devicePixelRatio || 1;
    c.width = w * dpr; c.height = h * dpr; c.style.width = w + "px"; c.style.height = h + "px";
    var ctx = c.getContext("2d"); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h);
    var x0 = view.extent[0], y0 = view.extent[1], x1 = view.extent[2], y1 = view.extent[3];
    var sx = w / (x1 - x0), sy = h / (y1 - y0);
    var px = function (x) { return (x - x0) * sx; }, py = function (y) { return (y1 - y) * sy; };
    var step = num("rect-grid");
    if (!(step > 0)) step = 10;   // empty, zero or negative input would never end the loops below
    while ((x1 - x0) / step > 60 || (y1 - y0) / step > 60) step *= 2;   // keep the grid readable
    ctx.lineWidth = 1; ctx.font = "11px Inter, sans-serif"; ctx.fillStyle = "rgba(255,255,255,.95)";
    ctx.shadowColor = "rgba(0,0,0,.7)"; ctx.shadowBlur = 2;
    // Label only every n-th line so labels stay at least ~56 px (x) / 24 px (y) apart on screen.
    var nx = Math.max(1, Math.ceil(56 / (step * sx))), ny = Math.max(1, Math.ceil(24 / (step * sy)));
    // y labels sit in a left column and x labels in a bottom row; skip labels where the two meet or that would be clipped.
    var label = function (v) { return +v.toFixed(2) + " m"; }, colW = 0, k;
    for (k = Math.ceil(y0 / step); k * step <= y1; k++) colW = Math.max(colW, ctx.measureText(label(k * step)).width);
    k = Math.ceil(x0 / step);
    for (var x = k * step; x <= x1; x += step, k++) {
      ctx.strokeStyle = Math.abs(x) < 1e-9 ? "rgba(243,156,18,.95)" : "rgba(255,255,255,.55)";
      ctx.beginPath(); ctx.moveTo(px(x), 0); ctx.lineTo(px(x), h); ctx.stroke();
      var tw = ctx.measureText(label(x)).width;
      if (k % nx === 0 && px(x) + 3 > colW + 10 && px(x) + 3 + tw < w - 2) ctx.fillText(label(x), px(x) + 3, h - 4);
    }
    k = Math.ceil(y0 / step);
    for (var y = k * step; y <= y1; y += step, k++) {
      ctx.strokeStyle = Math.abs(y) < 1e-9 ? "rgba(243,156,18,.95)" : "rgba(255,255,255,.55)";
      ctx.beginPath(); ctx.moveTo(0, py(y)); ctx.lineTo(w, py(y)); ctx.stroke();
      if (k % ny === 0 && py(y) - 3 < h - 18 && py(y) - 3 > 12) ctx.fillText(label(y), 3, py(y) - 3);
    }
    if (markerSea) {
      ctx.shadowBlur = 0; ctx.strokeStyle = "#f39c12"; ctx.lineWidth = 2; ctx.beginPath();
      markerSea.forEach(function (p, i) { if (i) ctx.lineTo(px(p[0]), py(p[1])); else ctx.moveTo(px(p[0]), py(p[1])); });
      ctx.closePath(); ctx.stroke();
    }
  }

  async function save() {
    try {
      var d = await post(base, marker());
      unsaved = false;
      var url = new URL(location.href);
      url.searchParams.set("mode", "rectify"); url.searchParams.set("notice", "Saved " + d.source + ". This image now uses it.");
      location.href = url.toString();
    } catch (e) { status(e.message, "error"); }
  }

  async function copy(by) {
    try {
      var d = await call(base + "/copy?by=" + by);
      fill(d.marker); markChanged();
      status("Copied from image " + d.stem + ". Check the corners, then save.");
      await preview(false);
    } catch (e) { status(e.message, "error"); }
  }


  document.addEventListener("aw-corners", function (e) {
    e.detail.forEach(function (c, i) { var el = $("rect-c" + i); if (el) el.textContent = Math.round(c[0]) + ", " + Math.round(c[1]); });
    for (var i = e.detail.length; i < 4; i++) { var el = $("rect-c" + i); if (el) el.textContent = "—"; }
    if (loaded) markChanged();
  });
  ["rect-width", "rect-length", "rect-height", "rect-camera-height", "rect-title"].forEach(function (id) {
    if ($(id)) $(id).addEventListener("input", markChanged);
  });
  ["rect-grid"].forEach(function (id) { if ($(id)) $(id).addEventListener("input", drawGrid); });
  if ($("rect-range")) $("rect-range").addEventListener("change", function () { if (view) preview(!(unsaved && complete())); });
  window.addEventListener("resize", drawGrid);
  window.addEventListener("beforeunload", function (e) { if (unsaved && $("rect-save")) { e.preventDefault(); e.returnValue = ""; } });
  document.addEventListener("aw-mode", function (e) {
    if (e.detail !== "rectify") return;
    if (!loaded) { load().then(function () { loaded = true; }); }
    else requestAnimationFrame(drawGrid);
  });

  window.AWRectify = { preview: function () { return preview(!unsaved); }, save: save, copy: copy };
})();
