"""The observation page: layers in the IceWatch view, categories, and choosing or creating a rectification."""
import base64
import csv
import io
import json
import subprocess
import time
from playwright.sync_api import expect
from pathlib import Path

import pytest
from PIL import Image

from tests.e2e.conftest import sign_in
from tests.e2e.helpers import confirm_ui, create_cruise, notice, register_source, rows, run

# Top to bottom: grey ice over most of the image, a band of nilas, open water at the bottom.
LAYERS = [("Grey ice", 0.0, 0.6), ("Nilas", 0.6, 0.8), ("Water", 0.8, 1.0)]
HOMOGRAPHY = {"homography": [[0.02, 0, -8], [0, -0.05, 60], [0, 0.0004, 1]]}


def band(size, top, bottom):
    w, h = size
    mask = Image.new("L", size, 0)
    mask.paste(255, (0, int(top * h), w, int(bottom * h)))
    buf = io.BytesIO()
    mask.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


@pytest.fixture(scope="module")
def cruise(browser, live_app, devices):
    """A cruise with two images from one camera; the first has three layers."""
    page = sign_in(browser, live_app)
    register_source(page, live_app, "camera-modal", {"title": "Bow camera", "url": devices.camera_url}, "Register camera")
    create_cruise(page, live_app, "bow", "Bow camera · HTTP camera")
    run(page, "Capture now")
    time.sleep(1.1)                                    # image names are capture times to the second
    run(page, "Capture now")
    first, second = sorted(r[0] for r in rows(page))
    size = Image.open(next((live_app.data / "cruises" / "bow").rglob(f"{first}.jpg"))).size
    instances = [dict(record_id=f"layer-{i}", mask=band(size, top, bottom), class_name=name, role="primary")
                 for i, (name, top, bottom) in enumerate(LAYERS)]
    r = page.request.post(f"{live_app.url}/api/persist/bow/{first}", data=json.dumps({"instances": instances}),
                          headers={"Content-Type": "application/json"})
    assert r.ok, r.text()
    page.context.close()
    return "bow", first, second


def import_homography(page, file_name, content, title=""):
    page.locator(".aw-rect-create", has=page.locator(".aw-rect-method", has_text="Import a homography file")).evaluate("d => d.open = true")
    page.locator("#homography-file").set_input_files(files=[{"name": file_name, "mimeType": "text/plain", "buffer": content}])
    page.locator("#file-title").fill(title)
    with page.expect_navigation():
        page.get_by_role("button", name="Import and use").click()


def open_icewatch(page, app, cruise, stem):
    page.goto(f"{app.url}/observe/{cruise}/{stem}?mode=icewatch")
    page.wait_for_function("document.querySelectorAll('#icewatch-layers-slot tbody tr[data-layer-id]').length === 3 && document.querySelector('.aw-bucket-layer')")


def roles(page):
    """Layer names in each category of the IceWatch record."""
    return {role: page.locator(f".aw-bucket[data-role={role}] .aw-bucket-layer strong").all_inner_texts()
            for role in ("primary", "secondary", "tertiary")}


def table_role(page, name):
    return page.locator("#icewatch-layers-slot tr", has_text=name).locator("select.aw-layer-role").input_value()


def test_observation_table_headings_sort_the_rows(page, live_app, cruise):
    name, first, second = cruise
    page.goto(f"{live_app.url}/cruise/{name}")
    header = page.get_by_role("button", name="Observation")
    header.click()
    forward = page.locator(".aw-table-scroll tbody tr td:nth-child(2) a").all_inner_texts()
    header.click()
    backward = page.locator(".aw-table-scroll tbody tr td:nth-child(2) a").all_inner_texts()
    assert forward == sorted([first, second]) and backward == list(reversed(forward))


DRAG = """([from, to]) => { const src = document.querySelector(from), dst = document.querySelector(to), dt = new DataTransfer();
    src.dispatchEvent(new DragEvent('dragstart', {bubbles: true, dataTransfer: dt}));
    dst.dispatchEvent(new DragEvent('dragover', {bubbles: true, cancelable: true, dataTransfer: dt}));
    if (!src.classList.contains('is-dragging')) throw new Error('the whole layer row is not highlighted while dragging');
    dst.dispatchEvent(new DragEvent('drop', {bubbles: true, cancelable: true, dataTransfer: dt}));
    src.dispatchEvent(new DragEvent('dragend', {bubbles: true, dataTransfer: dt})); }"""


