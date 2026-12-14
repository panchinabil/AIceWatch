"""The annotation canvas: brush and eraser strokes, superpixels, the selected layer and how opaque the layers are."""
import base64
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pytest
from playwright.sync_api import expect
from PIL import Image

from tests.e2e.conftest import sign_in
from tests.e2e.helpers import create_cruise, register_source, run

DEMO = Path(__file__).parents[2] / "assets" / "demo" / "demo-cruise.zip"
IMAGE = "demo-cruise/images/bow-026.jpg"   # 1920 × 1080, sea ice
W, H = 1920, 1080


@pytest.fixture(scope="module")
def observation(browser, live_app, tmp_path_factory):
    """One photo of sea ice in a cruise of its own."""
    folder = tmp_path_factory.mktemp("canvas")
    with zipfile.ZipFile(DEMO) as z: (folder / "ice.jpg").write_bytes(z.read(IMAGE))
    page = sign_in(browser, live_app)
    register_source(page, live_app, "image-archive-modal", {"title": "Canvas images", "path": folder})
    create_cruise(page, live_app, "canvas", "Canvas images · Image archive")
    run(page, "Import all")
    page.context.close()
    return "canvas", "ice"


def band(top, bottom):
    """A mask PNG (base64) of the rows from `top` to `bottom` (fractions of the height)."""
    mask = Image.new("L", (W, H), 0)
    mask.paste(255, (0, int(top * H), W, int(bottom * H)))
    buf = io.BytesIO()
    mask.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


def open_with(page, app, cruise, stem, layers=(), mode=""):
    """Save `layers` ((class, top, bottom), …) as the observation's layers, then open it."""
    instances = [dict(record_id=f"layer-{i}", mask=band(top, bottom), class_name=name) for i, (name, top, bottom) in enumerate(layers)]
    r = page.request.post(f"{app.url}/api/persist/{cruise}/{stem}", data=json.dumps({"instances": instances}),
                          headers={"Content-Type": "application/json"})
    assert r.ok, r.text()
    page.goto(f"{app.url}/observe/{cruise}/{stem}" + (f"?mode={mode}" if mode else ""))
    page.wait_for_function(f"document.querySelectorAll('.aw-layer-table tbody tr').length === {len(layers)}"
                           if layers else "document.querySelector('#layer-panel .aw-empty')")


def screen(page, x, y):
    """Where image pixel (x, y) is on the screen."""
    return page.evaluate("""([x, y]) => { const r = document.getElementById('c-ui').getBoundingClientRect();
                                         return [r.left + x * r.width / window.IMG_W, r.top + y * r.height / window.IMG_H]; }""", [x, y])


def stroke(page, start, end, steps=3):
    """Drag from image pixel `start` to `end` with only a few mouse events, as a fast hand does."""
    page.mouse.move(*screen(page, *start))
    page.mouse.down()
    page.mouse.move(*screen(page, *end), steps=steps)
    page.mouse.up()


def apply_and_save(page):
    page.locator("#apply-btn").click()
    page.locator("#save-btn").click()
    page.wait_for_function("document.getElementById('save-status').dataset.kind === 'ok'")


def saved_mask(page, app, cruise, stem, n=1):
    body = page.request.get(f"{app.url}/api/mask/{cruise}/{stem}/{n}").body()
    return np.array(Image.open(io.BytesIO(body)).convert("L")) > 127


def overlay(page, x, y):
    """RGBA of the layer overlay at image pixel (x, y)."""
    return page.evaluate("([x, y]) => [...document.getElementById('c-overlay').getContext('2d').getImageData(x, y, 1, 1).data]", [x, y])


def test_a_fast_brush_stroke_is_one_stroke(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem)
    page.locator(".aw-tool-control[data-tool=brush]").click()
    stroke(page, (200, 540), (1700, 540))
    apply_and_save(page)
    path = saved_mask(page, live_app, cruise, stem)[540, 200:1700]
    assert path.all(), f"{(~path).sum()} pixels along the stroke were left out"


