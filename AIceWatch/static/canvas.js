/**
 * AIceWatch — client-side annotation canvas.
 *
 * Reads TOOL_DEFS from server (embedded JSON). All overlay compositing,
 * tool/mode/label switching happen client-side. Server only for segmentation.
 * Supports: point, box, click, brush interactions. Eraser is client-only.
 */
(function () {
  "use strict";

  var W = 0, H = 0;
  var activeTool = "";
  var activeMode = "";
  var activeLabel = 2;
  var interaction = "";
  var points = [];
  var boxStart = null, boxEnd = null, dragging = false;
  var brushDown = false;
  var brushStroke = [];
  var lastBrush = null;           // where the brush was at the previous mouse event of a stroke
  var allowBrushOutside = true;
  var previewMask = null;
  var previewMasks = [], previewReplaceId = null;
  var previewCv = null, previewKey = "", previewOf = null, previewDirty = false;   // the preview as a bitmap in the active class's colour
  var OPACITY_KEY = "aw-layer-opacity";
  var overlayOpacity = (function() { var v = parseFloat(localStorage.getItem(OPACITY_KEY)); return isNaN(v) ? 0.7 : Math.max(0, Math.min(1, v)); })();
  var sp = null, spLoading = "", spHit = null;   // superpixels of the image: label map, pixels by label, boxes, boundary bitmap
  var layers = [];
  var layerFields = [
    {key:"index", label:"#", inline:false},
    {key:"name", label:"Label", inline:true, editor:"text"},
    {key:"class", label:"Class", inline:false},
    {key:"visible", label:"Show", inline:true, editor:"toggle"},
    {key:"role", label:"Role", inline:true, editor:"select"},
    {key:"actions", label:'<span class="sr-only">Delete</span>', inline:false},
  ];
  var nextId = 1;
  var nextLayerNumber = 1;
  var toolDefs = [];
  var dirty = false;
  var changesPerLayer = 1;
  var stagedChanges = 0;
  var stagedHistory = [];
  var selectedLayerId = null;
  var viewMode = "annotate";      // annotate | rectify | icewatch
  var annotateInteraction = "";   // the tool's interaction, restored when returning to annotate
  var corners = [];               // reference marker corners in image pixels (rectify mode)
  var dragCorner = -1;

  var LABELS = {};

  function $(id) { return document.getElementById(id); }
  function getTool(n) { return toolDefs.find(function(t){return t.name===n;}); }
  function getMode(toolName, modeName) {
    var t = getTool(toolName);
    return t ? t.modes.find(function(m){return m.name===modeName;}) : null;
  }

  function precomputeSlic() {
    if (!getTool("slic")) return;
    fetch("/api/tool/slic", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cruise: window.CRUISE, stem: window.STEM }),
    }).catch(function(){});
  }

  // ---- init ----
  async function init() {
    toolDefs = window.TOOL_DEFS || [];
    initialiseLabels(window.LABELS || []);
    W = window.IMG_W; H = window.IMG_H;
    $("c-overlay").width = W; $("c-overlay").height = H;
    $("c-ui").width = W; $("c-ui").height = H;
    bindCanvas($("c-ui"));
    buildTools();
    buildLabels();
    initOpacity();
    initBrushEdge();
    var baseImage = $("base-image");
    if (baseImage && !baseImage.complete) baseImage.addEventListener("load", precomputeSlic, { once: true });
    else precomputeSlic();
    if (toolDefs.length > 0) setTool(toolDefs[0].name);
    annotateInteraction = interaction;
    setViewMode(new URL(location.href).searchParams.get("mode") || "annotate");
    window.addEventListener("resize", function() { drawUI(); renderOverlay(); });   // the selection outline keeps its on-screen width
    await loadSavedMasks();
    buildLayerPanel();
    renderOverlay();
    setDirty(false);
    updateStagedChangeStatus();
  }

  // The picker's buttons are rendered by the server from the same label tree; a button's data-label is the class's number in LABELS.
  var openQualifiers = null;                       // the layer whose further labels are being chosen
  var RECENT_KEY = "aw-recent-classes", RECENT_MAX = 6;

  function initialiseLabels(tree) {
    LABELS = {};
    var nameToId = {};
    tree.forEach(function(node, index) {
      var id = index + 1;
      nameToId[node.name] = id;
      LABELS[id] = {
        iri: node.id || "",
        source: node.source || "",
        name: node.name,
        color: node.color || [128, 128, 128],
        parent: node.parent,
        depth: node.depth || 0,
        counts: node.counts || "none",
        heading: node.heading || null,
        definition: node.definition || "",
      };
    });
    activeLabel = nameToId["Ice"] || parseInt(Object.keys(LABELS)[0], 10) || 1;
  }
  function labelId(name) {
    for (var id in LABELS) if (LABELS[id].name === name) return parseInt(id, 10);
    return null;
  }

  async function loadSavedMasks() {
    try {
      var resp = await fetch(window.MASKS_URL);
      if (!resp.ok) return;
      var data = await resp.json();
      if (Array.isArray(data.fields) && data.fields.length) layerFields = data.fields.map(function(field) {
        return Object.assign({}, field, {label: field.key === "actions" ? '<span class="sr-only">' + field.label + '</span>' : field.label});
      });
      var nameToId = {};
      var iriToId = {};
      for (var idx in LABELS) {
        nameToId[LABELS[idx].name] = parseInt(idx);
        if (LABELS[idx].iri) iriToId[LABELS[idx].iri] = parseInt(idx);
      }
      for (var i = 0; i < data.instances.length; i++) {
        var inst = data.instances[i];
        var maskResp = await fetch(inst.url);
        if (!maskResp.ok) continue;
        var blob = await maskResp.blob();
        var mask = await decodeMaskBlob(blob);
        layers.push({
          id: inst.id, labelId: iriToId[inst.class_iri] || nameToId[inst.class_name] || activeLabel, tool: inst.source || "",
          recordId: inst.record_id || null,
          qualifiers: (inst.qualifiers || []).filter(function(q) { return nameToId[q]; }),
          author: inst.author || "",
          mask: mask, visible: true,
          name: "", customName: !!(inst.name && !/^Layer \d+$/.test(inst.name)),
          defaultName: inst.name || "Layer " + (i + 1), role: iceRole(iriToId[inst.class_iri] || nameToId[inst.class_name] || activeLabel, inst.role || "primary"),
        });
        if (layers[layers.length - 1].customName) layers[layers.length - 1].name = inst.name;
        var autoNumber = inst.name && /^Layer \d+$/.test(inst.name) ? parseInt(inst.name.slice(6), 10) : i + 1;
        nextLayerNumber = Math.max(nextLayerNumber, autoNumber + 1);
        nextId = Math.max(nextId, inst.id + 1);
      }
    } catch (e) { console.error("loadSavedMasks error:", e); }
  }

  // ---- dirty / save state ----
  function setDirty(v) {
    dirty = v;
    markParamsStale();
    if (v) showSaveStatus("Unsaved changes");
    var btn = $("save-btn");
    if (!btn) return;
    btn.disabled = !dirty && !window.PREVIEW_REF;
    btn.classList.toggle("opacity-50", !dirty);
    btn.classList.toggle("cursor-not-allowed", !dirty);
  }

  function updateStagedChangeStatus() {
    var status = $("staged-change-status");
    if (!status) return;
    status.textContent = (activeTool === "brush" || activeTool === "slic")
      ? stagedChanges + " stroke" + (stagedChanges === 1 ? "" : "s") + " staged"
      : interaction === "box"
        ? stagedChanges + " box" + (stagedChanges === 1 ? "" : "es") + " staged"
        : stagedChanges + " / " + changesPerLayer + " staged";
  }

  function setChangesPerLayer(value) {
    changesPerLayer = Math.max(1, Math.min(20, parseInt(value, 10) || 1));
    var input = $("changes-per-layer");
    if (input) input.value = changesPerLayer;
    updateStagedChangeStatus();
  }

  function beginStagedChange(unlimited) {
    if (!unlimited && stagedChanges >= changesPerLayer) {
      updateStagedChangeStatus();
      return false;
    }
    stagedChanges++;
    updateStagedChangeStatus();
    return true;
  }

  function recordStagedChange(data, mergePreview) {
    stagedHistory.push({ data: data, mergePreview: mergePreview });
  }

  async function rebuildStagedPreview() {
    previewMask = null;
    points = [];
    for (var i = 0; i < stagedHistory.length; i++) {
      var entry = stagedHistory[i];
      if (entry.data.points && entry.data.labels) {
        points = entry.data.points.map(function(point, idx) {
          return { x: point[0], y: point[1], label: entry.data.labels[idx] };
        });
      }
      if (entry.data.paint_points) paintStroke(entry.data.paint_points, entry.data.brush_size);
      else if (entry.data.sp_points && sp && sp.key === entry.data.sp_key) {
        spHit = new Uint8Array(sp.start.length); spErase = !!entry.data.erase;
        var pts = entry.data.sp_points;
        for (var j = 0; j < pts.length; j++) superpixelsAlong({ x: pts[Math.max(0, j - 1)][0], y: pts[Math.max(0, j - 1)][1] }, { x: pts[j][0], y: pts[j][1] }, entry.data.brush_size);
        spHit = null; spErase = false;
      } else if (entry.data.sp_points && !entry.data.erase) await sendSegment({ points: entry.data.sp_points, brush_size: entry.data.brush_size }, true);
      else if (entry.data.brush_points) await sendSegment({ points: entry.data.brush_points, brush_size: entry.data.brush_size }, true);
      else await sendSegment(entry.data, entry.mergePreview);
    }
    drawUI();
    renderOverlay();
  }

  function maskToPngB64(maskArr) {
    var cv = document.createElement("canvas");
    cv.width = W; cv.height = H;
    var ctx = cv.getContext("2d");
    var id = ctx.createImageData(W, H);
    for (var i = 0; i < maskArr.length; i++) {
      var o = i * 4;
      id.data[o] = id.data[o+1] = id.data[o+2] = maskArr[i];
      id.data[o+3] = 255;
    }
    ctx.putImageData(id, 0, 0);
    return cv.toDataURL("image/png").replace("data:image/png;base64,", "");
  }

  function showSaveStatus(text, kind) {
    var el = $("save-status");
    if (!el) return;
    el.textContent = text;
    el.dataset.kind = kind || "";
  }

  async function save() {
    var instances = layers.map(function(layer) {
      return { record_id: layer.recordId || crypto.randomUUID(), mask: maskToPngB64(layer.mask), class_name: LABELS[layer.labelId].name, class_iri: LABELS[layer.labelId].iri, qualifiers: layer.qualifiers || [], source: layer.tool || "manual",
               author: layer.author || "", name: layer.customName ? layer.name : layer.defaultName, role: layer.role || "primary" };
    });
    setDirty(false);
    showSaveStatus("Saving…");
    try {
      var resp = await fetch("/api/persist/" + window.CRUISE + "/" + window.STEM, {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ instances: instances }),
      });
      var data = await resp.json().catch(function() { return {}; });
      if (!resp.ok) { setDirty(true); showSaveStatus(data.error || "Save failed", "error"); return false; }
      showSaveStatus(data.sha ? "Saved · " + data.sha.slice(0, 7) : "No changes", "ok");
      if (window.htmx) htmx.trigger(document.body, "observation-saved");
      if (window.PREVIEW_REF) window.location = window.location.pathname;
      return true;
    } catch (e) { setDirty(true); showSaveStatus("Save failed: " + e, "error"); return false; }
  }

  // ---- canvas events ----
  function bindCanvas(c) {
    if (!c) return;
    c.onpointerdown = onDown;
    c.onpointermove = onMove;
    c.onpointerup = onUp;
    c.onpointercancel = onUp;
    c.onpointerleave = function(e) {
      if (interaction === "box" && dragging && boxStart && !allowBrushOutside) {
        var p = toImg(e);
        boxEnd = {
          x: Math.max(0, Math.min(W, p.x)),
          y: Math.max(0, Math.min(H, p.y)),
        };
        onUp(e);
      }
      if (!allowBrushOutside) brushDown = false;
    };
    c.oncontextmenu = function(e) { e.preventDefault(); };
  }

  // Image pixels per screen pixel, so points and handles keep their on-screen size at any zoom.
  function uiScale() { var c = $("c-ui"); var r = c && c.getBoundingClientRect(); return r && r.width ? W / r.width : 1; }

  function cornerAt(p) {
    var tol = 12 * uiScale();
    for (var i = corners.length - 1; i >= 0; i--) if (Math.hypot(corners[i].x - p.x, corners[i].y - p.y) <= tol) return i;
    return -1;
  }
  function emitCorners() { document.dispatchEvent(new CustomEvent("aw-corners", { detail: corners.map(function(c){ return [c.x, c.y]; }) })); }

  function toImg(e) {
    var c = $("c-ui"), r = c.getBoundingClientRect();
    return { x: (e.clientX - r.left) * W / r.width,
             y: (e.clientY - r.top)  * H / r.height };
  }

  function insideImage(p) { return p.x >= 0 && p.x < W && p.y >= 0 && p.y < H; }

  function captureStroke(e) {
    if (allowBrushOutside && e.pointerId !== undefined && e.currentTarget && e.currentTarget.setPointerCapture) {
      try { e.currentTarget.setPointerCapture(e.pointerId); } catch (_) {}
    }
  }

  function onDown(e) {
    if (window.AWViewport && AWViewport.isPanning("canvas-stack")) return;
    var p = toImg(e);
    if (viewMode === "icewatch") { selectLayerAt(Math.round(p.x), Math.round(p.y)); return; }
    if (interaction === "corners") {
      var hit = cornerAt(p);
      if (e.button === 2) { if (hit >= 0) { corners.splice(hit, 1); drawUI(); emitCorners(); } return; }
      if (hit >= 0) { dragCorner = hit; return; }
      if (corners.length < 4) { corners.push({ x: p.x, y: p.y }); drawUI(); emitCorners(); }
      return;
    }
    if (interaction === "point") {
      if (!beginStagedChange()) return;
      points.push({ x: p.x, y: p.y, label: e.button === 2 ? 0 : 1 });
      drawUI();
      var pointData = {
        points: points.map(function(q){return [q.x,q.y];}),
        labels: points.map(function(q){return q.label;})
      };
      recordStagedChange(pointData, false);
      sendSegment(pointData);
    } else if (interaction === "click") {
      if (!beginStagedChange()) return;
      var clickData = { x: Math.round(p.x), y: Math.round(p.y) };
      recordStagedChange(clickData, true);
      sendSegment(clickData, true);
    } else if (interaction === "box") {
      if (!beginStagedChange(true)) return;
      captureStroke(e);
      boxStart = p; boxEnd = null; dragging = true; boxInvert = e.button === 2;
    } else if (interaction === "brush") {
      if (activeTool === "slic" || activeTool === "brush") {
        if (!beginStagedChange(true)) return;
        brushDown = true;
        captureStroke(e);
        brushStroke = [[Math.round(p.x), Math.round(p.y)]];
        spErase = activeTool === "slic" && e.button === 2;
        lastBrush = p;
        if (activeTool === "brush") paintSegment(p, p, getBrushSize());
        else if (sp && sp.key === spKey()) { spHit = new Uint8Array(sp.start.length); superpixelsAlong(p, p, getBrushSize()); }
        drawBrushCursor(p.x, p.y);
      } else {
        brushDown = true;
        captureStroke(e);
        lastBrush = p;
        eraseSegment(p, p);
      }
    } else if (interaction === "click_layer") {
      // Object eraser: find topmost layer at pixel, delete it
      deleteLayerAt(Math.round(p.x), Math.round(p.y));
    }
  }

  function onMove(e) {
    if (window.AWViewport && AWViewport.isPanning("canvas-stack")) return;
    var p = toImg(e);
    if (interaction === "corners") {
      if (dragCorner >= 0) { corners[dragCorner] = { x: Math.max(0, Math.min(W, p.x)), y: Math.max(0, Math.min(H, p.y)) }; drawUI(); }
      $("c-ui").style.cursor = cornerAt(p) >= 0 ? "grab" : (corners.length < 4 ? "crosshair" : "default");
      return;
    }
    if (interaction === "box" && dragging) {
      boxEnd = allowBrushOutside ? { x: Math.max(0, Math.min(W, p.x)), y: Math.max(0, Math.min(H, p.y)) } : p;
      if (!allowBrushOutside && !insideImage(p)) return;
      drawUI();
    }
    else if (interaction === "brush") {
      drawBrushCursor(p.x, p.y);
      if (!brushDown) return;
      if (!allowBrushOutside && !insideImage(p)) return;
      // Paint along the path from the previous event, so a fast stroke stays one stroke.
      if (activeTool === "brush") paintSegment(lastBrush, p, getBrushSize());
      else if (activeTool === "slic") { if (spHit) superpixelsAlong(lastBrush, p, getBrushSize()); }
      else eraseSegment(lastBrush, p);
      lastBrush = p;
      if (activeTool === "slic" || activeTool === "brush") {
        var last = brushStroke[brushStroke.length - 1];
        if (Math.hypot(p.x - last[0], p.y - last[1]) >= 2) brushStroke.push([Math.round(p.x), Math.round(p.y)]);
      }
    }
  }

  function onUp(e) {
    if (dragCorner >= 0) { dragCorner = -1; emitCorners(); return; }
    if (interaction === "box" && dragging && boxStart && boxEnd) {
      dragging = false;
      var b = [boxStart.x, boxStart.y, boxEnd.x, boxEnd.y].map(Math.round);
      var boxData = { box: [Math.min(b[0],b[2]), Math.min(b[1],b[3]),
                Math.max(b[0],b[2]), Math.max(b[1],b[3])] };
      if (boxInvert && /threshold/.test(activeTool)) boxData.invert = true;
      recordStagedChange(boxData, true);
      sendSegment(boxData, true);
      boxStart = boxEnd = null;
      drawUI();
    }
    if (brushDown && brushStroke.length) {
      if (activeTool === "slic") {
        if (spHit) {   // the superpixels are already in the preview; the stroke is kept to redo it after an undo
          recordStagedChange({ sp_points: brushStroke, brush_size: getBrushSize(), sp_key: sp.key, erase: spErase }, true);
        } else if (spErase) {   // removing needs the superpixel map; nothing to remove before it arrives
        } else {       // the superpixel map has not arrived yet: ask the server
          var slicData = { brush_points: brushStroke, brush_size: getBrushSize() };
          recordStagedChange(slicData, true);
          sendSegment({ points: brushStroke, brush_size: getBrushSize() }, true);
        }
      } else if (activeTool === "brush") {
        recordStagedChange({ paint_points: brushStroke, brush_size: getBrushSize() }, true);
      }
    }
    brushDown = false;
    brushStroke = [];
    lastBrush = null;
    spHit = null; spErase = false;
    if (e && e.currentTarget && e.pointerId !== undefined && e.currentTarget.hasPointerCapture && e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
  }

  // ---- brush, eraser and superpixels (in the browser) ----
  // A layer that is not sea ice (water, ship, sky) starts outside the three IceWatch categories.
  function iceRole(labelId, role) {
    var ice = window.ICE_CLASSES || [];
    return LABELS[labelId] && ice.length && ice.indexOf(LABELS[labelId].name) < 0 && role !== "secondary" && role !== "tertiary" ? "other" : role;
  }
  var spErase = false, boxInvert = false;
  function getBrushSize(toolName) {
    var tool = toolName || activeTool;
    var el = document.querySelector('#tool-options-' + tool + ' input[name="brush_size"]');
    return el ? parseInt(el.value) : 20;
  }

  // Calls `hit(x, y, index)` for every pixel within `r` of the segment from `a` to `b`; returns the box it covered.
  function eachInStroke(a, b, r, hit) {
    var minX = Math.max(0, Math.floor(Math.min(a.x, b.x) - r)), maxX = Math.min(W - 1, Math.ceil(Math.max(a.x, b.x) + r));
    var minY = Math.max(0, Math.floor(Math.min(a.y, b.y) - r)), maxY = Math.min(H - 1, Math.ceil(Math.max(a.y, b.y) + r));
    var dx = b.x - a.x, dy = b.y - a.y, len2 = dx * dx + dy * dy, r2 = r * r;
    for (var y = minY; y <= maxY; y++) for (var x = minX; x <= maxX; x++) {
      var t = len2 ? Math.max(0, Math.min(1, ((x - a.x) * dx + (y - a.y) * dy) / len2)) : 0;
      var ex = x - (a.x + t * dx), ey = y - (a.y + t * dy);
      if (ex * ex + ey * ey <= r2) hit(x, y, y * W + x);
    }
    return [minX, minY, maxX + 1, maxY + 1];
  }

  function paintSegment(a, b, size) {
    if (!previewMask) previewMask = new Uint8Array(W * H);
    var box = eachInStroke(a, b, size / 2, function(x, y, i) { previewMask[i] = 255; });
    refreshPreview(box[0], box[1], box[2], box[3]);
    requestRender();
  }

  function eraseSegment(a, b) {
    var changed = false;
    layers.forEach(function(layer) {
      if (!layer.visible) return;
      var mask = layer.mask, touched = false;
      var box = eachInStroke(a, b, getBrushSize() / 2, function(x, y, i) { if (mask[i]) { mask[i] = 0; touched = true; } });
      if (touched) { refreshLayer(layer, box[0], box[1], box[2], box[3]); changed = true; }
    });
    if (changed) { setDirty(true); requestRender(); }
  }

  // Replays a stroke kept in the staged history.
  function paintStroke(pts, size) {
    for (var i = 0; i < pts.length; i++) {
      var a = { x: pts[Math.max(0, i - 1)][0], y: pts[Math.max(0, i - 1)][1] }, b = { x: pts[i][0], y: pts[i][1] };
      paintSegment(a, b, size);
    }
  }

  function spKey() { var o = getToolOptions("slic"); return (o.n_segments || 300) + "/" + (o.compactness || 25); }

  // Fetches the superpixel map of the image for the current settings once: a PNG whose red and green bytes hold each pixel's label.
  function loadSuperpixels() {
    var key = spKey(), o = getToolOptions("slic");
    if ((sp && sp.key === key) || spLoading === key) return;
    spLoading = key;
    var img = new window.Image();
    img.onload = function() {
      if (spLoading !== key) return;
      spLoading = "";
      if (img.naturalWidth !== W || img.naturalHeight !== H) return;
      var cv = newCanvas(), g = cv.getContext("2d", { willReadFrequently: true });
      g.drawImage(img, 0, 0);
      var d = g.getImageData(0, 0, W, H).data, n = W * H, labels = new Int32Array(n), max = 0, i, x, y;
      for (i = 0; i < n; i++) { labels[i] = d[i * 4] * 256 + d[i * 4 + 1]; if (labels[i] > max) max = labels[i]; }
      var start = new Int32Array(max + 2);
      for (i = 0; i < n; i++) start[labels[i] + 1]++;
      for (var l = 0; l <= max; l++) start[l + 1] += start[l];
      var next = start.slice(0, max + 1), pixels = new Int32Array(n), boxes = new Int32Array((max + 1) * 4);
      for (l = 0; l <= max; l++) { boxes[l * 4] = W; boxes[l * 4 + 1] = H; }
      for (y = 0, i = 0; y < H; y++) for (x = 0; x < W; x++, i++) {
        var b = labels[i] * 4;
        pixels[next[labels[i]]++] = i;
        if (x < boxes[b]) boxes[b] = x;
        if (y < boxes[b + 1]) boxes[b + 1] = y;
        if (x + 1 > boxes[b + 2]) boxes[b + 2] = x + 1;
        if (y + 1 > boxes[b + 3]) boxes[b + 3] = y + 1;
      }
      // Boundaries about one screen pixel wide: pixels whose right or lower neighbours belong to another superpixel.
      var t = Math.max(1, Math.round(uiScale())), edges = newCanvas(), eg = edges.getContext("2d"), id = eg.createImageData(W, H), ed = id.data;
      for (y = 0, i = 0; y < H; y++) for (x = 0; x < W; x++, i++) {
        if ((x + 1 < W && labels[i] !== labels[i + 1]) || (y + 1 < H && labels[i] !== labels[i + W]))
          for (var k = 0; k < t; k++) {
            var j = Math.min(n - 1, i + k), m = Math.min(n - 1, i + k * W);
            ed[j * 4] = ed[j * 4 + 1] = ed[j * 4 + 2] = ed[j * 4 + 3] = 255;
            ed[m * 4] = ed[m * 4 + 1] = ed[m * 4 + 2] = ed[m * 4 + 3] = 255;
          }
      }
      eg.putImageData(id, 0, 0);
      sp = { key: key, labels: labels, start: start, pixels: pixels, boxes: boxes, edges: edges };
      renderOverlay();
    };
    img.onerror = function() { if (spLoading === key) spLoading = ""; };
    img.src = "/api/slic/" + encodeURIComponent(window.CRUISE) + "/" + encodeURIComponent(window.STEM) +
              "?n_segments=" + (o.n_segments || 300) + "&compactness=" + (o.compactness || 25);
  }

  // Adds to the preview every superpixel the brush touches on its way from `a` to `b`.
  function superpixelsAlong(a, b, size) {
    if (!previewMask) previewMask = new Uint8Array(W * H);
    var found = [];
    eachInStroke(a, b, size / 2, function(x, y, i) { var l = sp.labels[i]; if (!spHit[l]) { spHit[l] = 1; found.push(l); } });
    found.forEach(function(l) {
      for (var j = sp.start[l]; j < sp.start[l + 1]; j++) previewMask[sp.pixels[j]] = spErase ? 0 : 255;
      refreshPreview(sp.boxes[l * 4], sp.boxes[l * 4 + 1], sp.boxes[l * 4 + 2], sp.boxes[l * 4 + 3]);
    });
    if (found.length) requestRender();
  }

  function drawBrushCursor(x, y) {
    var c = $("c-ui"); if (!c) return;
    var ctx = c.getContext("2d");
    ctx.clearRect(0, 0, W, H);
    var r = getBrushSize() / 2;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(255,255,255,0.6)";
    ctx.lineWidth = 1.5;
    ctx.stroke();
  }

  // ---- object eraser ----
  function deleteLayerAt(x, y) {
    for (var i = layers.length - 1; i >= 0; i--) {
      if (!layers[i].visible) continue;
      if (layers[i].mask[y * W + x] > 127) {
        layers.splice(i, 1);
        buildLayerPanel();
        renderOverlay();
        setDirty(true);
        return;
      }
    }
  }

  // ---- segment request ----
  async function sendSegment(data, mergePreview) {
    try {
      var opts = getToolOptions(activeTool);
      var resp = await fetch("/api/segment/" + window.CRUISE + "/" + window.STEM, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tool: activeTool, mode: activeMode, data: data, options: opts,
        }),
      });
      if (!resp.ok) return;
      var result = await resp.json();
      if (result.error) throw new Error(result.error);
      var nextMask = result.mask_b64 ? await decodeMaskPNG(result.mask_b64) : new Uint8Array(W * H);
      if (result.masks_b64) {
        previewMasks = await Promise.all(result.masks_b64.map(decodeMaskPNG));
        previewReplaceId = data.replace_layer_id || null;
        if (!previewMasks.length) throw new Error("Watershed found no regions. Lower the minimum region or choose another layer.");
      } else { previewMasks = []; previewReplaceId = null; }
      if (mergePreview && previewMask) {
        for (var i = 0; i < nextMask.length; i++) previewMask[i] = Math.max(previewMask[i], nextMask[i]);
        previewDirty = true;
      } else {
        previewMask = nextMask;
      }
      renderOverlay();
    } catch (e) { console.error("segment error:", e); }
  }

  function getToolOptions(toolName) {
    var panel = $("tool-options-" + toolName);
    if (!panel) return {};
    var opts = {};
    panel.querySelectorAll(".tool-option").forEach(function(el) {
      if (el.type === "checkbox") opts[el.name] = el.checked;
      else if (el.type === "range") opts[el.name] = parseFloat(el.value);
      else opts[el.name] = el.value;
    });
    return opts;
  }

  // ---- decode helpers ----
  function decodeMaskPNG(b64) {
    return new Promise(function(resolve) {
      var img = new window.Image();
      img.onload = function() {
        var cv = document.createElement("canvas");
        cv.width = img.width; cv.height = img.height;
        var ctx = cv.getContext("2d");
        ctx.drawImage(img, 0, 0);
        var d = ctx.getImageData(0, 0, img.width, img.height).data;
        var mask = new Uint8Array(img.width * img.height);
        for (var i = 0; i < mask.length; i++) mask[i] = d[i * 4];
        resolve(mask);
      };
      img.src = "data:image/png;base64," + b64;
    });
  }

  function decodeMaskBlob(blob) {
    return new Promise(function(resolve) {
      var img = new window.Image();
      img.onload = function() {
        var cv = document.createElement("canvas");
        cv.width = img.width; cv.height = img.height;
        var ctx = cv.getContext("2d");
        ctx.drawImage(img, 0, 0);
        var d = ctx.getImageData(0, 0, img.width, img.height).data;
        var mask = new Uint8Array(img.width * img.height);
        for (var i = 0; i < mask.length; i++) mask[i] = d[i * 4];
        resolve(mask);
        URL.revokeObjectURL(img.src);
      };
      img.src = URL.createObjectURL(blob);
    });
  }

  // ---- overlay compositing ----
  // Each layer, the preview and the superpixel boundaries are kept as bitmaps; a redraw only stacks them.
  function newCanvas() { var cv = document.createElement("canvas"); cv.width = W; cv.height = H; return cv; }

  // Paints the pixels of `mask` above 127 into `cv` in `color`, replacing whatever the box [x0, x1) × [y0, y1) held.
  function fillRegion(cv, mask, color, x0, y0, x1, y1) {
    x0 = Math.max(0, x0); y0 = Math.max(0, y0); x1 = Math.min(W, x1); y1 = Math.min(H, y1);
    var w = x1 - x0, h = y1 - y0;
    if (w <= 0 || h <= 0) return;
    var ctx = cv.getContext("2d"), id = ctx.createImageData(w, h), d = id.data;
    if (mask) for (var y = 0; y < h; y++) {
      var row = (y + y0) * W + x0, o = y * w * 4;
      for (var x = 0; x < w; x++, o += 4) if (mask[row + x] > 127) { d[o] = color[0]; d[o + 1] = color[1]; d[o + 2] = color[2]; d[o + 3] = 255; }
    }
    ctx.putImageData(id, x0, y0);
  }

  function colourKey(labelId) { return LABELS[labelId].color.join(","); }

  function layerBitmap(layer) {
    var key = colourKey(layer.labelId);
    if (!layer.bitmap || layer.bitmapKey !== key) {
      layer.bitmap = layer.bitmap || newCanvas(); layer.bitmapKey = key; layer.outline = null;
      fillRegion(layer.bitmap, layer.mask, LABELS[layer.labelId].color, 0, 0, W, H);
    }
    return layer.bitmap;
  }

  // After a layer's mask changed inside the box [x0, x1) × [y0, y1).
  function refreshLayer(layer, x0, y0, x1, y1) {
    layer.outline = null;
    if (layer.bitmap && layer.bitmapKey === colourKey(layer.labelId)) fillRegion(layer.bitmap, layer.mask, LABELS[layer.labelId].color, x0, y0, x1, y1);
  }

  function previewBitmap() {
    if (!previewCv) previewCv = newCanvas();
    if (previewOf !== previewMask || previewKey !== colourKey(activeLabel) || previewDirty) {
      fillRegion(previewCv, previewMask, LABELS[activeLabel].color, 0, 0, W, H);
      previewOf = previewMask; previewKey = colourKey(activeLabel); previewDirty = false;
    }
    return previewCv;
  }

  // After the preview mask changed inside a box, while the preview bitmap is otherwise current.
  function refreshPreview(x0, y0, x1, y1) {
    if (previewCv && previewOf === previewMask && previewKey === colourKey(activeLabel) && !previewDirty)
      fillRegion(previewCv, previewMask, LABELS[activeLabel].color, x0, y0, x1, y1);
  }

  // `src` grown by `r` pixels in every direction (a square neighbourhood).
  function dilated(src, r) {
    var a = newCanvas(), b = newCanvas(), ga = a.getContext("2d"), gb = b.getContext("2d");
    for (var dx = -r; dx <= r; dx++) ga.drawImage(src, dx, 0);
    for (var dy = -r; dy <= r; dy++) gb.drawImage(a, 0, dy);
    return b;
  }

  // A yellow line with a dark edge around the selected layer, about two screen pixels wide at any zoom.
  function outlineBitmap(layer) {
    var k = Math.max(1, Math.round(uiScale())), edge = k + Math.max(1, Math.round(0.5 * uiScale()));
    if (layer.outline && layer.outlineK === k) return layer.outline;
    var sil = layerBitmap(layer), cv = newCanvas(), ctx = cv.getContext("2d");
    [[edge, "rgba(15, 23, 42, 0.9)"], [k, "#facc15"]].forEach(function(ring) {
      var grown = dilated(sil, ring[0]), g = grown.getContext("2d");
      g.globalCompositeOperation = "destination-out"; g.drawImage(sil, 0, 0);
      g.globalCompositeOperation = "source-in"; g.fillStyle = ring[1]; g.fillRect(0, 0, W, H);
      ctx.drawImage(grown, 0, 0);
    });
    // The outside half of the outline is clipped when the mask reaches the canvas
    // edge. Draw the inside half too, so a selected full-frame mask still has a
    // visible boundary on all four image edges.
    var eroded = newCanvas(), eg = eroded.getContext("2d");
    eg.drawImage(sil, 0, 0);
    eg.globalCompositeOperation = "destination-in";
    for (var dx = -k; dx <= k; dx++) eg.drawImage(sil, dx, 0);
    for (var dy = -k; dy <= k; dy++) eg.drawImage(sil, 0, dy);
    var inner = newCanvas(), ig = inner.getContext("2d");
    ig.drawImage(sil, 0, 0);
    ig.globalCompositeOperation = "destination-out"; ig.drawImage(eroded, 0, 0);
    ig.globalCompositeOperation = "source-in"; ig.fillStyle = "#facc15"; ig.fillRect(0, 0, W, H);
    ctx.drawImage(inner, 0, 0);
    layer.outline = cv; layer.outlineK = k;
    return cv;
  }

  var renderQueued = false;
  function requestRender() {   // for mouse moves: at most one redraw per frame
    if (renderQueued) return;
    renderQueued = true;
    requestAnimationFrame(function() { renderQueued = false; renderOverlay(); });
  }

  function renderOverlay() {
    var cv = $("c-overlay");
    if (!cv || W === 0) return;
    var ctx = cv.getContext("2d");
    ctx.clearRect(0, 0, W, H);
    ctx.globalAlpha = overlayOpacity;
    layers.forEach(function(layer) { if (layer.visible) ctx.drawImage(layerBitmap(layer), 0, 0); });
    ctx.globalAlpha = 1;
    var selected = getSelectedLayer();
    if (selected && selected.visible && viewMode !== "rectify") ctx.drawImage(outlineBitmap(selected), 0, 0);
    if (activeTool === "slic" && sp && sp.edges && viewMode === "annotate") {
      ctx.globalAlpha = 0.35; ctx.drawImage(sp.edges, 0, 0); ctx.globalAlpha = 1;
    }
    updateApplyState();
    if (previewMask) { ctx.globalAlpha = 0.55; ctx.drawImage(previewBitmap(), 0, 0); ctx.globalAlpha = 1; }
  }

  function setOverlayOpacity(value) {
    overlayOpacity = Math.max(0, Math.min(1, value));
    try { localStorage.setItem(OPACITY_KEY, String(overlayOpacity)); } catch (e) {}
    var input = $("layer-opacity"), out = $("layer-opacity-value");
    if (input && parseFloat(input.value) !== Math.round(overlayOpacity * 100)) input.value = Math.round(overlayOpacity * 100);
    if (out) out.textContent = Math.round(overlayOpacity * 100) + "%";
    renderOverlay();
  }
  function initOpacity() {
    var input = $("layer-opacity");
    if (input) input.addEventListener("input", function() { setOverlayOpacity(parseFloat(input.value) / 100); });
    setOverlayOpacity(overlayOpacity);
  }

  function initBrushEdge() {
    var box = $("brush-edge-paint");
    if (!box) return;
    try {
      var saved = localStorage.getItem("aw-brush-edge-paint");
      if (saved !== null) box.checked = saved !== "false";
    } catch (e) {}
    allowBrushOutside = box.checked;
    box.addEventListener("change", function() {
      allowBrushOutside = box.checked;
      try { localStorage.setItem("aw-brush-edge-paint", String(allowBrushOutside)); } catch (e) {}
    });
  }

  function updateApplyState() {
    var btn = $("apply-btn");
    if (btn) btn.disabled = !previewMask;
  }

  // ---- draw UI canvas ----
  function drawUI() {
    var c = $("c-ui"); if (!c) return;
    var ctx = c.getContext("2d");
    ctx.clearRect(0, 0, W, H);
    var s = uiScale();
    if (interaction === "point") {
      for (var i = 0; i < points.length; i++) {
        var p = points[i];
        ctx.beginPath(); ctx.arc(p.x, p.y, 7 * s, 0, Math.PI * 2);
        ctx.fillStyle = p.label === 1 ? "#2ecc71" : "#e74c3c";
        ctx.fill(); ctx.strokeStyle = "#fff"; ctx.lineWidth = 2 * s; ctx.stroke();
      }
    }
    if (interaction === "corners" && corners.length) {
      ctx.beginPath();
      corners.forEach(function(c, i){ if (i) ctx.lineTo(c.x, c.y); else ctx.moveTo(c.x, c.y); });
      if (corners.length === 4) ctx.closePath();
      ctx.strokeStyle = "#f39c12"; ctx.lineWidth = 2 * s; ctx.setLineDash([8 * s, 4 * s]); ctx.stroke(); ctx.setLineDash([]);
      ctx.font = "600 " + Math.round(13 * s) + "px Inter, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      corners.forEach(function(c, i) {
        ctx.beginPath(); ctx.arc(c.x, c.y, 9 * s, 0, Math.PI * 2);
        ctx.fillStyle = "#2563eb"; ctx.fill(); ctx.strokeStyle = "#fff"; ctx.lineWidth = 2 * s; ctx.stroke();
        ctx.fillStyle = "#fff"; ctx.fillText(String(i + 1), c.x, c.y + 0.5 * s);
      });
    }
    if (interaction === "box" && boxStart && boxEnd) {
      ctx.strokeStyle = "#f39c12"; ctx.lineWidth = 2 * s;   // screen pixels, whatever the image size
      ctx.setLineDash([8 * s, 4 * s]);
      ctx.strokeRect(boxStart.x, boxStart.y, boxEnd.x - boxStart.x, boxEnd.y - boxStart.y);
      ctx.setLineDash([]);
    }
  }

  function resetInteraction() {
    points = []; boxStart = boxEnd = null; dragging = false;
    brushDown = false; previewMask = null; previewMasks = []; previewReplaceId = null;
    stagedChanges = 0;
    stagedHistory = [];
    updateStagedChangeStatus();
    drawUI(); renderOverlay();
  }

  // ---- sidebar: tools (grouped into family accordions, modes/options inline) ----
  function buildModesEl(t) {
    var wrap = document.createElement("div");
    wrap.className = "flex flex-wrap gap-1";
    for (var i = 0; i < t.modes.length; i++) {
      (function(m) {
        var btn = document.createElement("button");
        btn.className = "aw-mode-control";
        btn.dataset.mode = m.name;
        btn.innerHTML = '<uk-icon icon="' + m.icon + '" height="11"></uk-icon> ' + m.label;
        btn.onclick = function() { setMode(m.name); };
        wrap.appendChild(btn);
      })(t.modes[i]);
    }
    return wrap;
  }

  function buildToolItem(t) {
    var li = document.createElement("li");
    var btn = document.createElement("button");
    btn.className = "aw-tool-control";
    btn.dataset.tool = t.name;
    btn.innerHTML = '<uk-icon icon="' + t.icon + '" height="14"></uk-icon> ' + t.label;
    btn.onclick = function() { setTool(t.name); };
    li.appendChild(btn);
    var inline = document.createElement("div");
    inline.className = "aw-tool-options";
    inline.dataset.toolOptions = t.name;
    if (t.modes.length > 1) inline.appendChild(buildModesEl(t));
    var optPanel = $("tool-options-" + t.name);
    if (optPanel) { optPanel.classList.remove("hidden"); inline.appendChild(optPanel); }
    if (inline.children.length) li.appendChild(inline);
    return li;
  }

  function buildTools() {
    var list = $("tool-list");
    if (!list) return;
    list.innerHTML = "";
    var byFamily = {}, order = [];
    toolDefs.forEach(function(t) {
      var fam = t.family || "Tools";
      if (!byFamily[fam]) { byFamily[fam] = []; order.push(fam); }
      byFamily[fam].push(t);
    });
    order.forEach(function(fam) {
      var group = document.createElement("div");
      group.className = "aw-tool-family";
      var heading = document.createElement("div");
      heading.className = "aw-tool-family-summary";
      heading.textContent = fam;
      group.appendChild(heading);
      var ul = document.createElement("ul");
      ul.className = "aw-tool-family-list";
      byFamily[fam].forEach(function(t) { ul.appendChild(buildToolItem(t)); });
      group.appendChild(ul);
      list.appendChild(group);
    });
  }

  // ---- sidebar: class picker ----
  function buildLabels() {
    var list = $("label-list");
    if (!list) return;
    function pick(event) {
      var button = event.target.closest(".aw-label-control");
      if (button) setLabel(parseInt(button.dataset.label, 10));
    }
    list.addEventListener("click", pick);
    var chips = $("class-recent");
    if (chips) chips.addEventListener("click", pick);
    var search = $("class-search");
    if (search) {
      search.addEventListener("input", function() { filterClasses(search.value); });
      search.addEventListener("keydown", function(event) {
        if (event.key === "Escape" && search.value) { event.stopPropagation(); search.value = ""; filterClasses(""); }
        if (event.key === "Enter") {
          event.preventDefault();
          var first = list.querySelector(".aw-label-control.is-match");
          if (first) setLabel(parseInt(first.dataset.label, 10));
        }
      });
    }
    updateLabelSelection();
  }

  // Shows the classes whose names contain `text`, with the branches above them opened; an empty text restores the tree.
  var openBeforeSearch = null;
  function filterClasses(text) {
    var list = $("label-list");
    if (!list) return;
    var query = text.trim().toLowerCase();
    var branches = list.querySelectorAll("details.aw-acc-item");
    if (query && !openBeforeSearch) openBeforeSearch = Array.prototype.map.call(branches, function(d) { return d.open; });
    function visit(container) {
      var any = false;
      container.querySelectorAll(":scope > .aw-acc-node, :scope > .aw-acc-section > .aw-acc-node").forEach(function(node) {
        var details = node.querySelector(":scope > details");
        var button = node.querySelector(details ? ":scope > details > summary .aw-label-control" : ":scope > .aw-acc-head .aw-label-control");
        var self = !!query && button.querySelector(".aw-label-name").textContent.toLowerCase().indexOf(query) >= 0;
        var inner = details ? visit(details.querySelector(":scope > .aw-acc-list")) : false;
        button.classList.toggle("is-match", self);
        node.hidden = !!query && !self && !inner;
        if (details && query) details.open = inner;
        any = any || self || inner;
      });
      container.querySelectorAll(":scope > .aw-acc-section").forEach(function(section) {
        section.hidden = !!query && !section.querySelector(":scope > .aw-acc-node:not([hidden])");
      });
      return any;
    }
    var found = visit(list.querySelector(":scope > .aw-acc-list"));
    if (!query && openBeforeSearch) { branches.forEach(function(d, i) { d.open = openBeforeSearch[i]; }); openBeforeSearch = null; }
    var none = $("class-none");
    if (none) none.hidden = !query || found;
  }

  function recentNames() {
    try { return JSON.parse(localStorage.getItem(RECENT_KEY) || "[]").filter(function(name) { return labelId(name); }); }
    catch (e) { return []; }
  }
  function rememberClass(name) {
    var names = [name].concat(recentNames().filter(function(n) { return n !== name; })).slice(0, RECENT_MAX);
    try { localStorage.setItem(RECENT_KEY, JSON.stringify(names)); } catch (e) {}
  }
  function classChip(id) {
    var label = LABELS[id];
    var button = document.createElement("button");
    button.type = "button"; button.className = "aw-label-control aw-label-chip"; button.dataset.label = id;
    if (label.definition) button.title = label.definition;
    button.innerHTML = '<span class="aw-label-dot" style="background:rgb(' + label.color.join(",") + ')"></span>';
    var name = document.createElement("span");
    name.className = "aw-label-name"; name.textContent = label.name;
    button.appendChild(name);
    return button;
  }
  // Above the tree: the selected layer's classes (or the class the next layer gets), then recently used classes.
  function buildRecent() {
    var box = $("class-recent");
    if (!box) return;
    box.innerHTML = "";
    var layer = getSelectedLayer();
    var current = layer ? [layer.labelId].concat((layer.qualifiers || []).map(labelId).filter(Boolean)) : [activeLabel];
    var recent = recentNames().map(labelId).filter(function(id) { return id && current.indexOf(id) < 0; });
    [[layer ? "This layer" : "Next layer", current], ["Recent", recent]].forEach(function(group) {
      if (!group[1].length) return;
      var row = document.createElement("div");
      row.className = "aw-class-chips";
      var title = document.createElement("span");
      title.className = "aw-class-chips-title"; title.textContent = group[0];
      row.appendChild(title);
      group[1].forEach(function(id) { row.appendChild(classChip(id)); });
      box.appendChild(row);
    });
    box.hidden = !box.children.length;
  }

  function updateHint() {
    var m = getMode(activeTool, activeMode);
    var el = $("tool-hint");
    if (el && m) el.textContent = m.hint;
  }

  function updateToolGuidance() {
    var hint = $("tool-hint");
    var panel = document.querySelector('[data-tool-options="' + activeTool + '"]');
    if (hint && panel) panel.appendChild(hint);
  }

  function updateToolSelection() {
    document.querySelectorAll(".aw-tool-control").forEach(function(btn) {
      btn.classList.toggle("is-selected", btn.dataset.tool === activeTool);
    });
    document.querySelectorAll(".aw-tool-options[data-tool-options]").forEach(function(panel) {   // per-tool wrappers only, not the settings inside them
      panel.classList.toggle("hidden", panel.dataset.toolOptions !== activeTool);
    });
    document.querySelectorAll(".aw-mode-control").forEach(function(btn) {
      btn.classList.toggle("is-selected", btn.dataset.mode === activeMode);
    });
    updateHint();
    updateToolGuidance();
  }

  function updateLabelSelection() {
    var qualifierLayer = layers.find(function(layer) { return layer.id === openQualifiers; });
    if (!qualifierLayer) openQualifiers = null;
    buildRecent();
    document.querySelectorAll(".aw-label-control").forEach(function(btn) {
      var id = parseInt(btn.dataset.label, 10);
      var selected = qualifierLayer ? qualifierLayer.qualifiers.indexOf(LABELS[id].name) >= 0 : id === activeLabel;
      btn.classList.toggle("is-selected", selected);
      btn.classList.toggle("is-main", !!qualifierLayer && id === qualifierLayer.labelId);
      btn.setAttribute("aria-pressed", String(selected));
    });
    var mode = $("class-mode");
    if (!mode) return;
    mode.hidden = !qualifierLayer;
    mode.innerHTML = "";
    if (!qualifierLayer) return;
    var text = document.createElement("span");
    text.textContent = modeNote || "Further labels for " + layerLabel(qualifierLayer) + ": pick classes to add or remove them.";
    var done = document.createElement("button");
    done.type = "button"; done.className = "aw-class-mode-done"; done.textContent = "Done";
    done.onclick = closeQualifiers;
    mode.appendChild(text); mode.appendChild(done);
    modeNote = "";
  }
  var modeNote = "";

  function getSelectedLayer() {
    return layers.find(function(layer) { return layer.id === selectedLayerId; }) || null;
  }

  function selectLayer(id, toggle) {
    var layer = layers.find(function(candidate) { return candidate.id === id; });
    if (!layer) return;
    if (toggle && selectedLayerId === id) { selectedLayerId = null; buildLayerPanel(); renderOverlay(); return; }   // a second click unselects
    selectedLayerId = id;
    activeLabel = layer.labelId;
    updateLabelSelection();
    buildLayerPanel();
    renderOverlay();
    var row = document.querySelector('.aw-layer-table [data-layer-id="' + id + '"]');
    if (row && row.scrollIntoView) row.scrollIntoView({ block: "nearest" });
    if (activeTool === "watershed" && viewMode === "annotate") previewWatershed(layer);
  }

  // The IceWatch view selects the topmost visible layer under a click on the image.
  function selectLayerAt(x, y) {
    for (var i = layers.length - 1; i >= 0; i--) {
      if (layers[i].visible && layers[i].mask[y * W + x] > 127) { selectLayer(layers[i].id, true); return; }
    }
  }

  function previewWatershed(layer) {
    if (!layer || !layer.mask) {
      if (window.awToast) awToast("Select a layer to split with Watershed.", "info");
      return;
    }
    resetInteraction();
    selectedLayerId = layer.id; activeLabel = layer.labelId;
    sendSegment({ mask_b64: maskToPngB64(layer.mask), replace_layer_id: layer.id }, false);
  }

  // ---- tool/mode/label switching ----
  function setTool(name) {
    var def = getTool(name);
    if (!def) return;
    activeTool = name;
    var dm = def.modes.find(function(m){return m.default;}) || def.modes[0];
    activeMode = dm.name;
    interaction = dm.interaction;
    resetInteraction();
    fetch("/api/tool/" + name, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cruise: window.CRUISE, stem: window.STEM }),
    }).catch(function(){});
    if (name === "slic") loadSuperpixels();
    if (name === "watershed" && getSelectedLayer()) previewWatershed(getSelectedLayer());
    updateToolSelection();
    updateStagedChangeStatus();
  }
  // New superpixel settings need a new map.
  document.addEventListener("change", function(event) {
    if (event.target.closest && event.target.closest("#tool-options-slic") && /n_segments|compactness/.test(event.target.name) && activeTool === "slic") loadSuperpixels();
  });

  // ---- views: other images of the same moment, under the same layers ----
  document.addEventListener("click", function(event) {
    var button = event.target.closest("#view-switcher [data-view]");
    if (!button) return;
    var img = $("base-image");
    if (img) img.src = button.dataset.src;
    document.querySelectorAll("#view-switcher [data-view]").forEach(function(b) {
      var on = b === button; b.classList.toggle("is-active", on); b.setAttribute("aria-pressed", String(on));
    });
    window.AW_VIEW = parseInt(button.dataset.view, 10);
    document.dispatchEvent(new CustomEvent("aw-view", { detail: window.AW_VIEW }));
  });

  // ---- view modes ----
  function setViewMode(name) {
    if (["annotate", "rectify", "icewatch"].indexOf(name) < 0) name = "annotate";
    if (viewMode === "annotate" && interaction !== "corners") annotateInteraction = interaction;
    viewMode = name;
    var root = $("obs-root"); if (root) root.dataset.mode = name;
    document.querySelectorAll("[data-mode-button]").forEach(function(b) {
      var on = b.dataset.modeButton === name; b.setAttribute("aria-selected", on); b.classList.toggle("is-active", on);
    });
    points = []; boxStart = boxEnd = null; dragging = false; previewMask = null; previewMasks = []; previewReplaceId = null;
    interaction = name === "rectify" ? "corners" : name === "annotate" ? annotateInteraction : "";
    drawUI(); renderOverlay();
    var url = new URL(location.href);
    if (name === "annotate") url.searchParams.delete("mode"); else url.searchParams.set("mode", name);
    history.replaceState(null, "", url);
    var card = $("layers-card"), home = $(name === "icewatch" ? "icewatch-layers-slot" : "layers-home");
    if (card && home && card.parentNode !== home) home.appendChild(card);
    buildLayerPanel();
    if (name === "icewatch") buildReconciliationPanel();
    document.dispatchEvent(new CustomEvent("aw-mode", { detail: name }));
  }
  function getCorners() { return corners.map(function(c){ return [c.x, c.y]; }); }
  function setCorners(list) { corners = (list || []).slice(0, 4).map(function(c){ return { x: c[0], y: c[1] }; }); drawUI(); emitCorners(); }

  function setMode(name) {
    activeMode = name;
    var m = getMode(activeTool, name);
    if (m) interaction = m.interaction;
    resetInteraction();
    updateToolSelection();
  }

  function relabel(layer, idx) {
    var name = LABELS[idx].name;   // further labels never repeat the layer's class or a class above it
    layer.labelId = idx;
    layer.qualifiers = (layer.qualifiers || []).filter(function(q) { return q !== name && !classIsAncestor(q, name); });
  }

  function setLabel(idx) {
    if (viewMode !== "annotate") {
      updateLabelSelection();
      return;
    }
    var qualifierLayer = layers.find(function(layer) { return layer.id === openQualifiers; });
    if (qualifierLayer) {
      var name = LABELS[idx].name, main = LABELS[qualifierLayer.labelId].name;
      if (name === main || classIsAncestor(name, main)) {
        modeNote = name === main ? name + " is already the layer's class." : main + " is already a kind of " + name + ".";
        updateLabelSelection();
        return;
      }
      var at = qualifierLayer.qualifiers.indexOf(name);
      if (at >= 0) qualifierLayer.qualifiers.splice(at, 1);
      else {
        qualifierLayer.qualifiers = qualifierLayer.qualifiers.filter(function(existing) {
          return !classIsAncestor(name, existing) && !classIsAncestor(existing, name);
        });
        qualifierLayer.qualifiers.push(name);
        rememberClass(name);
      }
      setDirty(true);
      updateLabelSelection();
      buildLayerPanel();
      renderOverlay();
      return;
    }
    activeLabel = idx;
    rememberClass(LABELS[idx].name);
    var layer = getSelectedLayer();
    if (layer && layer.labelId !== idx) {
      relabel(layer, idx);
      setDirty(true);
      buildLayerPanel();
    }
    updateLabelSelection();
    renderOverlay();
  }

  // ---- layer inspector ----
  function classIsAncestor(ancestorName, childName) {
    var child = Object.keys(LABELS).map(function(id) { return LABELS[id]; }).find(function(label) {
      return label.name === childName;
    });
    while (child && child.parent) {
      if (child.parent === ancestorName) return true;
      var parentName = child.parent;
      child = Object.keys(LABELS).map(function(id) { return LABELS[id]; }).find(function(label) {
        return label.name === parentName;
      });
    }
    return false;
  }

  function qualifierToggle(layer) {
    var open = openQualifiers === layer.id;
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "aw-qual-toggle";
    btn.setAttribute("aria-expanded", String(open));
    btn.textContent = open ? "Done"
      : layer.qualifiers.length ? "Also " + layer.qualifiers.join(", ") + " · Edit" : "+ Add label";
    if (viewMode === "icewatch") {
      btn.disabled = true;
      btn.className += " is-disabled";
      btn.textContent = layer.qualifiers.length ? "Also " + layer.qualifiers.join(", ") : "+ Add label";
      btn.title = "Change the class and labels in the Annotate view.";
      return btn;
    }
    btn.title = open ? "Done adding labels" : btn.textContent;
    btn.onclick = function(event) {
      event.stopPropagation();
      if (openQualifiers === layer.id) {
        closeQualifiers();
        return;
      }
      selectLayer(layer.id);
      openQualifiers = layer.id;
      buildLayerPanel();
    };
    return btn;
  }

  function closeQualifiers() {
    if (openQualifiers === null) return;
    openQualifiers = null;
    buildLayerPanel();
  }
  document.addEventListener("keydown", function(e) { if (e.key === "Escape" && openQualifiers !== null) { e.stopImmediatePropagation(); closeQualifiers(); } }, true);

  function buildLayerPanel() {
    var panel = $("layer-panel");
    if (!panel) return;
    updateLabelSelection();
    if (layers.length === 0) {
      panel.innerHTML = '<p class="aw-empty">No layers yet. Use a tool, then press Apply.</p>';
      buildReconciliationPanel(); return;
    }
    panel.innerHTML = "";
    var table = document.createElement("table");
    table.className = "aw-layer-table";
    table.innerHTML = "<thead><tr>" + layerFields.map(function(field) { return "<th>" + field.label + "</th>"; }).join("") + "</tr></thead>";
    var body = document.createElement("tbody");
    layers.forEach(function(layer, index) {
      var row = document.createElement("tr");
      row.className = layer.id === selectedLayerId ? "is-selected" : "";
      row.dataset.layerId = String(layer.id);
      row.onclick = function() { selectLayer(layer.id, true); };
      row.draggable = true;
      row.ondragstart = function(event) {
        row.classList.add("is-dragging");
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/layer-id", String(layer.id));
      };
      row.ondragend = function() { row.classList.remove("is-dragging"); };
      // Dropping a row on another row moves it there; the layer keeps its name.
      row.ondragover = function(event) {
        if (!event.dataTransfer.types.includes("text/layer-id")) return;
        event.preventDefault(); event.dataTransfer.dropEffect = "move";
        var below = event.clientY > row.getBoundingClientRect().top + row.offsetHeight / 2;
        row.classList.toggle("is-drop-before", !below); row.classList.toggle("is-drop-after", below);
      };
      row.ondragleave = function() { row.classList.remove("is-drop-before", "is-drop-after"); };
      row.ondrop = function(event) {
        event.preventDefault();
        var after = row.classList.contains("is-drop-after");
        row.classList.remove("is-drop-before", "is-drop-after");
        var from = layers.findIndex(function(l) { return l.id === parseInt(event.dataTransfer.getData("text/layer-id"), 10); });
        if (from < 0 || layers[from] === layer) return;
        var moved = layers.splice(from, 1)[0], to = layers.indexOf(layer) + (after ? 1 : 0);
        layers.splice(to, 0, moved);
        buildLayerPanel(); renderOverlay(); setDirty(true);
      };

      var number = document.createElement("td");
      number.className = "aw-layer-index";
      var drag = document.createElement("button");
      drag.type = "button";
      drag.className = "aw-layer-drag";
      drag.setAttribute("aria-label", "Select " + layerLabel(layer) + ". Drag the row to an IceWatch category.");
      drag.innerHTML = '<uk-icon icon="hash" height="13"></uk-icon><span>' + (index + 1) + "</span>";
      drag.onclick = function(event) { event.stopPropagation(); selectLayer(layer.id, true); };
      number.appendChild(drag);
      row.appendChild(number);

      var nameCell = document.createElement("td");
      var name = document.createElement("input");
      name.type = "text";
      name.value = layerLabel(layer);
      name.className = "uk-input aw-layer-name";
      name.setAttribute("aria-label", "Label for layer " + (index + 1));
      name.onclick = function(event) { event.stopPropagation(); };
      name.onchange = function() {
        var value = name.value.trim();
        layer.customName = !!value && value !== layer.defaultName;
        layer.name = layer.customName ? value : "";
        setDirty(true); buildLayerPanel();
      };
      nameCell.appendChild(name); row.appendChild(nameCell);

      var classCell = document.createElement("td");
      var swatch = document.createElement("span");
      swatch.className = "aw-layer-swatch";
      swatch.style.background = "rgb(" + LABELS[layer.labelId].color.join(",") + ")";
      var className = document.createElement("span");
      className.className = "aw-layer-class-name";
      className.textContent = LABELS[layer.labelId].name;
      var classBox = document.createElement("div");
      classBox.className = "aw-layer-classbox";
      var classLine = document.createElement("div");
      classLine.className = "aw-layer-classline";
      classLine.appendChild(swatch); classLine.appendChild(className);
      classBox.appendChild(classLine);
      var qual = qualifierToggle(layer);
      if (qual) classBox.appendChild(qual);
      classCell.appendChild(classBox); row.appendChild(classCell);

      var visibleCell = document.createElement("td");
      var eye = document.createElement("button");
      eye.type = "button";
      eye.className = "aw-layer-icon-control" + (layer.visible ? " is-visible" : "");
      eye.setAttribute("aria-label", (layer.visible ? "Hide" : "Show") + " layer " + (index + 1));
      eye.innerHTML = '<uk-icon icon="' + (layer.visible ? "eye" : "eye-off") + '" height="12"></uk-icon>';
      eye.onclick = function(event) { event.stopPropagation(); layer.visible = !layer.visible; buildLayerPanel(); renderOverlay(); setDirty(true); };
      visibleCell.appendChild(eye); row.appendChild(visibleCell);

      var roleCell = document.createElement("td");
      var role = document.createElement("select");
      role.className = "uk-select aw-layer-role aw-themed-select";
      role.setAttribute("aria-label", "Role for layer " + (index + 1));
      ["primary", "secondary", "tertiary", "other"].forEach(function(value) {
        var option = document.createElement("option");
        option.value = value;
        option.textContent = value[0].toUpperCase() + value.slice(1);
        option.selected = layer.role === value;
        role.appendChild(option);
      });
      role.onclick = function(event) { event.stopPropagation(); };
      role.value = layer.role || "primary";
      role.onchange = function() { layer.role = role.value; layer.roleLocked = true; setDirty(true); buildReconciliationPanel(); };
      roleCell.appendChild(role); row.appendChild(roleCell);

      var deleteCell = document.createElement("td");
      var remove = document.createElement("button");
      remove.type = "button";
      remove.className = "aw-layer-icon-control is-destructive";
      remove.innerHTML = '<uk-icon icon="trash-2" height="12"></uk-icon>';
      remove.setAttribute("aria-label", "Delete layer " + (index + 1));
      remove.onclick = function(event) {
        event.stopPropagation(); layers.splice(index, 1);
        if (selectedLayerId === layer.id) selectedLayerId = null;
        buildLayerPanel(); renderOverlay(); setDirty(true);
      };
      deleteCell.appendChild(remove); row.appendChild(deleteCell);
      body.appendChild(row);
    });
    table.appendChild(body);
    var scroll = document.createElement("div");   // narrow screens scroll the table instead of the page
    scroll.className = "aw-table-scroll aw-layer-scroll"; scroll.appendChild(table); panel.appendChild(scroll);
    buildReconciliationPanel();
  }

  function moveLayerToRole(id, role) {
    var layer = layers.find(function(item) { return item.id === id; });
    if (!layer || ["primary", "secondary", "tertiary", "other"].indexOf(role) < 0) return;
    layer.role = role;
    layer.roleLocked = true;
    buildLayerPanel();
    renderOverlay();
    setDirty(true);
  }

  function layerLabel(layer) { return layer.customName ? layer.name : layer.defaultName; }

  function renumberLayers() {
    var i = 1;
    layers.forEach(function(layer) { if (!layer.customName) layer.defaultName = "Layer " + i++; });
    buildLayerPanel(); setDirty(true);
  }

  // The IceWatch form has one slot per category (.aw-bucket[data-role]); each shows the category's layers, which can be dragged between them.
  function buildReconciliationPanel() {
    document.querySelectorAll(".aw-bucket[data-role]").forEach(function(bucket) {
      var role = bucket.dataset.role;
      bucket.innerHTML = "";
      bucket.ondragover = function(event) { event.preventDefault(); bucket.classList.add("is-drop-target"); };
      bucket.ondragleave = function() { bucket.classList.remove("is-drop-target"); };
      bucket.ondrop = function(event) {
        event.preventDefault(); bucket.classList.remove("is-drop-target");
        moveLayerToRole(parseInt(event.dataTransfer.getData("text/layer-id"), 10), role);
      };
      var members = layers.filter(function(layer) { return (layer.role || "primary") === role; });   // every layer shows in the bucket of its role
      if (!members.length) {
        var empty = document.createElement("p");
        empty.className = "aw-reconcile-empty"; empty.textContent = layers.length ? "Drop layers here" : "No layers yet";
        bucket.appendChild(empty);
      }
      members.forEach(function(layer) {
        var chip = document.createElement("div");
        chip.className = "aw-bucket-layer" + (layer.id === selectedLayerId ? " is-selected" : "");
        chip.tabIndex = 0;
        chip.dataset.layerId = String(layer.id);
        chip.title = "Drag to another category";
        chip.onclick = function() { selectLayer(layer.id, true); };
        var swatch = document.createElement("span");
        swatch.className = "aw-layer-swatch"; swatch.style.background = "rgb(" + LABELS[layer.labelId].color.join(",") + ")";
        var text = document.createElement("span");
        text.className = "aw-bucket-layer-text";
        text.innerHTML = "<strong></strong><span></span>";
        text.firstChild.textContent = layerLabel(layer);
        text.lastChild.textContent = LABELS[layer.labelId].name + (layer.qualifiers && layer.qualifiers.length ? " · " + layer.qualifiers.join(", ") : "");
        chip.appendChild(swatch); chip.appendChild(text);
        if (role !== "other") {
          var remove = document.createElement("button");
          remove.type = "button"; remove.className = "aw-bucket-remove";
          remove.textContent = "×";
          remove.title = "Move " + layerLabel(layer) + " out of " + role + " ice";
          remove.setAttribute("aria-label", remove.title);
          remove.onclick = function(event) { event.stopPropagation(); moveLayerToRole(layer.id, "other"); };
          chip.appendChild(remove);
        }
        if (layer.qualifiers && layer.qualifiers.length > 1) {   // the record takes the first one; let the observer choose it
          var pickRow = document.createElement("div");
          pickRow.className = "aw-reconcile-qualifiers";
          layer.qualifiers.forEach(function(name, at) {
            var q = document.createElement("button");
            q.type = "button"; q.className = "aw-reconcile-qualifier" + (at === 0 ? " is-active" : "");
            q.textContent = name; q.setAttribute("aria-pressed", String(at === 0));
            q.title = at === 0 ? "Recorded for this layer" : "Record this one for this layer";
            q.onclick = function(event) {
              event.stopPropagation(); if (at === 0) return;
              layer.qualifiers.splice(at, 1); layer.qualifiers.unshift(name);
              setDirty(true); buildLayerPanel();
            };
            pickRow.appendChild(q);
          });
          chip.appendChild(pickRow);
        }
        bucket.appendChild(chip);
      });
    });
  }

  // Pixels each layer shows on the canvas: where layers overlap, the later layer wins.
  function layerPixels() {
    var owner = new Int16Array(W * H).fill(-1), counts = layers.map(function() { return 0; });
    layers.forEach(function(layer, li) { for (var i = 0; i < layer.mask.length; i++) if (layer.mask[i] > 127) owner[i] = li; });
    for (var i = 0; i < owner.length; i++) if (owner[i] >= 0) counts[owner[i]]++;
    return counts;
  }

  // Proposes categories by the IceWatch protocol (types covering at least 1/10, the three largest, thickest first) and lists the server's notes.
  async function categorize() {
    var pixels = layerPixels();
    try {
      var resp = await fetch("/api/icewatch/categorize", { method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({ layers: layers.map(function(layer, i) {
          return { class_name: LABELS[layer.labelId].name, qualifiers: layer.qualifiers || [], pixels: pixels[i] }; }) }) });
      var data = await resp.json();
      if (!resp.ok) throw new Error(data.error || "Request failed");
      var moved = 0;
      data.roles.forEach(function(role, i) { if (role && !layers[i].roleLocked && layers[i].role !== role) { layers[i].role = role; moved++; } });
      showCategorizeNotes(data);
      buildLayerPanel(); renderOverlay();
      if (moved) setDirty(true);
      if (window.awToast) awToast(moved ? "Layers sorted into categories. Press Save to keep this." : "The layers are already in these categories.", "ok");
      return true;
    } catch (e) { if (window.awToast) awToast("Could not categorize: " + e.message, "error"); return false; }
  }

  async function useLayers() {
    if (!await categorize()) return;
    if (dirty && !await save()) return;
    var form = $("params-panel"), body = new FormData();
    if (form) {
      var field = form.querySelector('[name="reconcile_by"]');
      if (field) body.append("reconcile_by", field.value);
    }
    try {
      var resp = await fetch("/api/params/" + window.CRUISE + "/" + window.STEM + "/sync",
                             { method: "POST", body: body });
      var html = await resp.text();
      if (!resp.ok) throw new Error(html.replace(/<[^>]+>/g, " ").trim() || "Could not use the layers.");
      var incoming = new DOMParser().parseFromString(html, "text/html");
      var selected = Array.from(incoming.querySelectorAll("uk-select[id] select")).map(function(select) {
        return [select.parentElement.id, select.value];
      });
      var panel = $("params-panel");
      if (panel) { panel.outerHTML = html; if (window.htmx) htmx.process(document.getElementById("params-panel")); }
      selected.forEach(function(item) { setTimeout(function() {
        var select = document.querySelector("#" + CSS.escape(item[0]) + " select");
        if (select) { select.value = item[1]; select.dispatchEvent(new Event("change", { bubbles: true })); }
      }, 0); });
      if (window.awToast) awToast("IceWatch record filled from the layers.", "ok");
      buildReconciliationPanel(); markParamsStale();
    } catch (e) { if (window.awToast) awToast(e.message, "error"); }
  }
  function typeText(t) { var parts = (t || "").split(" :: "); return parts.length > 1 ? parts[1] + " (" + parts[0] + ")" : "none"; }
  function showCategorizeNotes(data) {
    var list = $("categorize-notes");
    if (!list) return;
    list.innerHTML = "";
    var items = (data.notes || []).slice();
    if (data.thick_ice_type || data.thin_ice_type) items.unshift("Under 1/10: TH " + typeText(data.thick_ice_type) + ", OT " + typeText(data.thin_ice_type) + ".");
    items.forEach(function(text) { var li = document.createElement("li"); li.textContent = text; list.appendChild(li); });
    list.hidden = !items.length;
  }

  var syncAfterReload = false;
  document.addEventListener("click", function(event) {
    if (event.target.closest("[data-categorize]")) { event.preventDefault(); categorize(); return; }
    if (event.target.closest("[data-use-layers]")) { event.preventDefault(); useLayers(); return; }
    var sync = event.target.closest('#params-panel [hx-post$="/sync"]');
    if (sync && dirty) {   // the record is filled from saved masks: save first, then use the panel that saving reloads
      event.preventDefault(); event.stopImmediatePropagation();
      syncAfterReload = true;
      save().then(function() { if (dirty) syncAfterReload = false; });
    }
  }, true);
  document.addEventListener("htmx:afterSwap", function(event) {
    if (event.target && (event.target.id === "params-panel" || event.target.querySelector && event.target.querySelector("#params-panel"))) {
      buildReconciliationPanel(); markParamsStale();
    }
  });
  document.addEventListener("htmx:afterSettle", function() {   // htmx wires up new buttons only once they settle
    markParamsStale();
    var sync = document.querySelector('#params-panel [hx-post$="/sync"]');
    if (syncAfterReload && !dirty && sync) { syncAfterReload = false; sync.click(); }
  });
  function markParamsStale() {   // what the record and the concentration card show comes from the saved layers
    var form = $("params-panel"); if (form) form.classList.toggle("is-stale", !!dirty);
    var card = $("concentration-card"); if (card) card.classList.toggle("is-stale", !!dirty);
  }

  // ---- actions ----
  function apply() {
    if (!previewMask) return;
    if (previewMasks.length) {
      var sourceIndex = layers.findIndex(function(layer) { return layer.id === previewReplaceId; });
      var source = sourceIndex >= 0 ? layers[sourceIndex] : null;
      var insert = sourceIndex >= 0 ? sourceIndex : layers.length;
      if (sourceIndex >= 0) layers.splice(sourceIndex, 1);
      previewMasks.forEach(function(mask, at) {
        var automatic = "Layer " + (source && !source.customName && at === 0 ? parseInt((source.defaultName || "").slice(6), 10) || nextLayerNumber : nextLayerNumber++);
        layers.splice(insert + at, 0, {
          id: nextId++, recordId: crypto.randomUUID(), labelId: source ? source.labelId : activeLabel, tool: "watershed",
          qualifiers: source ? (source.qualifiers || []).slice() : [], mask: new Uint8Array(mask), visible: true,
          name: source && source.customName ? source.name + " " + (at + 1) : "",
          customName: !!(source && source.customName), defaultName: automatic, role: source ? source.role : "primary",
        });
      });
      selectedLayerId = null; previewMask = null; previewMasks = []; previewReplaceId = null;
      resetInteraction(); buildLayerPanel(); renderOverlay(); setDirty(true);
      return;
    }
    layers.push({
      id: nextId++, recordId: crypto.randomUUID(), labelId: activeLabel, tool: activeTool, qualifiers: [],
      mask: new Uint8Array(previewMask), visible: true,
      name: "", customName: false, defaultName: "Layer " + nextLayerNumber++,
      role: iceRole(activeLabel, ["primary", "secondary", "tertiary"][Math.min(layers.length, 2)]),
    });
    selectedLayerId = null;
    previewMask = null;
    resetInteraction(); buildLayerPanel(); renderOverlay(); setDirty(true);
  }

  function undo() {
    if (stagedHistory.length > 0) {
      stagedHistory.pop();
      stagedChanges = stagedHistory.length;
      rebuildStagedPreview();
      updateStagedChangeStatus();
      return;
    }
    if (previewMask || layers.length === 0) { resetInteraction(); renderOverlay(); return; }
    var removed = layers.pop();
    if (removed.id === selectedLayerId) selectedLayerId = null;
    previewMask = null;
    resetInteraction(); buildLayerPanel(); renderOverlay(); setDirty(true);
  }

  async function clearAll() {
    if (!window.awConfirm || !await window.awConfirm("Remove all layers? The saved masks stay until you press Save.")) return;
    layers = []; selectedLayerId = null; previewMask = null;
    resetInteraction(); buildLayerPanel(); renderOverlay(); setDirty(true);
  }

  // ---- keyboard shortcuts ----
  document.addEventListener("keydown", function(e) {
    // Shortcuts belong to the canvas: leave keys alone in controls, dialogs, dropdowns and the chat, and with modifiers.
    var t = e.target;
    if (t.closest && t.closest("input, select, textarea, button, a, summary, [contenteditable], .uk-modal, .uk-drop, #aw-chat")) return;
    if (viewMode !== "annotate") return;
    var undoKey = e.key === "z" && (e.ctrlKey || e.metaKey) && !e.altKey;
    if ((e.ctrlKey || e.metaKey || e.altKey) && !undoKey) return;
    if (e.key === "Escape") resetInteraction();
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); apply(); }
    if (e.key === "z" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); undo(); }
    var num = parseInt(e.key);
    if (num >= 1 && num <= 9) {
      var btns = Array.prototype.filter.call(document.querySelectorAll("#label-list .aw-label-control"), function(b) { return b.offsetParent; });
      if (btns[num - 1]) setLabel(parseInt(btns[num - 1].dataset.label, 10));
    }
    if (e.key === "s") setTool("sam");
    if (e.key === "l") setTool("slic");
    if (e.key === "t") setTool("otsu-threshold");
    if (e.key === "e") setTool("eraser");
  });

  window.addEventListener("beforeunload", function(e) {
    if (dirty) { e.preventDefault(); e.returnValue = ""; }
  });

  // ---- boot ----
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else { init(); }

  window.AIceWatch = {
    apply: apply, undo: undo, clearAll: clearAll, save: save,
    setTool: setTool, setLabel: setLabel, renumberLayers: renumberLayers,
    setViewMode: setViewMode, getCorners: getCorners, setCorners: setCorners,
    setChangesPerLayer: setChangesPerLayer
  };
})();