def test_icewatch_view_puts_layers_on_the_left_and_categories_in_the_record(page, live_app, cruise):
    name, first, _ = cruise
    open_icewatch(page, live_app, name, first)
    boxes = page.evaluate("""() => Object.fromEntries(['.aw-obs-centre', '.aw-obs-left', '.aw-obs-right'].map(s => {
        const r = document.querySelector(s).getBoundingClientRect(); return [s, {left: r.left, right: r.right}];
    }))""")
    assert boxes[".aw-obs-centre"]["right"] < boxes[".aw-obs-left"]["left"] < boxes[".aw-obs-right"]["left"], boxes
    assert page.locator("#layers-home #layers-card").count() == 0
    assert roles(page) == {"primary": ["Layer 1", "Layer 2"], "secondary": [], "tertiary": []}, "water is not ice and has no category"

    page.locator("#icewatch-layers-slot tr", has_text="Nilas").locator("select.aw-layer-role").select_option("secondary", force=True)
    assert roles(page)["secondary"] == ["Layer 2"], "changing a layer's role moves it to that category"
    assert page.locator(".aw-bucket-layer").first.get_attribute("draggable") != "true", "category chips are not reordered"

    page.evaluate(DRAG, ['#icewatch-layers-slot tr[data-layer-id="1"]', ".aw-bucket[data-role=tertiary]"])
    assert roles(page)["tertiary"] == ["Layer 1"] and table_role(page, "Grey ice") == "tertiary", "dragging a layer changes its role"
    page.locator(".aw-bucket[data-role=tertiary] .aw-bucket-remove").click()
    assert table_role(page, "Grey ice") == "other", "the bucket's small remove moves the layer to Other"

    page.locator("[data-mode-button=annotate]").click()
    page.locator("#layers-home #layers-card").wait_for()
    assert page.locator("#icewatch-layers-slot #layers-card").count() == 0


def test_unnamed_layer_numbers_are_stable_until_explicit_renumbering(page, live_app, cruise):
    name, first, _ = cruise
    open_with = f"{live_app.url}/observe/{name}/{first}"
    page.goto(open_with)
    page.locator(".aw-layer-table").wait_for()
    page.locator("#layers-home tr", has_text="Nilas").locator(".is-destructive").click()
    assert page.locator("#layers-home .aw-layer-name").evaluate_all("els => els.map(e => e.value)") == ["Layer 1", "Layer 3"]
    page.get_by_role("button", name="Renumber unnamed layers").click()
    assert page.locator("#layers-home .aw-layer-name").evaluate_all("els => els.map(e => e.value)") == ["Layer 1", "Layer 2"]
    page.once("dialog", lambda dialog: dialog.accept())
    page.reload()
    page.locator("#layers-home .aw-layer-table").wait_for()


def test_icewatch_layers_can_be_selected_and_reordered_but_not_relabeled(page, live_app, cruise):
    name, first, _ = cruise
    open_icewatch(page, live_app, name, first)
    row = page.locator("#icewatch-layers-slot tr", has_text="Grey ice")
    edit = row.locator(".aw-qual-toggle")
    assert edit.is_disabled() and "in the Annotate view" in edit.get_attribute("title")
    row.locator(".aw-layer-index").click()
    assert row.evaluate("e => e.classList.contains('is-selected')")
    role = row.locator("select.aw-layer-role")
    role.select_option("secondary", force=True)
    assert table_role(page, "Grey ice") == "secondary"
    page.locator("[data-mode-button=annotate]").click()
    assert not page.locator("#layers-home tr", has_text="Grey ice").locator(".aw-qual-toggle").is_disabled()


def test_icewatch_paired_fields_start_on_the_same_baseline(page, live_app, cruise):
    name, first, _ = cruise
    open_icewatch(page, live_app, name, first)
    tops = page.evaluate("""() => ['total_ice_conc', 'open_water_char'].map(id => {
        const el = document.getElementById(id), host = el.closest('uk-select') || el;
        return Math.round(host.getBoundingClientRect().top);
    })""")
    assert abs(tops[0] - tops[1]) <= 1, tops