def test_separate_brush_strokes_share_one_preview_and_one_layer(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem)
    page.locator(".aw-tool-control[data-tool=brush]").click()
    stroke(page, (200, 350), (800, 350))
    stroke(page, (1100, 700), (1700, 700))
    apply_and_save(page)
    mask = saved_mask(page, live_app, cruise, stem)
    assert mask[350, 200:800].all() and mask[700, 1100:1700].all()
    assert page.locator(".aw-layer-table tbody tr").count() == 1


def test_brush_keeps_painting_while_part_of_it_remains_on_the_image(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem)
    page.locator(".aw-tool-control[data-tool=brush]").click()
    page.locator(".aw-settings > summary").click()
    toggle = page.locator("#brush-edge-paint")
    assert toggle.is_checked()
    page.locator(".aw-settings > summary").click()
    stroke(page, (5, 500), (-12, 500), steps=1)
    apply_and_save(page)
    assert saved_mask(page, live_app, cruise, stem)[500, :8].all()


def test_bounding_boxes_wait_for_release_and_share_one_layer(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem)
    page.locator(".aw-tool-control[data-tool=otsu-threshold]").click()
    requests = []
    page.on("request", lambda r: requests.append(r.url) if "/api/segment/" in r.url else None)

    page.mouse.move(*screen(page, 200, 150))
    page.mouse.down()
    page.mouse.move(*screen(page, -30, 500), steps=2)
    assert not requests, "leaving the image did not finish the box"
    page.mouse.up()
    page.wait_for_timeout(300)
    expect(page.locator("#apply-btn")).to_be_enabled()
    assert len(requests) == 1

    page.mouse.move(*screen(page, 1100, 500))
    page.mouse.down()
    page.mouse.move(*screen(page, 1750, 900), steps=2)
    page.mouse.up()
    page.wait_for_timeout(300)
    assert len(requests) == 2
    apply_and_save(page)
    assert page.locator(".aw-layer-table tbody tr").count() == 1


def test_watershed_splits_one_selected_layer_in_place(page, live_app, observation):
    cruise, stem = observation
    mask = np.zeros((H, W), np.uint8)
    mask[200:500, 200:600] = 255
    mask[250:700, 900:1400] = 255
    buf = io.BytesIO(); Image.fromarray(mask, "L").save(buf, format="PNG")
    r = page.request.post(f"{live_app.url}/api/persist/{cruise}/{stem}",
                          data=json.dumps({"instances": [{"mask": base64.b64encode(buf.getvalue()).decode(), "class_name": "Grey ice"}]}),
                          headers={"Content-Type": "application/json"})
    assert r.ok, r.text()
    page.goto(f"{live_app.url}/observe/{cruise}/{stem}")
    page.locator(".aw-layer-table tbody tr").click()
    page.locator(".aw-tool-control[data-tool=watershed]").click()
    expect(page.locator("#apply-btn")).to_be_enabled()
    apply_and_save(page)
    assert page.locator(".aw-layer-table tbody tr").count() > 1
    assert set(page.locator(".aw-layer-class-name").all_inner_texts()) == {"Grey ice"}


def test_a_fast_eraser_stroke_erases_its_whole_path(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem, [("Grey ice", 0, 1)])
    page.locator(".aw-tool-control[data-tool=eraser]").click()
    stroke(page, (300, 540), (1600, 540))
    page.locator("#save-btn").click()
    page.wait_for_function("document.getElementById('save-status').dataset.kind === 'ok'")
    path = saved_mask(page, live_app, cruise, stem)[540, 300:1600]
    assert not path.any(), f"{path.sum()} pixels along the stroke were not erased"


def test_superpixels_are_added_while_the_brush_moves(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem)
    with page.expect_response(lambda r: "/api/slic/" in r.url and r.ok):
        page.locator(".aw-tool-control[data-tool=slic]").click()
    page.wait_for_function("""() => { const d = document.getElementById('c-overlay').getContext('2d').getImageData(0, 0, 1920, 1080).data;
                                      for (let i = 3; i < d.length; i += 4) if (d[i]) return true; return false; }""", polling=250)  # the boundaries show
    asked = []
    page.on("request", lambda r: asked.append(r.url) if "/api/segment/" in r.url else None)
    page.mouse.move(*screen(page, 300, 700))
    page.mouse.down()
    page.mouse.move(*screen(page, 900, 700), steps=4)
    expect(page.locator("#apply-btn")).to_be_enabled()   # the superpixels are in the preview before the mouse is released
    page.mouse.up()
    apply_and_save(page)
    assert asked == [], "the browser adds the superpixels itself"
    mask = saved_mask(page, live_app, cruise, stem)
    assert mask[700, 300:900].all(), "every superpixel along the stroke is added"
    assert mask.sum() > 600 * 30 * 2, "whole superpixels, not just the brush's path"


