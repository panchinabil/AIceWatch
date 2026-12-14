"""Views, homographies and labels: archives registered on the Sources page and combined with the images by an acquisition."""
import numpy as np
import pytest
from PIL import Image

from tests.e2e.helpers import create_cruise, notice, open_acquisition, open_register_form, register_source, run

SIZE = (80, 60)


@pytest.fixture(scope="module")
def folders(tmp_path_factory):
    """Two images, the same two with drops marked, a homography for the first, and a label image for each: water below ice."""
    root = tmp_path_factory.mktemp("inputs")
    for name in ("images", "drops", "homographies", "labels"):
        (root / name).mkdir()
    values = np.zeros(SIZE[::-1], np.uint8)
    values[: SIZE[1] // 2] = 4
    for stem in ("bow-1", "bow-2"):
        Image.new("RGB", SIZE, (90, 120, 160)).save(root / "images" / f"{stem}.jpg")
        Image.new("RGB", SIZE, (200, 40, 40)).save(root / "drops" / f"{stem}.jpg")
        Image.fromarray(values, "L").save(root / "labels" / f"{stem}.png")
    (root / "homographies" / "bow-1.txt").write_text("1 0 0\n0 1 0\n0 0 1\n")   # the images are already top-down
    return root


def register_label_archive(page, app, title, path, rows):
    open_register_form(page, app, "label-archive-modal")
    form = page.locator("#label-archive-modal form")
    form.locator("[name=title]").fill(title)
    form.locator("[name=path]").fill(str(path))
    for i, (value, label) in enumerate(rows):
        form.locator(f"[name=value_{i}]").fill(str(value))
        form.locator(f"#class_{i} select").select_option(label=label, force=True)
    page.locator("#label-archive-modal").get_by_role("button", name="Register source").click()
    page.wait_for_url("**/sources?notice=*")


def layer_classes(page):
    return page.locator(".aw-layer-class-name").all_inner_texts()


def test_an_acquisition_combines_views_homographies_and_labels(page, live_app, folders):
    register_source(page, live_app, "image-archive-modal", {"title": "Input images", "path": folders / "images"})
    register_source(page, live_app, "image-archive-modal", {"title": "Input drops", "path": folders / "drops"})
    register_source(page, live_app, "homography-archive-modal", {"title": "Input rig", "path": folders / "homographies", "frame_width": SIZE[0],
                                                                 "frame_height": SIZE[1], "px_per_m": 10, "camera_x": SIZE[0] / 2, "camera_y": SIZE[1]})
    register_label_archive(page, live_app, "Input labels", folders / "labels", [(0, "Water"), (4, "Ice")])
    assert notice(page) == "Registered Input labels."

    create_cruise(page, live_app, "inputs", "Input images · Image archive")
    form = open_acquisition(page, "Import all")
    form.locator(".aw-check-summary").click()
    form.locator(".aw-check-option", has_text="Input drops").locator("input").check()
    assert form.locator(".aw-check-summary-text").inner_text() == "Input drops", "the dropdown names the chosen views"
    form.get_by_label("View from Input drops, shown as").fill("With drops")
    form.locator("#homography_source_id select").select_option(label="Input rig · Homography archive", force=True)
    form.locator("#label_source_id select").select_option(label="Input labels · Label archive", force=True)
    form.locator("#split_label_masks").check()
    with page.expect_navigation():
        page.locator("#acquisition-modal").get_by_role("button", name="Save", exact=True).click()
    run(page, "Import all")
    assert notice(page) == "Imported 2 new images. 2 with a view from Input drops, 1 with a homography and 2 with labels."
    assert open_acquisition(page, "Import all").locator("#split_label_masks").is_checked()
    page.locator("#acquisition-modal").get_by_role("button", name="Cancel").click()

    page.goto(f"{live_app.url}/observe/inputs/bow-1")
    page.wait_for_function("document.querySelectorAll('.aw-layer-class-name').length >= 2")
    assert set(layer_classes(page)) == {"Water", "Ice"}
    view = page.locator("#view-switcher").get_by_role("button", name="With drops")
    assert view.get_attribute("title") == "Input drops", "the view goes by the acquisition's name; its source shows on hover"
    assert page.locator("#view-switcher").get_by_role("button", name="Reference").get_attribute("title") == "Input images"
    view.click()
    assert "/api/view/inputs/bow-1/0" in page.locator("#base-image").get_attribute("src")
    assert view.get_attribute("aria-pressed") == "true"
    assert set(layer_classes(page)) == {"Water", "Ice"}, "the layers stay when the view changes"

    page.goto(f"{live_app.url}/observe/inputs/bow-1?mode=rectify")
    assert page.locator(".aw-rect-current-name").inner_text() == "homography archive Input rig, file bow-1.txt"
    page.goto(f"{live_app.url}/sources")
    rig = page.locator("tr", has_text="Input rig")
    assert "inputs" in rig.inner_text(), "the archive lists the cruise that uses it"