def test_categorize_proposes_categories_by_the_icewatch_protocol(page, live_app, cruise):
    name, first, _ = cruise
    open_icewatch(page, live_app, name, first)
    with page.expect_response(lambda r: r.url.endswith("/sync")):
        page.locator("#params-panel").get_by_role("button", name="Use layers").click()
    page.wait_for_function("document.querySelector('.aw-bucket[data-role=secondary] .aw-bucket-layer')")
    # Grey ice (6/10) and nilas (2/10) both cover at least 1/10; grey ice is thicker, so it is primary.
    assert roles(page)["primary"][0] == "Layer 1" and "Layer 2" in roles(page)["secondary"]
    assert table_role(page, "Grey ice") == "primary" and table_role(page, "Nilas") == "secondary"
    assert "The labels do not give ice thickness" in page.locator("#categorize-notes").inner_text()


def test_saved_layers_fill_the_record(page, live_app, cruise):
    name, first, _ = cruise
    page.goto(f"{live_app.url}/observe/{name}/{first}?mode=rectify")
    import_homography(page, "bow.json", json.dumps(HOMOGRAPHY).encode())
    open_icewatch(page, live_app, name, first)
    page.locator("#icewatch-layers-slot tr", has_text="Nilas").locator("select.aw-layer-role").select_option("secondary", force=True)
    page.locator("#icewatch-layers-slot tr", has_text="Grey ice").locator("select.aw-layer-role").select_option("primary", force=True)
    with page.expect_response(lambda r: r.url.endswith("/sync")):
        page.locator("#params-panel").get_by_role("button", name="Use layers").click()
    page.wait_for_timeout(500)
    derived = [" ".join(t.split()) for t in page.locator(".params-derived").all_inner_texts()]
    assert "Grey ice" in derived[0] and "Nilas" in derived[1], derived
    assert page.locator("#params-panel #primary_stage_of_dev select").input_value().endswith("Grey Ice, 10-15cm")


def test_a_rectification_is_imported_reused_and_stopped(page, live_app, cruise):
    name, first, second = cruise
    page.goto(f"{live_app.url}/observe/{name}/{first}?mode=rectify")
    import_homography(page, "bad.txt", b"1 2 3")
    assert "this file has 3" in notice(page)

    import_homography(page, "deck.json", json.dumps(HOMOGRAPHY).encode(), "Deck calibration")
    assert notice(page) == "Imported deck.json as Deck calibration. This image now uses it."
    assert "Deck calibration" in page.locator(".aw-rect-current").inner_text()
    page.locator('[data-viewport-target="rect-stack"][data-viewport-action=in]').click()
    assert page.locator('[data-viewport-scale="rect-stack"]').inner_text() == "125%"
    assert "scale(1.25)" in page.locator("#rect-stack").get_attribute("style")

    page.goto(f"{live_app.url}/observe/{name}/{second}?mode=rectify")
    current = page.locator(".aw-rect-current").inner_text()
    assert "Deck calibration" in current and f"From observation {first}" in current, "a later image from the same camera inherits it"
    page.locator("#rectification_id select").select_option(label="Deck calibration", force=True)
    with page.expect_navigation():
        page.get_by_role("button", name="Use", exact=True).click()
    assert notice(page) == "This image now uses Deck calibration."
    page.get_by_role("button", name="Stop using it here").click()
    with page.expect_navigation():
        confirm_ui(page)
    assert notice(page).startswith("This image no longer uses Deck calibration.")

    page.goto(f"{live_app.url}/rectifications")
    assert "Imported from deck.json" in page.locator("main").inner_text()


def test_the_cruise_page_exports_the_icewatch_records(page, live_app, cruise):
    name, first, _ = cruise
    r = page.request.post(f"{live_app.url}/api/params/{name}/{first}",
                          form={"total_ice_conc": "7", "primary_concentration": "7", "primary_stage_of_dev": "40 :: Young Grey Ice, 10-15cm"})
    assert r.ok, r.text()
    page.goto(f"{live_app.url}/cruise/{name}")
    with page.expect_download() as info:
        page.get_by_role("link", name="IceWatch CSV").click()
    assert info.value.suggested_filename == f"{name}-icewatch.csv"
    text = Path(info.value.path()).read_text()
    assert text.splitlines()[0].split(",")[:9] == ["Date", "PO", "AO", "LAT", "LON", "TC", "OW", "OT", "TH"]
    assert ("7", "7", "40") in [(row["TC"], row["PPC"], row["PT"]) for row in csv.DictReader(io.StringIO(text))]