def test_the_selected_layer_is_outlined_and_a_click_selects_it_in_the_icewatch_view(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem, [("Grey ice", 0, 0.5), ("Water", 0.5, 1)], mode="icewatch")
    page.mouse.click(*screen(page, 960, 900))
    selected = page.locator("#icewatch-layers-slot tbody tr.is-selected")
    expect(selected).to_have_count(1)
    assert "Water" in selected.inner_text()
    edge = [overlay(page, 960, y) for y in range(520, 545)]   # just above the water's upper edge
    assert any(r > 230 and g > 180 and b < 90 for r, g, b, _ in edge), f"no outline above the water: {edge}"
    page.locator("#icewatch-layers-slot tr", has_text="Grey ice").locator(".aw-layer-index").click()
    assert "Grey ice" in page.locator("#icewatch-layers-slot tbody tr.is-selected").inner_text()


def test_selected_layer_has_an_outline_at_image_edges(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem, [("Grey ice", 0, 1)])
    page.locator(".aw-layer-table tbody tr").click()
    pixels = page.evaluate("""() => {
      const c = document.getElementById('c-overlay'), g = c.getContext('2d');
      return [g.getImageData(0, 300, 1, 1).data, g.getImageData(900, 0, 1, 1).data,
              g.getImageData(1919, 300, 1, 1).data, g.getImageData(900, 1079, 1, 1).data]
              .map(d => [...d]);
    }""")
    assert all(r > 180 and g > 150 and b < 130 for r, g, b, _ in pixels), pixels


def test_the_opacity_slider_sets_how_strongly_the_layers_cover_the_image(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem, [("Grey ice", 0, 1)])
    set_opacity = "v => { const s = document.getElementById('layer-opacity'); s.value = v; s.dispatchEvent(new Event('input', {bubbles: true})); }"
    page.evaluate(set_opacity, 0)
    assert overlay(page, 960, 540)[3] == 0
    page.evaluate(set_opacity, 100)
    assert overlay(page, 960, 540)[3] == 255
    page.reload()
    page.wait_for_function("document.querySelectorAll('.aw-layer-table tbody tr').length === 1")
    assert page.locator("#layer-opacity").input_value() == "100", "the browser remembers the opacity"
    assert page.locator("#layer-opacity-value").inner_text() == "100%"


def test_annotation_view_zoom_and_pan_keep_annotation_coordinates_correct(page, live_app, observation):
    cruise, stem = observation
    open_with(page, live_app, cruise, stem)
    controls = page
    controls.locator('[data-viewport-target="canvas-stack"][data-viewport-action=in]').click()
    expect(page.locator('[data-viewport-scale="canvas-stack"]')).to_have_text("125%")
    controls.locator('[data-viewport-target="canvas-stack"][data-viewport-action=pan]').click()
    rect = page.locator("#canvas-stack").bounding_box()
    page.mouse.move(rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2)
    page.mouse.down()
    page.mouse.move(rect["x"] + rect["width"] / 2 + 60, rect["y"] + rect["height"] / 2 + 30, steps=2)
    page.mouse.up()
    assert "translate(" in page.locator("#canvas-stack").get_attribute("style")
    controls.locator('[data-viewport-target="canvas-stack"][data-viewport-action=pan]').click()  # back to the selected annotation tool
    page.locator(".aw-tool-control[data-tool=brush]").click()
    stroke(page, (900, 520), (1020, 520))
    apply_and_save(page)
    mask = saved_mask(page, live_app, cruise, stem)
    assert mask[520, 900:1020].all(), "screen points were converted back to image pixels"
    controls.locator('[data-viewport-target="canvas-stack"][data-viewport-action=reset]').click()
    expect(page.locator('[data-viewport-scale="canvas-stack"]')).to_have_text("100%")