def test_a_saved_marker_is_shown_under_its_name(page, live_app, cruise):
    name, _, second = cruise
    w, h = Image.open(next((live_app.data / "cruises" / name).rglob(f"{second}.jpg"))).size
    marker = dict(corners=[[0.4 * w, 0.9 * h], [0.6 * w, 0.9 * h], [0.57 * w, 0.75 * h], [0.43 * w, 0.75 * h]],
                  width_m=10, length_m=8, height_m=0, title="Bow mark")
    r = page.request.post(f"{live_app.url}/api/rectify/{name}/{second}", data=json.dumps(marker),
                          headers={"Content-Type": "application/json"})
    assert r.ok, r.text()
    page.goto(f"{live_app.url}/observe/{name}/{second}?mode=rectify")
    page.locator("#rect-stack").wait_for()
    assert page.locator("#rect-source").inner_text() == "Homography: Bow mark", "the saved marker, not a new one"
    with page.expect_response(lambda r: r.url.endswith("/preview")):
        page.locator("#rect-range").fill("60")
        page.locator("#rect-range").dispatch_event("change")
    assert page.locator("#rect-source").inner_text() == "Homography: Bow mark"


def test_real_pointer_drag_moves_a_layer_and_a_second_click_unselects(page, live_app, cruise):
    name, first, _ = cruise
    open_icewatch(page, live_app, name, first)
    page.locator("#icewatch-layers-slot tr[data-layer-id] .aw-layer-drag").nth(1).drag_to(page.locator(".aw-bucket[data-role=tertiary]"))
    expect(page.locator(".aw-bucket[data-role=tertiary] .aw-bucket-layer")).to_have_count(1)
    expect(page.locator(".aw-bucket[data-role=tertiary] .aw-bucket-remove")).to_have_count(1)
    row = page.locator("#icewatch-layers-slot tr[data-layer-id]").first
    row.click(position={"x": 5, "y": 20}); expect(page.locator("#icewatch-layers-slot tr.is-selected")).to_have_count(1)
    row.click(position={"x": 5, "y": 20}); expect(page.locator("#icewatch-layers-slot tr.is-selected")).to_have_count(0)


def test_cruise_export_import_round_trip(page, live_app, cruise):
    """Export packs records, masks, images and CSV; import restores them and refuses duplicates. Runs last: it moves the cruise."""
    import shutil, zipfile
    page.goto(f"{live_app.url}/cruise/bow")
    with page.expect_download() as d: page.get_by_role("link", name="Export").click()
    data = Path(d.value.path()).read_bytes()
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    assert {"bow/cruise.yaml", "bow/icewatch.csv"} <= set(names)
    assert any(n.startswith("bow/observations/") for n in names) and any(n.startswith("bow/masks/") for n in names)
    assert any(n.startswith("bow/images/") and n.endswith(".jpg") for n in names)
    zip_path = live_app.data.parent / "bow.zip"; zip_path.write_bytes(data)

    def upload():
        page.goto(f"{live_app.url}/")
        page.get_by_role("button", name="Import").click()
        page.set_input_files("#cruise-import-form input[type=file]", str(zip_path))
        page.locator("#cruise-import-modal").get_by_role("button", name="Import").click()

    upload(); expect(page.locator("main [role=alert]")).to_contain_text("already exists")
    page.request.post(f"{live_app.url}/cruise/bow/delete")
    shutil.move(live_app.data / "cruises" / "bow", live_app.data.parent / "bow-old")
    upload(); page.wait_for_url(f"{live_app.url}/cruise/bow*")
    expect(page.locator("main [role=alert]")).to_contain_text("Imported bow")
    first = sorted(r[0] for r in rows(page))[0]
    restored = (live_app.data / "cruises" / "bow" / "observations" / f"{first}.yaml").read_text()
    assert restored == (live_app.data.parent / "bow-old" / "observations" / f"{first}.yaml").read_text()
    status = subprocess.run(["git", "-C", str(live_app.data), "status", "--porcelain", "cruises/bow"], capture_output=True, text=True).stdout
    assert status == "", status                        # imported records and masks are committed
